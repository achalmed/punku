"""punku/api_agendas.py — LAS AGENDAS DE PEDIDOS (2026-11-18; lo puro en punku/agendas.py).

    GET    /api/entradas/agendas                          las agendas con sus cifras (la del Presupuesto del año nace sola)
    POST   /api/entradas/agendas                          una agenda nueva {nombre, etiqueta, anio, desde, hasta, palabras, tipos…}
    GET    /api/entradas/agendas/{aid}                    una agenda, con sus tipos (y «Otros»), las posturas y los cargos
    PUT    /api/entradas/agendas/{aid}                    la cambia · DELETE la retira (deja de aplicarse; lo suyo se conserva)
    POST   /api/entradas/agendas/{aid}/reconocer          lo YA recibido que le pide algo (simula; ?aplicar=1 lo incluye y
                                                          le pone la etiqueta). Lo que decidió una persona no se toca.
    GET    /api/entradas/agendas/{aid}/pedidos            sus pedidos (incluidos, posibles y excluidos) con el recibido
    PUT    /api/entradas/agendas/{aid}/pedidos/{eid}      lo que decide una persona {estado, tipos, nota} (también agregar uno)
    POST   /api/entradas/agendas/{aid}/leer               una transcripción o un documento, en pronunciamientos (no guarda)
    POST   /api/entradas/agendas/{aid}/leer-archivo       lo mismo con un archivo (PDF, Word, TXT, SRT, VTT)
    POST   /api/entradas/agendas/{aid}/cargas             guarda la carga y sus pronunciamientos (los revisados en pantalla)
    GET    /api/entradas/agendas/{aid}/cargas             las cargas · DELETE …/cargas/{cid} la quita con sus pronunciamientos
    GET    /api/entradas/agendas/{aid}/pronunciamientos   lo que dijeron las autoridades
    POST   /api/entradas/agendas/{aid}/pronunciamientos   uno escrito a mano · PUT/DELETE …/{pid} lo corrige o lo quita
    GET    /api/entradas/agendas/{aid}/contraste          pedidos frente a pronunciamientos: por pedido, por tipo y la matriz

Va antes que los recibidos en el manifiesto (sus rutas fijas no deben caer en `/{eid}`). La cuenta de invitado solo mira.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario, usuario_actual

from punku import agendas as ag
from punku import eventos as punku_eventos
from punku.db import obtener_sesion_punku
from punku.modelos import Agenda, AgendaCarga, AgendaPedido, AgendaPronunciamiento, Entrada, EtiquetaRecibido

router = APIRouter(prefix="/api/entradas/agendas", tags=["agendas"])

GRUPO_ETIQUETA = "Tema"
COLOR_ETIQUETA = "#7B1FA2"   # el de la etiqueta del presupuesto (punku/presupuesto.py)
ESTADOS = {"incluido": "Incluido", "posible": "Posible, por revisar", "excluido": "Excluido"}
MAX_TEXTO = 2_000_000


def _equipo(u: Usuario) -> None:
    if u.rol == "invitado":
        raise HTTPException(403, "La cuenta de invitado solo puede consultar.")


# --------------------------------------------------------------------------------------------------------------------
# La agenda
# --------------------------------------------------------------------------------------------------------------------


def _como_dict(a: Agenda) -> dict:
    return {"id": a.id, "nombre": a.nombre, "descripcion": a.descripcion, "etiqueta_id": a.etiqueta_id, "anio": a.anio,
            "desde": a.desde, "hasta": a.hasta, "palabras": list(a.palabras or []), "tipos": list(a.tipos or []),
            "tipos_documentales": list(a.tipos_documentales or []), "activa": a.activa}


async def _etiqueta_nombre(sesion: AsyncSession, a: Agenda) -> str:
    if not a.etiqueta_id:
        return ""
    return (await sesion.execute(select(EtiquetaRecibido.nombre).where(EtiquetaRecibido.id == a.etiqueta_id))).scalar() or ""


async def _regla(sesion: AsyncSession, a: Agenda) -> dict:
    """La agenda en la forma que leen las funciones puras (con el nombre de su etiqueta)."""
    return {**_como_dict(a), "etiqueta": await _etiqueta_nombre(sesion, a) or a.nombre}


async def asegurar_presupuesto(sesion: AsyncSession) -> Agenda | None:
    """La agenda del Presupuesto del año (el de punku/presupuesto.py: el siguiente, o el configurado), creada si falta, con
    la etiqueta «Presupuesto AAAA» que ya pone la regla del articulado. Sin commit."""
    from punku import etiquetas as etq
    from punku import presupuesto as pres
    from punku.config import config
    from punku.entradas import hoy_lima

    anio = pres.anio_por_omision(hoy_lima(), config.presupuesto_anio)
    nombre = pres.etiqueta(anio)
    a = (await sesion.execute(select(Agenda).where(func.lower(Agenda.nombre) == nombre.lower()))).scalar()
    if a is not None:
        return a
    base = ag.presupuesto(anio, nombre)
    etiqueta_id = await etq.asegurar(sesion, nombre, pres.GRUPO_ETIQUETA, pres.COLOR_ETIQUETA)
    a = Agenda(nombre=base["nombre"], descripcion=base["descripcion"], etiqueta_id=etiqueta_id, anio=base["anio"], desde=base["desde"],
               hasta=base["hasta"], palabras=base["palabras"], tipos=base["tipos"], tipos_documentales=base["tipos_documentales"])
    sesion.add(a)
    await sesion.flush()
    return a


async def _agenda(sesion: AsyncSession, aid: int) -> Agenda:
    a = await sesion.get(Agenda, aid)
    if a is None:
        raise HTTPException(404, "No existe esa agenda.")
    return a


class DatosAgenda(BaseModel):
    nombre: str = Field(min_length=1, max_length=60)
    etiqueta: str = Field("", max_length=60)
    descripcion: str = Field("", max_length=600)
    anio: str = Field("", max_length=4)
    desde: str = Field("", max_length=10)
    hasta: str = Field("", max_length=10)
    palabras: list[str] = Field(default_factory=list, max_length=40)
    tipos: list[dict] = Field(default_factory=list, max_length=20)
    tipos_documentales: list[str] = Field(default_factory=list, max_length=10)


@router.get("")
async def listar(todas: bool = False, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    await asegurar_presupuesto(sesion)
    await sesion.commit()
    q = select(Agenda).order_by(Agenda.activa.desc(), Agenda.creado_en.desc())
    if not todas:
        q = q.where(Agenda.activa.is_(True))
    agendas = (await sesion.execute(q)).scalars().all()
    cuentas = {(aid, est): n for aid, est, n in (await sesion.execute(
        select(AgendaPedido.agenda_id, AgendaPedido.estado, func.count()).group_by(AgendaPedido.agenda_id, AgendaPedido.estado))).all()}
    prons = dict((await sesion.execute(select(AgendaPronunciamiento.agenda_id, func.count()).group_by(AgendaPronunciamiento.agenda_id))).all())
    cargas = dict((await sesion.execute(select(AgendaCarga.agenda_id, func.count()).group_by(AgendaCarga.agenda_id))).all())
    salida = []
    for a in agendas:
        salida.append({**_como_dict(a), "etiqueta": await _etiqueta_nombre(sesion, a), "incluidos": cuentas.get((a.id, "incluido"), 0),
                       "posibles": cuentas.get((a.id, "posible"), 0), "excluidos": cuentas.get((a.id, "excluido"), 0),
                       "pronunciamientos": prons.get(a.id, 0), "cargas": cargas.get(a.id, 0)})
    return {"agendas": salida}


@router.get("/{aid}")
async def ver(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    a = await _agenda(sesion, aid)
    regla = await _regla(sesion, a)
    return {**regla, "tipos_con_otros": ag.tipos_con_otros(regla), "posturas": ag.POSTURAS, "tipos_autoridad": ag.TIPOS_AUTORIDAD,
            "estados": ESTADOS, "estados_contraste": ag.ESTADOS_CONTRASTE}


async def _guardar(sesion: AsyncSession, a: Agenda, datos: DatosAgenda) -> None:
    from punku import etiquetas as etq

    try:
        v = ag.validar(datos.model_dump())
    except ValueError as err:
        raise HTTPException(422, str(err)) from err
    otra = (await sesion.execute(select(Agenda.id).where(func.lower(Agenda.nombre) == v["nombre"].lower(), Agenda.id != (a.id or 0)))).scalar()
    if otra:
        raise HTTPException(409, "Ya hay una agenda con ese nombre.")
    etiqueta_id = await etq.asegurar(sesion, v["etiqueta"], GRUPO_ETIQUETA, COLOR_ETIQUETA)
    if etiqueta_id is None:
        raise HTTPException(409, f"La etiqueta «{v['etiqueta']}» está retirada: vuelva a activarla o elija otro nombre.")
    a.nombre, a.descripcion, a.anio, a.desde, a.hasta = v["nombre"], v["descripcion"], v["anio"], v["desde"], v["hasta"]
    a.palabras, a.tipos, a.tipos_documentales, a.etiqueta_id = v["palabras"], v["tipos"], v["tipos_documentales"], etiqueta_id


@router.post("")
async def crear(datos: DatosAgenda, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    a = Agenda(creado_por=usuario.id)
    await _guardar(sesion, a, datos)
    sesion.add(a)
    await sesion.flush()
    punku_eventos.bitacora(sesion, usuario.id, "agendas", f"Agenda nueva: {a.nombre}")
    await sesion.commit()
    return _como_dict(a)


@router.put("/{aid}")
async def cambiar(aid: int, datos: DatosAgenda, usuario: Usuario = Depends(usuario_actual),
                  sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    await _guardar(sesion, a, datos)
    a.activa = True
    punku_eventos.bitacora(sesion, usuario.id, "agendas", f"Agenda {a.nombre}: cambió su regla o sus tipos")
    await sesion.commit()
    return _como_dict(a)


@router.delete("/{aid}")
async def retirar(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    a.activa = False
    punku_eventos.bitacora(sesion, usuario.id, "agendas", f"Agenda {a.nombre}: retirada (sus pedidos y pronunciamientos se conservan)")
    await sesion.commit()
    return {"ok": True}


# --------------------------------------------------------------------------------------------------------------------
# Los pedidos
# --------------------------------------------------------------------------------------------------------------------


def _es_respuesta(e: Entrada) -> bool:
    return e.categoria == "respuesta" or bool(e.pedido) or bool(e.responde_a_documento_id)


def _pedidos_al_despacho(e: Entrada) -> list[str]:
    v = (e.ficha_extra or {}).get("pedidos_al_despacho") or []
    if isinstance(v, str):
        return [v]
    return [x if isinstance(x, str) else " ".join(str(y) for y in (x or {}).values() if isinstance(y, str)) for x in v if x]


def decidir(regla: dict, e: Entrada) -> dict | None:
    """Lo que la regla decide de un recibido para una agenda (puro sobre el recibido): None, o {estado, confianza, motivo, tipos}."""
    if e.unida_a:
        return None
    pedidos = _pedidos_al_despacho(e)
    r = ag.pertenece(regla, e.asunto or "", e.resumen or "", pedidos, e.texto or "", _es_respuesta(e),
                     bool(regla.get("etiqueta_id")) and regla["etiqueta_id"] in (e.etiquetas or []), e.tipo_documental or "",
                     e.fecha_recepcion or "")
    if not r:
        return None
    c = ag.clasificar(regla, e.asunto or "", e.resumen or "", pedidos, e.texto or "")
    return {"estado": "posible" if r["confianza"] == "baja" else "incluido", "confianza": r["confianza"],
            "motivo": f"{r['motivo']} · {c['motivo']}"[:400], "tipos": c["tipos"]}


def _poner_etiqueta(e: Entrada, etiqueta_id: int | None) -> bool:
    if etiqueta_id and etiqueta_id not in (e.etiquetas or []):
        e.etiquetas = [*(e.etiquetas or []), etiqueta_id]
        return True
    return False


async def reconocer_en(sesion: AsyncSession, a: Agenda, entradas: list[Entrada], aplicar: bool, usuario_id: int | None) -> list[dict]:
    """La regla sobre esos recibidos: lo nuevo, lo que cambia de tipos o de estado (solo lo de la regla) y nada de lo que
    decidió una persona. Con `aplicar`, lo escribe y pone la etiqueta a lo incluido. Sin commit. → los cambios."""
    regla = await _regla(sesion, a)
    ids = [e.id for e in entradas]
    previos = {p.entrada_id: p for p in (await sesion.execute(select(AgendaPedido).where(
        AgendaPedido.agenda_id == a.id, AgendaPedido.entrada_id.in_(ids)))).scalars().all()} if ids else {}
    cambios = []
    for e in entradas:
        previo = previos.get(e.id)
        if previo is not None and previo.origen == "persona":
            continue
        d = decidir(regla, e)
        if d is None:
            if previo is not None and previo.estado != "excluido":
                # La regla ya no lo ve (cambió la agenda): sale, pero queda la fila para que se vea por qué.
                cambios.append({"entrada_id": e.id, "accion": "sale", "antes": previo.estado, "despues": "excluido", "tipos": previo.tipos,
                                "motivo": "la regla ya no lo reconoce"})
                if aplicar:
                    previo.estado, previo.motivo = "excluido", "la regla ya no lo reconoce"
            continue
        if previo is None:
            cambios.append({"entrada_id": e.id, "accion": "entra", "antes": "", "despues": d["estado"], "tipos": d["tipos"], "motivo": d["motivo"]})
            if aplicar:
                sesion.add(AgendaPedido(agenda_id=a.id, entrada_id=e.id, estado=d["estado"], tipos=d["tipos"], confianza=d["confianza"],
                                        motivo=d["motivo"], origen="regla", usuario_id=usuario_id))
        elif previo.estado != d["estado"] or list(previo.tipos or []) != d["tipos"]:
            cambios.append({"entrada_id": e.id, "accion": "cambia", "antes": previo.estado, "despues": d["estado"], "tipos": d["tipos"],
                            "motivo": d["motivo"]})
            if aplicar:
                previo.estado, previo.tipos, previo.confianza, previo.motivo = d["estado"], d["tipos"], d["confianza"], d["motivo"]
        if aplicar and d["estado"] == "incluido":
            _poner_etiqueta(e, a.etiqueta_id)
    return cambios


async def al_registrar(sesion: AsyncSession, e: Entrada, usuario_id: int | None) -> list[str]:
    """AL REGISTRAR UN RECIBIDO: las agendas activas que le tocan (la del Presupuesto del año nace sola). Sin commit; nunca
    hace fallar el registro. → los nombres de las agendas en que entró."""
    try:
        await asegurar_presupuesto(sesion)
        nombres = []
        for a in (await sesion.execute(select(Agenda).where(Agenda.activa.is_(True)))).scalars().all():
            for c in await reconocer_en(sesion, a, [e], True, usuario_id):
                if c["accion"] == "entra":
                    nombres.append(f"{a.nombre} ({'posible' if c['despues'] == 'posible' else ', '.join(c['tipos'])})")
        return nombres
    except Exception:  # noqa: BLE001 — una agenda nunca impide registrar
        import logging

        logging.getLogger(__name__).exception("Mesa de Partes: no se pudieron aplicar las agendas al recibido %s", e.id)
        return []


def _registro(e: Entrada) -> str:
    from punku import archivo

    return archivo.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else f"recibido {e.id}"


def fila_recibido(e: Entrada) -> dict:
    """Lo del recibido que muestra un pedido (puro sobre el recibido)."""
    extra = e.ficha_extra or {}
    institucion = str(extra.get("remitente_institucion") or "").strip()
    return {"entrada_id": e.id, "registro": _registro(e), "fecha": str(e.fecha_recepcion or "")[:10], "documento": e.documento or "",
            "remitente": e.remitente or "", "cargo": e.remitente_cargo or "", "institucion": institucion,
            "clase_remitente": ag.clase_remitente(e.remitente or "", institucion, e.remitente_cargo or "", str(extra.get("remitente_tipo") or ""),
                                                  e.texto or ""),
            "departamento": str(extra.get("remitente_departamento") or e.departamento or ""), "asunto": e.asunto or "",
            "resumen": e.resumen or "", "estado_recibido": e.estado, "enlace": f"/recibidos?ver={e.id}",
            "claves": ag.claves_de(e.asunto or "", e.resumen or "", institucion, e.remitente or "", " ".join(_pedidos_al_despacho(e)))}


@router.post("/{aid}/reconocer")
async def reconocer(aid: int, aplicar: bool = False, usuario: Usuario = Depends(usuario_actual),
                    sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Lo ya recibido, con la regla de la agenda (simula por omisión)."""
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    entradas = (await sesion.execute(select(Entrada).where(Entrada.unida_a.is_(None)).order_by(Entrada.id))).scalars().all()
    cambios = await reconocer_en(sesion, a, list(entradas), aplicar, usuario.id)
    por_id = {e.id: e for e in entradas}
    items = [{**c, "registro": _registro(por_id[c["entrada_id"]]), "asunto": (por_id[c["entrada_id"]].asunto or "")[:160]} for c in cambios]
    if aplicar and cambios:
        punku_eventos.bitacora(sesion, usuario.id, "agendas", f"Agenda {a.nombre}: la regla sobre lo ya recibido, {len(cambios)} cambio(s)")
        await sesion.commit()
    return {"total": len(items), "entran": sum(1 for c in items if c["accion"] == "entra" and c["despues"] == "incluido"),
            "posibles": sum(1 for c in items if c["despues"] == "posible"), "items": items, "aplicado": bool(aplicar)}


async def _pedidos(sesion: AsyncSession, a: Agenda, estados: tuple[str, ...] = ("incluido", "posible", "excluido")) -> list[dict]:
    filas = (await sesion.execute(select(AgendaPedido, Entrada).join(Entrada, Entrada.id == AgendaPedido.entrada_id)
                                  .where(AgendaPedido.agenda_id == a.id, AgendaPedido.estado.in_(estados))
                                  .order_by(Entrada.fecha_recepcion.desc(), Entrada.id.desc()))).all()
    nombres = ag.nombres_de_tipos(_como_dict(a))
    return [{**fila_recibido(e), "id": p.entrada_id, "pedido_id": p.id, "estado": p.estado, "estado_etiqueta": ESTADOS.get(p.estado, p.estado),
             "tipos": list(p.tipos or []), "tipos_nombres": [nombres.get(t, t) for t in p.tipos or []], "confianza": p.confianza,
             "motivo": p.motivo, "origen": p.origen, "nota": p.nota} for p, e in filas]


@router.get("/{aid}/pedidos")
async def pedidos(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    a = await _agenda(sesion, aid)
    filas = await _pedidos(sesion, a)
    return {"pedidos": filas, "por_estado": {k: sum(1 for f in filas if f["estado"] == k) for k in ESTADOS}}


class DecisionPedido(BaseModel):
    estado: str | None = Field(None, max_length=12)
    tipos: list[str] | None = Field(None, max_length=6)
    nota: str = Field("", max_length=400)


@router.put("/{aid}/pedidos/{eid}")
async def decidir_pedido(aid: int, eid: int, datos: DecisionPedido, usuario: Usuario = Depends(usuario_actual),
                         sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Lo que decide una persona: incluirlo (también uno que la regla no vio), dejarlo como posible, excluirlo (con su
    motivo) o corregir sus tipos. Desde aquí la regla no lo vuelve a tocar. Incluir pone la etiqueta; excluir la quita."""
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    e = await sesion.get(Entrada, eid)
    if e is None:
        raise HTTPException(404, "No existe ese recibido.")
    validos = {t["clave"] for t in ag.tipos_con_otros(_como_dict(a))}
    if datos.estado is not None and datos.estado not in ESTADOS:
        raise HTTPException(422, "Estado no válido.")
    if datos.estado == "excluido" and not datos.nota.strip():
        raise HTTPException(422, "Diga por qué se excluye (queda anotado).")
    p = (await sesion.execute(select(AgendaPedido).where(AgendaPedido.agenda_id == a.id, AgendaPedido.entrada_id == eid))).scalar()
    if p is None:
        d = decidir(await _regla(sesion, a), e)
        p = AgendaPedido(agenda_id=a.id, entrada_id=eid, estado="incluido", tipos=(d or {}).get("tipos") or [ag.OTROS],
                         confianza="alta", motivo="lo agregó una persona")
        sesion.add(p)
    if datos.tipos is not None:
        tipos = [t for t in dict.fromkeys(datos.tipos) if t in validos]
        p.tipos = tipos or [ag.OTROS]
    if datos.estado is not None:
        p.estado = datos.estado
    p.origen, p.nota, p.usuario_id = "persona", datos.nota.strip()[:400] or p.nota, usuario.id
    if a.etiqueta_id:
        if p.estado == "incluido":
            _poner_etiqueta(e, a.etiqueta_id)
        elif p.estado == "excluido" and a.etiqueta_id in (e.etiquetas or []):
            e.etiquetas = [i for i in e.etiquetas if i != a.etiqueta_id]
    punku_eventos.bitacora(sesion, usuario.id, "agendas", f"Agenda {a.nombre}, {_registro(e)}: {ESTADOS[p.estado].lower()}"
                                                          f" ({', '.join(p.tipos)}){' · ' + p.nota if p.nota else ''}")
    await sesion.commit()
    return {"ok": True, "estado": p.estado, "tipos": p.tipos}


# --------------------------------------------------------------------------------------------------------------------
# Las cargas y los pronunciamientos
# --------------------------------------------------------------------------------------------------------------------


class Carga(BaseModel):
    texto: str = Field("", max_length=MAX_TEXTO)
    titulo: str = Field("", max_length=300)
    clase: str = Field("transcripcion", max_length=20)
    autoridad: str = Field("", max_length=200)
    cargo: str = Field("", max_length=200)
    entidad: str = Field("", max_length=200)
    fecha: str = Field("", max_length=10)
    evento: str = Field("", max_length=300)
    fuente: dict = Field(default_factory=dict)
    archivo: str = Field("", max_length=300)
    # Los pronunciamientos revisados en pantalla (al guardar): si no viajan, se leen del texto.
    pronunciamientos: list[dict] | None = None
    todo: bool = False   # también lo que no toca la agenda (saludos, otros temas)


def _leer(regla: dict, c: Carga) -> list[dict]:
    trozos = ag.partir(c.texto, c.autoridad)
    prs = ag.pronunciamientos(regla, trozos, c.autoridad, c.cargo, c.entidad, solo_de_la_agenda=not c.todo)
    for p in prs:
        p["tipo_autoridad"] = ag.tipo_autoridad(p["cargo"] or (c.cargo if p["orador"] == c.autoridad else p["orador"]), p["entidad"] or "")
        p["autoridad"] = p.pop("orador")
    return prs


@router.post("/{aid}/leer")
async def leer(aid: int, datos: Carga, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """La transcripción o el documento, en pronunciamientos leídos (sin guardar): para revisarlos antes de «Guardar»."""
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    if not datos.texto.strip():
        raise HTTPException(422, "Pegue la transcripción o el texto del documento.")
    regla = await _regla(sesion, a)
    prs = _leer(regla, datos)
    return {"pronunciamientos": prs, "trozos": len(ag.partir(datos.texto, datos.autoridad)), "caracteres": len(datos.texto)}


def texto_de_archivo(nombre: str, datos: bytes) -> str:
    """El texto de un PDF (pdftotext, todas las páginas), un Word (su document.xml) o un texto (TXT, SRT, VTT, MD)."""
    from punku import formatos

    ext = Path(nombre or "").suffix.lower()
    if datos[:5] == b"%PDF-" or ext == ".pdf":
        with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
            fh.write(datos)
            fh.flush()
            try:
                r = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", fh.name, "-"], capture_output=True, timeout=120)
            except (OSError, subprocess.SubprocessError) as err:
                raise HTTPException(422, "No se pudo leer el PDF.") from err
            texto = r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""
        if not texto.strip():
            raise HTTPException(422, "El PDF no tiene texto (es un escaneo): regístrelo en la Mesa de Partes para su OCR o pegue el texto.")
        return re.sub(r"[ \t]{2,}", " ", texto)
    if ext in (".docx", ".odt") or datos[:2] == b"PK":
        import io

        try:
            with zipfile.ZipFile(io.BytesIO(datos)) as z:
                xml = z.read("word/document.xml" if "word/document.xml" in z.namelist() else "content.xml").decode("utf-8", "replace")
        except (zipfile.BadZipFile, KeyError) as err:
            raise HTTPException(422, "No se pudo abrir el documento.") from err
        xml = re.sub(r"</w:p>|</text:p>|<w:br/>", "\n", xml)
        from html import unescape

        return unescape(re.sub(r"<[^>]+>", "", xml))
    return formatos.texto_plano(datos)


@router.post("/{aid}/leer-archivo")
async def leer_archivo(aid: int, archivo: UploadFile = File(...), usuario: Usuario = Depends(usuario_actual),
                       sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El texto de un archivo, para ponerlo en la carga (la persona dice después quién habla y lo lee)."""
    _equipo(usuario)
    await _agenda(sesion, aid)
    datos = await archivo.read(25 * 1024 * 1024 + 1)
    if len(datos) > 25 * 1024 * 1024:
        raise HTTPException(413, "El archivo pesa más de 25 MB.")
    texto = texto_de_archivo(archivo.filename or "", datos)
    return {"texto": texto[:MAX_TEXTO], "nombre": archivo.filename or "", "caracteres": len(texto)}


def _limpio_pronunciamiento(p: dict, validos: set[str]) -> dict:
    tipos = [t for t in dict.fromkeys(p.get("tipos") or []) if t in validos] or [ag.OTROS]
    postura = p.get("postura") if p.get("postura") in ag.POSTURAS else "menciona"
    tipo_aut = p.get("tipo_autoridad") if p.get("tipo_autoridad") in ag.TIPOS_AUTORIDAD else ag.tipo_autoridad(p.get("cargo") or "", p.get("entidad") or "")
    return {"autoridad": str(p.get("autoridad") or "")[:200], "cargo": str(p.get("cargo") or "")[:200], "entidad": str(p.get("entidad") or "")[:200],
            "tipo_autoridad": tipo_aut, "minuto": str(p.get("minuto") or "")[:12], "texto": str(p.get("texto") or "")[:20000], "tipos": tipos,
            "postura": postura, "evidencia": str(p.get("evidencia") or "")[:300],
            "montos": [float(m) for m in (p.get("montos") or []) if isinstance(m, (int, float))][:10]}


def _fuente(f: dict) -> dict:
    claves = ("autor", "fecha", "titulo", "medio", "url", "descripcion")
    return {k: str((f or {}).get(k) or "").strip()[:500] for k in claves if (f or {}).get(k)}


@router.post("/{aid}/cargas")
async def guardar_carga(aid: int, datos: Carga, usuario: Usuario = Depends(usuario_actual),
                        sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Guarda la carga (su texto y su fuente) y sus pronunciamientos: los que se revisaron en pantalla o, si no viajan,
    los que se leen del texto."""
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    if not datos.texto.strip() and not datos.pronunciamientos:
        raise HTTPException(422, "No hay nada que guardar.")
    if not (datos.autoridad.strip() or any((p or {}).get("autoridad") for p in datos.pronunciamientos or [])):
        raise HTTPException(422, "Diga quién habla (la autoridad) o póngalo en cada pronunciamiento.")
    regla = await _regla(sesion, a)
    validos = {t["clave"] for t in ag.tipos_con_otros(regla)}
    prs = datos.pronunciamientos if datos.pronunciamientos is not None else _leer(regla, datos)
    fecha = datos.fecha if re.fullmatch(r"\d{4}-\d{2}-\d{2}", datos.fecha or "") else ""
    carga = AgendaCarga(agenda_id=a.id, titulo=datos.titulo.strip() or datos.evento.strip() or f"Lo que dijo {datos.autoridad}".strip(),
                        clase=datos.clase if datos.clase in ("transcripcion", "acta", "documento", "nota") else "transcripcion",
                        autoridad=datos.autoridad.strip(), cargo=datos.cargo.strip(), entidad=datos.entidad.strip(), fecha=fecha,
                        evento=datos.evento.strip(), fuente=_fuente(datos.fuente), texto=datos.texto[:MAX_TEXTO], archivo=datos.archivo,
                        creado_por=usuario.id)
    sesion.add(carga)
    await sesion.flush()
    for n, p in enumerate(prs):
        limpio = _limpio_pronunciamiento({**p, "autoridad": p.get("autoridad") or datos.autoridad, "cargo": p.get("cargo") or "",
                                          "entidad": p.get("entidad") or ""}, validos)
        if not limpio["texto"].strip():
            continue
        sesion.add(AgendaPronunciamiento(agenda_id=a.id, carga_id=carga.id, orden=n + 1, fecha=fecha, creado_por=usuario.id,
                                         origen="persona" if datos.pronunciamientos is not None else "regla", **limpio))
    punku_eventos.bitacora(sesion, usuario.id, "agendas", f"Agenda {a.nombre}: carga «{carga.titulo}», {len(prs)} pronunciamiento(s)")
    await sesion.commit()
    return {"id": carga.id, "pronunciamientos": len(prs)}


@router.get("/{aid}/cargas")
async def cargas(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    a = await _agenda(sesion, aid)
    n = dict((await sesion.execute(select(AgendaPronunciamiento.carga_id, func.count()).where(AgendaPronunciamiento.agenda_id == a.id)
                                   .group_by(AgendaPronunciamiento.carga_id))).all())
    filas = (await sesion.execute(select(AgendaCarga).where(AgendaCarga.agenda_id == a.id).order_by(AgendaCarga.fecha.desc(), AgendaCarga.id.desc()))).scalars().all()
    return {"cargas": [{"id": c.id, "titulo": c.titulo, "clase": c.clase, "autoridad": c.autoridad, "cargo": c.cargo, "entidad": c.entidad,
                        "fecha": c.fecha, "evento": c.evento, "fuente": c.fuente or {}, "referencia": referencia_apa(c), "caracteres": len(c.texto or ""),
                        "pronunciamientos": n.get(c.id, 0)} for c in filas]}


CLASES_CARGA = {"transcripcion": "Transcripción", "acta": "Acta", "documento": "Documento", "nota": "Nota"}


def referencia_apa(c: AgendaCarga) -> str:
    """La referencia APA 7 de una carga (la regla común de tiqsi/apa.py): «Autor. (2026, 18 de noviembre). Título
    [Transcripción]. Medio. URL». El autor, el que se dio o la entidad de la autoridad; sin fecha, «s. f.»."""
    from tiqsi import apa

    f = c.fuente or {}
    autor = f.get("autor") or c.entidad or c.autoridad or ""
    titulo = (f.get("titulo") or c.titulo or c.evento or "Sin título").rstrip(".")
    clase = CLASES_CARGA.get(c.clase, "")
    return apa.referencia_pagina(f"{titulo} [{clase}]" if clase else titulo, autor=autor, fecha=f.get("fecha") or c.fecha or "",
                                 sitio=f.get("medio") or "", url=f.get("url") or "")


@router.delete("/{aid}/cargas/{cid}")
async def quitar_carga(aid: int, cid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    c = await sesion.get(AgendaCarga, cid)
    if c is None or c.agenda_id != a.id:
        raise HTTPException(404, "No existe esa carga.")
    n = (await sesion.execute(delete(AgendaPronunciamiento).where(AgendaPronunciamiento.carga_id == cid))).rowcount
    await sesion.delete(c)
    punku_eventos.bitacora(sesion, usuario.id, "agendas", f"Agenda {a.nombre}: quitó la carga «{c.titulo}» y sus {n} pronunciamiento(s)")
    await sesion.commit()
    return {"ok": True, "quitados": n}


async def _pronunciamientos(sesion: AsyncSession, a: Agenda) -> list[dict]:
    filas = (await sesion.execute(select(AgendaPronunciamiento, AgendaCarga).outerjoin(AgendaCarga, AgendaCarga.id == AgendaPronunciamiento.carga_id)
                                  .where(AgendaPronunciamiento.agenda_id == a.id)
                                  .order_by(AgendaPronunciamiento.fecha.desc(), AgendaPronunciamiento.carga_id, AgendaPronunciamiento.orden))).all()
    nombres = ag.nombres_de_tipos(_como_dict(a))
    return [{"id": p.id, "carga_id": p.carga_id, "orden": p.orden, "autoridad": p.autoridad, "cargo": p.cargo, "entidad": p.entidad,
             "tipo_autoridad": p.tipo_autoridad, "tipo_autoridad_etiqueta": ag.TIPOS_AUTORIDAD.get(p.tipo_autoridad, ""), "fecha": p.fecha,
             "minuto": p.minuto, "texto": p.texto, "tipos": list(p.tipos or []), "tipos_nombres": [nombres.get(t, t) for t in p.tipos or []],
             "postura": p.postura, "postura_etiqueta": ag.POSTURAS.get(p.postura, ""), "evidencia": p.evidencia, "montos": list(p.montos or []),
             "origen": p.origen, "carga": c.titulo if c else "", "evento": c.evento if c else "", "referencia": referencia_apa(c) if c else ""}
            for p, c in filas]


@router.get("/{aid}/pronunciamientos")
async def pronunciamientos(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    a = await _agenda(sesion, aid)
    return {"pronunciamientos": await _pronunciamientos(sesion, a)}


class Pronunciamiento(BaseModel):
    autoridad: str = Field("", max_length=200)
    cargo: str = Field("", max_length=200)
    entidad: str = Field("", max_length=200)
    tipo_autoridad: str = Field("", max_length=20)
    fecha: str = Field("", max_length=10)
    minuto: str = Field("", max_length=12)
    texto: str = Field("", max_length=20000)
    tipos: list[str] = Field(default_factory=list, max_length=6)
    postura: str = Field("", max_length=12)


@router.post("/{aid}/pronunciamientos")
async def nuevo_pronunciamiento(aid: int, datos: Pronunciamiento, usuario: Usuario = Depends(usuario_actual),
                                sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Uno escrito a mano (lo que se oyó y no tiene transcripción): si no trae tipos o postura, los lee la regla."""
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    if not datos.texto.strip() or not datos.autoridad.strip():
        raise HTTPException(422, "Escriba quién lo dijo y qué dijo.")
    regla = await _regla(sesion, a)
    leido = ag.pronunciamientos(regla, [{"orador": datos.autoridad, "minuto": datos.minuto, "texto": datos.texto}], solo_de_la_agenda=False)[0]
    limpio = _limpio_pronunciamiento({**leido, **{k: v for k, v in datos.model_dump().items() if v}}, {t["clave"] for t in ag.tipos_con_otros(regla)})
    p = AgendaPronunciamiento(agenda_id=a.id, fecha=datos.fecha if re.fullmatch(r"\d{4}-\d{2}-\d{2}", datos.fecha or "") else "",
                              origen="persona", creado_por=usuario.id, **limpio)
    sesion.add(p)
    await sesion.commit()
    return {"id": p.id}


@router.put("/{aid}/pronunciamientos/{pid}")
async def corregir_pronunciamiento(aid: int, pid: int, datos: Pronunciamiento, usuario: Usuario = Depends(usuario_actual),
                                   sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    p = await sesion.get(AgendaPronunciamiento, pid)
    if p is None or p.agenda_id != a.id:
        raise HTTPException(404, "No existe ese pronunciamiento.")
    validos = {t["clave"] for t in ag.tipos_con_otros(_como_dict(a))}
    actual = {"autoridad": p.autoridad, "cargo": p.cargo, "entidad": p.entidad, "tipo_autoridad": p.tipo_autoridad, "minuto": p.minuto,
              "texto": p.texto, "tipos": p.tipos, "postura": p.postura, "evidencia": p.evidencia, "montos": p.montos}
    limpio = _limpio_pronunciamiento({**actual, **{k: v for k, v in datos.model_dump().items() if v}}, validos)
    for k, v in limpio.items():
        setattr(p, k, v)
    if datos.fecha and re.fullmatch(r"\d{4}-\d{2}-\d{2}", datos.fecha):
        p.fecha = datos.fecha
    p.origen = "persona"
    await sesion.commit()
    return {"ok": True}


@router.delete("/{aid}/pronunciamientos/{pid}")
async def quitar_pronunciamiento(aid: int, pid: int, usuario: Usuario = Depends(usuario_actual),
                                 sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    a = await _agenda(sesion, aid)
    p = await sesion.get(AgendaPronunciamiento, pid)
    if p is None or p.agenda_id != a.id:
        raise HTTPException(404, "No existe ese pronunciamiento.")
    await sesion.delete(p)
    await sesion.commit()
    return {"ok": True}


# --------------------------------------------------------------------------------------------------------------------
# El contraste
# --------------------------------------------------------------------------------------------------------------------


async def contraste_de(sesion: AsyncSession, a: Agenda) -> dict:
    regla = _como_dict(a)
    peds = await _pedidos(sesion, a, ("incluido",))
    prs = await _pronunciamientos(sesion, a)
    c = ag.contraste(regla, peds, prs)
    por_id = {p["id"]: p for p in peds}
    # El estado del cruce va aparte del estado del pedido en la agenda (incluido, posible, excluido).
    c["pedidos"] = [{**por_id[x["id"]], "contraste": x["estado"], "contraste_etiqueta": x["estado_etiqueta"], "directos": x["directos"],
                     "por_tema": x["por_tema"], "cita": x["cita"], "tema_postura": x["tema_postura"], "tema_autoridad": x["tema_autoridad"]}
                    for x in c["pedidos"]]
    c["tipos"] = ag.tipos_con_otros(regla)
    c["por_clase"] = [{"clase": k, "n": n} for k, n in sorted(
        {f["clase_remitente"]: sum(1 for g in peds if g["clase_remitente"] == f["clase_remitente"]) for f in peds}.items(), key=lambda x: -x[1])]
    return c


@router.get("/{aid}/contraste")
async def contraste(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    a = await _agenda(sesion, aid)
    return await contraste_de(sesion, a)
