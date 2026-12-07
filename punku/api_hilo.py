"""EL CASO COMPLETO y COMPARTIR UNA RESPUESTA (2026-11-14; las reglas puras, en punku/compartir.py).

- `GET  /api/entradas/{id}/hilo`                — el pedido, lo que hicimos, lo que respondieron, de dónde vino, a quién se
                                                   le devuelve y lo ya compartido, desde cualquier recibido de la cadena.
- `GET  /api/entradas/hilo/documento/{doc}`     — lo mismo desde un oficio nuestro.
- `POST /api/entradas/{id}/compartir/preparar`  — el mensaje y, si se pide, el enlace temporal al PDF.
- `POST /api/entradas/{id}/compartir`           — registra una salida (WhatsApp, el PDF, correo, su mesa de partes, enlace).
- `GET  /api/entradas/{id}/compartidos`         — lo compartido y los enlaces de ese recibido.
- `POST /api/entradas/compartidos/enlaces/{id}/retirar` — el enlace deja de abrir.
- `GET  /api/publico/compartido/{token}`        — PÚBLICA: el PDF de un enlace vigente; lo demás, el mismo 404.

Reutiliza lo de la ficha (`api_entradas._vinculos`, `_cruce`): no hay un segundo cálculo de quién respondió.
"""
from __future__ import annotations

import asyncio
import logging
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tiqsi.puertos import Usuario, usuario_actual
from tiqsi.pdf import contar_paginas
from tiqsi.web import enviar_archivo

from punku import compartir as cmp
from punku import mesa_virtual as mv
from punku import entradas as svc
from punku import puertos
from punku.api_entradas import _breve_entrada, _cruce, _entrada, _vinculos
from punku.db import obtener_sesion_punku
from punku.modelos import Analisis, Caso, CasoAccion, CasoVinculo, EnlaceCompartido, Entrada, EntradaArchivo, EnvioRecibido, MesaArchivo, MesaTramite

log = logging.getLogger("qillqa.compartir")

router = APIRouter(prefix="/api/entradas", tags=["recibidos"])
router_publico = APIRouter(prefix="/api/publico/compartido", tags=["público"])


# --- el caso completo ------------------------------------------------------------------------------------------------

async def _pedido_de(sesion: AsyncSession, e: Entrada) -> Entrada:
    """El recibido que originó la cadena: si `e` responde a un oficio nuestro, el recibido que ese oficio atendía."""
    if not e.responde_a_documento_id:
        return e
    rels = await puertos.relaciones_de(f"doc:{e.responde_a_documento_id}")
    for pid in cmp.pedidos_de_relaciones(rels, e.responde_a_documento_id):
        if pid != e.id:
            p = await sesion.get(Entrada, pid)
            if p is not None:
                return p
    return e


async def _respuestas(sesion: AsyncSession, ids: list[int]) -> dict[int, dict]:
    """Lo sistematizado de cada respuesta: su documento, su resumen, sus compromisos y plazos, si se estudió y cuántas
    veces se compartió."""
    if not ids:
        return {}
    filas = {e.id: e for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(ids)))).scalars()}
    acciones = (await sesion.execute(select(CasoAccion).where(CasoAccion.fuente_ref.in_([f"entrada:{i}" for i in ids]))
                                     .order_by(CasoAccion.plazo, CasoAccion.id))).scalars().all()
    estudiadas = set((await sesion.execute(select(Analisis.entrada_id).where(Analisis.entrada_id.in_(ids)))).scalars())
    envios = dict((await sesion.execute(select(EnvioRecibido.entrada_id, func.count()).where(EnvioRecibido.entrada_id.in_(ids))
                                        .group_by(EnvioRecibido.entrada_id))).all())
    salida = {}
    for i, e in filas.items():
        salida[i] = {
            "documento": e.documento or "", "resumen": e.resumen or "", "fecha_documento": e.fecha_documento or "",
            "compromisos": [{"id": a.id, "tipo": a.tipo, "descripcion": a.descripcion, "plazo": a.plazo, "estado": a.estado,
                             "caso_id": a.caso_id} for a in acciones if a.fuente_ref == f"entrada:{i}"],
            "estudiada": i in estudiadas, "compartida": int(envios.get(i, 0)),
        }
    return salida


async def _beneficiario(sesion: AsyncSession, pedido: Entrada) -> dict:
    fichas = await puertos.fichas([pedido.remitente_persona_id] if pedido.remitente_persona_id else [],
                                  [pedido.remitente_institucion_id] if pedido.remitente_institucion_id else [])
    persona = fichas["personas"].get(pedido.remitente_persona_id) if pedido.remitente_persona_id else None
    inst = fichas["instituciones"].get(pedido.remitente_institucion_id) if pedido.remitente_institucion_id else None
    mesa = None
    tramite = None
    if pedido.via == "mesa_virtual":
        t = (await sesion.execute(select(MesaTramite).where(MesaTramite.entrada_id == pedido.id))).scalar()
        if t is not None:
            mesa = {"nombre": t.nombre, "correo": t.correo, "telefono": t.telefono}
            tramite = {"expediente": t.expediente, "estado": t.estado}
    nombre = (persona or {}).get("nombre") or (mesa or {}).get("nombre") or pedido.remitente or ""
    return {
        "nombre": nombre, "cargo": (persona or {}).get("cargo") or pedido.remitente_cargo or "",
        "persona_id": (persona or {}).get("id"), "institucion_id": (inst or {}).get("id"),
        "institucion": (inst or {}).get("nombre") or "",
        "contactos": cmp.contactos(persona, inst, mesa),
        # El pedido llegó por nuestra mesa virtual: la respuesta puede quedar en su trámite (C4, 2026-11-14).
        "tramite": tramite,
    }


async def _envios(sesion: AsyncSession, entrada_ids: list[int]) -> list[dict]:
    if not entrada_ids:
        return []
    filas = (await sesion.execute(select(EnvioRecibido).where(EnvioRecibido.entrada_id.in_(entrada_ids))
                                  .order_by(EnvioRecibido.creado_en.desc(), EnvioRecibido.id.desc()).limit(50))).scalars().all()
    nombres = await puertos.nombres_de({f.creado_por for f in filas if f.creado_por})
    return [{"id": f.id, "entrada_id": f.entrada_id, "archivo_id": f.archivo_id, "via": f.via,
             "via_texto": cmp.ETIQUETA_VIA.get(f.via, f.via), "destinatario": f.destinatario, "contacto": f.contacto,
             "por": nombres.get(f.creado_por, ""), "en": f.creado_en.isoformat() if f.creado_en else None} for f in filas]


async def _hilo(sesion: AsyncSession, e: Entrada) -> dict:
    pedido = await _pedido_de(sesion, e)
    vinculos = await _vinculos(sesion, pedido)
    ids_doc = [v["id"] for v in vinculos]
    if e.responde_a_documento_id and e.responde_a_documento_id not in ids_doc:
        # Una respuesta a un oficio que aún no está ligado a un pedido: el oficio entra igual.
        breve = (await puertos.breves([e.responde_a_documento_id])).get(e.responde_a_documento_id)
        if breve:
            vinculos.append({**breve, "rol": "consulta", "tipo": "responde", "fuente": "", "contexto": "", "relacion_id": 0})
            ids_doc.append(e.responde_a_documento_id)
    destinatarios = [d for d in [await puertos.destinatarios_de(i) for i in ids_doc] if d]
    cruce = await _cruce(destinatarios, sesion)
    oficios = []
    for v in vinculos:
        c = cruce.get(v["id"]) or {"destinatarios": [], "copias": [], "sin_asignar": [], "respondieron": 0, "faltan": 0}
        oficios.append({**v, **c})
    ids_resp = sorted({r["id"] for o in oficios for d in o["destinatarios"] + o["copias"] for r in d["respuestas"]}
                      | {r["id"] for o in oficios for r in o["sin_asignar"]})
    sistematizado = await _respuestas(sesion, ids_resp)
    for o in oficios:
        for d in o["destinatarios"] + o["copias"]:
            d["respuestas"] = [{**r, **sistematizado.get(r["id"], {})} for r in d["respuestas"]]
        o["sin_asignar"] = [{**r, **sistematizado.get(r["id"], {})} for r in o["sin_asignar"]]
    # Los casos y la Semana de representación que lo reúnen.
    refs = [f"entrada:{pedido.id}", f"entrada:{e.id}"]
    caso_ids = list(dict.fromkeys((await sesion.execute(select(CasoVinculo.caso_id).where(CasoVinculo.ref.in_(refs)))).scalars()))
    casos = [{"id": c.id, "titulo": c.titulo, "estado": c.estado, "tipo": c.tipo}
             for c in (await sesion.execute(select(Caso).where(Caso.id.in_(caso_ids)))).scalars()] if caso_ids else []
    refs_casos = list((await sesion.execute(select(CasoVinculo.ref).where(CasoVinculo.caso_id.in_(caso_ids))))
                      .scalars()) if caso_ids else []
    semanas = cmp.semanas_de(await puertos.relaciones_de(f"entrada:{pedido.id}"), refs_casos)
    # Una respuesta cuyo oficio no está ligado a ningún recibido: no se sabe quién lo pidió (devolverla a quien respondió
    # no tiene sentido); el beneficiario queda por elegir.
    sin_pedido = pedido.id == e.id and bool(e.responde_a_documento_id)
    vacio = {"nombre": "", "cargo": "", "persona_id": None, "institucion_id": None, "institucion": "", "contactos": []}
    return {
        "entrada_id": e.id,
        "pedido": None if sin_pedido else {**_breve_entrada(pedido), "documento": pedido.documento or "",
                                           "resumen": pedido.resumen or "", "es_este": pedido.id == e.id},
        "oficios": oficios,
        "cuentas": cmp.resumen_respuestas(oficios),
        "casos": casos,
        "semanas": semanas,
        "beneficiario": vacio if sin_pedido else await _beneficiario(sesion, pedido),
        "compartidos": await _envios(sesion, ids_resp or [e.id]),
    }


@router.get("/{eid}/hilo")
async def hilo(eid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El caso completo de un recibido, sea el pedido o una de sus respuestas."""
    return await _hilo(sesion, await _entrada(sesion, eid))


@router.get("/hilo/documento/{doc_id}")
async def hilo_de_documento(doc_id: int, _: Usuario = Depends(usuario_actual),
                            sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El caso completo desde un oficio nuestro: el recibido que atendía o, si no lo hay, la primera respuesta que le llegó."""
    pid = next(iter(cmp.pedidos_de_relaciones(await puertos.relaciones_de(f"doc:{doc_id}"), doc_id)), None)
    if pid is None:
        pid = (await sesion.execute(select(Entrada.id).where(Entrada.responde_a_documento_id == doc_id)
                                    .order_by(Entrada.id).limit(1))).scalar()
    if pid is None:
        raise HTTPException(404, "Ningún recibido de la Mesa de Partes está ligado a este documento.")
    return await _hilo(sesion, await _entrada(sesion, pid))


# --- compartir -------------------------------------------------------------------------------------------------------

def _base_publica() -> str:
    """La base del enlace: la dirección pública de Qillqa si está (QILLQA_URL_PUBLICA, https); si no, la web usa su origen."""
    url = (os.environ.get("QILLQA_URL_PUBLICA") or "").strip().rstrip("/")
    return url if url.startswith("https://") else ""


async def _archivo_de(sesion: AsyncSession, e: Entrada, archivo_id: int) -> tuple[Path | None, str]:
    """(ruta, nombre) del archivo compartido: 0 = el principal; N = el anexo N de ese recibido."""
    if not archivo_id:
        return svc.ruta_de(e.archivo), e.nombre_original or Path(e.archivo or "").name
    a = await sesion.get(EntradaArchivo, archivo_id)
    if a is None or a.entrada_id != e.id:
        raise HTTPException(404, "Ese archivo no es de este recibido.")
    return svc.ruta_de(a.archivo), getattr(a, "nombre", "") or Path(a.archivo or "").name


class Preparar(BaseModel):
    archivo_id: int = 0
    pedido_id: int | None = None
    destinatario: str = Field("", max_length=300)
    # 0 = sin enlace (el PDF va por el menú de compartir del celular o como adjunto).
    dias: int = Field(7, ge=0, le=30)
    # Reusar el enlace ya creado al cambiar de destinatario (no se crea otro).
    enlace_id: int | None = None
    # «respuesta» (Caso completo) o «documento» (la cabecera de la ficha, 2026-11-15): cómo lo dice el mensaje.
    que_es: str = Field("respuesta", pattern="^(respuesta|documento)$")


@router.post("/{eid}/compartir/preparar")
async def preparar(eid: int, datos: Preparar, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El mensaje listo para editar y, con `dias`, el enlace temporal (su token se ve solo aquí, una vez)."""
    e = await _entrada(sesion, eid)
    ruta, nombre = await _archivo_de(sesion, e, datos.archivo_id)
    if ruta is None or not ruta.exists():
        raise HTTPException(404, "El archivo no está en el disco: no se puede compartir.")
    pedido = await sesion.get(Entrada, datos.pedido_id) if datos.pedido_id else None
    enlace, token = None, ""
    if datos.enlace_id:
        enlace = await sesion.get(EnlaceCompartido, datos.enlace_id)
        if enlace is None or enlace.entrada_id != e.id or not cmp.vigente(enlace.vence_en, enlace.retirado_en):
            enlace = None
    if enlace is None and datos.dias:
        token = cmp.token_nuevo()
        enlace = EnlaceCompartido(huella=cmp.huella(token), entrada_id=e.id, archivo_id=datos.archivo_id,
                                  vence_en=cmp.vence(datos.dias), creado_por=usuario.id)
        sesion.add(enlace)
        await sesion.commit()
    yo = (await puertos.nombres_de([usuario.id])).get(usuario.id, "")
    base = _base_publica()
    url = (base + cmp.ruta_publica(token)) if token and base else ""
    vence_texto = cmp.fecha_larga(enlace.vence_en) if enlace is not None else ""
    texto = cmp.mensaje(destinatario=datos.destinatario, remitente=e.remitente or "", documento=e.documento or "",
                        pedido=(pedido.asunto if pedido is not None and pedido.id != e.id else "") or "",
                        enlace=url or ("{enlace}" if token or enlace is not None else ""), vence_texto=vence_texto,
                        trabajador=yo, hora=datetime.now(cmp.LIMA).hour, que_es=datos.que_es)
    return {
        "texto": texto, "asunto_correo": f"{'Documento' if datos.que_es == 'documento' else 'Respuesta'}: {(e.documento or e.asunto or 'documento')[:150]}",
        "archivo": {"id": datos.archivo_id, "nombre": nombre,
                    "ruta": f"/api/entradas/{e.id}/pdf" if not datos.archivo_id else f"/api/entradas/{e.id}/archivos/{datos.archivo_id}/pdf"},
        # El token solo viaja al crearlo; al reusar un enlace, la web conserva la URL que ya tenía.
        "enlace": None if enlace is None else {"id": enlace.id, "ruta": cmp.ruta_publica(token) if token else "", "url": url,
                                                "vence_en": enlace.vence_en.isoformat(), "vence_texto": vence_texto},
        "base": base,
    }


class Registro(BaseModel):
    via: str
    archivo_id: int = 0
    pedido_id: int | None = None
    persona_id: int | None = None
    institucion_id: int | None = None
    destinatario: str = Field("", max_length=300)
    contacto: str = Field("", max_length=300)
    texto: str = Field("", max_length=6000)
    enlace_id: int | None = None


@router.post("/{eid}/compartir", status_code=201)
async def registrar(eid: int, datos: Registro, usuario: Usuario = Depends(usuario_actual),
                    sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Registra que se compartió (no prueba que llegó: lo dice el texto de la ficha)."""
    e = await _entrada(sesion, eid)
    if datos.via not in cmp.VIAS:
        raise HTTPException(422, f"Vía no válida: «{datos.via}».")
    f = EnvioRecibido(entrada_id=e.id, archivo_id=datos.archivo_id, pedido_id=datos.pedido_id, via=datos.via,
                      persona_id=datos.persona_id, institucion_id=datos.institucion_id, destinatario=datos.destinatario.strip(),
                      contacto=datos.contacto.strip(), texto=datos.texto, enlace_id=datos.enlace_id, creado_por=usuario.id)
    sesion.add(f)
    await sesion.commit()
    return (await _envios(sesion, [e.id]))[0]


class AlTramite(BaseModel):
    pedido_id: int
    archivo_id: int = 0
    texto: str = Field("", max_length=6000)


@router.post("/{eid}/compartir/tramite", status_code=201)
async def al_tramite(eid: int, datos: AlTramite, usuario: Usuario = Depends(usuario_actual),
                     sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Deja la respuesta (un recibido: lo que contestó la entidad) en el trámite de nuestra mesa virtual por el que llegó
    el pedido (C4, 2026-11-14): quien lo presentó la descarga desde su seguimiento. Como «Atender», entregar la respuesta
    deja el trámite atendido; queda en su historia pública y en lo compartido."""
    e = await _entrada(sesion, eid)
    pedido = await sesion.get(Entrada, datos.pedido_id)
    if pedido is None or pedido.via != "mesa_virtual":
        raise HTTPException(409, "El pedido no llegó por la mesa de partes virtual.")
    t = (await sesion.execute(select(MesaTramite).where(MesaTramite.entrada_id == pedido.id))).scalar()
    if t is None:
        raise HTTPException(404, "El trámite de la mesa virtual de ese pedido no existe.")
    ruta, nombre = await _archivo_de(sesion, e, datos.archivo_id)
    if ruta is None or not ruta.is_file():
        raise HTTPException(404, "El archivo no está en el disco: no se puede entregar.")
    if ruta.suffix.lower() != ".pdf":
        raise HTTPException(409, "Solo se entrega un PDF en el trámite.")
    sha = await asyncio.to_thread(mv.huella, ruta)
    previos = await mv.archivos_de(sesion, t.id)
    if any(a.clase == "respuesta" and a.sha256 == sha for a in previos):
        raise HTTPException(409, f"Esa respuesta ya está en el trámite {t.expediente}.")
    carpeta = mv.carpeta_tramite(t.expediente, t.recibido_en.astimezone(mv.zona()).date())
    destino = carpeta / mv.nombre_en_disco(len(previos) + 1, "respuesta", "pdf")
    await asyncio.to_thread(shutil.copyfile, ruta, destino)
    sesion.add(MesaArchivo(tramite_id=t.id, clase="respuesta", archivo=mv.relativa(destino), nombre=mv.sanear_nombre(nombre),
                           tipo="pdf", bytes=destino.stat().st_size, paginas=await asyncio.to_thread(contar_paginas, destino), sha256=sha,
                           creado_por=usuario.id))
    de = " · ".join(x for x in (e.remitente or "", e.documento or "") if x)
    if t.estado != "atendido":
        mv.poner_estado(t, pedido, "atendido")
    mv.movimiento(sesion, t, "atendido", f"Llegó la respuesta{f' de {de}' if de else ''}: está disponible para descargar.",
                  usuario_id=usuario.id)
    sesion.add(EnvioRecibido(entrada_id=e.id, archivo_id=datos.archivo_id, pedido_id=pedido.id, via="tramite",
                             destinatario=t.nombre or pedido.remitente or "", contacto=t.expediente, texto=datos.texto,
                             creado_por=usuario.id))
    await sesion.commit()
    return {"expediente": t.expediente, "estado": t.estado}


@router.get("/{eid}/compartidos")
async def compartidos(eid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    e = await _entrada(sesion, eid)
    enlaces = (await sesion.execute(select(EnlaceCompartido).where(EnlaceCompartido.entrada_id == e.id)
                                    .order_by(EnlaceCompartido.creado_en.desc()))).scalars().all()
    return {"envios": await _envios(sesion, [e.id]),
            "enlaces": [{"id": x.id, "archivo_id": x.archivo_id, "vence_en": x.vence_en.isoformat(),
                         "vence_texto": cmp.fecha_larga(x.vence_en), "vigente": cmp.vigente(x.vence_en, x.retirado_en),
                         "retirado": x.retirado_en is not None, "vistas": x.vistas,
                         "ultima_vista_en": x.ultima_vista_en.isoformat() if x.ultima_vista_en else None} for x in enlaces]}


@router.post("/compartidos/enlaces/{enlace_id}/retirar")
async def retirar(enlace_id: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    x = await sesion.get(EnlaceCompartido, enlace_id)
    if x is None:
        raise HTTPException(404, "El enlace no existe.")
    if x.retirado_en is None:
        x.retirado_en = datetime.now(timezone.utc)
        await sesion.commit()
    return {"ok": True}


# --- el enlace público -----------------------------------------------------------------------------------------------

_NO_ESTA = "Este enlace no existe, venció o fue retirado. Pida a quien se lo envió uno nuevo."


@router_publico.get("/{token}")
async def abrir(token: str, sesion: AsyncSession = Depends(obtener_sesion_punku)) -> Response:
    """El PDF de un enlace vigente, para verlo en el navegador; cualquier otro token, el mismo 404 (no dice si existió)."""
    cabeceras = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer",
                 "X-Content-Type-Options": "nosniff"}
    x = None
    if cmp.token_valido(token):
        x = (await sesion.execute(select(EnlaceCompartido).where(EnlaceCompartido.huella == cmp.huella(token)))).scalar()
    e = await sesion.get(Entrada, x.entrada_id) if x is not None and cmp.vigente(x.vence_en, x.retirado_en) else None
    ruta, nombre = (None, "")
    if e is not None:
        try:
            ruta, nombre = await _archivo_de(sesion, e, x.archivo_id)
        except HTTPException:
            ruta = None
    if ruta is None or not ruta.exists() or ruta.suffix.lower() != ".pdf":
        return Response(_NO_ESTA, status_code=404, media_type="text/plain; charset=utf-8", headers=cabeceras)
    x.vistas = (x.vistas or 0) + 1
    x.ultima_vista_en = datetime.now(timezone.utc)
    await sesion.commit()
    nombre_pdf = Path(nombre).stem + ".pdf" if nombre else ruta.name
    respuesta = enviar_archivo(ruta, nombre_pdf, "application/pdf")
    # Para verlo en el navegador del celular, no para descargarlo; y sin caché (el enlace puede retirarse).
    from urllib.parse import quote

    respuesta.headers["content-disposition"] = f"inline; filename*=utf-8''{quote(nombre_pdf)}"
    for k, v in cabeceras.items():
        respuesta.headers[k] = v
    return respuesta
