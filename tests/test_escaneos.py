"""Los escaneos del teléfono por revisar (2026-12-21; punku/escaneos.py): quién los ve, qué se recibe y cuándo se van.

Las rutas se prueban sin base. Lo que es de la base (repetidos, tope, caducidad, consumo al registrar) corre solo si
`PUNKU_BASE_PRUEBA` da la dirección de una base de pruebas (su nombre debe decir «prueba»); si no, se salta.
"""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tiqsi.puertos import usuario_actual

from punku import api_entradas, api_escaneos, contrato, escaneos
from punku.db import obtener_sesion_punku
from punku.manifiesto import MANIFIESTO

PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
BASE = os.environ.get("PUNKU_BASE_PRUEBA", "")
con_base = pytest.mark.skipif("prueba" not in BASE.rsplit("/", 1)[-1], reason="sin PUNKU_BASE_PRUEBA")


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    """Las rutas, con dos escaneos guardados: el 1 es de la cuenta 7 y el 2, de la 8."""
    guardados = {}
    for i, de in ((1, 7), (2, 8)):
        (tmp_path / f"{i}.pdf").write_bytes(PDF)
        guardados[i] = SimpleNamespace(id=i, usuario_id=de, nombre=f"Escaneo {i}.pdf", archivo=f"{i}.pdf", bytes=len(PDF),
                                       paginas=1, creado_en=None)
    usuario = SimpleNamespace(id=7, rol="asesor")
    recibidos = []

    class Sesion:
        async def get(self, _modelo, i):
            return guardados.get(i)

    async def de(_s, uid):
        return [e for e in guardados.values() if e.usuario_id == uid]

    async def descartar(_s, e):
        guardados.pop(e.id)

    async def recibir(_s, uid, ruta, nombre):
        recibidos.append((uid, nombre, ruta.read_bytes()))
        return {"id": 3, "estado": "nuevo"}

    async def analizar_lote(_s, archivos):
        return [{"nombre": a.filename, "bytes": len(await a.read())} for a in archivos]

    monkeypatch.setattr(escaneos, "raiz", lambda: tmp_path)
    monkeypatch.setattr(escaneos, "de", de)
    monkeypatch.setattr(escaneos, "descartar", descartar)
    monkeypatch.setattr(escaneos, "recibir", recibir)
    monkeypatch.setattr(api_escaneos, "_analizar_lote", analizar_lote)

    def carpeta():
        (tmp_path / "lote").mkdir(exist_ok=True)
        return tmp_path / "lote"
    monkeypatch.setattr(api_escaneos, "_carpeta_de_trabajo", carpeta)

    app = FastAPI()
    for r in MANIFIESTO.routers:   # con el orden de verdad: `/escaneos` no debe caer en `/{eid}`
        app.include_router(r)
    app.dependency_overrides[usuario_actual] = lambda: usuario
    app.dependency_overrides[obtener_sesion_punku] = lambda: Sesion()
    c = TestClient(app)
    c.usuario, c.recibidos, c.guardados, c.lote = usuario, recibidos, guardados, tmp_path / "lote"
    return c


def _subir(c, datos=PDF, nombre="Escaneo.pdf"):
    return c.post("/api/entradas/escaneos/subir", files={"archivo": (nombre, datos, "application/pdf")})


def test_cada_quien_ve_solo_los_suyos(cliente):
    assert [e["id"] for e in cliente.get("/api/entradas/escaneos").json()] == [1]
    assert cliente.post("/api/entradas/escaneos/2/analizar").status_code == 404
    assert cliente.delete("/api/entradas/escaneos/2").status_code == 404
    assert 2 in cliente.guardados


def test_se_lee_por_el_camino_de_cualquier_archivo_y_sigue_por_revisar(cliente):
    r = cliente.post("/api/entradas/escaneos/1/analizar")
    assert r.json() == [{"nombre": "Escaneo 1.pdf", "bytes": len(PDF)}] and 1 in cliente.guardados
    assert cliente.delete("/api/entradas/escaneos/1").json() == {"id": 1} and 1 not in cliente.guardados


def test_subir_guarda_para_la_cuenta_del_token_y_limpia_lo_temporal(cliente):
    r = _subir(cliente)
    assert r.status_code == 201 and r.json() == {"id": 3, "estado": "nuevo"}
    assert cliente.recibidos == [(7, "Escaneo.pdf", PDF)] and not cliente.lote.exists()


def test_solo_pdf_y_con_tope(cliente, monkeypatch):
    assert _subir(cliente, nombre="foto.jpg").status_code == 422
    monkeypatch.setattr(api_entradas.formatos, "MAX_BYTES", 10)
    assert _subir(cliente).status_code == 413
    assert cliente.recibidos == [] and not cliente.lote.exists()


def test_lo_que_no_es_pdf_por_dentro_se_rechaza(tmp_path):
    (tmp_path / "x.pdf").write_bytes(b"no soy un PDF")
    with pytest.raises(escaneos.NoEsPdf):
        asyncio.run(escaneos.recibir(None, 7, tmp_path / "x.pdf", "x.pdf"))


def test_el_invitado_no_escanea_ni_ve(cliente):
    cliente.usuario.rol = "invitado"
    assert _subir(cliente).status_code == 403
    assert cliente.get("/api/entradas/escaneos").json() == []
    assert cliente.post("/api/entradas/escaneos/1/analizar").status_code == 403


def test_un_escaneo_por_revisar_no_es_un_archivo_huerfano():
    assert ("escaneos_por_revisar", "archivo") in {(m.__tablename__, c) for m, c in contrato.columnas_con_rutas()}


@con_base
def test_repetidos_tope_caducidad_y_registro(tmp_path, monkeypatch):
    from sqlalchemy import delete, select, update
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from punku.modelos import BasePunku, EscaneoPorRevisar as E

    monkeypatch.setattr(escaneos, "raiz", lambda: tmp_path)
    A, B = 990_001, 990_002   # cuentas que no existen: no se mezclan con las de la base

    def pdf(n: int):
        (tmp_path / f"{n}.pdf").write_bytes(PDF + str(n).encode())
        return tmp_path / f"{n}.pdf"

    async def todo():
        motor = create_async_engine(BASE)
        async with motor.begin() as con:
            await con.run_sync(BasePunku.metadata.create_all)
        async with AsyncSession(motor, expire_on_commit=False) as s:
            await s.execute(delete(E).where(E.usuario_id.in_([A, B])))
            await s.commit()
            try:
                uno = await escaneos.recibir(s, A, pdf(1), "Escaneo.pdf")
                assert uno["estado"] == "nuevo"
                assert await escaneos.recibir(s, A, pdf(1), "Otro.pdf") == {"id": uno["id"], "estado": "repetido"}
                ajeno = await escaneos.recibir(s, B, pdf(1), "Escaneo.pdf")   # la misma hoja, de otra persona: es suya
                assert ajeno["estado"] == "nuevo" and await escaneos.uno(s, A, ajeno["id"]) is None
                fila = await escaneos.uno(s, A, uno["id"])
                archivo = escaneos.ruta_de(fila)
                assert archivo.is_file()

                monkeypatch.setattr(escaneos, "MAX_ESPERANDO", 1)
                with pytest.raises(escaneos.Lleno):
                    await escaneos.recibir(s, A, pdf(2), "Escaneo.pdf")
                monkeypatch.setattr(escaneos, "MAX_ESPERANDO", 50)

                await escaneos.registrados(s, [fila.sha256])   # registrado: deja de esperar, con su archivo
                assert await escaneos.de(s, A) == [] and await escaneos.de(s, B) == [] and not archivo.exists()

                viejo = await escaneos.recibir(s, A, pdf(3), "Escaneo.pdf")
                await s.execute(update(E).where(E.id == viejo["id"])
                                .values(creado_en=datetime.now(timezone.utc) - timedelta(days=escaneos.DIAS + 1)))
                await s.commit()
                assert await escaneos.de(s, A) == []
                assert (await s.execute(select(E.id).where(E.id == viejo["id"]))).first() is None
                assert not list((tmp_path / "recibidos" / escaneos.CARPETA).iterdir())
            finally:
                await s.execute(delete(E).where(E.usuario_id.in_([A, B])))
                await s.commit()
        await motor.dispose()

    asyncio.run(todo())
