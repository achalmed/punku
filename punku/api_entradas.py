"""API de la BANDEJA DE ENTRADA (documentos recibidos, 2026-10-06; servicios/entradas.py).

Flujo de la web: arrastrar uno o varios PDF (o Word e imágenes, que se pasan a PDF) →
`POST /analizar` (guarda cada PDF a la espera y devuelve su ficha automática y si es un
duplicado) → la persona revisa y corrige las fichas: junta las partes de un mismo envío
(`POST /unir`) y pega el resumen del grupo (`POST /leer-resumen`, que también propone el
evento de la Agenda) → `POST /api/entradas` (las registra). Para subir sin revisar (p. ej. lo que lleve el bot
de Telegram) existe `POST /subir`, que hace las dos cosas de una vez.

Después: lista con filtros, ficha, actualizar (asignar, plazo, atención, campaña),
archivar y reabrir, el PDF (por `enviar_archivo`), «Responder» (crea el borrador del
oficio de respuesta, vinculado) y vincular a mano un documento propio.
"""

from __future__ import annotations

import json
import operator
import re
import shutil
import tempfile
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from functools import reduce
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import and_, case, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from tiqsi.modulo import opcional
from tiqsi.puertos import Usuario, solo_administrador, usuario_actual
from tiqsi.pdf import contar_paginas
from tiqsi.web import enviar_archivo

from punku.modelos import Entrada, EntradaArchivo, EntradaVersion, MesaArchivo, MesaTramite, PapeleraEntrada
from punku import almacenamiento as almacen
from punku import archivo as arch
from punku import caducidad
from punku import duplicados as dupl
from punku import escaneos
from punku import formatos
from punku import identificadores as idents
from punku import papelera
from punku import plazos
from punku import tipologia
from punku import entradas as svc
from punku import busqueda as bsq
from punku.texto import nombre_documento
from punku import eventos as punku_eventos
from punku import puertos
from punku import temas as temas_svc
from punku.config import config
from punku.db import obtener_sesion_punku

import logging

log = logging.getLogger("qillqa.entradas")
router = APIRouter(prefix="/api/entradas", tags=["entradas"])


def _puede_escribir(u: Usuario) -> None:
    if u.rol == "invitado":
        raise HTTPException(403, "La cuenta de invitado solo puede consultar.")


async def _entrada(sesion: AsyncSession, eid: int) -> Entrada:
    e = await sesion.get(Entrada, eid)
    if e is None:
        raise HTTPException(404, "El documento recibido no existe.")
    return e


def _texto_valido(valor: str, permitidos: tuple[str, ...], campo: str) -> str:
    if valor not in permitidos:
        raise HTTPException(422, f"{campo} no válido: «{valor}». Opciones: {', '.join(permitidos)}.")
    return valor


def _fecha(valor: str, campo: str) -> str:
    valor = (valor or "").strip()
    if valor and not (len(valor) == 10 and valor[4] == "-" and valor[7] == "-" and valor.replace("-", "").isdigit()):
        raise HTTPException(422, f"{campo}: use el formato AAAA-MM-DD.")
    return valor


# --- serialización ----------------------------------------------------------------------


async def _nombres(sesion: AsyncSession, filas: list[Entrada]) -> tuple[dict, dict, dict, dict]:
    uids = {x for e in filas for x in (e.responsable_id, e.creado_por) if x}
    pids = {e.remitente_persona_id for e in filas if e.remitente_persona_id}
    iids = {e.remitente_institucion_id for e in filas if e.remitente_institucion_id}
    dids = {x for e in filas for x in (e.respuesta_documento_id, e.responde_a_documento_id, e.responde_a_propuesto) if x}
    # Las cuentas y el directorio, por el contrato (Punku P1a): «identidad.v1» y «directorio.v1».
    usuarios = await puertos.nombres_de(uids)
    fichas = await puertos.fichas(pids, iids)
    personas, insts = fichas["personas"], fichas["instituciones"]
    docs = await puertos.breves(dids)   # el documento propio, por «documentos.v1» (Punku P1b)
    return usuarios, personas, insts, docs


def _delegacion(e: Entrada) -> str:
    from punku import registro as reg

    return reg.delegacion(getattr(e, "ficha_extra", None) or {}, e.remitente or "", e.remitente_cargo or "") if e.responde_a_documento_id or (
        (getattr(e, "ficha_extra", None) or {}).get("responde_a_dirigido_a")) else ""


def _resumen(e: Entrada, nombres: tuple[dict, dict, dict, dict], hoy: str) -> dict:
    usuarios, personas, insts, docs = nombres
    p = personas.get(e.remitente_persona_id) if e.remitente_persona_id else None
    # El contacto enlazado que NO es quien firma (2026-11-08: el diputado quedó enlazado como remitente de dos oficios): se
    # muestra el nombre del documento y se avisa; nunca el del contacto equivocado.
    contacto_distinto = ""
    if p and svc.es_nombre_de_persona(e.remitente or "") and not svc.mismo_nombre(e.remitente, p["nombre"]):
        contacto_distinto, p = p["nombre"], None
    i = insts.get(e.remitente_institucion_id) if e.remitente_institucion_id else None
    # Vinculado al directorio, el remitente se ve con su nombre VIGENTE (2026-10-12); lo registrado queda en
    # `remitente_registrado` (punku_puertos.remitente_vigente). El CARGO es el que dice el documento (2026-11-08, Edison:
    # «el cargo no concuerda con el documento»: el directorio decía «Jefe del Área…» y el oficio, «Director (e)»); el del
    # directorio va aparte, en `remitente_cargo_directorio`, para cotejar y sincronizar.
    remitente, cargo_vigente = puertos.remitente_vigente(
        e.remitente, e.remitente_cargo, (p["nombre"], p["cargo"] or "") if p else None,
        # Solo enlazado a una institución: su nombre de hoy, salvo que el documento diga quién firma (2026-11-08: el
        # remitente es la persona; la institución va en su fila).
        i["nombre"] if i and not p and not contacto_distinto and not svc.es_nombre_de_persona(e.remitente or "") else None)
    remitente_cargo = e.remitente_cargo or cargo_vigente
    return {
        "id": e.id,
        # El número de registro de lo que no llegó por la mesa virtual (2026-10-31, punku/archivo.py).
        "registro": arch.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else "",
        "std_numero": e.std_numero,
        "documento": e.documento,
        "clase": e.clase,
        "via": e.via,
        # A quién va dirigido y cuántos destinatarios (2026-11-14); la delegación, en una línea («Relaciones» y el aviso).
        "dirigido": getattr(e, "dirigido", "") or "",
        "destinatarios_total": getattr(e, "destinatarios_total", None),
        "delegacion": _delegacion(e),
        "remitente": remitente,
        "remitente_cargo": remitente_cargo,
        "remitente_cargo_directorio": (p["cargo"] or "") if p else "",
        # El cargo en la ORGANIZACIÓN (junta, sindicato, frente; 2026-11-08, Edison: «la Mesa no diferencia una organización de
        # una institución») y el cargo que la persona ya dio por bueno aunque difiera del Directorio.
        "remitente_cargo_organizacion": (p.get("organizacion_cargo") or "") if p else "",
        "remitente_organizacion": ((p.get("organizacion_siglas") or p.get("organizacion") or "") if p else ""),
        "cargo_conciliado": str(((getattr(e, "ficha_extra", None) or {}).get("cargo_conciliado")) or ""),
        "remitente_contacto_distinto": contacto_distinto,
        "forma_atencion": svc.forma_atencion(e),
        "remitente_registrado": e.remitente,
        "remitente_persona_id": e.remitente_persona_id,
        "remitente_persona": p["nombre"] if p else "",
        "remitente_institucion_id": e.remitente_institucion_id,
        "remitente_institucion": (i["siglas"] or i["nombre"]) if i else "",
        "remitente_institucion_nombre": i["nombre"] if i else "",
        "fecha_documento": e.fecha_documento,
        "fecha_recepcion": e.fecha_recepcion,
        # Cuándo se subió al sistema (2026-11-10: la lista ordena por la fecha del documento o por lo subido hace poco).
        "subido_en": e.creado_en.isoformat() if e.creado_en else "",
        "etiquetas": list(e.etiquetas or []),
        "asunto": e.asunto,
        "referencia": e.referencia,
        "resumen": e.resumen,
        "atencion": e.atencion,
        "categoria": e.categoria or "",
        "requiere_revision": bool(e.requiere_revision),
        "pedido": e.pedido or "",
        "pedido_senal": e.pedido_senal or "",
        "responde_a_documento_id": e.responde_a_documento_id,
        "responde_a": docs.get(e.responde_a_documento_id) if e.responde_a_documento_id else None,
        # La vinculación dudosa, por confirmar (2026-10-28), y el destinatario que fijó una persona.
        "responde_a_propuesto": e.responde_a_propuesto,
        "responde_a_propuesto_doc": docs.get(e.responde_a_propuesto) if e.responde_a_propuesto else None,
        "responde_a_motivo": e.responde_a_motivo or "",
        "responde_a_destinatario": e.responde_a_destinatario or "",
        "responsable_id": e.responsable_id,
        "responsable": usuarios.get(e.responsable_id, "") if e.responsable_id else "",
        "plazo": e.plazo,
        "ampliaciones": list(e.ampliaciones or []),
        # Trae la ficha de un proyecto de ley (2026-11-03, prompt 25): la lista lo marca; la ficha viaja en el detalle.
        "proyecto_ley": bool((getattr(e, "proyecto_ley", None) or {}).get("ficha")),
        "estado": e.estado,
        "campana": e.campana,
        "nota": e.nota,
        "origen_campos": e.origen_campos or {},
        # El laboratorio documental (2026-11-07): el tipo de la tipología, la ubicación, el formato y su original.
        "tipo_documental": getattr(e, "tipo_documental", "") or "",
        "tipo_documental_etiqueta": tipologia.etiqueta_tipo(getattr(e, "tipo_documental", "") or "") if getattr(e, "tipo_documental", "") else "",
        "departamento": getattr(e, "departamento", "") or "",
        "provincia": getattr(e, "provincia", "") or "",
        "distrito": getattr(e, "distrito", "") or "",
        "formato": getattr(e, "formato", "") or "pdf",
        "tiene_original": bool(getattr(e, "original", "")),
        "ficha_extra": getattr(e, "ficha_extra", None) or {},
        # Quién envía, si llegó impreso y a qué tema va con su motivo (2026-11-11, el contrato de los temas).
        **_remitente_de(e), "tema_chat": svc.tema_chat_de(e),
        "parece_escaneo": _parece_escaneo(e)[0],
        "nombre_original": e.nombre_original,
        "paginas": e.paginas,
        "bytes": e.bytes,
        "respuesta": docs.get(e.respuesta_documento_id) if e.respuesta_documento_id else None,
        # Si venció de verdad, si solo se demoró o si está por vencer (2026-11-25, punku/plazos.py), y si el evento ya pasó.
        **plazos.de_ficha(e, hoy),
        # Pide fecha en la Agenda y no la tiene (2026-12-07): la lista lo marca y la franja lo cuenta.
        "falta_agendar": plazos.falta_agendar(e),
        # ¿Requiere atención? (2026-11-09, punku/atencion.py): la razón en una línea tenue y si lo fijó una persona.
        "requiere_atencion": bool(e.requiere_atencion),
        "requiere_atencion_razon": e.requiere_atencion_razon or "",
        "requiere_atencion_fijada": e.requiere_atencion_fijada,
        "creado_por": usuarios.get(e.creado_por, "") if e.creado_por else "",
        "creado_en": e.creado_en.isoformat() if e.creado_en else None,
        "respondida_en": e.respondida_en.isoformat() if e.respondida_en else None,
        "archivada_en": e.archivada_en.isoformat() if e.archivada_en else None,
        "cita": svc.texto_cita(e),
    }


# --- conciliación perezosa ---------------------------------------------------------------

_ULTIMA_CONCILIACION = [0.0]


async def _al_dia(sesion: AsyncSession) -> None:
    """Conciliación con los oficios propios y avisos de plazo vencido, como mucho una vez
    por minuto (la lista y la tarjeta del Inicio la disparan)."""
    if time.monotonic() - _ULTIMA_CONCILIACION[0] < 60:
        return
    _ULTIMA_CONCILIACION[0] = time.monotonic()
    cambios, relaciones = await svc.conciliar_todo(sesion)
    await plazos.al_dia(sesion)   # los eventos que pasaron, antes de avisar lo vencido
    vencidas = await svc.avisar_vencidas(sesion)
    if cambios or vencidas or sesion.dirty:
        await sesion.commit()
    if cambios:
        await puertos.registrar_relaciones(relaciones)   # el grafo es de Qillqa: «relaciones.v1», después del commit


# --- lista, resumen y campañas ------------------------------------------------------------


@router.get("")
async def listar(
    q: str = "",
    estado: str = "",
    atencion: str = "",
    responsable: str = "",
    vencidas: bool = False,
    demoradas: bool = False,
    por_vencer: bool = False,
    campana: str = "",
    clase: str = "",
    via: str = "",
    responde_a: int | None = None,
    pedido: str = "",
    institucion: int | None = None,
    responde: bool = False,
    propuesta: bool = False,
    desde: str = "",
    hasta: str = "",
    sin_agendar: bool = False,
    limite: int = 200,
    desde_n: int = 0,
    orden: str = "",
    etiqueta: str = "",
    tipo_remitente: str = "",
    f: str | None = Query(None, max_length=20000),
    universo: bool = False,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Documentos recibidos con filtros. `orden` (2026-11-10, Edison: «de forma predeterminada ordenarse con la fecha del
    documento principal y el usuario puede ordenar por la fecha de subido»): «documento» (la fecha del documento, la más
    reciente primero; sin ella, la de recepción), «subido» (lo subido hace poco primero), «remitente» (A a Z) o vacío (lo
    por atender con plazo más cercano primero, el de siempre). `etiqueta`: ids del catálogo separados por coma (todas). `estado`: uno de los cuatro, «abiertas» (por atender: nueva o en atención y que
    requiere atención, punku/atencion.py), «atendidas» (respondida o archivada) o vacío (todas menos archivadas).
    `desde`/`hasta`: el rango de fechas de RECEPCIÓN (2026-12-07); `sin_agendar`: los que no tienen actividad apuntada en la
    Agenda (con `atencion=agendar`, los que falta agendar). `limite` y `desde_n`: por partes. `responsable`: un id, «yo» o «sin».
    `responde_a`: los que contestan ese oficio propio, archivados incluidos (el visor del oficio los
    muestra en su pestaña «Respuesta», 2026-10-26). `pedido`: «todos» (las respuestas a los pedidos de información
    de la entidad) o un tipo de respuesta; `institucion`: la entidad que lo envía (2026-10-27).

    `f` (2026-11-10, fase 4 del plan de los filtros): lo elegido en el PANEL COMÚN DE FILTROS (JSON, `Seleccion` de
    `@qillqa/tiqsi`) con las claves de la fuente «recibidos» de los consolidados. Con `f`, el estado vacío ya no esconde lo
    archivado (lo decide el panel) y la respuesta trae `panel`: {facetas, conteos} sobre lo que dejan los demás filtros
    (`universo`: los conteos sobre todo)."""
    seleccion = None
    if f is not None:
        try:
            seleccion = json.loads(f or "{}")
        except ValueError:
            raise HTTPException(422, "Los filtros del panel no se pudieron leer.") from None
        if not isinstance(seleccion, dict):
            raise HTTPException(422, "Los filtros del panel no se pudieron leer.")
        if not estado:
            estado = "todas"
    await _al_dia(sesion)
    hoy = svc.hoy_lima()
    cond = []
    if responde_a is not None:
        cond.append(Entrada.responde_a_documento_id == responde_a)
        estado = "todas"
    if estado == "abiertas":
        cond += [Entrada.estado.in_(svc.ESTADOS_ABIERTOS), Entrada.requiere_atencion.is_(True)]
    elif estado == "atendidas":
        # Lo ya atendido (2026-12-07): respondido o archivado, que es lo que cuenta la cifra «atendidos» de la franja.
        cond.append(Entrada.estado.in_(("respondida", "archivada")))
    elif estado == "todas":
        pass
    elif estado:
        cond.append(Entrada.estado == _texto_valido(estado, svc.ESTADOS, "Estado"))
    else:
        cond.append(Entrada.estado != "archivada")
    if atencion:
        cond.append(Entrada.atencion == _texto_valido(atencion, svc.ATENCIONES, "Tipo de atención"))
    if clase:
        cond.append(Entrada.clase == _texto_valido(clase, svc.CLASES, "Clase"))
    if via:
        cond.append(Entrada.via == _texto_valido(via, svc.VIAS, "Vía"))
    if responsable == "yo":
        cond.append(Entrada.responsable_id == usuario.id)
    elif responsable == "sin":
        cond.append(Entrada.responsable_id.is_(None))
    elif responsable.isdigit():
        cond.append(Entrada.responsable_id == int(responsable))
    if vencidas:
        cond.append(Entrada.id.in_(await plazos.ids_en(sesion, ("vencida",), hoy) or {-1}))
    if demoradas:
        cond.append(Entrada.id.in_(await plazos.ids_en(sesion, ("demorada",), hoy) or {-1}))
    if por_vencer:
        cond.append(Entrada.id.in_(await plazos.ids_en(sesion, ("por_vencer",), hoy) or {-1}))
    if campana:
        cond.append(Entrada.campana == campana)
    if pedido == "todos":
        cond.append(Entrada.pedido != "")
    elif pedido:
        cond.append(Entrada.pedido == _texto_valido(pedido, svc.PEDIDOS, "Tipo de respuesta"))
    if institucion is not None:
        cond.append(Entrada.remitente_institucion_id == institucion)
    # Las respuestas a documentos propios, las vinculaciones por confirmar y lo recibido desde una fecha (2026-10-28).
    if responde:
        cond.append(Entrada.responde_a_documento_id.is_not(None))
    if propuesta:
        cond.append(Entrada.responde_a_propuesto.is_not(None))
    if desde:
        cond.append(Entrada.fecha_recepcion >= _fecha(desde, "Desde"))
    # Un RANGO de recepción (2026-12-07, Edison: «aquí podemos filtrar por un rango de fecha»): `desde` ya estaba; con
    # `hasta` la lista se acota a un tramo («del 1 al 15 de noviembre»), no solo a «de tal fecha en adelante».
    if hasta:
        cond.append(Entrada.fecha_recepcion <= _fecha(hasta, "Hasta"))
    # Lo que pide agendarse y no está en la Agenda (2026-12-07): la cifra «por agendar» filtra la lista con esto.
    if sin_agendar:
        cond.append(~Entrada.ficha_extra.has_key("agenda_evento"))
    # Palabra por palabra, todas y en cualquier orden, sin tildes ni mayúsculas (2026-11-13): cada una en lo propio, en el
    # número de registro o de expediente y en la institución o la persona vinculadas del directorio. Cada término vale
    # además por sus formas equivalentes —su sigla, su nombre entero, sus sinónimos y su raíz (2026-12-09,
    # `punku/busqueda.py`)—, y el directorio se consulta con todas ellas: «MINEDU» halla al Ministerio de Educación.
    pares: list[tuple[list[str], object]] = []
    solo_ficha: list[object] = []
    for grupo in bsq.grupos_de_busqueda(q):
        instituciones: set[int] = set()
        personas: set[int] = set()
        for forma in grupo[:3]:
            if len(forma) >= 3:
                i, pe = await puertos.en_el_directorio(forma)
                instituciones |= i
                personas |= pe
        pares.append((grupo, condicion_de_palabra(grupo, instituciones, personas)))
        solo_ficha.append(condicion_de_palabra(grupo, instituciones, personas, con_texto=False))
    for tid in [t for t in etiqueta.split(",") if t.strip().isdigit()][:6]:
        cond.append(Entrada.etiquetas.contains([int(tid)]))
    if tipo_remitente:
        # Quién envía (2026-11-11): el tipo guardado (lo leyó el prompt, lo dedujo la regla o lo puso una persona).
        from punku import remitente as rem

        try:
            cond.append(Entrada.ficha_extra["remitente_tipo"].astext == rem.tipo_de_filtro(tipo_remitente))
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
    # Qué exige lo buscado, en CUATRO intentos, del más preciso al más amplio; se queda en el primero que da algo y la
    # lista avisa con cuál halló, en vez de callar (2026-12-03 los dos últimos; los dos primeros, el 2026-12-09, Edison:
    # «pongo una palabra y muestra documentos que nada tienen que ver»):
    #   1. «exacta»     TODAS las palabras en la FICHA (asunto, remitente, número, resumen, lugar…).
    #   2. «texto»      TODAS, pero dejando que alguna la diga solo el texto del PDF o el de un anexo.
    #   3. «aproximada» las que cada uno cumpla, con el que cumple más arriba.
    #   4. «parecida»   lo que se PARECE a lo buscado («Manrrique» por «Manrique»).
    busqueda = None
    grupos = [g for g, _ in pares]
    if pares:
        async def cuantos(condicion) -> int:
            return (await sesion.execute(select(func.count()).select_from(Entrada).where(*cond, condicion))).scalar_one()

        en_ficha, con_texto = and_(*solo_ficha), and_(*[c for _, c in pares])
        modo, exige = "exacta", en_ficha
        if not await cuantos(en_ficha):
            modo, exige, n = "texto", con_texto, await cuantos(con_texto)
            if not n and len(pares) > 1:
                modo, exige = "aproximada", or_(*[c for _, c in pares])
                n = await cuantos(exige)
            parecido = None if n else (condicion_de_parecido(grupos) if await hay_parecido(sesion) else None)
            if parecido is not None and await cuantos(parecido):
                modo, exige = "parecida", parecido
        cond.append(exige)
        # Las otras formas con que se buscó cada término, para que la lista pueda decirlo («MINEDU» → «Ministerio de
        # Educación»): las que no escribió la persona, con sus tildes y sin las raíces, que son del motor y a nadie le
        # dicen nada («puell» por «puelles»).
        tambien = list(dict.fromkeys(bsq.etiqueta(f) for g in grupos for f in g[1:] if not bsq.es_raiz(f, g[0])))
        busqueda = {"modo": modo, "palabras": [g[0] for g in grupos], "ignoradas": svc.ignoradas_de_busqueda(q),
                    "tambien": tambien}
    panel = None
    if seleccion is not None:
        from punku import consolidados as cons

        base = set((await sesion.execute(select(Entrada.id).where(*cond))).scalars())
        p = await cons.panel_de_la_mesa(sesion, base, seleccion, universo)
        cond.append(Entrada.id.in_(p["ids"] or {-1}))
        panel = {"facetas": p["facetas"], "conteos": p["conteos"]}
    total = (await sesion.execute(select(func.count()).select_from(Entrada).where(*cond))).scalar_one()
    fecha_doc = func.coalesce(func.nullif(Entrada.fecha_documento, ""), Entrada.fecha_recepcion)
    criterios = {
        "documento": (fecha_doc.desc(), Entrada.creado_en.desc(), Entrada.id.desc()),
        "subido": (Entrada.creado_en.desc(), Entrada.id.desc()),
        "remitente": (func.lower(Entrada.remitente).asc(), fecha_doc.desc(), Entrada.id.desc()),
    }
    de_siempre = (
        # Primero lo por atender con plazo más cercano; después lo más reciente.
        (Entrada.estado.in_(svc.ESTADOS_ABIERTOS) & Entrada.requiere_atencion.is_(True)).desc(),
        (Entrada.plazo == "").asc(), Entrada.plazo.asc(),
        Entrada.fecha_recepcion.desc(), Entrada.id.desc(),
    )
    if pares and orden not in criterios:
        # Con búsqueda y sin un orden elegido, primero lo que más se acerca a lo buscado (2026-12-03); si se halló por
        # parecido, primero lo que más se le parece (2026-12-09).
        de_siempre = ((puntaje_de_parecido(grupos) if busqueda and busqueda["modo"] == "parecida"
                       else puntaje_de_busqueda(pares)).desc(), *de_siempre)
    filas = (await sesion.execute(
        select(Entrada).where(*cond)
        .order_by(*criterios.get(orden, de_siempre))
        .offset(max(desde_n, 0)).limit(min(max(limite, 1), 500))
    )).scalars().all()
    nombres = await _nombres(sesion, list(filas))
    mesa = await _mesa(sesion, [e.id for e in filas if e.via == "mesa_virtual"])
    anexos = dict((await sesion.execute(select(EntradaArchivo.entrada_id, func.count()).where(
        EntradaArchivo.entrada_id.in_([e.id for e in filas])).group_by(EntradaArchivo.entrada_id))).all()) if filas else {}
    from punku import etiquetas as etq

    autos = await etq.automaticas_de(sesion, list(filas))
    # Si el aviso de cada uno sigue en el grupo de Telegram (2026-12-07): UNA lectura para toda la página, nunca una
    # por fila. `None` = el chat no contestó, y entonces `copias_telegram` no viaja y la bandeja no pinta la marca.
    copias = await puertos.copias_telegram([f"entrada:{e.id}" for e in filas])
    return {"total": total, "items": [{**_resumen(e, nombres, hoy), "mesa": mesa.get(e.id), "n_archivos": 1 + anexos.get(e.id, 0),
                                       "etiquetas_auto": autos.get(e.id, []),
                                       **({"copias_telegram": copias.get(f"entrada:{e.id}", [])} if copias is not None else {})}
                                      for e in filas],
            **({"panel": panel} if panel is not None else {}),
            **({"busqueda": busqueda} if busqueda else {})}


def _sin_tildes(col):
    """La columna en minúsculas y sin tildes, como `svc.palabras_de_busqueda` deja el término (sin la extensión unaccent)."""
    return func.translate(func.lower(col), svc.CON_TILDE, svc.SIN_TILDE)


# DÓNDE se busca, en tres ámbitos, del que más identifica al recibido al que más ruido trae (2026-12-09, Edison: «pongo
# una palabra y muestra documentos que nada tienen que ver»). La lista empieza por la FICHA y solo baja al texto del PDF
# si la ficha no da nada: un oficio sobre plazas asistenciales que en su página 6 dice «agua» no es un documento sobre
# el agua.
CAMPOS_FUERTES = (Entrada.asunto, Entrada.remitente, Entrada.documento, Entrada.std_numero, Entrada.campana)
# El resto de lo que una persona escribió o revisó en la ficha (el cargo y el nombre del archivo incluidos).
CAMPOS_FICHA = (Entrada.remitente_cargo, Entrada.nombre_original, Entrada.referencia, Entrada.resumen, Entrada.nota,
                Entrada.pedido_senal, Entrada.tipo_documental, Entrada.responde_a_destinatario, Entrada.departamento,
                Entrada.provincia, Entrada.distrito)
# El TEXTO del documento y el de sus anexos: lo que dice el PDF entero, que nadie redactó para identificarlo.
CAMPOS_TEXTO = (Entrada.texto,)


# El patrón de palabra vive en la capa pura, porque lo usan dos buscadores: la bandeja y las fichas de caso.
_patron = bsq.patron


def _dice(col, formas: list[str], entera: bool = False):
    """Que la columna, sin tildes ni mayúsculas, empiece una palabra con alguna de las formas; con `entera`, que la
    palabra sea exactamente esa (`\\M` cierra el final de palabra)."""
    sin = _sin_tildes(col)
    return or_(*[sin.op("~")(_patron(f, entera)) for f in formas])


def condicion_de_palabra(palabra, instituciones: set[int] = frozenset(), personas: set[int] = frozenset(),
                         con_texto: bool = True):
    """Lo que una palabra de la búsqueda exige a un recibido (pura; 2026-11-13, más campos el 2026-12-03, por palabra y
    por ámbitos el 2026-12-09): que empiece una PALABRA, sin tildes ni mayúsculas, en lo que lo identifica
    (`CAMPOS_FUERTES`) o en el resto de su ficha (`CAMPOS_FICHA`), en el nombre o la descripción de uno de sus anexos,
    o en el expediente de la mesa virtual; o que sea su número de registro («REC-2026-00012», «2026-12»); o que su
    institución o persona vinculada sea una de las que el directorio halló con esa palabra.

    Con `con_texto`, también el TEXTO del documento y el de sus anexos: eso es lo que la lista intenta en segundo lugar,
    cuando ninguna ficha dice lo que se busca.

    `palabra` puede ser un GRUPO de formas equivalentes (`punku/busqueda.py`: la sigla y su nombre, los sinónimos, la
    raíz): basta que aparezca UNA; la primera manda para el número de registro (2026-12-09)."""
    formas = [palabra] if isinstance(palabra, str) else [f for f in palabra if f]
    palabra = formas[0]

    def tiene(col):
        return _dice(col, formas)

    campos = CAMPOS_FUERTES + CAMPOS_FICHA + (CAMPOS_TEXTO if con_texto else ())
    opciones = [tiene(c) for c in campos]
    # Un memorial lo firma el frente, no quien lo trajo: lo buscado también se busca en los anexos (2026-12-03). Su
    # nombre y su descripción son ficha; su texto, texto.
    de_anexos = [tiene(EntradaArchivo.nombre), tiene(EntradaArchivo.descripcion)]
    if con_texto:
        de_anexos.append(tiene(EntradaArchivo.texto))
    opciones.append(Entrada.id.in_(select(EntradaArchivo.entrada_id).where(or_(*de_anexos))))
    opciones.append(Entrada.id.in_(select(MesaTramite.entrada_id).where(tiene(MesaTramite.expediente))))
    registro = svc.registro_buscado(palabra)
    if registro and registro[0] == "rec":
        opciones.append((Entrada.registro_anio == registro[1]) & (Entrada.registro_numero == registro[2]))
    elif registro:
        opciones.append(Entrada.id.in_(select(MesaTramite.entrada_id).where(
            MesaTramite.anio == registro[1], MesaTramite.correlativo == registro[2])))
    if instituciones:
        opciones.append(Entrada.remitente_institucion_id.in_(sorted(instituciones)))
    if personas:
        opciones.append(Entrada.remitente_persona_id.in_(sorted(personas)))
    return or_(*opciones)


def puntaje_de_busqueda(pares: list[tuple[object, object]]):
    """Cuánto se acerca un recibido a lo buscado (pura; 2026-12-03, con las formas equivalentes el 2026-12-09), por cada
    palabra buscada, en lo que lo identifica (`CAMPOS_FUERTES`):

        4  la palabra ENTERA tal como se escribió        «mina» en «la mina de Apurímac»
        3  ENTERA una forma equivalente suya             «minería», «MINEDU» por «Ministerio de Educación»
        2  una palabra que solo EMPIEZA igual            «mina» en «MINAN»; «invit» en «invitación»
        1  en cualquier otra parte (la ficha, el texto, un anexo, el directorio)

    Ordena la lista cuando hay búsqueda, y pone arriba lo que cumple MÁS palabras cuando ninguna las cumple todas (la
    búsqueda aproximada).

    Que la PALABRA ENTERA mande es de 2026-12-09, y lo enseñaron los datos de verdad: buscando «mina», el ministerio
    «MINAN» salía por delante de la pequeña minería. Un prefijo coincide por azar; un sinónimo del `siglas.yml` lo
    escribió alguien a propósito."""
    def fuerte(formas, entera: bool = False):
        return or_(*[_dice(c, formas, entera=entera) for c in CAMPOS_FUERTES])

    partes = [case((fuerte(formas[:1], entera=True), 4), (fuerte(formas[1:], entera=True), 3), (fuerte(formas), 2),
                   (cond, 1), else_=0) if len(formas) > 1
              else case((fuerte(formas, entera=True), 4), (fuerte(formas), 2), (cond, 1), else_=0)
              for formas, cond in [([p] if isinstance(p, str) else list(p), c) for p, c in pares]]
    return reduce(operator.add, partes) if partes else literal(0)


# --- el tercer intento: lo que SE PARECE a lo buscado (2026-12-09) ----------------------------------------------------
# Edison: quien busca escribe «Manrrique» o «Fernandes» y no halla nada. Cuando ni exigiendo todas las palabras ni
# exigiendo una sola sale algo, se buscan los recibidos cuyo asunto, remitente o documento tengan una palabra PARECIDA
# (trigramas de PostgreSQL, extensión pg_trgm). Si la base no la tiene, este intento no existe y todo sigue igual.
CAMPOS_PARECIDO = (Entrada.asunto, Entrada.remitente, Entrada.remitente_cargo, Entrada.documento, Entrada.nombre_original)
UMBRAL_PARECIDO = 0.55
MINIMO_PARECIDO = 4   # con menos letras, todo se parece a todo

_trigramas: bool | None = None


async def hay_parecido(sesion: AsyncSession) -> bool:
    """Si la base sabe comparar por parecido (pg_trgm instalada). Se pregunta una vez por proceso; `to_regproc` no
    revienta la transacción cuando la función no existe."""
    global _trigramas
    if _trigramas is None:
        from sqlalchemy import text

        try:
            _trigramas = bool((await sesion.execute(text("SELECT to_regproc('word_similarity') IS NOT NULL"))).scalar())
        except Exception:   # una base que no es PostgreSQL: sin este intento
            log.warning("No se pudo saber si la base compara por parecido; la búsqueda no lo intentará.", exc_info=True)
            _trigramas = False
    return _trigramas


def _formas_parecibles(grupo) -> list[str]:
    formas = [grupo] if isinstance(grupo, str) else list(grupo)
    return [f for f in formas if len(f) >= MINIMO_PARECIDO]


def parecido_de_grupo(grupo):
    """Cuánto se parece lo mejor de un recibido a un término (0 a 1, pura): la palabra más cercana en su asunto, su
    remitente, su cargo, su número de documento o el nombre del archivo."""
    formas = _formas_parecibles(grupo)
    if not formas:
        return literal(0.0)
    return func.greatest(*[func.word_similarity(f, _sin_tildes(c)) for c in CAMPOS_PARECIDO for f in formas])


def condicion_de_parecido(grupos: list) -> object | None:
    """Que al recibido se le parezca AL MENOS UNO de los términos buscados (pura). None si ninguno tiene letras
    suficientes para comparar por parecido."""
    partes = [parecido_de_grupo(g) >= UMBRAL_PARECIDO for g in grupos if _formas_parecibles(g)]
    return or_(*partes) if partes else None


def puntaje_de_parecido(grupos: list):
    """Cuánto se parece un recibido a todo lo buscado (pura): la suma de los parecidos de cada término."""
    partes = [parecido_de_grupo(g) for g in grupos if _formas_parecibles(g)]
    return reduce(operator.add, partes) if partes else literal(0.0)


async def _mesa(sesion: AsyncSession, ids: list[int]) -> dict[int, dict]:
    """Expediente y estado PÚBLICO de los recibidos que llegaron por la mesa de partes virtual
    (2026-10-12, servicios/mesa_virtual.py): la lista los distingue y avisa lo observado."""
    if not ids:
        return {}
    from punku.modelos import MesaTramite
    from punku import mesa_virtual as mv

    hoy = mv.ahora_local().date()
    filas = (await sesion.execute(select(MesaTramite).where(MesaTramite.entrada_id.in_(ids)))).scalars()
    return {t.entrada_id: {"expediente": t.expediente, "estado": t.estado, "estado_texto": mv.ETIQUETA.get(t.estado, t.estado),
                           "plazo_subsanacion": t.plazo_subsanacion.isoformat() if t.plazo_subsanacion else "",
                           "vencido": bool(t.estado == "observado" and t.plazo_subsanacion and hoy > t.plazo_subsanacion)}
            for t in filas}


@router.get("/plazo")
async def calcular_plazo(
    dias: int,
    desde: str = "",
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Hasta qué día va un plazo de `dias` hábiles contado desde `desde` (la recepción; hoy si falta), desde el día hábil
    siguiente (2026-10-22, Edison: «cuando recibimos un documento tenemos de 7 a 15 días para responder»)."""
    from punku import mesa_virtual as mv

    if not 1 <= dias <= 60:
        raise HTTPException(422, "Entre 1 y 60 días hábiles.")
    try:
        inicio = date.fromisoformat(desde) if desde else mv.ahora_local().date()
    except ValueError:
        raise HTTPException(422, "La fecha va como AAAA-MM-DD.")
    cfg = await mv.cargar_config(sesion)
    return {"dias": dias, "desde": inicio.isoformat(), "plazo": mv.sumar_habiles(inicio, dias, cfg).isoformat()}


@router.get("/resumen")
async def resumen(
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Para la tarjeta del Inicio: nuevas, en atención, por vencer, vencidas, las mías y
    las cinco más urgentes."""
    await _al_dia(sesion)
    hoy = svc.hoy_lima()
    abiertas = (await sesion.execute(select(Entrada).where(Entrada.estado.in_(svc.ESTADOS_ABIERTOS),
                                                           Entrada.requiere_atencion.is_(True)))).scalars().all()
    # Primero lo que vence pronto y luego lo que venció hace menos (2026-11-25: antes, lo más viejo tapaba lo que aún se puede
    # atender); lo demorado, con una fecha que nadie fijó, no es urgente.
    sit = {e.id: plazos.situacion(e, hoy) for e in abiertas}
    urgentes = sorted((e for e in abiertas if sit[e.id] == "por_vencer"), key=lambda e: (plazos.limite(e)[0], e.id))[:5]
    urgentes += sorted((e for e in abiertas if sit[e.id] == "vencida"), key=lambda e: (plazos.limite(e)[0], e.id), reverse=True)[:5 - len(urgentes)]
    nombres = await _nombres(sesion, urgentes)
    return {
        "nuevas": sum(1 for e in abiertas if e.estado == "nueva"),
        "en_atencion": sum(1 for e in abiertas if e.estado == "en_atencion"),
        "por_vencer": sum(1 for s in sit.values() if s == "por_vencer"),
        "vencidas": sum(1 for s in sit.values() if s == "vencida"),
        "demoradas": sum(1 for s in sit.values() if s == "demorada"),
        "mias": sum(1 for e in abiertas if e.responsable_id == usuario.id),
        "sin_responsable": sum(1 for e in abiertas if not e.responsable_id),
        "urgentes": [_resumen(e, nombres, hoy) for e in urgentes],
    }


@router.get("/almacenamiento")
async def almacenamiento_de_lo_recibido(
    limite: int = Query(25, ge=1, le=200),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """LO QUE OCUPA LO RECIBIDO (2026-11-30, Edison: «el tamaño de todos los archivos que entraron; necesitamos revisar
    para comprimir»): el total de `recibidos/`, el desglose por año y por rol, los envíos más pesados y qué conviene
    comprimir, con el peso de DISCO (el de la base se queda atrás tras el OCR).

    Solo lee: no comprime, no mueve y no borra nada (`punku/almacenamiento.py`)."""
    return await almacen.resumen(sesion, limite)


@router.get("/caducidad")
async def ver_caducidad(
    hoy: str = "",
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """QUÉ DEJÓ DE SERVIR (2026-12-03, Edison: «las invitaciones, que se eliminen automáticamente; archivos de agendas y
    otros que no tiene relevancia mantener en Qillqa»): lo caducado, lo que caduca pronto y lo que una regla alcanza pero
    una ancla conserva, con el motivo de cada uno (`punku/caducidad.py`).

    Solo lee: la pasada que escribe es `POST /caducidad/aplicar` (y la diaria del manifiesto)."""
    return (await caducidad.revisar(sesion, hoy))[1]


@router.post("/caducidad/aplicar")
async def aplicar_caducidad(
    hoy: str = "",
    tope: int = Query(caducidad.TOPE_POR_VUELTA, ge=1, le=200),
    usuario: Usuario = Depends(solo_administrador),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Lo caducado, a la PAPELERA (recuperable `papelera.DIAS` días; solo quien administra). No borra nada: la papelera
    lo descarta sola pasados sus días. Nunca manda más de `tope` de una vez."""
    hecho = await caducidad.pasar(sesion, hoy, aplicar=True, usuario_id=usuario.id, tope=tope)
    if hecho["idos"]:
        punku_eventos.bitacora(sesion, usuario.id, "entradas",
                               f"Caducidad aplicada: {len(hecho['idos'])} recibidos a la papelera")
        await sesion.commit()
    else:
        await sesion.rollback()
    return hecho


@router.get("/papelera")
async def ver_papelera(
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Lo eliminado que aún se puede restaurar (lo que pasó de `papelera.DIAS` días se descarta aquí)."""
    if await papelera.vaciar_viejos(sesion):
        await sesion.commit()
    # Lo ya descartado NO se lista (2026-12-07): de él solo queda el nombre, para que lo que lo cita siga diciendo qué
    # era. Enseñarlo aquí prometería un «Restaurar» que no existe, y esta lista es justamente la de lo recuperable.
    filas = [f for f in (await sesion.execute(
        select(PapeleraEntrada).order_by(PapeleraEntrada.eliminado_en.desc()))).scalars().all()
        if not papelera.solo_el_nombre(f)]
    usuarios = await puertos.nombres_de({f.eliminado_por for f in filas if f.eliminado_por})
    return {"dias": papelera.DIAS, "items": [papelera.ficha(f, usuarios) for f in filas]}


@router.post("/papelera/{pid}/restaurar")
async def restaurar_de_papelera(
    pid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    _puede_escribir(usuario)
    f = await sesion.get(PapeleraEntrada, pid)
    if f is None:
        raise HTTPException(404, "Ya no está en la papelera.")
    try:
        e = await papelera.restaurar(sesion, f)
    except papelera.NoSeRestaura as error:
        raise HTTPException(409, str(error)) from None
    punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {f.etiqueta} restaurado de la papelera")
    # Vuelve con su número: lo que lo vinculaba (tareas y eventos de la Agenda) deja de verlo como eliminado (2026-11-12,
    # auditoría de integraciones de Qillqa, pendiente 8). La clave lleva la fila de la papelera: restaurar dos veces el
    # mismo recibido (eliminado otra vez entre medio) cuenta las dos.
    punku_eventos.emitir(sesion, "entrada.restaurada", f"entrada:{e.id}", _datos_evento(e), clave=f"entrada:{e.id}:restaurada:{pid}",
                         usuario_id=usuario.id)
    await sesion.commit()
    return {"id": e.id, "registro": arch.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else ""}


@router.delete("/papelera/{pid}")
async def descartar_de_papelera(
    pid: int,
    usuario: Usuario = Depends(solo_administrador),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Lo descarta para siempre (solo quien administra; lo demás se descarta solo a los `papelera.DIAS` días)."""
    f = await sesion.get(PapeleraEntrada, pid)
    if f is None:
        raise HTTPException(404, "Ya no está en la papelera.")
    await papelera.descartar(sesion, f)
    punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {f.etiqueta} descartado de la papelera")
    await sesion.commit()
    return {"ok": True}


@router.get("/campanas")
async def campanas(
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> list[dict]:
    """Las campañas (grupos de cartas iguales) con su conteo."""
    filas = (await sesion.execute(
        select(Entrada.campana, func.count(),
               func.count().filter(Entrada.estado.in_(svc.ESTADOS_ABIERTOS), Entrada.requiere_atencion.is_(True)))
        .where(Entrada.campana != "").group_by(Entrada.campana).order_by(func.count().desc())
    )).all()
    return [{"campana": c, "total": t, "abiertas": a} for c, t, a in filas]


# --- respuestas a los pedidos de información de la entidad (2026-10-27) ------------------------------------------


@router.get("/pedidos/resumen")
async def pedidos_resumen(
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Para la vista «Respuestas a pedidos»: cuántas hay de cada tipo (sin archivar), cuántas nadie revisó todavía y las
    entidades que respondieron, con su conteo (el filtro por entidad solo ofrece esas)."""
    filas = (await sesion.execute(
        select(Entrada.pedido, Entrada.estado, Entrada.remitente_institucion_id)
        .where(Entrada.pedido != "", Entrada.estado != "archivada"))).all()
    por_entidad: dict[int, int] = {}
    for _p, _e, iid in filas:
        if iid:
            por_entidad[iid] = por_entidad.get(iid, 0) + 1
    insts = (await puertos.fichas([], list(por_entidad)))["instituciones"] if por_entidad else {}
    entidades = sorted(
        ({"id": i, "nombre": insts[i]["nombre"], "siglas": insts[i]["siglas"] or "", "total": n}
         for i, n in por_entidad.items() if i in insts),
        key=lambda x: (-x["total"], svc.normalizar(x["nombre"])))
    return {
        "total": len(filas),
        "por_subtipo": {k: sum(1 for p, *_ in filas if p == k) for k in svc.PEDIDOS},
        "sin_revisar": sum(1 for _p, e, _i in filas if e == "nueva"),
        "entidades": entidades,
    }


@router.get("/pedidos/ajuste")
async def pedidos_ajuste(
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """El interruptor: ¿se clasifican solas las respuestas a pedidos de información al registrar? Y la última pasada aplicada (cuándo
    y cuántos), que se puede deshacer."""
    from punku.modelos import AjustePunku

    ultima = await sesion.get(AjustePunku, CLAVE_ULTIMA_PASADA)
    u = ultima.valor if ultima else {}
    return {"automatico": await svc.pedidos_automaticos(sesion),
            "ultima_pasada": {"en": u.get("en", ""), "cambios": len(u.get("items") or [])} if u.get("items") else None}


class AjustePedidos(BaseModel):
    automatico: bool


@router.put("/pedidos/ajuste")
async def guardar_pedidos_ajuste(
    datos: AjustePedidos,
    usuario: Usuario = Depends(solo_administrador),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    from punku.modelos import AjustePunku

    fila = await sesion.get(AjustePunku, svc.CLAVE_AJUSTE_PEDIDOS)
    if fila is None:
        sesion.add(AjustePunku(clave=svc.CLAVE_AJUSTE_PEDIDOS, valor={"automatico": datos.automatico}))
    else:
        fila.valor = {**(fila.valor or {}), "automatico": datos.automatico}
    punku_eventos.bitacora(sesion, usuario.id, "ajustes",
                           f"Respuestas a pedidos: clasificación automática {'encendida' if datos.automatico else 'apagada'}")
    await sesion.commit()
    return {"automatico": datos.automatico}


def _texto_para_clasificar(e: Entrada) -> str:
    """El texto del PDF; sin él (un escaneo), lo que dice la ficha, con el remitente arriba como membrete."""
    if len((e.texto or "").strip()) >= 40:
        return e.texto
    return "\n".join(x for x in (e.remitente, e.documento, e.asunto, e.referencia, e.resumen) if x)


def propuesta_pedido(e: Entrada, asunto_propio: str = "") -> tuple[str, str] | None:
    """El tipo de respuesta que la regla propone para un recibido ya registrado, o None si no le toca: lo que puso una
    persona (a mano o al aplicar un pegado) no lo cambia ninguna pasada. `asunto_propio`: el del oficio de la entidad al
    que responde, si se sabe (pura sobre la fila)."""
    if (e.origen_campos or {}).get("pedido") in ("persona", "pegado"):
        return None
    return svc.pedido_de(_texto_para_clasificar(e), e.clase, e.categoria or "", bool(e.responde_a_documento_id), e.via,
                         pedido_propio=svc.es_pedido_de_informacion(asunto_propio))


async def asuntos_propios(filas: list[Entrada]) -> dict[int, str]:
    """{id del oficio propio: su asunto} de los oficios a los que responden estos recibidos («documentos.v1»)."""
    ids = list({e.responde_a_documento_id for e in filas if e.responde_a_documento_id})
    return {i: (d.get("asunto") or "") for i, d in (await puertos.breves(ids)).items()} if ids else {}


class Pasada(BaseModel):
    aplicar: bool = False


# El registro para deshacer la última pasada aplicada: en la base de la Mesa de Partes, no en un archivo suelto.
CLAVE_ULTIMA_PASADA = "pedidos_ultima_pasada"


@router.post("/pedidos/clasificar")
async def clasificar_pedidos(
    datos: Pasada,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """La pasada sobre lo ya registrado: SIMULA por omisión (qué cambiaría y por qué, sin escribir) y con `aplicar`
    (solo un administrador) lo escribe y devuelve el registro para deshacer (`POST /pedidos/deshacer`). Solo toca el
    subtipo: ni la atención ni el plazo de lo ya registrado, para no levantar vencimientos viejos."""
    _puede_escribir(usuario)
    if datos.aplicar and usuario.rol != "administrador":
        raise HTTPException(403, "Aplicar la pasada es de un administrador.")
    filas = (await sesion.execute(select(Entrada).order_by(Entrada.fecha_recepcion.desc(), Entrada.id.desc()))).scalars().all()
    asuntos = await asuntos_propios(list(filas))
    cambios, deshacer, sin_tocar = [], [], 0
    for e in filas:
        prop = propuesta_pedido(e, asuntos.get(e.responde_a_documento_id or 0, ""))
        if prop is None:
            sin_tocar += 1
            continue
        sub, senal = prop
        if sub == (e.pedido or ""):
            continue
        cambios.append({"id": e.id, "asunto": (e.asunto or e.documento or "")[:160], "remitente": (e.remitente or "")[:120],
                        "fecha_recepcion": e.fecha_recepcion, "antes": e.pedido or "", "despues": sub, "senal": senal})
        if datos.aplicar:
            origen = dict(e.origen_campos or {})
            deshacer.append({"id": e.id, "pedido": e.pedido or "", "pedido_senal": e.pedido_senal or "", "origen": origen.get("pedido", "")})
            e.pedido, e.pedido_senal = sub, senal
            if sub:
                origen["pedido"] = "documento"
            else:
                origen.pop("pedido", None)
            e.origen_campos = origen
    if datos.aplicar and cambios:
        from punku.modelos import AjustePunku

        registro = {"en": datetime.now(timezone.utc).isoformat(timespec="seconds"), "usuario_id": usuario.id, "items": deshacer}
        fila = await sesion.get(AjustePunku, CLAVE_ULTIMA_PASADA)
        if fila is None:
            sesion.add(AjustePunku(clave=CLAVE_ULTIMA_PASADA, valor=registro))
        else:
            fila.valor = registro
        punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Respuestas a pedidos: {len(cambios)} recibido(s) clasificado(s) por la pasada")
        await sesion.commit()
    por = {k: sum(1 for c in cambios if c["despues"] == k) for k in svc.PEDIDOS}
    return {"aplicado": bool(datos.aplicar), "revisados": len(filas), "a_mano": sin_tocar, "cambios": cambios,
            "por_subtipo": {**por, "quitados": sum(1 for c in cambios if not c["despues"])}, "deshacer": deshacer}


class ItemDeshacer(BaseModel):
    id: int
    pedido: str = ""
    pedido_senal: str = ""
    origen: str = ""


class Deshacer(BaseModel):
    # Sin items, los de la última pasada aplicada.
    items: list[ItemDeshacer] | None = Field(None, max_length=5000)


@router.post("/pedidos/deshacer")
async def deshacer_pedidos(
    datos: Deshacer,
    usuario: Usuario = Depends(solo_administrador),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Vuelve atrás una pasada con su registro (el de la última, si no viene otro): cada recibido recupera el subtipo, la
    señal y el origen que tenía. Lo que una persona cambió después de la pasada no se toca."""
    from punku.modelos import AjustePunku

    ultima = await sesion.get(AjustePunku, CLAVE_ULTIMA_PASADA)
    items = datos.items if datos.items is not None else [ItemDeshacer(**x) for x in ((ultima.valor or {}).get("items") or [])] if ultima else []
    n = 0
    for it in items:
        e = await sesion.get(Entrada, it.id)
        if e is None or (it.pedido and it.pedido not in svc.PEDIDOS) or (e.origen_campos or {}).get("pedido") == "persona":
            continue
        origen = dict(e.origen_campos or {})
        if it.origen in ("documento", "pegado", "persona"):
            origen["pedido"] = it.origen
        else:
            origen.pop("pedido", None)
        e.pedido, e.pedido_senal, e.origen_campos = it.pedido, it.pedido_senal[:300], origen
        n += 1
    if datos.items is None and ultima is not None:
        await sesion.delete(ultima)
    if n:
        punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Respuestas a pedidos: pasada deshecha en {n} recibido(s)")
    await sesion.commit()
    return {"restaurados": n}


# --- a qué documento propio responde, quién respondió y quién falta, y las cifras (2026-10-28) -----------------------
# Edison: «que cada respuesta que llega por Mesa de Partes quede vinculada sola a nuestro documento enviado, con un mapa
# de quién respondió y quién falta»; la secretaria: «un panel pequeño para ver cómo van los recibidos». La relación es la
# de siempre (`documentos.v1.respuesta_recibida`: entrada:M → doc:N «responde» y la actuación del seguimiento), la que
# lee la pestaña «Respuesta» del documento enviado: no hay un camino aparte.


async def proponer_responde_a(referencia: str, *, cita: dict | None = None, texto_cita: str = "", expediente: str = "",
                              std: str = "") -> dict | None:
    """{doc, segura, motivo}: el documento propio al que responde, o None. Segura = la cita trae serie, número y año y
    nombra las siglas de la entidad (`entradas.cita_propia_segura`); lo demás (sin año, sin siglas, por expediente o
    por el número del STD) es dudoso y se propone."""
    cita = cita or svc.referencia_citada(referencia or "")
    if cita:
        doc = await puertos.documento_citado(cita)
        if doc:
            segura = svc.cita_propia_segura(cita, texto_cita or referencia, config.siglas)
            falta = "" if segura else (" sin el año" if not cita.get("anio") else " sin las siglas de la entidad")
            return {"doc": doc, "segura": segura, "motivo": f"la referencia cita su número{falta}"}
    for valor, que in ((expediente, "el expediente"), (std, "el registro del STD")):
        valor = (valor or "").strip()
        if valor:
            doc = await _documento_por_expediente(None, valor)
            if doc:
                return {"doc": doc, "segura": False, "motivo": f"coincide {que} {valor[:40]}"}
    return None


def aplicar_propuesta(e: Entrada, p: dict | None) -> bool:
    """La propuesta en el recibido: la segura vincula (y lo dice el origen, para poder deshacerla), la dudosa queda por
    confirmar. Devuelve si vinculó. No hace commit ni avisa a Gestión documental (`despues_de_vincular`)."""
    if p is None:
        return False
    e.responde_a_motivo = p["motivo"][:300]
    if p["segura"]:
        e.responde_a_documento_id, e.responde_a_propuesto = p["doc"]["id"], None
        e.origen_campos = {**(e.origen_campos or {}), "responde_a": "documento"}
        return True
    e.responde_a_propuesto = p["doc"]["id"]
    return False


async def despues_de_vincular(e: Entrada, antes: int | None, usuario_id: int | None) -> None:
    """Tras el commit, Gestión documental al día con el cambio de `responde_a_documento_id`: sale la respuesta del
    documento anterior y entra en el nuevo (relación y actuación, la misma de registrar)."""
    if antes and antes != e.responde_a_documento_id:
        await puertos.respuesta_retirada(e.id, antes)
    if e.responde_a_documento_id and e.responde_a_documento_id != antes:
        await puertos.respuesta_recibida(e.id, e.responde_a_documento_id, e.fecha_recepcion, svc.texto_cita(e), usuario_id)
        await codigo_del_pedido(e.id, e.responde_a_documento_id)


async def codigo_del_pedido(eid: int, doc_id: int) -> None:
    """La respuesta a un pedido de la entidad lleva el número de ese pedido como código `pedido` (2026-11-07) y, por la
    regla, entra al caso «Pedido de información» de ese oficio si existe: así todas las respuestas a un oficio múltiple
    se juntan en una ficha. El número sale de Gestión documental («documentos.v1».breves); sin el módulo, nada."""
    from punku.api_casos import vincular_por_regla
    from punku.db import SesionPunku

    breves = await puertos.breves([doc_id])
    numero = (breves.get(doc_id) or {}).get("numero") or ""
    if not numero or numero.lower().startswith("borrador"):
        return
    async with SesionPunku() as sesion:
        await guardar_identificadores(sesion, eid, [{"tipo": "pedido", "valor": numero, "texto": f"Responde al documento propio {numero}", "origen": "documento"}])
        await vincular_por_regla(sesion, eid)
        await sesion.commit()


def _texto_remitente(e: Entrada, inst: dict | None) -> str:
    """Lo que dice quién envía la respuesta: firmante, cargo, entidad del directorio, documento y el membrete."""
    membrete = "\n".join([ln for ln in (e.texto or "").splitlines() if ln.strip()][:15])
    return "\n".join(x for x in (e.remitente, e.remitente_cargo, (inst or {}).get("nombre", ""), (inst or {}).get("siglas", ""),
                                 e.documento, membrete) if x)


def _texto_firmante(e: Entrada, inst: dict | None) -> str:
    """Solo quién firma la respuesta y su entidad (sin el membrete ni el documento): para reconocer a una copia."""
    return "\n".join(x for x in (e.remitente, e.remitente_cargo, (inst or {}).get("nombre", ""), (inst or {}).get("siglas", "")) if x)


def indice_destinatario(lineas: list[str], e: Entrada, inst: dict | None, copias: list[str] | None = None) -> int | None:
    """A cuál línea corresponde la respuesta: la que fijó una persona o, si no, la que reconoce la regla. Las COPIAS
    (2026-11-08, Edison: «incluso nos puede responder una persona de la con copia») van después de los destinatarios
    (índice ≥ len(lineas)): una respuesta es de una copia si una persona lo fijó o si quien la firma se reconoce, sin
    duda, en esa copia y no en un destinatario; si no, la regla de siempre entre los destinatarios."""
    copias = list(copias or [])
    todas = lineas + copias
    if e.responde_a_destinatario and e.responde_a_destinatario in todas:
        return todas.index(e.responde_a_destinatario)
    if lineas and copias:
        i = svc.asignar_destinatario(todas, _texto_firmante(e, inst))
        if i is not None and i >= len(lineas):
            return i
    return svc.asignar_destinatario(lineas, _texto_remitente(e, inst))


def _breve_entrada(e: Entrada) -> dict:
    return {"id": e.id, "asunto": (e.asunto or e.documento or "")[:200], "remitente": e.remitente or "",
            "fecha_recepcion": e.fecha_recepcion, "pedido": e.pedido or "", "estado": e.estado}


async def _cruce(docs: list[dict], sesion: AsyncSession) -> dict[int, dict]:
    """{id del documento: {destinatarios: [{linea, nombre, respuestas}], copias: [{linea, nombre, respuestas}],
    sin_asignar, respondieron, faltan}} de los documentos propios `docs` (los de `destinatarios_de`), con las respuestas
    registradas en la Mesa de Partes. Las copias pueden responder, pero no cuentan en `respondieron` ni en `faltan`."""
    ids = [d["id"] for d in docs]
    if not ids:
        return {}
    filas = (await sesion.execute(select(Entrada).where(Entrada.responde_a_documento_id.in_(ids))
                                  .order_by(Entrada.fecha_recepcion, Entrada.id))).scalars().all()
    insts = (await puertos.fichas([], list({e.remitente_institucion_id for e in filas if e.remitente_institucion_id})))["instituciones"] \
        if any(e.remitente_institucion_id for e in filas) else {}
    por_doc: dict[int, list[Entrada]] = {}
    for e in filas:
        por_doc.setdefault(e.responde_a_documento_id, []).append(e)
    salida = {}
    for d in docs:
        lineas = list(d.get("destinatarios") or [])
        copias = [c for c in (d.get("copias") or []) if c not in lineas]
        grupos: list[list[dict]] = [[] for _ in lineas + copias]
        sin: list[dict] = []
        for e in por_doc.get(d["id"], []):
            i = indice_destinatario(lineas, e, insts.get(e.remitente_institucion_id), copias)
            (grupos[i] if i is not None else sin).append(_breve_entrada(e))
        de_copias, grupos = grupos[len(lineas):], grupos[:len(lineas)]
        respondieron = sum(1 for g in grupos if g)
        # Sin destinatarios en los campos, cuenta el documento: respondido si llegó alguna respuesta.
        total = len(lineas) or 1
        hechos = respondieron if lineas else (1 if sin else 0)
        salida[d["id"]] = {
            "destinatarios": [{"linea": ln, "nombre": ln.split(" — ", 1)[0].strip(), "respuestas": g} for ln, g in zip(lineas, grupos)],
            "copias": [{"linea": ln, "nombre": ln.split(" — ", 1)[0].strip(), "respuestas": g} for ln, g in zip(copias, de_copias)],
            "sin_asignar": sin, "respondieron": hechos, "faltan": max(total - hechos - (len(sin) if lineas else 0), 0),
        }
    return salida


@router.get("/control/{doc_id}")
async def control_respuestas(
    doc_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Quién respondió y quién falta de un documento propio (2026-10-28): sus destinatarios (de sus campos, por
    «documentos.v1») con las respuestas que llegaron por la Mesa de Partes, asignadas por la regla o por una persona.
    Lo muestran la ficha del recibido y la pestaña «Respuesta» del documento enviado."""
    d = await puertos.destinatarios_de(doc_id)
    if d is None:
        raise HTTPException(404, "El documento no existe o los documentos propios no están disponibles.")
    return {"documento": {k: d.get(k) for k in ("id", "numero", "estado", "asunto", "multiple")}, **(await _cruce([d], sesion))[d["id"]]}


class Destinatario(BaseModel):
    linea: str = Field("", max_length=300)


@router.put("/{eid}/destinatario")
async def fijar_destinatario(
    eid: int,
    datos: Destinatario,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Fija a mano a qué destinatario corresponde esta respuesta (vacío = que lo reconozca la regla)."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    e.responde_a_destinatario = datos.linea.strip()
    await sesion.commit()
    return {"ok": True, "destinatario": e.responde_a_destinatario}


class RequiereAtencion(BaseModel):
    """`valor`: sí o no; None devuelve la decisión a la regla. `razon`: por qué, en una línea (opcional)."""
    valor: bool | None = None
    razon: str = Field("", max_length=200)


@router.put("/{eid}/atencion")
async def fijar_atencion(
    eid: int,
    datos: RequiereAtencion,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """«Requiere atención» sí o no, a mano (2026-11-09, punku/atencion.py): lo que marca una persona manda sobre la regla
    y la razón dice quién y por qué; `valor` None lo devuelve a la regla."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    origen = dict(e.origen_campos or {})
    if datos.valor is None:
        origen.pop("requiere_atencion", None)
        e.requiere_atencion_razon = ""
    else:
        quien = (getattr(usuario, "nombre_completo", "") or "una persona").strip()
        razon = " ".join(datos.razon.split())
        origen["requiere_atencion"] = "persona"
        e.requiere_atencion_razon = (f"Lo marcó {quien}" + (f": {razon}" if razon else ""))[:300]
    e.origen_campos = origen
    e.requiere_atencion_fijada = datos.valor
    await sesion.commit()
    return {"requiere_atencion": bool(e.requiere_atencion), "requiere_atencion_razon": e.requiere_atencion_razon or "",
            "requiere_atencion_fijada": e.requiere_atencion_fijada}


PERIODOS = {"dia": 1, "semana": 7, "mes": 30, "todo": None}


@router.get("/estadisticas")
async def estadisticas(
    periodo: str = "semana",
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Las cifras de la franja de la Mesa de Partes (2026-10-28, la secretaria: «ver cómo van los recibidos»): lo
    recibido en el día, los últimos 7 o los últimos 30 días, por día, por tipo, por entidad y por estado; cuántos son
    respuestas a documentos propios; cuántas respuestas faltan (los destinatarios de los documentos enviados con plazo
    que aún no respondieron) y cuántas vinculaciones esperan confirmación.

    «todo» (2026-11-09): todo el historial, por mes; `desde` es entonces la primera recepción. Solo se leen las columnas
    que se cuentan (nunca el texto), para que siga rápido con todos los documentos. Coherencia: por atender ≤ recibidos,
    vencidos ⊂ por atender (abierto, requiere atención y con plazo pasado); «faltan» no depende del periodo."""
    if periodo not in PERIODOS:
        raise HTTPException(422, "Periodo: dia, semana, mes o todo.")
    dias = PERIODOS[periodo]
    hoy = date.fromisoformat(svc.hoy_lima())
    # Solo las columnas que se cuentan; de `ficha_extra`, la ÚNICA clave que hace falta (si la Agenda ya tiene el acto),
    # no el objeto entero: la franja se pide con cada recarga de la lista.
    cols = (Entrada.id, Entrada.fecha_recepcion, Entrada.clase, Entrada.remitente_institucion_id, Entrada.remitente, Entrada.estado,
            Entrada.plazo, Entrada.requiere_atencion, Entrada.responde_a_documento_id, Entrada.atencion,
            Entrada.ficha_extra["agenda_evento"].label("agenda_evento"))
    if dias is None:
        primera = (await sesion.execute(select(func.min(Entrada.fecha_recepcion)).where(Entrada.fecha_recepcion != ""))).scalar()
        desde = primera or hoy.isoformat()
    else:
        desde = (hoy - timedelta(days=dias - 1)).isoformat()
    filas = (await sesion.execute(select(*cols).where(Entrada.fecha_recepcion >= desde))).all()
    if dias is None:   # por mes, desde el de la primera recepción
        por_dia, (a, m) = {}, (int(desde[:4]), int(desde[5:7]))
        while (a, m) <= (hoy.year, hoy.month):
            por_dia[f"{a:04d}-{m:02d}"] = 0
            a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    else:
        por_dia = {(hoy - timedelta(days=i)).isoformat(): 0 for i in range(dias)}
    por_clase: dict[str, int] = {}
    por_inst: dict[int, int] = {}
    sin_inst: dict[str, int] = {}
    for e in filas:
        clave = (e.fecha_recepcion or "")[:7] if dias is None else e.fecha_recepcion
        if clave in por_dia:
            por_dia[clave] += 1
        por_clase[e.clase] = por_clase.get(e.clase, 0) + 1
        if e.remitente_institucion_id:
            por_inst[e.remitente_institucion_id] = por_inst.get(e.remitente_institucion_id, 0) + 1
        elif e.remitente:
            sin_inst[e.remitente] = sin_inst.get(e.remitente, 0) + 1
    insts = (await puertos.fichas([], list(por_inst)))["instituciones"] if por_inst else {}
    entidades = [{"nombre": (insts.get(i) or {}).get("siglas") or (insts.get(i) or {}).get("nombre") or f"Institución {i}",
                  "institucion_id": i, "total": n} for i, n in por_inst.items()]
    entidades += [{"nombre": r[:80], "institucion_id": None, "total": n} for r, n in sin_inst.items()]
    entidades.sort(key=lambda x: (-x["total"], x["nombre"]))
    # Las respuestas que faltan: los documentos enviados con plazo, cruzados con lo que llegó (no depende del periodo).
    esperan = await puertos.esperan_respuesta()
    cruce = await _cruce(esperan, sesion)
    con_faltas = []
    for d in esperan:
        c = cruce.get(d["id"], {})
        if not c.get("faltan") or (d.get("situacion") == "respondido" and not c.get("respondieron")):
            continue   # respondido por otro camino (una respuesta subida a mano en Gestión documental)
        faltan = [x["nombre"] for x in c.get("destinatarios", []) if not x["respuestas"]] if d.get("destinatarios") else []
        con_faltas.append({"id": d["id"], "numero": d["numero"], "asunto": d["asunto"], "vence": d.get("vence"),
                           "situacion": d.get("situacion"), "faltan": faltan, "n": c["faltan"]})
    por_confirmar = (await sesion.execute(select(func.count()).select_from(Entrada)
                                          .where(Entrada.responde_a_propuesto.is_not(None)))).scalar_one()
    # Lo que venció de verdad y lo que solo se demoró (2026-11-25, punku/plazos.py).
    vencidos = await plazos.ids_en(sesion, ("vencida",), hoy.isoformat())
    demorados = await plazos.ids_en(sesion, ("demorada",), hoy.isoformat())
    return {
        "periodo": periodo, "desde": desde, "unidad": "mes" if dias is None else "dia",
        "recibidos": len(filas),
        "por_dia": [{"fecha": f, "total": n} for f, n in sorted(por_dia.items())],
        "por_clase": [{"clase": c, "total": n} for c, n in sorted(por_clase.items(), key=lambda x: -x[1])],
        "por_entidad": entidades[:8],
        "por_atender": sum(1 for e in filas if e.estado in svc.ESTADOS_ABIERTOS and e.requiere_atencion),
        "atendidos": sum(1 for e in filas if e.estado in ("respondida", "archivada")),
        # Lo que el despacho todavía tiene que hacer con cada uno (2026-12-07, Edison: «agregar una sección que diga por
        # agendar, para ver las que faltan agendar; y otro también para conocimiento, otro atendidos»).
        "por_agendar": sum(1 for e in filas if e.estado in svc.ESTADOS_ABIERTOS and e.atencion == "agendar" and not e.agenda_evento),
        "para_conocimiento": sum(1 for e in filas if e.estado in svc.ESTADOS_ABIERTOS and e.atencion == "conocimiento"),
        "vencidos": sum(1 for e in filas if e.id in vencidos),
        "demorados": sum(1 for e in filas if e.id in demorados),
        "respuestas": sum(1 for e in filas if e.responde_a_documento_id),
        "faltan": sum(x["n"] for x in con_faltas),
        "documentos_con_faltas": con_faltas[:40],
        "por_confirmar": por_confirmar,
    }


# Los temas del chat de lo ya registrado, con la regla del 2026-11-11 (punku/temas.py).
@router.post("/temas/reclasificar")
async def reclasificar_temas(
    aplicar: bool = False,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """SIMULA por omisión a qué tema del chat va cada recibido con la regla nueva (el contrato de los temas): {total,
    cambian, filas: [{id, codigo, remitente, tema_actual, tema_nuevo, tipo_remitente, sede, motivo, requiere_revision,
    cambia}]}. Lo viejo sin tipo de remitente lo deduce por el membrete, el remitente, su cargo y el directorio; si no se
    puede, queda «por revisar». Con `?aplicar=1` (un administrador) escribe solo lo que cambia, deja constancia en la
    bitácora y mueve el aviso de lo que cambia de tema. Lo que una persona eligió a mano no se toca."""
    from punku import temas

    _puede_escribir(usuario)
    if aplicar and usuario.rol != "administrador":
        raise HTTPException(403, "Aplicar la reclasificación es de un administrador.")
    r = await temas.reclasificar(sesion, aplicar, usuario.id)
    if aplicar:
        await sesion.commit()
        for eid in r["mover"]:
            await puertos.propagar(f"entrada:{eid}")   # el aviso, al tema nuevo (como al editar la ficha)
    else:
        await sesion.rollback()
    return r


class Impreso(BaseModel):
    impreso: bool = False


@router.post("/{eid}/impreso")
async def confirmar_impreso(
    eid: int,
    datos: Impreso,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """«¿Este documento se recibió impreso?» Sí o No (2026-11-11): lo guarda, recalcula el tema y, si cambia, el aviso pasa al
    tema nuevo. → {recibido_impreso, tema_antes, tema_chat, motivo, cambio}."""
    from punku import temas

    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    r = await temas.confirmar_impreso(sesion, e, datos.impreso, usuario.id)
    await sesion.commit()
    if r["cambio"]:
        await puertos.propagar(f"entrada:{e.id}")
    return r


class TemaElegido(BaseModel):
    tema_chat: str | None = None


@router.post("/{eid}/tema")
async def elegir_tema(
    eid: int,
    datos: TemaElegido,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """El tema del chat que elige quien registra (2026-11-13): un tema de lo recibido manda sobre la regla; vacío lo
    devuelve a la regla. Si cambia, el aviso pasa al tema nuevo. → {tema_antes, tema_chat, motivo, cambio, elegido}."""
    from punku import temas

    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    try:
        r = await temas.elegir(sesion, e, datos.tema_chat, usuario.id)
    except ValueError as x:
        raise HTTPException(422, str(x)) from x
    await sesion.commit()
    if r["cambio"]:
        await puertos.propagar(f"entrada:{e.id}")
    return r


# La pasada sobre lo ya registrado: vincular a los documentos propios lo que los cita (2026-10-28).
CLAVE_PASADA_RESPUESTAS = "respuestas_ultima_pasada"


@router.post("/respuestas/vincular")
async def vincular_registrados(
    datos: Pasada,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """SIMULA por omisión qué recibidos ya registrados responden a un documento propio (por su Referencia): lo seguro
    se vincularía y lo dudoso quedaría por confirmar. Con `aplicar` (un administrador) lo escribe, avisa a Gestión
    documental y guarda el registro para deshacer (`POST /respuestas/deshacer`). Lo que decidió una persona no se toca."""
    _puede_escribir(usuario)
    if datos.aplicar and usuario.rol != "administrador":
        raise HTTPException(403, "Aplicar la pasada es de un administrador.")
    filas = (await sesion.execute(select(Entrada).where(Entrada.responde_a_documento_id.is_(None))
                                  .order_by(Entrada.fecha_recepcion.desc(), Entrada.id.desc()))).scalars().all()
    cambios, deshacer, vinculadas = [], [], []
    for e in filas:
        if (e.origen_campos or {}).get("responde_a") == "persona":
            continue
        p = await proponer_responde_a(e.referencia or svc.extraer_referencia(e.texto or ""))
        if p is None or (not p["segura"] and e.responde_a_propuesto == p["doc"]["id"]):
            continue
        cambios.append({"id": e.id, "asunto": (e.asunto or e.documento or "")[:160], "remitente": (e.remitente or "")[:120],
                        "fecha_recepcion": e.fecha_recepcion, "documento": p["doc"], "segura": p["segura"], "motivo": p["motivo"]})
        if datos.aplicar:
            deshacer.append({"id": e.id, "propuesto": e.responde_a_propuesto, "motivo": e.responde_a_motivo or "",
                             "origen": (e.origen_campos or {}).get("responde_a", "")})
            if aplicar_propuesta(e, p):
                vinculadas.append(e)
    if datos.aplicar and cambios:
        from punku.modelos import AjustePunku

        registro = {"en": datetime.now(timezone.utc).isoformat(timespec="seconds"), "usuario_id": usuario.id, "items": deshacer}
        fila = await sesion.get(AjustePunku, CLAVE_PASADA_RESPUESTAS)
        if fila is None:
            sesion.add(AjustePunku(clave=CLAVE_PASADA_RESPUESTAS, valor=registro))
        else:
            fila.valor = registro
        punku_eventos.bitacora(sesion, usuario.id, "entradas",
                               f"Respuestas: {len(vinculadas)} recibido(s) vinculado(s) a su documento y {len(cambios) - len(vinculadas)} por confirmar")
        await sesion.commit()
        for e in vinculadas:
            await despues_de_vincular(e, None, usuario.id)
    return {"aplicado": bool(datos.aplicar), "revisados": len(filas), "cambios": cambios,
            "seguras": sum(1 for c in cambios if c["segura"]), "dudosas": sum(1 for c in cambios if not c["segura"])}


@router.get("/respuestas/ultima-pasada")
async def ultima_pasada_respuestas(
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    from punku.modelos import AjustePunku

    fila = await sesion.get(AjustePunku, CLAVE_PASADA_RESPUESTAS)
    v = fila.valor if fila else {}
    return {"en": v.get("en", ""), "cambios": len(v.get("items") or [])} if v.get("items") else {}


@router.post("/respuestas/deshacer")
async def deshacer_vinculacion(
    usuario: Usuario = Depends(solo_administrador),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Vuelve atrás la última pasada: cada recibido recupera su propuesta, y lo que se vinculó sale de Gestión
    documental. Lo que una persona cambió después no se toca."""
    from punku.modelos import AjustePunku

    fila = await sesion.get(AjustePunku, CLAVE_PASADA_RESPUESTAS)
    items = (fila.valor or {}).get("items") or [] if fila else []
    retiradas: list[tuple[int, int]] = []
    n = 0
    for it in items:
        e = await sesion.get(Entrada, int(it.get("id") or 0))
        if e is None or (e.origen_campos or {}).get("responde_a") == "persona":
            continue
        if e.responde_a_documento_id:
            retiradas.append((e.id, e.responde_a_documento_id))
        origen = dict(e.origen_campos or {})
        if it.get("origen"):
            origen["responde_a"] = it["origen"]
        else:
            origen.pop("responde_a", None)
        e.responde_a_documento_id, e.responde_a_propuesto = None, it.get("propuesto")
        e.responde_a_motivo, e.origen_campos = str(it.get("motivo") or "")[:300], origen
        n += 1
    if fila is not None:
        await sesion.delete(fila)
    if n:
        punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Respuestas: vinculación deshecha en {n} recibido(s)")
    await sesion.commit()
    for eid, doc in retiradas:
        await puertos.respuesta_retirada(eid, doc)
    return {"restaurados": n}


# --- subir: analizar y confirmar ------------------------------------------------------------


async def _directorio(sesion: AsyncSession) -> tuple[list, list]:
    """(instituciones, personas) activas para cruzar el remitente, por «directorio.v1» (Punku P1a)."""
    return await puertos.para_cruzar()


async def _existentes(sesion: AsyncSession) -> list[tuple[int, str, str]]:
    return [(i, s, n) for i, s, n in (await sesion.execute(select(Entrada.id, Entrada.sha256, Entrada.std_numero))).all()]


async def _huellas(sesion: AsyncSession) -> list[dupl.Huella]:
    """Lo ya registrado, para medir el parentesco de lo que llega (punku/duplicados.py): los principales y los anexos, con
    sus METADATOS (huellas, número, remitente, fecha, páginas, STD y códigos), sin su texto (2026-11-09: metadatos
    primero). El texto de un recibido se trae solo si es candidato (`_con_texto`)."""
    from punku.modelos import EntradaIdentificador

    claves: dict[int, set[str]] = {}
    for eid, tipo, valor in (await sesion.execute(select(EntradaIdentificador.entrada_id, EntradaIdentificador.tipo,
                                                         EntradaIdentificador.valor))).all():
        claves.setdefault(eid, set()).update(idents.claves([{"tipo": tipo, "valor": valor}]))
    salida: list[dupl.Huella] = []
    for eid, sha, std, documento, remitente, asunto, th, fecha, paginas, anio, numero in (await sesion.execute(select(
            Entrada.id, Entrada.sha256, Entrada.std_numero, Entrada.documento, Entrada.remitente, Entrada.asunto,
            Entrada.texto_huella, Entrada.fecha_documento, Entrada.paginas, Entrada.registro_anio, Entrada.registro_numero)
            .order_by(Entrada.id.desc()))).all():
        salida.append(dupl.Huella(nombre=f"n.º {eid} · {asunto or documento or ''}"[:160], id=eid, sha256=sha or "", std=std or "",
                                  documento=documento or "", remitente=remitente or "", huella_texto=th or "",
                                  fecha=fecha or "", paginas=paginas or 0, identificadores=frozenset(claves.get(eid, ())),
                                  asunto=asunto or "", codigo=arch.texto_registro(anio, numero) if numero else f"n.º {eid}"))
    for aid, eid, sha, nombre, th, ficha in (await sesion.execute(select(
            EntradaArchivo.id, EntradaArchivo.entrada_id, EntradaArchivo.sha256, EntradaArchivo.nombre,
            EntradaArchivo.texto_huella, EntradaArchivo.ficha))).all():
        salida.append(dupl.Huella(nombre=f"anexo de n.º {eid} · {nombre}"[:160], id=eid, sha256=sha or "", huella_texto=th or "",
                                  documento=str((ficha or {}).get("documento") or ""), anexo=True))
    return salida


# Las tejas de cada recibido, entre una lectura y otra (2026-11-09): cortar un texto en tejas es lo caro de compararlo. La
# clave es el id; el valor, (hash del texto, tejas): si el texto cambió, se cortan de nuevo. Se poda a lo más reciente.
_TEJAS: dict[int, tuple[int, frozenset[int]]] = {}
_TEJAS_MAX = 2000


async def _con_texto(sesion: AsyncSession, huellas: list[dupl.Huella]) -> None:
    """Pone su texto (y sus tejas guardadas) a los recibidos de `huellas` que aún no lo tienen: solo a los que se van a
    medir por texto, los candidatos o, si la persona lo pide, los 600 más recientes."""
    falta = {h.id: h for h in huellas if h.id is not None and not h.anexo and not h.texto}
    if not falta:
        return
    for eid, texto in (await sesion.execute(select(Entrada.id, Entrada.texto).where(Entrada.id.in_(list(falta))))).all():
        h = falta[eid]
        h.texto = _solo_principal(texto or "")
        if not h.texto:
            continue
        guardado = _TEJAS.get(eid)
        if guardado is not None and guardado[0] == hash(h.texto):
            h._tejas = guardado[1]


def _guardar_tejas(huellas: list[dupl.Huella]) -> None:
    """Guarda las tejas que se cortaron al comparar (se llama en el hilo de la comparación)."""
    for h in huellas:
        if h.id is not None and not h.anexo and h.texto and h._tejas is not None:
            _TEJAS[h.id] = (hash(h.texto), h._tejas)
    if len(_TEJAS) > _TEJAS_MAX:
        for eid in sorted(_TEJAS)[: len(_TEJAS) - _TEJAS_MAX]:
            _TEJAS.pop(eid, None)


def _comparar(nuevo: dupl.Huella, otros: list[dupl.Huella], por_texto: bool = False) -> list[dict]:
    """Los parentescos y, de paso, guarda las tejas cortadas: cálculo puro, para correr fuera del bucle de la API."""
    lista = dupl.parientes(nuevo, otros, por_texto=por_texto)
    _guardar_tejas(otros)
    return lista


async def _parientes(sesion: AsyncSession, nuevo: dupl.Huella, huellas: list[dupl.Huella]) -> list[dict]:
    """Metadatos primero (2026-11-09): de lo registrado, solo los candidatos por sus metadatos traen su texto y se miden."""
    import asyncio

    candidatos = [h for h in huellas if dupl.candidato(nuevo, h)]
    if nuevo.texto:
        await _con_texto(sesion, candidatos)
    return await asyncio.to_thread(_comparar, nuevo, huellas)


def _solo_principal(texto: str) -> str:
    """El texto de un recibido trae al final el de sus anexos (para el buscador); para comparar, solo el del principal."""
    return (texto or "").split("\n\n\x1e", 1)[0]


def _huella_de(analizado: dict, lote: str = "") -> dupl.Huella:
    f = analizado.get("ficha") or {}
    return dupl.Huella(nombre=analizado.get("nombre", ""), sha256=analizado.get("token", ""), texto=analizado.get("_texto", ""),
                       std=f.get("std_numero", ""), documento=f.get("documento", ""), remitente=f.get("remitente", ""),
                       asunto=f.get("asunto", ""), fecha=f.get("fecha_documento", ""), paginas=analizado.get("paginas") or 0,
                       identificadores=idents.claves(analizado.get("identificadores") or []), lote=lote)


async def _recibir(archivo: UploadFile, tmp: Path) -> tuple[Path | None, str]:
    """Guarda lo subido en la carpeta de trabajo del lote: (ruta, motivo de rechazo)."""
    sufijo = Path(archivo.filename or "documento.pdf").suffix.lower()
    if sufijo not in formatos.EXTENSIONES:
        return None, f"Ese formato no se recibe: {formatos.DESCRIPCION}."
    ruta = tmp / f"{uuid.uuid4().hex}{sufijo}"
    tam = 0
    with ruta.open("wb") as fh:
        while trozo := await archivo.read(1024 * 1024):
            tam += len(trozo)
            if tam > formatos.MAX_BYTES:
                return None, f"Pesa más de {formatos.MAX_BYTES // (1024 * 1024)} MB."
            fh.write(trozo)
    return ruta, ""


def _poner_en_espera(ruta: Path, prep: formatos.Preparado | None = None) -> tuple[Path | None, str, str]:
    """(ruta en espera, huella, motivo de rechazo). El nombre en espera es la huella: la del ORIGINAL tal como llegó (dos
    subidas del mismo Excel son el mismo archivo aunque sus PDF de lectura difieran). Junto al PDF esperan el original
    («<huella>.orig.<ext>») y el texto fiel («<huella>.txt»), si los hay (2026-11-07)."""
    if ruta.stat().st_size > formatos.MAX_BYTES:
        return None, "", f"Pesa más de {formatos.MAX_BYTES // (1024 * 1024)} MB."
    with ruta.open("rb") as fh:
        if not svc.es_pdf(fh.read(8)):
            return None, "", "El archivo no es un PDF válido."
    original = prep.original if prep is not None else None
    sha = svc.huella(original or ruta)
    espera = svc.carpeta_por_confirmar()
    destino = espera / f"{sha}.pdf"
    shutil.copyfile(ruta, destino)
    if original is not None:
        shutil.copyfile(original, espera / f"{sha}.orig.{prep.formato}")
    if prep is not None and prep.texto:
        (espera / f"{sha}.txt").write_text(prep.texto, encoding="utf-8")
    return destino, sha, ""


def _carpeta_de_trabajo() -> Path:
    """Carpeta temporal del lote, junto a los PDF en espera (mismo disco); se borra al terminar."""
    return Path(tempfile.mkdtemp(prefix=".lote-", dir=svc.carpeta_por_confirmar()))


async def _analizar_uno(sesion: AsyncSession, nombre: str, ruta: Path, directorio, existentes, previas, hoy,
                        prep: formatos.Preparado | None = None, huellas: list[dupl.Huella] | None = None) -> dict:
    import asyncio

    from punku import registro as reg

    destino, sha, motivo = await asyncio.to_thread(_poner_en_espera, ruta, prep)
    if destino is None:
        return {"nombre": nombre, "error": motivo}
    texto = await asyncio.to_thread(svc.texto_pdf, destino)
    fiel = prep.texto if prep is not None else ""
    fd = await _ficha(sesion, nombre, texto, fiel, prep.familia if prep is not None else "pdf",
                      prep.formato if prep is not None else "pdf", directorio, previas, hoy)
    ids_hallados = idents.extraer(f"{texto}\n{fiel}")
    r = {
        "token": sha,
        "nombre": nombre,
        "bytes": destino.stat().st_size,
        "paginas": await asyncio.to_thread(contar_paginas, destino),
        "formato": prep.formato if prep is not None else "pdf",
        "familia": prep.familia if prep is not None else "pdf",
        "ficha": fd,
        "identificadores": ids_hallados,
        "copia_de_descarga": svc.nombre_limpio(nombre) != nombre,
        "_texto": texto or fiel,
        # ¿Es el que remite a los demás? (2026-11-18, `registro.puntaje_principal`): la web pone primero al de más puntos.
        "principal_puntaje": reg.puntaje_principal(nombre, texto or fiel),
    }
    # Parentesco con lo ya registrado (2026-11-07, punku/duplicados.py): solo el archivo idéntico es un duplicado.
    h = _huella_de(r)
    parientes = await _parientes(sesion, h, huellas or [])
    r["parentescos"] = parientes
    r["duplicado"] = dupl.duplicado_de(parientes)
    # ¿El anexo olvidado de un recibido ya registrado? (2026-11-14): se ofrece «Agregar a REC-…».
    if not r["duplicado"]:
        r["pertenece_a"] = dupl.pertenece_a(h, huellas or [])
    # ¿Es una norma publicada que ya está en la biblioteca Calibre? (2026-11-18, punku/normas.py): se ofrece enlazarla.
    if prep is None:
        norma, libros = await asyncio.to_thread(norma_y_biblioteca, nombre, texto, sha, r["bytes"])
        if norma:
            r["norma"], r["biblioteca"] = norma, libros
    return r


def norma_y_biblioteca(nombre: str, texto: str, sha: str, tamano: int) -> tuple[dict | None, list[dict]]:
    """La norma que ES el archivo (punku/normas.py) y los libros de la biblioteca que son ella: [{calibre_id, titulo,
    identico, por, enlazable, motivo}], sin la ruta del disco (no sale a la web). Lo que no es norma no se busca. Lee
    disco: fuera del bucle de la API."""
    from punku import normas

    n = normas.detectar(nombre, texto)
    if n is None:
        return None, []
    libros = []
    for h in puertos.norma_en_biblioteca(n.clave, sha, tamano):
        motivo = arch.por_que_no_enlazar(h.get("ruta"))
        libros.append({"calibre_id": int(h["calibre_id"]), "titulo": str(h.get("titulo") or ""), "identico": bool(h.get("identico")),
                       "por": str(h.get("por") or ""), "enlazable": not motivo, "motivo": motivo})
    return n.como_dict(), libros


async def _ficha(sesion: AsyncSession, nombre: str, texto: str, fiel: str, familia: str, formato: str,
                 directorio, previas, hoy) -> dict:
    """La ficha automática y el tipo documental propuesto. Sin texto (un original cuya copia de lectura aún se hace), sale
    del nombre del archivo: el n.º STD y lo demás los trae el prompt."""
    import asyncio

    pedidos = await svc.pedidos_automaticos(sesion)
    # Cruzar el texto con todo el Directorio también es cálculo puro: fuera del bucle de la API (2026-11-09).
    ficha = await asyncio.to_thread(
        svc.construir_ficha, nombre, f"{texto}\n{fiel}" if fiel else texto, hoy=hoy, instituciones=directorio[0],
        personas=directorio[1], siglas_propias=config.siglas, previas=previas, pedidos=pedidos,
    )
    fd = ficha.como_dict()
    # El tipo documental que proponen las señales de la tipología (2026-11-07); la persona o el prompt lo confirman.
    tipo, senal = tipologia.proponer(texto, fd.get("asunto", ""), fd.get("clase", ""), fd.get("documento", ""))
    # Una hoja de cálculo o una presentación sin un número de documento que diga otra cosa es eso: un cuadro, una lámina.
    if familia in ("hoja", "presentacion") and not fd.get("documento"):
        tipo, senal = ("hoja_calculo" if familia == "hoja" else "presentacion"), f"el formato {formato}"
    fd["tipo_documental"], fd["tipo_senal"] = tipo, senal
    # ¿Preguntar si llegó impreso? (2026-11-11): un PDF sin texto propio en la primera página, un nombre de escáner, una foto.
    from punku import remitente as rem

    fd["parece_escaneo"], fd["escaneo_motivo"] = rem.parece_escaneo(nombre, texto, "", None, formato if familia != "pdf" else "pdf")
    return fd


# --- el original se sube tal cual; su copia de lectura, aparte (2026-11-09) ------------------------------------------
# Edison: «no debe convertir a PDF, debe subir el documento original… tal como son», y eligió «subir tal cual, PDF
# aparte». Un Word, un Excel o una foto queda a la espera como llegó y vuelve al instante; la copia en PDF (para el
# visor, el cargo, unir y separar) se hace en segundo plano. Quien la necesita (la vista previa, registrar, unir,
# «Buscar parecidos por texto») la espera con `_en_espera`; si la API se reinició a medias, se vuelve a lanzar.
_COPIAS: dict[str, "asyncio.Task[str]"] = {}


def _hacer_copia(sha: str) -> str:
    """La copia de lectura de un original a la espera: deja `<sha>.txt` (el texto fiel) y, al final, `<sha>.pdf`, de modo
    que el PDF solo aparece completo. → el motivo si no se pudo ("" si se hizo)."""
    espera = svc.carpeta_por_confirmar()
    original = next((p for p in espera.glob(f"{sha}.orig.*") if p.is_file()), None)
    if original is None:
        return "El archivo ya no está a la espera (pasaron 24 h o ya se registró): vuelva a subirlo."
    ext = original.suffix.lower()
    tmp = Path(tempfile.mkdtemp(prefix=".copia-", dir=espera))
    try:
        trabajo = tmp / f"{sha}{ext}"
        shutil.copyfile(original, trabajo)
        pdf, texto = formatos.copia_de_lectura(trabajo, ext, tmp)
        if texto:
            (espera / f"{sha}.txt").write_text(texto, encoding="utf-8")
        shutil.move(str(pdf), espera / f"{sha}.pdf")
        return ""
    except formatos.ErrorFormato as e:
        return str(e)
    except Exception:  # noqa: BLE001 — lo que falle se dice a quien espere la copia; la API sigue
        log.exception("Mesa de Partes: no se pudo hacer la copia de lectura de %s", sha[:12])
        return "No se pudo hacer la copia de lectura del archivo."
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _lanzar_copia(sha: str) -> None:
    """Hace la copia de lectura en segundo plano, una sola vez por archivo."""
    import asyncio

    t = _COPIAS.get(sha)
    if svc.ruta_por_confirmar(sha) is not None:
        return
    # La que corre no se repite; la que falló tampoco (su motivo se dice a quien espere). Una que terminó bien y ya no
    # está (se registró) o una cancelada, sí.
    if t is not None and (not t.done() or (not t.cancelled() and t.result())):
        return
    if len(_COPIAS) > 200:
        for k in [k for k, v in _COPIAS.items() if v.done()]:
            _COPIAS.pop(k, None)
    _COPIAS[sha] = asyncio.create_task(asyncio.to_thread(_hacer_copia, sha))


async def _en_espera(token: str) -> tuple[Path | None, str]:
    """(el PDF a la espera, el motivo si no lo hay). Si es el de un original cuya copia aún se hace, la espera."""
    import asyncio

    ruta = svc.ruta_por_confirmar(token)
    if ruta is not None or not svc.extras_por_confirmar(token)[0]:
        return ruta, "" if ruta is not None else "Ya no está a la espera (pasaron 24 h o ya se registró): vuelva a subirlo."
    _lanzar_copia(token)
    t = _COPIAS.get(token)
    # `shield`: si quien espera se va (cerró la pestaña), la copia sigue para el próximo.
    motivo = await asyncio.shield(t) if t is not None else ""
    ruta = svc.ruta_por_confirmar(token)
    return ruta, motivo or ("" if ruta is not None else "No se pudo hacer la copia de lectura del archivo.")


async def _analizar_original(sesion: AsyncSession, nombre: str, trabajo: Path, ext: str, familia: str, directorio,
                             previas, hoy, huellas: list[dupl.Huella]) -> dict:
    """Lo que no es PDF: el original queda a la espera tal cual y vuelve al instante, con la ficha de su nombre; su copia
    de lectura sigue en segundo plano (`_lanzar_copia`)."""
    import asyncio

    sha = await asyncio.to_thread(svc.huella, trabajo)
    espera = svc.carpeta_por_confirmar()
    await asyncio.to_thread(shutil.copyfile, trabajo, espera / f"{sha}.orig{ext}")
    _lanzar_copia(sha)
    fd = await _ficha(sesion, nombre, "", "", familia, ext.lstrip("."), directorio, previas, hoy)
    r = {
        "token": sha,
        "nombre": nombre,
        "bytes": trabajo.stat().st_size,
        "paginas": 0,
        "formato": ext.lstrip("."),
        "familia": familia,
        "ficha": fd,
        "identificadores": [],
        "copia_de_descarga": svc.nombre_limpio(nombre) != nombre,
        "_texto": "",
    }
    parientes = await _parientes(sesion, _huella_de(r), huellas or [])
    r["parentescos"] = parientes
    r["duplicado"] = dupl.duplicado_de(parientes)
    return r


async def _contexto(sesion: AsyncSession) -> tuple:
    directorio = await _directorio(sesion)
    existentes = await _existentes(sesion)
    previas = [(a, c) for a, c in (await sesion.execute(
        select(Entrada.asunto, Entrada.campana).where(Entrada.campana != ""))).all()]
    return directorio, existentes, previas, svc.hoy_lima()


async def _analizar_lote(sesion: AsyncSession, archivos: list[UploadFile]) -> list[dict]:
    import asyncio

    directorio, existentes, previas, hoy = await _contexto(sesion)
    huellas = await _huellas(sesion)
    salida = []
    lote = uuid.uuid4().hex[:8]
    del_lote: list[dupl.Huella] = []
    tmp = _carpeta_de_trabajo()
    try:
        for archivo in archivos[:60]:
            nombre = Path(archivo.filename or "documento.pdf").name
            ruta, motivo = await _recibir(archivo, tmp)
            ext, familia = "", ""
            if ruta is not None:
                try:
                    ext, familia = await asyncio.to_thread(formatos.reconocer, ruta, nombre)
                except formatos.ErrorFormato as e:
                    ruta, motivo = None, str(e)
            if ruta is None:
                salida.append({"nombre": nombre, "error": motivo})
                continue
            # Un Word, un Excel o una foto se sube tal cual, con el nombre que trajo (el n.º STD se lee igual); su copia de
            # lectura se hace aparte (2026-11-09).
            if familia == "pdf":
                r = await _analizar_uno(sesion, nombre, ruta, directorio, existentes, previas, hoy, None, huellas)
            else:
                trabajo = await asyncio.to_thread(formatos.con_su_extension, ruta, ext)
                r = await _analizar_original(sesion, nombre, trabajo, ext, familia, directorio, previas, hoy, huellas)
            if r.get("token"):
                # Dentro del lote, el mismo registro STD es el MISMO ENVÍO, no un duplicado (2026-11-07, la causa de que cinco
                # archivos de una respuesta salieran «repetidos»): solo el archivo idéntico se repite.
                h = _huella_de(r, lote)
                propios = await asyncio.to_thread(dupl.parientes, h, del_lote)
                if propios:
                    r["parentescos"] = sorted(propios + r["parentescos"], key=lambda p: dupl.GRADOS.index(p["grado"]))[:5]
                    if not r.get("duplicado") and propios[0]["bloquea"]:
                        r["duplicado"] = {"id": None, "motivo": f"el mismo archivo que «{propios[0]['nombre']}», en este mismo lote"}
                del_lote.append(h)
            r.pop("_texto", None)
            salida.append(r)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return salida


@router.post("/analizar")
async def analizar(
    archivos: list[UploadFile] = File(...),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> list[dict]:
    """Uno o varios archivos (PDF, Word o imágenes: estos se pasan a PDF): cada uno queda
    a la espera (24 h) y vuelve con su ficha automática y, si ya estaba registrado, el
    aviso de duplicado. Nada se registra aún. Dos archivos iguales en el mismo lote
    también se avisan."""
    _puede_escribir(usuario)
    return await _analizar_lote(sesion, archivos)


class Parecidos(BaseModel):
    token: str = Field(min_length=8, max_length=80)


@router.post("/parecidos")
async def parecidos(
    datos: Parecidos,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """«Buscar parecidos por texto» (2026-11-09): lo que espera a registrarse, medido por su texto con los 600 recibidos
    más recientes, tengan o no metadatos en común. Es lo opcional: por defecto se compara por metadatos."""
    import asyncio

    _puede_escribir(usuario)
    ruta, motivo = await _en_espera(datos.token)
    if ruta is None:
        raise HTTPException(409, motivo)
    texto = await asyncio.to_thread(svc.texto_pdf, ruta)
    fiel = ruta.with_suffix(".txt")
    if fiel.is_file():
        texto = f"{texto}\n{fiel.read_text(encoding='utf-8', errors='replace')}"
    if not texto.strip():
        return {"parentescos": [], "sin_texto": True}
    recientes = [h for h in await _huellas(sesion) if not h.anexo][:600]
    await _con_texto(sesion, recientes)
    nuevo = dupl.Huella(nombre=ruta.name, sha256=datos.token, texto=texto)
    lista = await asyncio.to_thread(_comparar, nuevo, recientes, True)
    return {"parentescos": [p for p in lista if p["grado"] in ("identico", "mismo_contenido", "version")], "sin_texto": False}


class Unir(BaseModel):
    tokens: list[str] = Field(min_length=2, max_length=60)
    nombre: str = ""


@router.post("/unir")
async def unir(
    datos: Unir,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Varios PDF ya analizados que son partes de UN envío (la citación, su agenda y los
    proyectos) → un solo PDF, en el orden dado, con su ficha. Las partes siguen a la espera
    (se limpian solas a las 24 h)."""
    import asyncio

    _puede_escribir(usuario)
    esperadas = [await _en_espera(t) for t in datos.tokens]
    rutas = [r for r, _ in esperadas]
    if any(r is None for r in rutas):
        raise HTTPException(409, next(m for r, m in esperadas if r is None))
    directorio, existentes, previas, hoy = await _contexto(sesion)
    tmp = _carpeta_de_trabajo()
    try:
        try:
            unido = await asyncio.to_thread(svc.unir_pdfs, rutas, tmp / "unido.pdf")
        except svc.ErrorConversion as e:
            raise HTTPException(422, str(e)) from None
        nombre = Path(datos.nombre or f"{datos.tokens[0][:12]}.pdf").name
        r = await _analizar_uno(sesion, nombre, unido, directorio, existentes, previas, hoy, None, await _huellas(sesion))
        r.pop("_texto", None)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.get("error"):
        raise HTTPException(422, r["error"])
    return {**r, "partes": len(rutas)}


class Resumen(BaseModel):
    texto: str = Field(min_length=1, max_length=60000)
    actual: dict = {}          # la ficha como está en pantalla (para la tabla de diferencias)
    excluir_id: int | None = None   # la entrada abierta: no es duplicado de sí misma
    # Los nombres de los demás archivos del envío, en orden (2026-10-31): el servidor les reparte las descripciones.
    anexos: list[str] = Field(default_factory=list, max_length=30)
    # El nombre del que hoy es el principal (2026-10-31): si el prompt dice que el principal es otro, se propone cambiarlo.
    nombre: str = Field("", max_length=300)
    # Todos los archivos del envío, en orden (2026-11-03): con varios documentos (esquema v8), a cuál pertenece cada uno.
    envio: list[str] = Field(default_factory=list, max_length=60)
    # El archivo al que se aplica (2026-11-14): para no proponer que pertenece a sí mismo ni a su propio duplicado.
    token: str = Field("", max_length=64)
    # Aplicarlo aunque parezca de OTRO documento (2026-11-17, `registro.coherencia`): solo quien lo pide a sabiendas.
    forzar: bool = False
    # Los archivos a la espera de los anexos, en el orden de `anexos` (2026-11-18): si el resultado no se lee en el principal
    # sino en uno de ellos, ese pasa a ser el principal en vez de rechazar el pegado.
    tokens_anexos: list[str] = Field(default_factory=list, max_length=30)


def _evento_de(ag: dict) -> dict | None:
    """El bloque `agenda` del pegado → el evento que se propone a la Agenda (la forma de
    `POST /api/agenda/eventos`)."""
    if not ag or not ag.get("inicio") or not ag.get("titulo"):
        return None
    inicio = ag["inicio"]
    todo_el_dia = bool(ag.get("todo_el_dia")) or "T" not in inicio
    descripcion = [ag.get("descripcion", "")] if ag.get("descripcion") else []
    for k, rotulo in (("convoca", "Convoca"), ("confirmacion", "Confirmación"), ("accion_previa", "Acción previa"), ("prioridad", "Prioridad")):
        if ag.get(k):
            descripcion.append(f"{rotulo}: {ag[k]}")
    return {
        "titulo": ag["titulo"][:300], "tipo": ag.get("tipo") or "externa",
        "inicio": inicio if "T" in inicio else f"{inicio}T00:00:00",
        "fin": ag.get("fin") if ag.get("fin") and "T" in ag.get("fin", "") else None,
        "todo_el_dia": todo_el_dia, "lugar": (ag.get("lugar") or "")[:300],
        "modalidad": ag.get("modalidad") or "presencial", "enlace": ag.get("enlace") or "",
        "descripcion": "\n".join(descripcion), "participa": ag.get("participa") or [],
        "recordatorio_minutos": ag.get("recordatorio"),
    }


class PegadoDeAnexo(BaseModel):
    """El resultado del prompt corrido sobre UN archivo del envío (2026-12-07)."""
    texto: str = Field(min_length=1, max_length=60000)
    # Cómo se llama el archivo que se está mirando: solo para el aviso de que el resultado parece de otro.
    nombre: str = Field("", max_length=300)


@router.post("/pegar/anexo")
async def pegar_anexo(datos: PegadoDeAnexo, usuario: Usuario = Depends(usuario_actual)) -> dict:
    """El resultado del prompt leído como la ficha de UN SOLO archivo del envío (2026-12-07, Edison: «una opción de pegar
    prompt, un solo botón que abra una ventana para pegar resultado de prompt, pero para documentos específicos… así
    pueda actualizar datos faltantes uno por uno, cuando son demasiado extensos y no fueron leídos por completo»).

    Cuando un envío trae un oficio y tres informes de cien páginas, una sola corrida del prompt sobre todo el conjunto
    deja huecos en los anexos. Entonces se corre el MISMO prompt sobre ese anexo solo y se pega aquí: el bloque describe
    ese documento, y de él sale su ficha de archivo. No escribe nada ni toca el envío: devuelve la ficha para que la
    pantalla la ponga en el archivo que se está mirando, y la persona revisa antes de registrar.

    → {ficha, documento, avisos}. 422 si el texto no es el formato."""
    _puede_escribir(usuario)
    pegado = puertos.pegado()
    le = pegado.interpretar(datos.texto, ("documento-recibido",))
    if not le.valido:
        raise HTTPException(422, {"codigo": "pegado_invalido", "errores": le.errores, "avisos": le.avisos,
                                  "formatos": [f for f in pegado.formatos() if f["tipo"] == "documento-recibido"]})
    val = le.valores
    ficha = svc.ficha_de_documento(val)
    avisos = list(le.avisos)
    # El resultado de OTRO archivo no se rechaza —puede que el prompt llame distinto al adjunto—, pero se dice, que es lo
    # que deja decidir a quien mira el PDF al lado.
    nombres = [str(x or "") for x in [val.get("principal"), *(val.get("archivos") or [])] if str(x or "").strip()]
    if datos.nombre.strip() and nombres and not svc.parecen_el_mismo_archivo(datos.nombre, nombres):
        avisos.append(f"El resultado nombra «{nombres[0]}» y usted está mirando «{datos.nombre}»: revise que sea el mismo documento.")
    if not ficha:
        avisos.append("El resultado no trae ningún dato de la ficha de este documento.")
    return {"ficha": ficha, "documento": str(val.get("documento") or ""), "avisos": avisos}


@router.post("/pegar")
async def pegar(
    datos: Resumen,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """El resultado del prompt de recepción pegado (bloque `documento-recibido` o, de
    transición, el mensaje 📌/🗓️ con rótulos) → vista previa: los campos de la ficha, la
    tabla de diferencias con lo que hay en pantalla y las propuestas (remitente del
    directorio, duplicado por n.º STD, documento propio que cita, evento para la Agenda).
    No escribe nada: la ficha se guarda con `POST /api/entradas` o `PUT /{eid}`.

    Varios documentos en un envío (esquema v8, 2026-11-03): el bloque es el primero y `documentos` trae los otros; cada
    uno se lee con los mismos cruces y vuelve en `documentos` con sus campos, y `propuestas.reparto` dice qué archivos del
    envío (`envio`, por su posición) son de cada documento, el primero de cada lista el suyo."""
    _puede_escribir(usuario)
    from punku import registro as reg

    # El texto del documento al que se aplica (el archivo a la espera o el recibido que se corrige), una sola vez.
    texto_doc = await _texto_para_comprobar(datos.token, datos.excluir_id, sesion)
    r = await _leer_recibido(datos, sesion, texto_doc)
    val = r.pop("_valores")
    # ¿El resultado es de ESTE documento? (2026-11-17, REC-2026-00224: se pegó el de otro documento y salió con otro
    # remitente, otro asunto y otro departamento). Si nada de lo que lo identifica se lee en el PDF, no se aplica.
    co = reg.coherencia(val, texto_doc)
    # Un envío de varios archivos (2026-11-18, Edison: la matriz de aportes llegó primero y quedó de principal; el resultado,
    # del oficio que la remite, se rechazó como «de otro documento»): el resultado se busca en TODOS los archivos del envío.
    # Si se lee en un anexo, ese pasa a ser el principal (la web ya sabe intercambiarlos por `principal_indice`), y el
    # remitente y la firma se comprueban contra su texto. Solo se rechaza si no se lee en ninguno. Un principal sin texto
    # legible (un escaneo) no se busca en los demás: un anexo que cite el mismo oficio pasaría adelante sin serlo.
    if not datos.forzar and datos.tokens_anexos and co["legible"] and not reg.coincide(co):
        textos = [await _texto_para_comprobar(t, None, sesion) if t else "" for t in datos.tokens_anexos[: len(datos.anexos)]]
        k = reg.archivo_del_resultado(val, textos)
        if k is not None:
            texto_doc = textos[k]
            r = await _leer_recibido(datos, sesion, texto_doc, principal_forzado=k + 1)
            val = r.pop("_valores")
            co = reg.coherencia(val, texto_doc)
    if co["ajeno"] and not datos.forzar:
        quien = reg.firmante(texto_doc, _destinatarios_del_bloque(val), config.siglas)
        firma = f", que firma {quien['nombre']}" if quien.get("fuente") in ("firma_digital", "pie_de_firma") else ""
        raise HTTPException(422, {"codigo": "pegado_ajeno", "coherencia": co, "errores": [
            f"Este resultado es de otro documento: habla de «{' '.join(str(val.get('asunto') or '').split())[:110]}»"
            f"{', de ' + str(val['remitente']) if val.get('remitente') else ''}, y ni ese asunto, ni el número, ni el remitente "
            f"se leen en este PDF{firma}. Copie el prompt otra vez y péguelo en un chat NUEVO junto con este archivo."]})
    otros = [x for x in (val.get("documentos") or []) if isinstance(x, dict)]
    crudos = [x for x in (r.pop("_crudo").get("documentos") or []) if isinstance(x, dict)]
    if otros:
        r["documentos"] = []
        for i, crudo in enumerate(crudos):
            sub = Resumen(texto=svc.texto_de_documento(crudo), excluir_id=datos.excluir_id)
            try:
                # Sin texto que comprobar: el del archivo es el del primer documento, no el de los otros.
                d = await _leer_recibido(sub, sesion, "")
                d.pop("_valores"), d.pop("_crudo")
            except HTTPException as e:
                d = {"error": (e.detail or {}).get("errores", [str(e.detail)])[0] if isinstance(e.detail, dict) else str(e.detail)}
            r["documentos"].append({**d, "archivos": [str(x) for x in (crudo.get("archivos") or [])]})
    # Los códigos íntegros (2026-11-14, REC-2026-00203: cinco informes con «Informe N° 001-2026-PARA»): si dos documentos del
    # envío traen el mismo, se avisa para revisarlo contra el papel antes de registrar.
    codigos = [str(val.get("documento") or ""), *[str(c.get("documento") or "") for c in crudos],
               *[str(f.get("documento") or "") for f in (val.get("fichas_anexos") or []) if isinstance(f, dict)]]
    repetidos = reg.codigos_repetidos(codigos)
    if repetidos:
        r["propuestas"]["codigos_repetidos"] = repetidos
        r["lectura"]["avisos"] = [*r["lectura"].get("avisos", []),
                                  f"Dos documentos del envío traen el mismo código ({'; '.join(repetidos[:3])}): revise contra el papel que cada uno lleve el suyo completo."]
    if datos.envio and (otros or val.get("archivos")):
        r["propuestas"]["reparto"] = svc.reparto_de_documentos(
            [[str(x) for x in (val.get("archivos") or [])], *[[str(x) for x in (c.get("archivos") or [])] for c in crudos]], datos.envio)
    return r


def _destinatarios_del_bloque(val: dict) -> list[str]:
    """A quién va el documento según el bloque (`dirigido_a` y las personas con papel de destinatario): su firma, si el PDF
    trae adjunto el oficio propio de la entidad, no es la del remitente (puro)."""
    personas = [str(p.get("nombre") or "") for p in (val.get("personas") or []) if isinstance(p, dict) and p.get("rol") == "destinatario"]
    return [x for x in (str(val.get("dirigido_a") or ""), *personas) if x.strip()]


async def _leer_recibido(datos: Resumen, sesion: AsyncSession, texto_doc: str | None = None,
                         principal_forzado: int | None = None) -> dict:
    """Un bloque `documento-recibido` leído con sus cruces → la respuesta de `/pegar` (más `_valores` y `_crudo`, para
    quien la llama). 422 si no es el formato. `texto_doc`, el texto del documento contra el que se comprueba el remitente
    (None: se busca; "": no se comprueba). `principal_forzado`: la posición del principal entre [nombre, *anexos] cuando el
    resultado se leyó en ese archivo (manda sobre lo que el bloque diga en `principal`)."""
    pegado = puertos.pegado()   # «pegado.v1» (Punku P1a)
    respuesta_lectura = pegado.respuesta
    le = pegado.interpretar(datos.texto, ("documento-recibido",))
    if not le.valido:
        raise HTTPException(422, {"codigo": "pegado_invalido", "errores": le.errores, "avisos": le.avisos,
                                  "formatos": [f for f in pegado.formatos() if f["tipo"] == "documento-recibido"]})
    val = le.valores
    propuestas: dict = {}
    dudosos: set[str] = set()
    # UN ENVÍO ES UN RECIBIDO (2026-12-03, svc.documentos_a_anexos): los `documentos` que el prompt lista pero que son
    # otros documentos del mismo envío (el mismo trámite del STD, o uno dentro del archivo de otro) pasan a
    # `fichas_anexos` y se avisa. Así no se parte en dos lo que la secretaria subió como un solo conjunto.
    avisos_envio = svc.documentos_a_anexos(val, datos.envio or [datos.nombre, *datos.anexos], le.crudo)
    # La categoría con poca confianza, o sin reconocer, se CONFIRMA (2026-10-18): la tabla ofrece las
    # opciones (la propuesta y sus alternativas) y la ficha queda «por revisar» hasta que alguien decida.
    alternativas = [a for a in (val.get("categoria_alternativas") or []) if isinstance(a, str)]
    alternativas = [x for x in (pegado.opcion(a, le.esquema.campos["categoria"]) for a in alternativas) if x]
    confianza = val.get("categoria_confianza") or ("baja" if "categoria" in le.dudas else "alta")
    if val.get("categoria") and (confianza == "baja" or alternativas):
        opciones = [val["categoria"]] + [a for a in alternativas if a != val["categoria"]]
        if confianza == "baja":
            opciones = opciones + [c for c in svc.CATEGORIAS if c not in opciones]
            le.dudas["categoria"] = {"valor": val["categoria"], "opciones": opciones}
            dudosos.add("categoria")
        propuestas["categoria_opciones"] = opciones
    propuestas["requiere_revision"] = confianza == "baja" or "categoria" in le.dudas or not val.get("categoria")
    # El nombre del archivo nunca es el asunto (2026-11-10): si el prompt repitió un nombre de máquina («Scan…», «IMG_…»)
    # no se aplica; sin asunto, la ficha queda «por revisar».
    if svc.asunto_es_nombre(str(val.get("asunto") or ""), datos.nombre, "pegado"):
        val.pop("asunto", None)
    if not str(val.get("asunto") or "").strip():
        propuestas["requiere_revision"] = propuestas["sin_asunto"] = True
    # La respuesta a un pedido de información de la entidad (esquema v4, 2026-10-27): con poca confianza se confirma,
    # como la categoría.
    if val.get("respuesta_pedido") and (val.get("respuesta_pedido_confianza") or "alta") == "baja":
        opciones = [val["respuesta_pedido"]] + [x for x in (*svc.PEDIDOS, "no_es_respuesta") if x != val["respuesta_pedido"]]
        le.dudas["respuesta_pedido"] = {"valor": val["respuesta_pedido"], "opciones": opciones}
        dudosos.add("respuesta_pedido")
        propuestas["requiere_revision"] = True
    # Remitente e institución contra el directorio (lo mismo que hace la ficha automática).
    if val.get("remitente") or val.get("remitente_institucion"):
        insts, personas = await _directorio(sesion)
        texto_cruce = "\n".join(x for x in (val.get("remitente_institucion", ""), val.get("remitente", ""), val.get("remitente_cargo", "")) if x)
        c = svc.cruzar_remitente(texto_cruce, insts, personas, config.siglas)
        propuestas["remitente_persona_id"] = c.persona_id
        propuestas["remitente_institucion_id"] = c.institucion_id
        if c.institucion_id is None and c.candidatas:
            # Homónimos de entidades distintas («Dirección Ejecutiva»): no se adivina, se elige entre ellos con su ruta.
            propuestas["instituciones_candidatas"] = [{"id": i, "nombre": svc.ruta_institucion(i, insts)} for i in c.candidatas[:8]]
            dudosos.add("remitente_institucion_id")
            propuestas["requiere_revision"] = True
        elif c.institucion_id is None and val.get("remitente_institucion"):
            n = svc.normalizar(val["remitente_institucion"])
            candidatas = [{"id": x[0], "nombre": x[1]} for x in insts
                          if svc.similitud(n, x[1]) >= 0.5 or (x[2] and svc.normalizar(x[2]) == n)][:5]
            if candidatas:
                propuestas["instituciones_candidatas"] = candidatas
                dudosos.add("remitente_institucion_id")
    # Duplicado por n.º STD (la misma comprobación de /analizar).
    if val.get("std_numero"):
        std = "".join(ch for ch in val["std_numero"] if ch.isdigit())
        if std:
            q = select(Entrada.id, Entrada.asunto, Entrada.estado).where(Entrada.std_numero == std)
            if datos.excluir_id:
                q = q.where(Entrada.id != datos.excluir_id)
            otra = (await sesion.execute(q)).first()
            if otra:
                # El mismo registro del STD es el MISMO TRÁMITE, no el mismo documento (2026-11-07, punku/duplicados.py): se
                # informa («del mismo envío») y ya no se pide confirmar el número.
                propuestas["duplicado"] = {"id": otra[0], "asunto": otra[1], "estado": otra[2], "std_numero": std, "mismo_envio": True}
    # El documento propio al que responde (2026-10-28, esquema v5): lo que la IA leyó (serie, número, año, expediente o
    # registro del STD) o, si no, la Referencia. La cita segura queda como «responde a»; la dudosa, por confirmar.
    cita_ia = None
    if val.get("responde_a_serie") and str(val.get("responde_a_numero") or "").strip():
        serie = str(val["responde_a_serie"]).strip()
        numero, anio = svc.numero_y_anio_citados(val["responde_a_numero"], val.get("responde_a_anio") or "")
        if numero:
            cita_ia = {"serie": svc.SERIES_PROPIAS.get(svc.normalizar(serie), serie.upper()), "numero": numero,
                       "anio": anio}
    texto_cita = "\n".join(str(val.get(k) or "") for k in ("responde_a_documento", "referencia"))
    prop = await proponer_responde_a(str(val.get("referencia") or ""), cita=cita_ia, texto_cita=texto_cita,
                                     expediente=str(val.get("responde_a_expediente") or val.get("expediente") or ""),
                                     std=str(val.get("responde_a_std") or ""))
    if prop:
        propuestas["responde_a" if prop["segura"] else "responde_a_propuesto"] = prop["doc"]
        propuestas["responde_a_motivo"] = prop["motivo"]
        if val.get("expediente") and not prop["segura"]:
            propuestas["expediente_doc"] = prop["doc"]
    # La reunión o actividad a la que da seguimiento → el evento parecido de la Agenda.
    if val.get("reunion"):
        propuestas["reunion_existente"] = await _reunion_parecida(sesion, str(val["reunion"]))
    # La actividad que convoca → evento de la Agenda (nuevo o el que ya está).
    ev = _evento_de(val.get("agenda") or {})
    if ev:
        propuestas["evento"] = ev
        agenda = opcional("agenda.v1")
        propuestas["evento_existente"] = await agenda.parecido(ev["titulo"], ev["inicio"], ev["todo_el_dia"]) if agenda else None
        # Lo que el documento CAMBIA en la agenda (2026-11-11, Edison: «no duplicar sino actualizar nada más si ya
        # existe, sea una agenda que se repite»): Tareas y Agenda dice si es una actividad que ya está (la ocurrencia de
        # esa fecha, si se repite), qué le cambia o si hay que elegir entre dos; se aplica al registrar.
        if agenda is not None and "cambio_propuesto" in dir(agenda):
            # Si contesta con seguridad un oficio nuestro, la Agenda lo sabe (2026-12-11, registro.actividad_de_respuesta):
            # la reunión que ese oficio pidió es la que se confirma, no otra nueva por confirmar.
            from punku import registro as reg_agenda

            nuestro = prop["doc"] if prop and prop["segura"] else None
            _con_cambio_de_agenda(propuestas, await agenda.cambio_propuesto(reg_agenda.actividad_de_respuesta(val["agenda"], val, nuestro)))
    r = respuesta_lectura(le, datos.actual, dudosos=dudosos)
    if avisos_envio:
        r["lectura"]["avisos"] = [*r["lectura"].get("avisos", []), *avisos_envio]
        propuestas["un_solo_envio"] = avisos_envio
    # A quién va dirigido (2026-11-14): 80 destinatarios o más es una distribución masiva aunque el prompt no lo diga.
    from punku import registro as reg

    dirigido = reg.dirigido_de(str(r["campos"].get("dirigido") or ""), val.get("destinatarios_total"))
    if dirigido:
        r["campos"]["dirigido"] = dirigido
    propuestas["ingreso"] = reg.ingreso(val, r["campos"])
    # ¿El remitente se lee en el documento? (2026-11-15, el Oficio N° 1153-2026-D-FCSYH: la IA puso a quien mandó el correo
    # «por encargo de la Sra. Decana», no a quien firma). El texto, del archivo a la espera o del recibido que se corrige.
    # ¿Y es quien FIRMA? (2026-11-17, REC-2026-00224: Edison, «el remitente es quien firma el documento»): estar en el texto
    # no basta (el destinatario también está); si la firma digital o su pie dicen otro nombre, se avisa y se ofrece ese.
    nombre_rem = str(r["campos"].get("remitente") or "").strip()
    if nombre_rem:
        if texto_doc is None:
            texto_doc = await _texto_para_comprobar(datos.token, datos.excluir_id, sesion)
        esta = reg.remitente_en_texto(nombre_rem, texto_doc)
        quien = reg.firmante(texto_doc, _destinatarios_del_bloque(val), config.siglas) if texto_doc else {}
        segura = quien.get("fuente") in ("firma_digital", "pie_de_firma")
        motivo = ""
        if segura and not reg.mismo_nombre(nombre_rem, quien["nombre"]):
            esta, motivo = False, "no_firma"
        elif esta is False:
            motivo = "no_aparece"
        if esta is not None:
            propuestas["remitente_en_documento"] = {
                "nombre": nombre_rem, "esta": esta, "motivo": motivo,
                # Quien firma (la firma digital, su pie o la regla del final), para ofrecerlo si no es el mismo.
                "firma": "" if esta else quien.get("nombre", ""), "firma_cargo": "" if esta else quien.get("cargo", ""),
                "firma_fuente": "" if esta else quien.get("fuente", "")}
            # En la ficha ya registrada, pegar guarda de una vez: el aviso va con lo guardado.
            if not esta and datos.excluir_id:
                otro = f" Firma {quien['nombre']}{', ' + quien['cargo'] if quien.get('cargo') else ''}: corríjalo en la ficha." if quien.get("nombre") else ""
                r["lectura"]["avisos"] = [*r["lectura"].get("avisos", []),
                                          f"«{nombre_rem}» {'no es quien firma el documento' if motivo == 'no_firma' else 'no aparece en el documento'}: el remitente es quien firma.{otro}"]
    for k in ("remitente_persona_id", "remitente_institucion_id"):
        if k in propuestas and propuestas[k] is not None:
            r["campos"][k] = propuestas[k]
    if propuestas.get("responde_a"):
        r["campos"]["responde_a_documento_id"] = propuestas["responde_a"]["id"]
    elif propuestas.get("responde_a_propuesto"):
        r["campos"]["responde_a_propuesto"] = propuestas["responde_a_propuesto"]["id"]
    if propuestas.get("responde_a_motivo"):
        r["campos"]["responde_a_motivo"] = propuestas["responde_a_motivo"]
    r["campos"]["requiere_revision"] = bool(propuestas.get("requiere_revision"))
    if r["campos"].get("pedido") == "no_es_respuesta":
        r["campos"]["pedido"] = ""
    # Con varios archivos (esquemas v6 y v7, 2026-10-31): cuál es el principal y la lista de anexos «nombre: qué
    # contiene», para describir cada uno. `principal_indice` es la posición del principal entre [nombre, *anexos];
    # las descripciones van en el orden de los que quedan como anexos.
    nombres = [datos.nombre, *datos.anexos] if datos.anexos else []
    indice = svc.indice_principal(str(val.get("principal") or ""), nombres) if nombres and val.get("principal") else None
    if nombres and principal_forzado is not None and 0 <= principal_forzado < len(nombres):
        indice = principal_forzado
    if indice is not None:
        propuestas["principal_indice"] = indice
        propuestas["principal"] = nombres[indice]
    if val.get("anexos"):
        propuestas["anexos"] = [str(x) for x in val["anexos"] if str(x or "").strip()]
        if datos.anexos:
            quedan = [n for i, n in enumerate(nombres) if i != (indice or 0)]
            propuestas["anexos_descripciones"] = svc.descripciones_de_anexos(propuestas["anexos"], quedan)
    # El laboratorio documental (esquema v9, 2026-11-07): los códigos (los que trae y los que la regla lee del texto), lo
    # demás de la ficha, la ficha de cada anexo y los casos que existen con esos códigos o que se propone crear.
    lista = idents.del_pegado(val.get("identificadores") or [])
    # La extracción estructurada (esquema 12, 2026-11-14; punku/extraccion.py): sus CUI y sus normas son también códigos.
    from punku import extraccion as extr

    extraccion = extr.del_pegado(val)
    ya = {(i["tipo"], i["valor"]) for i in lista}
    lista += [i for i in extr.identificadores(extraccion) if (i["tipo"], i["valor"]) not in ya]
    propuestas["identificadores"] = [{**i, "origen": "pegado"} for i in lista]
    # Duplicados por los METADATOS que leyó el prompt (2026-11-09, Edison): el número del documento, el remitente, la
    # fecha y los códigos, contra lo registrado; sin medir textos. El mismo STD ya se avisa arriba como «del mismo envío».
    nuevo = dupl.Huella(documento=str(val.get("documento") or ""), remitente=str(val.get("remitente") or ""),
                        fecha=str(val.get("fecha_documento") or ""), identificadores=idents.claves(lista))
    if nuevo.documento or nuevo.identificadores:
        registrados = [h for h in await _huellas(sesion) if h.id != datos.excluir_id]
        hallados = [p for p in dupl.parientes(nuevo, registrados) if p["grado"] != "mismo_envio"]
        if hallados:
            propuestas["parentescos"] = hallados[:3]
    # ¿Es el anexo olvidado de un recibido ya registrado? (2026-11-14): lo que dice el prompt (`anexo_de`), el mismo STD o el
    # mismo remitente y asunto; se ofrece «Agregar a REC-…» y la persona decide.
    huella_propia = dupl.Huella(sha256=datos.token, documento="" if val.get("anexo_de") else str(val.get("documento") or ""),
                                remitente=str(val.get("remitente") or ""), asunto=str(val.get("asunto") or ""),
                                std="".join(ch for ch in str(val.get("std_numero") or "") if ch.isdigit()))
    if val.get("anexo_de") or huella_propia.std or not huella_propia.documento:
        todos = [h for h in await _huellas(sesion) if h.id != datos.excluir_id]
        perteneciente = dupl.pertenece_a(huella_propia, todos, str(val.get("anexo_de") or ""))
        if perteneciente:
            propuestas["pertenece_a"] = perteneciente
    extra = {k: val[k] for k in ("relaciones", "personas", "compromisos", "pedidos_al_despacho", "actividad_representacion",
                                 "observaciones", "dirigido_a", "accion_requerida", "norma", "prioridad", "relacion")
             if val.get(k) not in (None, "", [], {})}
    # Quién envía y la pista del papel (esquema 10, 2026-11-11; con el 9 se leen de lo que vino tal cual): a lo demás de la
    # ficha; la pista solo sugiere preguntar «¿se recibió impreso?», nunca decide el tema.
    from punku import remitente as rem

    extra.update(rem.del_pegado(val, le.crudo))
    # El canal, el destino, la naturaleza, el tipo de respuesta y la delegación (esquema 14, 2026-11-14; punku/registro.py).
    from punku import registro as reg

    extra.update(reg.del_pegado(val))
    # El tipo de caso que propone el registro (esquema 13, 2026-11-14): una clave de la tipología; la regla lo pesa con la
    # materia y las señales (`casos.proponer_casos`) y la persona decide en la sección «Casos» del recibido.
    tipo_caso = str(val.get("tipo_caso") or "").strip().lower()
    if tipo_caso in tipologia.casos() and tipo_caso != "general":
        extra["tipo_caso"] = tipo_caso
        propuestas["tipo_caso"] = {"tipo": tipo_caso, "etiqueta": tipologia.casos()[tipo_caso].get("etiqueta", tipo_caso)}
    if extraccion:
        extra["extraccion"] = extraccion
        propuestas["extraccion"] = {k: len(v) for k, v in extraccion.items() if v}
    # Lo que pide para la Ley de Presupuesto (esquema 11, 2026-11-12; punku/presupuesto.py): el bloque, validado; con un
    # esquema anterior no viene y la regla lo reconoce al registrar.
    from punku import presupuesto as pres

    pedido_presupuesto = pres.del_pegado(val)
    if pedido_presupuesto:
        extra["pedido_presupuesto"] = pedido_presupuesto
        propuestas["presupuesto"] = {"anio": pedido_presupuesto.get("anio_fiscal"), "articulos": len(pedido_presupuesto["articulos"]),
                                     "etiqueta": pres.etiqueta(pedido_presupuesto.get("anio_fiscal") or "")}
    if extra.get("indicio_impreso") is True:
        propuestas["preguntar_impreso"] = "el resultado del prompt dice que parece entregado en papel"
    if extra:
        propuestas["ficha_extra"] = extra
    if val.get("fichas_anexos"):
        nombres_anexos = [n for i, n in enumerate(nombres) if i != (indice or 0)] if nombres else []
        propuestas["fichas_anexos"] = svc.fichas_de_anexos([x for x in val["fichas_anexos"] if isinstance(x, dict)], nombres_anexos)
    if lista:
        from punku import casos as casos_svc
        from punku.api_casos import casos_existentes

        existentes = await casos_existentes(sesion)
        propuestas["casos"] = {"por_vincular": casos_svc.vinculos_por_regla(lista, existentes),
                               "por_crear": casos_svc.propuestas_de_caso(lista, existentes)}
    if datos.excluir_id:
        await _repegado(datos, le, val, r, propuestas, sesion)
    r["propuestas"] = propuestas
    r["_valores"], r["_crudo"] = val, le.crudo
    return r


# Volver a pegar sobre una ficha ya registrada (2026-11-17, REC-2026-00224: se pegó el resultado de otro documento y, al pegar
# el bueno encima, quedaron el plazo, la institución, las personas y las líneas de la nota del primero). Lo que el bloque NO
# trae y vino de un pegado anterior se vacía; nunca la fecha de recepción ni el canal, que los dice quien registró.
_VACIAR_AL_REPEGAR = ("plazo", "referencia", "std_numero", "departamento", "provincia", "distrito")


def _texto_de_nota(v) -> str:
    if isinstance(v, list):
        return "; ".join(str(x) for x in v)
    if isinstance(v, bool):
        return "sí" if v else "no"
    return str(v)


def _lineas_de_nota(le) -> tuple[list[str], list[str]]:
    """Las etiquetas de las claves del esquema que van a la nota («Prioridad», «Origen»…) y las líneas que trae el bloque."""
    etiquetas, lineas = [], []
    for clave, d in (le.esquema.campos if le.esquema else {}).items():
        if "destino" in d and not d.get("destino") and d.get("anexar_a") == "nota":
            etiqueta = d.get("etiqueta") or clave
            etiquetas.append(etiqueta)
            v = le.valores.get(clave)
            if v not in (None, "", [], {}):
                lineas.append(f"{etiqueta}: {_texto_de_nota(v)}")
    return etiquetas, lineas


async def _repegado(datos: Resumen, le, val: dict, r: dict, propuestas: dict, sesion: AsyncSession) -> None:
    """Lo que la lectura propone para REEMPLAZAR lo del pegado anterior en la ficha `datos.excluir_id`: la nota sin sus
    líneas viejas, los campos que el bloque deja vacíos, el remitente que ya no es el del directorio y la ficha de cada
    anexo por su id (`propuestas.fichas_anexos_por_id`). Lo que una persona puso (`origen_campos`) no se toca."""
    from punku import registro as reg

    e = await sesion.get(Entrada, datos.excluir_id)
    if e is None:
        return
    origen, campos = e.origen_campos or {}, r["campos"]
    etiquetas, lineas = _lineas_de_nota(le)
    actual = (datos.actual or {}).get("nota")
    campos["nota"] = reg.nota_repegada(str(e.nota if actual is None else actual), lineas, etiquetas)
    for k in _VACIAR_AL_REPEGAR:
        if k not in campos and getattr(e, k, None) and origen.get(k) != "persona":
            campos[k] = None
    # Otro remitente que el directorio no reconoce: la persona y la entidad del anterior no son las suyas.
    if val.get("remitente") and e.remitente and not reg.mismo_nombre(str(val["remitente"]), e.remitente) \
            and origen.get("remitente") != "persona":
        for k in ("remitente_persona_id", "remitente_institucion_id"):
            if campos.get(k) is None and getattr(e, k) is not None:
                campos[k] = None
    fichas = [x for x in (val.get("fichas_anexos") or []) if isinstance(x, dict)]
    if fichas:
        archivos = (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id)
                                         .order_by(EntradaArchivo.orden))).scalars().all()
        por_id = {a.id: f for a, f in zip(archivos, svc.fichas_de_anexos(fichas, [a.nombre for a in archivos])) if f}
        if por_id:
            propuestas["fichas_anexos_por_id"] = por_id


async def _texto_para_comprobar(token: str, entrada_id: int | None, sesion: AsyncSession) -> str:
    """El texto del documento: el del archivo a la espera (con su texto fiel) o el del recibido ya registrado; "" sin él."""
    import asyncio

    if token:
        ruta = svc.ruta_por_confirmar(token)
        fiel = svc.extras_por_confirmar(token)[2]
        texto = await asyncio.to_thread(svc.texto_pdf, ruta) if ruta is not None else ""
        return f"{texto}\n{fiel}"
    if entrada_id:
        e = await sesion.get(Entrada, entrada_id)
        return _solo_principal(e.texto or "") if e is not None else ""
    return ""


def _con_cambio_de_agenda(propuestas: dict, cambio: dict | None) -> None:
    """Pone en `propuestas` lo que el documento cambia en la agenda («agenda.v1».cambio_propuesto) como `agenda_cambio`,
    el `estado` con que nace el evento nuevo si la entidad concedió lo pedido, y el `evento_existente` que le corresponde: el que actualiza (las pestañas abiertas antes de esto lo vinculan en vez de
    crear otro); ninguno si hay que elegir o si no hay nada que suspender o cancelar. Pura."""
    if not cambio:
        return
    propuestas["agenda_cambio"] = cambio
    if cambio.get("confirma") and cambio.get("accion") == "crear" and propuestas.get("evento"):
        # La entidad concedió lo que el despacho pidió y la Agenda no tenía la actividad: nace confirmada (2026-12-11).
        propuestas["evento"] = {**propuestas["evento"], "estado": "confirmado"}
    objetivo = cambio.get("objetivo") or None
    if cambio.get("accion") in ("actualizar", "nada") and objetivo:
        propuestas["evento_existente"] = {"id": objetivo["evento_id"], "titulo": objetivo["titulo"], "inicio": objetivo["inicio"]}
    elif cambio.get("accion") in ("elegir", "sin_actividad"):
        propuestas["evento_existente"] = None


async def _documento_citado(sesion: AsyncSession, referencia: str) -> dict | None:
    """El documento propio cuyo número aparece en la referencia: «Oficio N.° 0123-2026-…» (serie por su
    nombre, número y año) o «OF-0123». Casa por serie + número + año cuando el año viene (2026-10-18;
    antes solo la serie abreviada y por número suelto, con falsos positivos). Lo busca Qillqa («documentos.v1»)."""
    cita = svc.referencia_citada(referencia)
    return await puertos.documento_citado(cita) if cita else None


async def _documento_por_expediente(sesion: AsyncSession, expediente: str) -> dict | None:
    """El oficio propio que lleva ese expediente (el de la entidad o el registro STD del Congreso)."""
    digitos = "".join(ch for ch in expediente if ch.isdigit())
    n = svc.normalizar(expediente)
    if len(digitos) < 3 and len(n) < 4:
        return None
    return await puertos.documento_por_expediente(expediente)


async def _reunion_parecida(sesion: AsyncSession, reunion: str) -> dict | None:
    """El evento de la Agenda al que el documento da seguimiento (Tareas y Agenda, «agenda.v1».reunion_parecida: por su
    fecha si la trae y, si no, el más parecido por título de los últimos y próximos 90 días)."""
    agenda = opcional("agenda.v1")
    return await agenda.reunion_parecida(reunion) if agenda is not None else None


@router.post("/leer-resumen")
async def leer_resumen(
    datos: Resumen,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Alias de `/pegar` para las pestañas abiertas antes del 2026-10-11: devuelve además
    la forma antigua (`tipo`, `ficha`, `evento`, `evento_existente`, `avisos`)."""
    r = await pegar(datos, usuario, sesion)
    prop = r.get("propuestas", {})
    r.update({
        "tipo": "agenda" if prop.get("evento") else "comunicado",
        "ficha": r["campos"], "evento": prop.get("evento"), "evento_existente": prop.get("evento_existente"),
        "avisos": r["lectura"]["avisos"],
    })
    return r


@router.get("/por-confirmar/{token}/pdf")
async def pdf_por_confirmar(
    token: str,
    peticion: Request,
    _: Usuario = Depends(usuario_actual),
) -> Response:
    """El PDF analizado aún sin registrar (vista previa antes de confirmar la ficha)."""
    ruta, motivo = await _en_espera(token)
    if ruta is None:
        raise HTTPException(404, motivo)
    return enviar_archivo(ruta, f"{token[:12]}.pdf", peticion=peticion)


class FichaEntrada(BaseModel):
    std_numero: str = Field("", max_length=20)
    documento: str = Field("", max_length=300)
    clase: str = "otro"
    via: str = "std"
    # A quién va dirigido y cuántos destinatarios (2026-11-14, esquema 14; punku/registro.py).
    dirigido: str = Field("", max_length=20)
    destinatarios_total: int | None = Field(None, ge=0, le=100000)
    remitente: str = Field("", max_length=300)
    remitente_cargo: str = Field("", max_length=300)
    remitente_persona_id: int | None = None
    remitente_institucion_id: int | None = None
    fecha_documento: str = ""
    fecha_recepcion: str = ""
    asunto: str = ""
    referencia: str = ""
    resumen: str = ""
    atencion: str = "conocimiento"
    # Clasificación (2026-10-18): qué es para el despacho, si queda «por revisar» y el oficio propio al que responde.
    categoria: str = ""
    requiere_revision: bool = False
    responde_a_documento_id: int | None = None
    # La vinculación dudosa que trajo el pegado, por confirmar, y su motivo (2026-10-28).
    responde_a_propuesto: int | None = None
    responde_a_motivo: str = Field("", max_length=300)
    # Respuesta a un pedido de información de la entidad (2026-10-27): su tipo y en qué se basó la regla (vacío = no lo es).
    pedido: str = ""
    pedido_senal: str = Field("", max_length=300)
    responsable_id: int | None = None
    plazo: str = ""
    campana: str = Field("", max_length=160)
    nota: str = ""
    # {campo: 'documento' | 'pegado' | 'persona'}: de dónde salió cada dato (2026-10-11).
    origen_campos: dict = {}
    # El laboratorio documental (2026-11-07): el tipo de la tipología, la ubicación y lo demás que sabe la ficha.
    tipo_documental: str = Field("", max_length=60)
    departamento: str = Field("", max_length=80)
    provincia: str = Field("", max_length=80)
    distrito: str = Field("", max_length=80)
    ficha_extra: dict = {}
    # Quién envía y si llegó impreso (2026-11-11, esquema 10 del bloque y el contrato de los temas): van a `ficha_extra`
    # (`_campos_remitente`). `recibido_impreso` lo confirma una persona (la pregunta Sí/No de la subida y del bot).
    remitente_tipo: str | None = Field(None, max_length=40)
    remitente_tipo_confianza: str | None = Field(None, max_length=10)
    remitente_departamento: str | None = Field(None, max_length=80)
    remitente_evidencia: str | None = Field(None, max_length=400)
    remitente_institucion: str | None = Field(None, max_length=300)
    indicio_impreso: bool | None = None
    recibido_impreso: bool | None = None
    # Lo que pide para la Ley de Presupuesto (2026-11-12, esquema 11): el bloque `pedido_presupuesto`, a `ficha_extra`
    # (punku/presupuesto.py `del_pegado`); por aquí llega del chat, que registra con los campos del pegado.
    pedido_presupuesto: dict | None = None
    # La extracción estructurada (2026-11-14, esquema 12): el bloque `extraccion`, a `ficha_extra` (punku/extraccion.py);
    # por aquí llega del chat, como el pedido de presupuesto.
    extraccion: dict | None = None


class Identificador(BaseModel):
    tipo: str = Field(min_length=1, max_length=40)
    valor: str = Field(min_length=1, max_length=120)
    texto: str = Field("", max_length=200)
    origen: str = "documento"


class Anexo(BaseModel):
    """Otro archivo del mismo envío, ya analizado (a la espera): su token, el nombre con que llegó y qué contiene."""
    token: str
    nombre: str = Field("", max_length=300)
    descripcion: str = Field("", max_length=500)
    # Su propia ficha (2026-11-07): lo que se sabe de ese archivo (documento, clase, fecha, asunto, resumen…).
    ficha: dict = {}
    # La norma que ya está en la biblioteca (2026-11-18): el libro de Calibre al que se enlaza en vez de guardar la copia.
    calibre_id: int | None = None


class Confirmar(FichaEntrada):
    token: str
    nombre: str = ""
    # Los demás archivos del envío, en orden (2026-10-31): un solo recibido con todos sus archivos.
    anexos: list[Anexo] = Field(default_factory=list, max_length=30)
    # Los códigos del documento (2026-11-07): los que leyó la regla y los que trajo el prompt.
    identificadores: list[Identificador] = Field(default_factory=list, max_length=80)


class Lote(BaseModel):
    items: list[Confirmar] = Field(min_length=1, max_length=60)
    # Mandar a la papelera el archivo de Descargas de lo que se registró (2026-11-14, punku/descargas.py): el interruptor
    # de la ventana; solo obra en la computadora donde corre Qillqa.
    papelera_descargas: bool = False


async def _validar(sesion: AsyncSession, datos: dict) -> dict:
    """Valida y normaliza los campos de una ficha (crear o actualizar)."""
    if "std_numero" in datos:
        datos["std_numero"] = "".join(c for c in (datos["std_numero"] or "") if c.isdigit())
    if "clase" in datos:
        _texto_valido(datos["clase"], svc.CLASES, "Clase")
    if "via" in datos:
        _texto_valido(datos["via"], svc.VIAS, "Vía")
    if datos.get("dirigido"):
        _texto_valido(datos["dirigido"], svc.DIRIGIDOS, "A quién va dirigido")
    if "dirigido" in datos or "destinatarios_total" in datos:
        from punku import registro as reg

        if "dirigido" in datos:
            datos["dirigido"] = reg.dirigido_de(datos.get("dirigido") or "", datos.get("destinatarios_total"))
    if "atencion" in datos:
        _texto_valido(datos["atencion"], svc.ATENCIONES, "Tipo de atención")
    if datos.get("categoria"):
        _texto_valido(datos["categoria"], svc.CATEGORIAS, "Categoría")
    if datos.get("pedido") == "no_es_respuesta":   # el vocabulario del pegado lo dice así; la base, vacío
        datos["pedido"] = ""
    if datos.get("pedido"):
        _texto_valido(datos["pedido"], svc.PEDIDOS, "Tipo de respuesta")
    for campo, rotulo in (("fecha_documento", "Fecha del documento"), ("fecha_recepcion", "Fecha de recepción"), ("plazo", "Plazo")):
        if campo in datos:
            datos[campo] = _fecha(datos[campo], rotulo)
    if datos.get("fecha_recepcion"):
        # Nada se recibe «mañana» (2026-11-14: el 13/11 por la tarde se registraron 16 recibidos con fecha 14/11, que el
        # pegado tomó del nombre del escáner, «Scan14-11-2026-…», con su reloj adelantado): la de hoy, aquí.
        datos["fecha_recepcion"] = svc.recepcion_no_futura(datos["fecha_recepcion"], svc.hoy_lima())
    if datos.get("responsable_id"):
        if not await puertos.cuenta_activa(datos["responsable_id"]):
            raise HTTPException(422, "El responsable no es una cuenta activa.")
    pid, iid = datos.get("remitente_persona_id"), datos.get("remitente_institucion_id")
    if pid or iid:
        # Lo vinculado que ya no está en el directorio se desvincula (sin directorio, se conserva).
        if opcional("directorio.v1") is not None:
            existen = await puertos.fichas([pid] if pid else [], [iid] if iid else [])
            if pid and int(pid) not in existen["personas"]:
                datos["remitente_persona_id"] = None
            if iid and int(iid) not in existen["instituciones"]:
                datos["remitente_institucion_id"] = None
    for campo in ("asunto", "referencia", "resumen", "nota", "remitente", "documento", "campana", "remitente_cargo"):
        if campo in datos and isinstance(datos[campo], str):
            # El asunto, literal pero sin gritar (2026-11-08): un asunto todo en mayúsculas baja a mayúscula inicial.
            datos[campo] = (svc.normalizar_asunto(datos[campo]) if campo == "asunto"
                            else nombre_documento(datos[campo]) if campo == "documento" else datos[campo].strip())
    if "origen_campos" in datos:
        oc = datos["origen_campos"] or {}
        datos["origen_campos"] = {str(k): v for k, v in oc.items() if v in ("documento", "pegado", "persona")}
    for campo in ("tipo_documental", "departamento", "provincia", "distrito"):
        if campo in datos and isinstance(datos[campo], str):
            datos[campo] = datos[campo].strip()
    if datos.get("tipo_documental") and datos["tipo_documental"] not in tipologia.tipos():
        # Un tipo que la tipología no conoce no se pierde: queda en lo demás de la ficha y el tipo, vacío.
        datos.setdefault("ficha_extra", {})
        datos["ficha_extra"] = {**(datos.get("ficha_extra") or {}), "tipo_propuesto": datos["tipo_documental"]}
        datos["tipo_documental"] = ""
    if "ficha_extra" in datos:
        from punku import registro as reg

        # Lo que la persona ajustó del aviso (2026-11-14), sin valores ajenos a su vocabulario.
        datos["ficha_extra"] = reg.aviso_valido(_ficha_extra_valida(datos["ficha_extra"]))
    datos["_remitente"] = _campos_remitente(datos)
    registro_campos = {k: datos.pop(k) for k in CAMPOS_REGISTRO if k in datos}
    if registro_campos:
        from punku import registro as reg

        for k, valores in (("naturaleza", svc.NATURALEZAS), ("respuesta_tipo", svc.RESPUESTA_TIPOS),
                           ("dirigido_finalidad", svc.FINALIDADES)):
            if registro_campos.get(k) and registro_campos[k] not in valores:
                raise HTTPException(422, f"«{registro_campos[k]}» no es un valor de {k}.")
        datos["_remitente"] = {**datos["_remitente"], **reg.del_pegado(registro_campos)}
    if "pedido_presupuesto" in datos:
        from punku import presupuesto as pres

        bloque = datos.pop("pedido_presupuesto")
        pedido = pres.del_pegado({"pedido_presupuesto": bloque}) if isinstance(bloque, dict) else None
        if pedido or (isinstance(bloque, dict) and bloque.get("pide") is False):
            # «No es un pedido de presupuesto», dicho por una persona, también se guarda: la regla ya no lo propone.
            datos["_remitente"] = {**datos["_remitente"], "pedido_presupuesto": pedido or {"pide": False}}
    if "extraccion" in datos:
        from punku import extraccion as extr

        bloque = datos.pop("extraccion")
        hecha = extr.del_pegado({"extraccion": bloque}) if isinstance(bloque, dict) else None
        if hecha:
            datos["_remitente"] = {**datos["_remitente"], "extraccion": hecha}
    return datos


# Lo del registro revisado que también se corrige después (2026-11-14): va a `ficha_extra` por `_remitente`.
CAMPOS_REGISTRO = ("naturaleza", "respuesta_tipo", "dirigido_finalidad", "responde_a_dirigido_a", "responde_por_delegacion")


CAMPOS_REMITENTE = ("remitente_tipo", "remitente_tipo_confianza", "remitente_departamento", "remitente_evidencia",
                    "remitente_institucion", "indicio_impreso", "recibido_impreso")


def _campos_remitente(datos: dict) -> dict:
    """Saca de `datos` los campos del remitente y del impreso (2026-11-11) y → lo que va a `ficha_extra`, ya validado
    (`remitente.del_pegado`). Quién lo dijo: lo que trae `origen_campos` (pegado por omisión; persona si lo dice). Un tipo o
    un departamento que no existe es un 422 (pura salvo la excepción)."""
    from punku import remitente as rem

    crudo = {k: datos.pop(k) for k in CAMPOS_REMITENTE if k in datos}
    crudo = {k: v for k, v in crudo.items() if v is not None}
    if not crudo:
        return {}
    for k, valido, rotulo in (("remitente_tipo", rem.tipo_valido, "Tipo de remitente"),
                              ("remitente_departamento", rem.departamento_valido, "Departamento del remitente")):
        if str(crudo.get(k) or "").strip() and not valido(crudo[k]):
            raise HTTPException(422, f"{rotulo}: «{crudo[k]}» no existe.")
    salida = rem.del_pegado(crudo)
    origen = (datos.get("origen_campos") or {})
    for k in ("remitente_tipo", "remitente_departamento"):
        if k in salida and origen.get(k) == "persona":
            salida[f"{k}_origen"] = "persona"
            if k == "remitente_tipo":
                salida["remitente_tipo_confianza"] = "alta"
    # Vaciar un campo lo BORRA (2026-12-07): `del_pegado` no devuelve lo vacío, y sin esto el dato equivocado se quedaba
    # porque la clave no viajaba. El tipo ya era así desde el 2026-11-11.
    for k in ("remitente_tipo", "remitente_departamento", "remitente_institucion"):
        if str(crudo.get(k, "_")).strip() == "":
            salida[k] = ""
    if "recibido_impreso" in crudo:
        salida["recibido_impreso"] = bool(crudo["recibido_impreso"])
    return salida


def _ficha_extra_valida(extra) -> dict:
    """Lo demás de la ficha (personas, compromisos, pedidos, relaciones, lo propio del tipo): un diccionario de a lo sumo
    64 KB en JSON; lo demás se descarta."""
    import json

    if not isinstance(extra, dict):
        return {}
    try:
        return extra if len(json.dumps(extra, ensure_ascii=False, default=str)) <= 65536 else {}
    except (TypeError, ValueError):
        return {}


async def guardar_identificadores(sesion: AsyncSession, entrada_id: int, lista: list[dict], archivo_id: int | None = None,
                                  reemplazar_origen: str | None = None) -> int:
    """Guarda los identificadores del recibido (o de uno de sus archivos) sin repetir. Con `reemplazar_origen`, antes quita
    los de ese origen para ese archivo (lo que una persona puso nunca lo quita otra lectura). → cuántos nuevos."""
    from sqlalchemy import delete

    from punku.modelos import EntradaIdentificador

    if reemplazar_origen:
        q = delete(EntradaIdentificador).where(EntradaIdentificador.entrada_id == entrada_id,
                                               EntradaIdentificador.origen == reemplazar_origen)
        q = q.where(EntradaIdentificador.archivo_id.is_(None) if archivo_id is None else EntradaIdentificador.archivo_id == archivo_id)
        await sesion.execute(q)
    ya = {(t, v) for t, v in (await sesion.execute(select(EntradaIdentificador.tipo, EntradaIdentificador.valor).where(
        EntradaIdentificador.entrada_id == entrada_id,
        EntradaIdentificador.archivo_id.is_(None) if archivo_id is None else EntradaIdentificador.archivo_id == archivo_id))).all()}
    n = 0
    for x in lista:
        tipo = str(x.get("tipo") or "").strip()[:40]
        valor = idents.normalizar(tipo, str(x.get("valor") or ""))[:120]
        if not tipo or not valor or (tipo, valor) in ya or (tipo in idents.TIPOS and not idents.valido(tipo, valor)):
            continue
        ya.add((tipo, valor))
        origen = x.get("origen") if x.get("origen") in idents.ORIGENES else "documento"
        sesion.add(EntradaIdentificador(entrada_id=entrada_id, archivo_id=archivo_id, tipo=tipo, valor=valor,
                                        texto=str(x.get("texto") or "")[:200], origen=origen))
        n += 1
    return n


def _avisar_asignacion(sesion: AsyncSession, e: Entrada, usuario: Usuario) -> None:
    if e.responsable_id:
        punku_eventos.avisar(
            sesion, e.responsable_id,
            f"{usuario.nombre_completo} le encargó un documento recibido ({svc.ETIQUETA_ATENCION.get(e.atencion, e.atencion).lower()}): "
            f"«{(e.asunto or e.documento or 'sin asunto')[:120]}»" + (f", plazo {e.plazo}" if e.plazo else "") + ".",
            tipo="entrada", destino=f"entrada:{e.id}", evitar=usuario.id,
        )


async def _responde_a_existe(e: Entrada) -> None:
    """El oficio propio al que el recibido responde debe existir (si los documentos están, por «documentos.v1»)."""
    if e.responde_a_documento_id and opcional("documentos.v1") is not None \
            and e.responde_a_documento_id not in await puertos.breves([e.responde_a_documento_id]):
        e.responde_a_documento_id = None


_TAREAS: set = set()   # las tareas en curso (que el recolector no las corte a medias)


async def registrar_mapa(e: Entrada) -> int:
    """El mapa de relaciones del recibido (2026-11-14; punku/extraccion.py) al grafo de Qillqa: sus normas, CUI, proyectos
    de ley y las personas y entidades del Directorio que nombra. Después del commit; nunca falla."""
    from punku import extraccion as extr
    from punku.db import SesionPunku
    from punku.modelos import EntradaIdentificador

    async with SesionPunku() as s:
        codigos = [{"tipo": t, "valor": v, "texto": x} for t, v, x in (await s.execute(select(
            EntradaIdentificador.tipo, EntradaIdentificador.valor, EntradaIdentificador.texto).where(
            EntradaIdentificador.entrada_id == e.id))).all()]
    return await extr.registrar_mapa(e.id, e.ficha_extra or {}, codigos)


async def despues_de_registrar(e: Entrada, usuario_id: int | None) -> None:
    """Después del commit de un recibido nuevo: si responde a un oficio PROPIO (2026-10-18), la relación y la actuación
    «respuesta» en el seguimiento del oficio (Qillqa, por «documentos.v1»); nunca hace fallar el registro."""
    if e.responde_a_documento_id:
        await puertos.respuesta_recibida(e.id, e.responde_a_documento_id, e.fecha_recepcion, svc.texto_cita(e), usuario_id)
    await registrar_mapa(e)
    # Sus CUI, al consolidado (2026-11-10): aparte, porque consulta el MEF; lo que no responda queda para «Agregar un CUI».
    if config.cui_al_consolidado:
        import asyncio

        from punku import consolidados

        tarea = asyncio.create_task(consolidados.cui_de_recibido(e.id, usuario_id))
        _TAREAS.add(tarea)
        tarea.add_done_callback(_TAREAS.discard)


def _sin_asunto_falso(datos: dict, nombre: str) -> None:
    """El nombre del archivo nunca es el asunto (2026-11-10, REC-2026-00110 «Scan20261110123940»): si el asunto que llega
    al registrar es el nombre del archivo (lo leyó la regla, o el prompt repitió un nombre de máquina), queda vacío; y sin
    asunto, el recibido queda «por revisar». Lo que escribió una persona manda (`entradas.asunto_es_nombre`)."""
    origen = dict(datos.get("origen_campos") or {})
    if svc.asunto_es_nombre(datos.get("asunto") or "", nombre or "", str(origen.get("asunto") or "")):
        datos["asunto"] = ""
        origen.pop("asunto", None)
        datos["origen_campos"] = origen
    if not str(datos.get("asunto") or "").strip():
        datos["requiere_revision"] = True


async def _registrar(sesion: AsyncSession, item: Confirmar, usuario: Usuario, existentes) -> tuple[Entrada | None, dict | None]:
    import asyncio

    ruta, motivo = await _en_espera(item.token)
    if ruta is None:
        return None, {"motivo": motivo}
    datos = await _validar(sesion, item.model_dump(exclude={"token", "nombre", "anexos", "identificadores"}))
    # Quién envía y si llegó impreso (2026-11-11), con lo demás de la ficha.
    remitente_dicho = datos.pop("_remitente", {})
    if remitente_dicho:
        datos["ficha_extra"] = {**(datos.get("ficha_extra") or {}), **remitente_dicho}
    _sin_asunto_falso(datos, item.nombre)
    # Solo el MISMO archivo es un duplicado (2026-11-07): el mismo registro del STD es el mismo envío, no el mismo
    # documento (punku/duplicados.py); eso se avisa al analizar y la persona decide.
    dup = svc.duplicado(item.token, "", existentes)
    if dup:
        return None, dup
    original, formato, fiel = svc.extras_por_confirmar(item.token)
    texto = await asyncio.to_thread(svc.texto_pdf, ruta)
    if fiel:
        texto = f"{texto}\n{fiel}" if texto.strip() else fiel
    paginas = await asyncio.to_thread(contar_paginas, ruta)
    tam = ruta.stat().st_size
    if not datos.get("tipo_documental"):
        datos["tipo_documental"] = tipologia.proponer(texto, datos.get("asunto", ""), datos.get("clase", ""), datos.get("documento", ""))[0]
    datos["fecha_recepcion"] = datos["fecha_recepcion"] or svc.hoy_lima()
    # Su número de registro y, con él, su carpeta y su nombre (2026-10-31, punku/archivo.py).
    anio = int(svc.hoy_lima()[:4])
    numero = await arch.siguiente_registro(sesion, anio)
    exp = arch.texto_registro(anio, numero)
    destino = f"{arch.carpeta_de(exp, datos['fecha_recepcion'], svc.hoy_lima())}/{arch.nombre_principal(exp, datos['remitente'] or '', datos['asunto'] or datos['documento'] or '', '.pdf', datos.get('documento') or '')}"
    archivo = await asyncio.to_thread(arch.mover_a, ruta, destino)
    # El original intacto (un Word, un Excel, una foto), junto a su copia de lectura (2026-11-07, punku/formatos.py).
    rel_original = ""
    if original is not None:
        rel_original = await asyncio.to_thread(arch.mover_a, original, arch.ruta_original(archivo, formato))
    e = Entrada(
        despacho_id=1, periodo=config.periodo, archivo=archivo, nombre_original=(item.nombre or "")[:300],
        sha256=item.token, bytes=tam, paginas=paginas, texto=texto[:200_000], creado_por=usuario.id,
        registro_anio=anio, registro_numero=numero, texto_huella=dupl.huella_texto(texto), formato=formato,
        original=rel_original,
        estado="en_atencion" if datos.get("responsable_id") else "nueva", **datos,
    )
    sesion.add(e)
    await sesion.flush()
    existentes.append((e.id, e.sha256, e.std_numero))
    # Sus códigos: los que lee la regla y los que trajo el prompt o puso la persona (2026-11-07).
    await guardar_identificadores(sesion, e.id, [*idents.extraer(texto), *[i.model_dump() for i in item.identificadores]])
    await sesion.flush()
    # Los demás archivos del envío, como anexos en su carpeta (2026-10-31), con su propia ficha (2026-11-07).
    partes = [Parte(r, a.nombre, a.descripcion, *svc.extras_por_confirmar(a.token), ficha=a.ficha, calibre_id=a.calibre_id)
              for a in item.anexos if a.token != item.token and (r := (await _en_espera(a.token))[0])]
    await _sumar_anexos(sesion, e, partes, usuario.id)
    # A los casos que YA existen con su misma clave (el mismo CUI, el mismo proyecto de ley): la regla, verificable.
    from punku.api_casos import vincular_por_regla

    await vincular_por_regla(sesion, e.id)
    _avisar_asignacion(sesion, e, usuario)
    # Responde a un oficio PROPIO (2026-10-18): la relación se registra después del commit (`despues_de_registrar`).
    await _responde_a_existe(e)
    # Sin «responde a» del pegado ni de una persona, lo busca la regla en la Referencia (2026-10-28): la cita segura
    # vincula ya (Gestión documental se entera en `despues_de_registrar`), la dudosa queda por confirmar.
    if not e.responde_a_documento_id and not e.responde_a_propuesto and (e.origen_campos or {}).get("responde_a") != "persona":
        aplicar_propuesta(e, await proponer_responde_a(e.referencia or ""))
    # Si ese oficio pedía información, es su respuesta aunque el texto no lo diga (2026-10-27); lo puesto a mano o por el
    # pegado manda.
    if e.responde_a_documento_id and not e.pedido and (e.origen_campos or {}).get("pedido") not in ("persona", "pegado") \
            and await svc.pedidos_automaticos(sesion):
        prop = propuesta_pedido(e, (await asuntos_propios([e])).get(e.responde_a_documento_id, ""))
        if prop and prop[0]:
            e.pedido, e.pedido_senal = prop
            e.origen_campos = {**(e.origen_campos or {}), "pedido": "documento"}
    # El tema del chat con la regla del contrato (2026-11-11, punku/temas.py): el remitente que falta (tipo y sede, por reglas
    # y el directorio), su motivo y, si no es seguro, «por revisar». Antes de las etiquetas: la del remitente sale de aquí.
    from punku import temas

    try:
        await temas.asentar(e)
    except Exception:  # noqa: BLE001 — el tema se puede reclasificar después; registrar no falla por él
        log.exception("Mesa de Partes: no se pudo asentar el tema del recibido %s", e.id)
    # Los artículos que pide para la Ley de Presupuesto, al consolidado (2026-11-12): una ficha por artículo.
    from punku import api_presupuesto

    articulos = await api_presupuesto.al_registrar(sesion, e, usuario.id)
    if articulos:
        punku_eventos.bitacora(sesion, usuario.id, "casos", f"Recibido {e.id}: {len(articulos)} artículo(s) para el Presupuesto al consolidado")
    # Las preparadas que la regla sabe poner (2026-11-10, punku/etiquetas.py): con sus códigos y su pedido ya decididos.
    if config.etiquetas_al_registrar:
        from punku import etiquetas as etq

        puestas = await etq.poner_por_regla(sesion, e)
        if puestas:
            punku_eventos.bitacora(sesion, usuario.id, "etiquetas", f"Recibido {e.id}, etiquetas por regla: {'; '.join(puestas)}")
    # Las agendas de pedidos (2026-11-18, punku/agendas.py): después de las etiquetas, porque la de la agenda basta para entrar.
    from punku import api_agendas

    en_agendas = await api_agendas.al_registrar(sesion, e, usuario.id)
    if en_agendas:
        punku_eventos.bitacora(sesion, usuario.id, "agendas", f"Recibido {e.id}, pide a la agenda: {'; '.join(en_agendas)}")
    # Lo que el recibido anuncia (una citación, una sesión) se propone en la Agenda (2026-10-12);
    # Lo que el recibido anuncia lo propone Tareas y Agenda al recibir «entrada.registrada» por el bus (fase 10.2b).
    punku_eventos.emitir(sesion, "entrada.registrada", f"entrada:{e.id}", _datos_evento(e), usuario_id=usuario.id)
    return e, None


def _datos_evento(e: Entrada) -> dict:
    # Sin asunto ni documento, el aviso lo dice (2026-11-10): nunca el nombre del archivo.
    return {"asunto": e.asunto or e.documento or "Asunto por completar", "remitente": e.remitente or "", "clase": e.clase, "atencion": e.atencion,
            "plazo": e.plazo or "", "responsable_id": e.responsable_id, "std_numero": e.std_numero or "",
            "via": e.via or "", "tema_chat": svc.tema_chat_de(e),
            # Quién envía (2026-11-11): la línea «🏷️ Organización · Junín» del aviso.
            **_remitente_de(e)}


def _parece_escaneo(e: Entrada) -> tuple[bool, str]:
    """¿Hay que preguntar si llegó impreso? (`remitente.parece_escaneo` con lo guardado del recibido; pura)."""
    from punku import remitente as rem

    return rem.parece_escaneo(e.nombre_original or "", e.texto or "", e.via or "", (e.ficha_extra or {}).get("indicio_impreso"),
                              getattr(e, "formato", "") or "pdf")


def _remitente_de(e: Entrada) -> dict:
    """{remitente_tipo, remitente_tipo_etiqueta, remitente_tipo_confianza, remitente_departamento, remitente_membrete,
    recibido_impreso, tema_motivo} de un recibido (pura). `remitente_membrete` (2026-11-14): la entidad que leyó el prompt
    en el membrete (`ficha_extra.remitente_institucion`), para que el aviso diga CUÁL entidad envía cuando el recibido no
    está vinculado al Directorio (Qillqa, `redaccion_chat.quien_envia`). `remitente_tipo_confianza` (2026-12-07): para que
    la ficha del detalle marque «Por confirmar» lo que la IA propuso con poca confianza, como ya lo hace la subida; lo que
    corrigió una persona es «alta» y deja de marcarse."""
    from punku import remitente as rem

    extra = e.ficha_extra or {}
    tipo = rem.tipo_valido(extra.get("remitente_tipo"))
    confianza = str(extra.get("remitente_tipo_confianza") or "")
    return {"remitente_tipo": tipo, "remitente_tipo_etiqueta": rem.ETIQUETA_TIPO.get(tipo, ""),
            "remitente_tipo_confianza": confianza if tipo and confianza in rem.CONFIANZAS else "",
            "remitente_departamento": rem.departamento_valido(extra.get("remitente_departamento")),
            "remitente_membrete": " ".join(str(extra.get("remitente_institucion") or "").split())[:300],
            "remitente_evidencia": " ".join(str(extra.get("remitente_evidencia") or "").split())[:400],
            "recibido_impreso": extra.get("recibido_impreso") is True, "tema_motivo": str(extra.get("tema_motivo") or "")}


@router.post("")
async def confirmar(
    lote: Lote,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Registra las fichas revisadas. Un duplicado (por huella o por número STD) no se
    registra: vuelve en `duplicadas` con la entrada que ya existe."""
    _puede_escribir(usuario)
    from punku import descargas

    existentes = await _existentes(sesion)
    creadas, duplicadas, por_token, nuevas, a_limpiar, escaneados = [], [], {}, [], [], []
    for item in lote.items:
        # Lo que se buscará en Descargas, antes de que el registro lo saque de la espera (su tamaño acota la búsqueda).
        tokens = [(item.token, item.nombre), *[(a.token, a.nombre) for a in item.anexos if a.token != item.token]]
        en_espera = [{"sha": t, "nombre": n, "tamano": descargas.tamano_en_espera(t)} for t, n in tokens] if lote.papelera_descargas else []
        e, dup = await _registrar(sesion, item, usuario, existentes)
        if e is None:
            duplicadas.append({"nombre": item.nombre, **(dup or {})})
        else:
            creadas.append(e.id)
            por_token[item.token] = e.id
            nuevas.append(e)
            a_limpiar += en_espera
            escaneados += [t for t, _ in tokens]
    await sesion.commit()
    await escaneos.registrados(sesion, escaneados)   # lo escaneado con el teléfono deja de estar por revisar (2026-12-21)
    for e in nuevas:
        await despues_de_registrar(e, usuario.id)
        arch.ocr_despues(e.id)   # la capa de texto, en el mismo PDF, sin hacer esperar (2026-10-31)
    if creadas:
        _ULTIMA_CONCILIACION[0] = 0.0  # que la próxima lista concilie lo nuevo
    # `por_token`: qué entrada salió de cada PDF (la web vincula ahí el evento de la Agenda). `descargas`: lo que se mandó a la
    # papelera de Descargas (o por qué no).
    return {"creadas": creadas, "duplicadas": duplicadas, "por_token": por_token,
            "descargas": await _limpiar_descargas(a_limpiar)}


async def _limpiar_descargas(archivos: list[dict]) -> list[dict]:
    """Lo registrado, de Descargas a la papelera (punku/descargas.py), fuera del bucle de la API; nunca hace fallar el
    registro."""
    import asyncio

    from punku import descargas

    if not archivos:
        return []
    try:
        return await asyncio.to_thread(descargas.limpiar, archivos)
    except Exception:  # noqa: BLE001 — registrar ya se hizo; esto es una comodidad
        log.exception("Mesa de Partes: no se pudo revisar la carpeta de Descargas")
        return [{"nombre": str(a.get("nombre") or ""), "resultado": "error"} for a in archivos]


@router.get("/descargas")
async def estado_descargas(_: Usuario = Depends(usuario_actual)) -> dict:
    """¿Puede el servidor mandar a la papelera el archivo de Descargas? (2026-11-14) Solo en la computadora donde corre."""
    from punku import descargas

    return {"disponible": descargas.disponible()}


class EnEspera(BaseModel):
    token: str = Field(min_length=64, max_length=64)
    nombre: str = Field("", max_length=300)
    descripcion: str = Field("", max_length=500)
    # La norma que ya está en la biblioteca (2026-11-18): el libro al que se enlaza.
    calibre_id: int | None = None


class SumarEnEspera(BaseModel):
    archivos: list[EnEspera] = Field(min_length=1, max_length=30)
    papelera_descargas: bool = False


@router.post("/{eid}/anexos-en-espera")
async def sumar_en_espera(
    eid: int,
    datos: SumarEnEspera,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """«Agregar a REC-…» (2026-11-14): los archivos ya analizados (a la espera) se suman como anexos del recibido `eid`,
    por el mismo camino de «Agregar archivos» (`_sumar_anexos`); no se crea un registro nuevo. 404 si alguno ya no espera."""
    from punku import descargas

    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    partes, a_limpiar = [], []
    for a in datos.archivos:
        ruta, motivo = await _en_espera(a.token)
        if ruta is None:
            raise HTTPException(404, f"{a.nombre or 'El archivo'}: {motivo}")
        if datos.papelera_descargas:
            a_limpiar.append({"sha": a.token, "nombre": a.nombre, "tamano": descargas.tamano_en_espera(a.token)})
        partes.append(Parte(ruta, a.nombre, a.descripcion, *svc.extras_por_confirmar(a.token), calibre_id=a.calibre_id))
    n = await _sumar_anexos(sesion, e, partes, usuario.id)
    punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {e.id}: {n} anexo(s) sumados desde el registro")
    await sesion.commit()
    await escaneos.registrados(sesion, [a.token for a in datos.archivos])
    await puertos.propagar(f"entrada:{e.id}")
    return {"id": e.id, "registro": arch.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else "",
            "sumados": n, "archivos": await _archivos(sesion, e), "descargas": await _limpiar_descargas(a_limpiar)}


class ContactoEnRegistro(BaseModel):
    """El remitente de la ficha en pantalla, antes de registrar (2026-11-15): quien firma, su cargo y lo ya vinculado."""
    nombre: str = Field(min_length=1, max_length=300)
    cargo: str = Field("", max_length=300)
    persona_id: int | None = None
    institucion_id: int | None = None
    # crear | vincular (con `persona_id`); `actualizar_cargo`: el cargo del documento pasa a la ficha que ya existe.
    accion: str = "crear"
    actualizar_cargo: bool = False


def _remitente_de_pantalla(d: ContactoEnRegistro) -> dict:
    return {"tipo_persona": "natural", "con_cargo": True, "nombre": d.nombre.strip(), "representante": "", "cargo": d.cargo.strip(), "correo": "",
            "telefono": "", "direccion": "", "doc_numero": ""}


@router.post("/contacto/propuesta")
async def contacto_propuesto(datos: ContactoEnRegistro, usuario: Usuario = Depends(usuario_actual)) -> dict:
    """¿Quien firma ya está en el Directorio? (2026-11-15, Edison: «en el formulario me debe aparecer para actualizar el
    directorio, con el dato del documento»). Lo que coincide y lo vinculado, como «Llevar al directorio»; sin escribir."""
    _puede_escribir(usuario)
    return await puertos.directorio().coincidencias(_remitente_de_pantalla(datos), datos.persona_id, datos.institucion_id)


@router.post("/contacto")
async def contacto_al_directorio(datos: ContactoEnRegistro, usuario: Usuario = Depends(usuario_actual)) -> dict:
    """Crea el contacto con los datos del documento (nombre, cargo y la institución vinculada) o vincula el que ya está y, si
    se pide, le pone el cargo del documento. → {persona_id, institucion_id, hecho}; la ficha en pantalla los toma."""
    _puede_escribir(usuario)
    if datos.accion not in ("crear", "vincular") or (datos.accion == "vincular" and not datos.persona_id):
        raise HTTPException(422, "Elija crear el contacto o vincular uno que exista.")
    origen = "un recibido en registro"
    try:
        r = await puertos.directorio().llevar(_remitente_de_pantalla(datos), origen, datos.accion, datos.persona_id,
                                              "vincular" if datos.institucion_id else "omitir", datos.institucion_id, usuario.id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if datos.accion == "vincular" and datos.actualizar_cargo and datos.cargo.strip() and r.get("persona_id"):
        try:
            cambio = await puertos.actualizar_persona(r["persona_id"], {"cargo": datos.cargo.strip()}, usuario.id, "Mesa de Partes, registro")
        except HTTPException as error:
            if error.status_code != 409:
                raise
            # El contacto ya quedó vinculado: solo su cargo no cambió, y se dice por qué.
            r["hecho"] = [*r["hecho"], f"su cargo no se cambió: {error.detail}"]
            return r
        if "cargo" in (cambio.get("protegidos") or []):
            r["hecho"] = [*r["hecho"], "el cargo lo dicta su cuenta de Qillqa: no se cambió"]
        elif cambio.get("cambiados"):
            r["hecho"] = [*r["hecho"], "cargo puesto al día"]
    return r


class VistaPrevia(BaseModel):
    """La ficha como está en pantalla (los campos del formulario y `ficha_extra`), para componer el aviso sin registrar."""
    ficha: dict = Field(default_factory=dict)


@router.post("/aviso/vista-previa")
async def vista_previa_aviso(
    datos: VistaPrevia,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """El aviso que saldrá al chat y a Telegram al registrar (2026-11-14): lo compone el anfitrión («redaccion.v1»,
    `vista_previa_recibido`) con la misma función que al registrar, y el tema que le da la regla o la persona. No escribe.
    → {disponible, texto, tema, tema_regla, temas_chat}."""
    from punku import aviso

    _puede_escribir(usuario)
    return await aviso.vista_previa(datos.ficha)


@router.post("/subir")
async def subir(
    archivos: list[UploadFile] = File(...),
    via: str = Form("std"),
    campana: str = Form(""),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Analizar y registrar de una vez, con la ficha automática tal cual (para un puente
    automático; la web usa analizar + confirmar para revisar antes)."""
    _puede_escribir(usuario)
    _texto_valido(via, svc.VIAS, "Vía")
    analizados = await _analizar_lote(sesion, archivos)
    existentes = await _existentes(sesion)
    creadas, duplicadas, rechazadas, nuevas = [], [], [], []
    for a in analizados:
        if a.get("error"):
            rechazadas.append({"nombre": a["nombre"], "motivo": a["error"]})
            continue
        f = {k: v for k, v in a["ficha"].items() if k in FichaEntrada.model_fields}
        item = Confirmar(token=a["token"], nombre=a["nombre"], **{**f, "via": via, "campana": campana or f.get("campana", "")})
        e, dup = await _registrar(sesion, item, usuario, existentes)
        if e is None:
            duplicadas.append({"nombre": a["nombre"], **(dup or {})})
        else:
            creadas.append(e.id)
            nuevas.append(e)
    await sesion.commit()
    for e in nuevas:
        await despues_de_registrar(e, usuario.id)
        arch.ocr_despues(e.id)
    return {"creadas": creadas, "duplicadas": duplicadas, "rechazadas": rechazadas}


# --- una entrada ------------------------------------------------------------------------------


async def _vinculos(sesion: AsyncSession, e: Entrada) -> list[dict]:
    """Documentos propios relacionados con la entrada (el grafo de Qillqa, por «relaciones.v1»). La relación en que el
    RECIBIDO responde a un documento propio (entrada:M → doc:N, 2026-10-28) no es una respuesta nuestra: la muestra
    aparte la sección «Responde a nuestro documento»."""
    ids = {}
    for r in await puertos.relaciones_de(f"entrada:{e.id}"):
        if r["origen"] == f"entrada:{e.id}" and r["tipo"] == "responde":
            continue
        otro = r["origen"] if r["destino"] == f"entrada:{e.id}" else r["destino"]
        if otro.startswith("doc:") and otro[4:].isdigit():
            ids.setdefault(int(otro[4:]), r)
    if not ids:
        return []
    docs = await puertos.breves(list(ids))
    salida = []
    for did, r in ids.items():
        d = docs.get(did)
        if d is None:
            continue
        salida.append({**d, "tipo": r["tipo"], "fuente": r["fuente"], "contexto": r["contexto"], "relacion_id": r["id"], "rol": svc.rol_de(e, did)})
    return salida


@router.get("/{eid}")
async def ficha(
    eid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    e = await _entrada(sesion, eid)
    nombres = await _nombres(sesion, [e])
    # El texto ya no viaja (2026-10-31): el OCR va en el mismo PDF, que se lee y se busca; la búsqueda usa `texto`.
    return {
        **_resumen(e, nombres, svc.hoy_lima()),
        "mesa": (await _mesa(sesion, [e.id])).get(e.id) if e.via == "mesa_virtual" else None,
        "vinculos": await _vinculos(sesion, e),
        # Qué tiene YA en la Agenda y en Tareas, en vivo (2026-12-07, Edison: «un indicativo que me haga entender que ya
        # están en la agenda o en la tarea»). Lo del aviso de Telegram lo dice `EstadoTelegram` por su propio camino,
        # que además sabe si lo quitaron: la ficha no vuelve a preguntarlo.
        "vinculado": await plazos.lo_vinculado(e.id),
        "tiene_pdf": svc.ruta_de(e.archivo) is not None,
        "versiones": await _versiones(sesion, e.id),
        "archivos": await _archivos(sesion, e),
        "historia": svc.historia(e, nombres[0]),
        "eliminar": {"motivo": papelera.por_que_no(e, await papelera.ultimo_registro(sesion, e.registro_anio))},
        "proyecto_ley_ficha": dict(e.proyecto_ley or {}),
        "etiquetas_auto": (await _etq_automaticas(sesion, e)),
        # Elegir el tema del chat a mano o volver a la regla (2026-11-13, `temas.del_selector`).
        **temas_svc.del_selector(e),
    }


async def _etq_automaticas(sesion: AsyncSession, e: Entrada) -> list[dict]:
    from punku import etiquetas as etq

    return (await etq.automaticas_de(sesion, [e])).get(e.id, [])


# --- el proyecto de ley que trae (prompt 25, 2026-11-03) ---------------------------------------------------------------


class PegadoProyecto(BaseModel):
    texto: str = Field(min_length=1, max_length=60000)
    # Guardar sin contarlo en el chat (una corrección menor de lo ya compartido).
    compartir: bool = True


def _leer_proyecto(texto: str):
    """El bloque `proyecto-ley-recibido` leído por «pegado.v1»; 422 con los errores si no lo es."""
    pegado = puertos.pegado()
    le = pegado.interpretar(texto, (svc.FORMATO_PROYECTO_LEY,))
    if not le.valido:
        raise HTTPException(422, {"codigo": "pegado_invalido", "errores": le.errores, "avisos": le.avisos,
                                  "formatos": [f for f in pegado.formatos() if f["tipo"] == svc.FORMATO_PROYECTO_LEY]})
    return pegado, le


@router.post("/{eid}/proyecto-ley/leer")
async def leer_proyecto_ley(
    eid: int,
    datos: PegadoProyecto,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Vista previa del resultado del prompt 25 pegado en el recibido: la ficha, los avisos, las dudas y el mensaje del
    grupo que escribió la IA. No escribe nada."""
    _puede_escribir(usuario)
    await _entrada(sesion, eid)
    _, le = _leer_proyecto(datos.texto)
    return {"ficha": le.valores, "avisos": le.avisos, "dudas": le.dudas, "mensaje": svc.mensaje_sin_cerca(le.resto)}


@router.put("/{eid}/proyecto-ley")
async def guardar_proyecto_ley(
    eid: int,
    datos: PegadoProyecto,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Guarda la ficha del proyecto de ley en el recibido y, si `compartir`, la cuenta en el canal Proyectos de ley y en el
    grupo de Telegram (evento `entrada.proyecto_ley`, por las reglas de Qillqa). Se lee de nuevo aquí: lo que guarda el
    servidor es lo que dice el texto, no lo que mandó la pantalla."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    pegado, le = _leer_proyecto(datos.texto)
    guardado = svc.guardar_proyecto_ley(sesion, e, le.valores, le.resto, usuario.id, datos.compartir)
    await sesion.commit()
    try:   # la constancia de lo pegado, en el registro de Qillqa (si el anfitrión la ofrece)
        await pegado.constancia(usuario.id, svc.FORMATO_PROYECTO_LEY, datos.texto, le.valores, f"entrada:{e.id}",
                                version=le.version or 1, fuente=le.fuente or "yaml")
    except Exception as error:  # noqa: BLE001 — la ficha ya está guardada; la constancia no la deshace
        log.warning("Sin constancia del pegado del proyecto de ley de la entrada %s: %s", e.id, error)
    return {"proyecto_ley_ficha": guardado, "avisos": le.avisos}


@router.delete("/{eid}/proyecto-ley")
async def quitar_proyecto_ley(
    eid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Quita la ficha del proyecto de ley (se pegó en el recibido equivocado). Lo ya contado en el chat queda."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    e.proyecto_ley = {}
    punku_eventos.bitacora(sesion, usuario.id, "proyecto_ley", f"Recibido {e.id}: se quitó la ficha del proyecto de ley")
    await sesion.commit()
    return {"proyecto_ley_ficha": {}}


# --- eliminar a la papelera (2026-10-31) ------------------------------------------------------------------------------


@router.delete("/{eid}")
async def eliminar(
    eid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Lo lleva a la papelera (punku/papelera.py) para volver a subirlo: su fila y sus archivos se guardan `papelera.DIAS`
    días. Solo el último número de registro de su año; nunca lo de la mesa virtual ni lo que ya tiene respuesta."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    motivo = papelera.por_que_no(e, await papelera.ultimo_registro(sesion, e.registro_anio))
    if motivo:
        raise HTTPException(409, motivo)
    datos = _datos_evento(e)
    f = await papelera.eliminar(sesion, e, usuario.id)
    await sesion.flush()   # el número de la fila de la papelera, para la clave
    # Con la fila de la papelera en la clave (2026-11-12): eliminar, restaurar y volver a eliminar cuenta dos veces.
    punku_eventos.emitir(sesion, "entrada.eliminada", f"entrada:{eid}", datos, clave=f"entrada:{eid}:eliminada:{f.id}",
                         usuario_id=usuario.id)
    punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {f.etiqueta} a la papelera")
    await sesion.commit()
    return {"ok": True, "papelera_id": f.id, "etiqueta": f.etiqueta, "dias": papelera.DIAS}


@router.put("/{eid}/archivos/{aid}/principal")
async def hacer_principal(
    eid: int,
    aid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> list[dict]:
    """El anexo `aid` pasa a ser el documento principal y el principal de antes, un anexo en su lugar (2026-10-31: el
    resultado del prompt dice cuál es el principal). Lo de la mesa virtual no cambia: lo declaró el remitente."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    if e.via == "mesa_virtual":
        raise HTTPException(409, "En la mesa virtual el principal lo declaró el remitente: no se cambia.")
    a = await sesion.get(EntradaArchivo, aid)
    if a is None or a.entrada_id != eid:
        raise HTTPException(404, "Ese archivo no es de este documento recibido.")
    if a.sha256 and a.sha256 != e.sha256:
        otro = (await sesion.execute(select(Entrada.id).where(Entrada.sha256 == a.sha256, Entrada.id != eid))).first()
        if otro is not None:
            raise HTTPException(409, f"Ese archivo ya es el principal de otro recibido (n.º {otro[0]}).")
    # También QUÉ DOCUMENTO es cada uno (2026-11-08): el anexo que sube se lleva su ficha a `ficha_extra.ficha_principal`
    # (de ahí sale el nombre del principal en el visor y en la lista) y el que baja recibe la del principal de antes.
    sube = dict(a.ficha or {})
    extra = dict(e.ficha_extra or {})
    baja = dict(extra.get("ficha_principal") or ficha_de_entrada(e))
    if sube:
        extra["ficha_principal"] = sube
    else:
        extra.pop("ficha_principal", None)
    e.ficha_extra = extra
    a.ficha, a.origen_campos = baja, {}
    e.archivo, a.archivo = a.archivo, e.archivo
    e.nombre_original, a.nombre = (a.nombre or "")[:300], (e.nombre_original or "")[:300]
    e.bytes, a.bytes = a.bytes, e.bytes
    e.paginas, a.paginas = a.paginas, e.paginas
    if a.sha256:
        e.sha256, a.sha256 = a.sha256, e.sha256
    # También el TEXTO y su huella, el formato y el original (2026-11-08): antes se quedaban cruzados, y el recibido 10 de la
    # Mesa guardaba el texto del memorando mientras su PDF principal era el oficio; la búsqueda, los códigos y el contexto
    # de los prompts leían el documento equivocado.
    e.texto, a.texto = a.texto or "", e.texto or ""
    e.texto_huella, a.texto_huella = a.texto_huella or "", e.texto_huella or ""
    for campo in ("formato", "original"):
        if hasattr(e, campo) and hasattr(a, campo):
            ve, va = getattr(e, campo), getattr(a, campo)
            setattr(e, campo, va or ""), setattr(a, campo, ve or "")
    a.descripcion = ""
    await sesion.flush()
    await arch.ordenar(sesion, e)
    await sesion.commit()
    return await _archivos(sesion, e)


# --- las versiones del PDF (Raphi R6, 2026-10-27): junto al original, que nunca se toca -----------------------


def _version(v: EntradaVersion) -> dict:
    return {"id": v.id, "nombre": v.nombre, "archivo": Path(v.archivo).name, "bytes": v.bytes, "paginas": v.paginas,
            "creado_en": v.creado_en.isoformat() if v.creado_en else None}


async def _versiones(sesion: AsyncSession, eid: int) -> list[dict]:
    filas = (await sesion.execute(select(EntradaVersion).where(EntradaVersion.entrada_id == eid)
                                  .order_by(EntradaVersion.creado_en.desc(), EntradaVersion.id.desc()))).scalars().all()
    return [_version(v) for v in filas]


@router.post("/{eid}/versiones", status_code=201)
async def nueva_version(
    eid: int,
    archivo: UploadFile = File(...),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Otra versión del PDF del recibido (con OCR, sellada, comprimida, foliada), junto al original y sin tocarlo.
    El mismo PDF que el original no se guarda (409); el mismo que otra versión devuelve esa versión."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    if svc.ruta_de(e.archivo) is None:
        raise HTTPException(404, "El PDF original no está en el archivo documental: la versión no tiene junto a qué ir.")
    tmp = svc.carpeta_por_confirmar() / f".version-{uuid.uuid4().hex}.pdf"
    try:
        tam = 0
        with tmp.open("wb") as fh:
            while trozo := await archivo.read(1024 * 1024):
                tam += len(trozo)
                if tam > svc.MAX_PDF:
                    raise HTTPException(413, f"Pesa más de {svc.MAX_PDF // (1024 * 1024)} MB.")
                fh.write(trozo)
        with tmp.open("rb") as fh:
            if not svc.es_pdf(fh.read(8)):
                raise HTTPException(400, "Una versión del recibido tiene que ser un PDF.")
        sha = svc.huella(tmp)
        if sha == e.sha256:
            raise HTTPException(409, "Es el mismo PDF que el original.")
        ya = (await sesion.execute(select(EntradaVersion).where(EntradaVersion.entrada_id == eid,
                                                                EntradaVersion.sha256 == sha))).scalars().first()
        if ya is not None:
            return _version(ya)
        paginas = contar_paginas(tmp)
        exp = await arch.expediente_de(sesion, e)
        cabeza = exp or Path(e.archivo).stem.split("_")[0]
        rel = arch.mover_a(tmp, f"{Path(e.archivo).parent}/{arch.nombre_derivado('version', cabeza, arch.que_de_version(archivo.filename or ''))}")
    finally:
        tmp.unlink(missing_ok=True)
    v = EntradaVersion(entrada_id=eid, archivo=rel, nombre=Path(archivo.filename or "").name[:300], bytes=tam,
                       paginas=paginas, sha256=sha, creado_por=usuario.id)
    sesion.add(v)
    await sesion.commit()
    await sesion.refresh(v)
    return _version(v)


@router.get("/{eid}/versiones/{vid}/pdf")
async def pdf_version(
    eid: int,
    vid: int,
    peticion: Request,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> Response:
    v = await sesion.get(EntradaVersion, vid)
    if v is None or v.entrada_id != eid:
        raise HTTPException(404, "Esa versión no existe.")
    ruta = svc.ruta_de(v.archivo)
    if ruta is None:
        raise HTTPException(404, "El PDF de esta versión no está en el archivo documental.")
    return enviar_archivo(ruta, ruta.name, peticion=peticion)


class Cambio(BaseModel):
    std_numero: str | None = Field(None, max_length=20)
    documento: str | None = Field(None, max_length=300)
    # El laboratorio (2026-11-07): el tipo documental de la tipología y la ubicación. La web los mandaba desde el formulario
    # de la ficha y el modelo los dejaba caer sin aviso: el tipo que elegía la secretaria no se guardaba.
    tipo_documental: str | None = Field(None, max_length=60)
    departamento: str | None = Field(None, max_length=120)
    provincia: str | None = Field(None, max_length=120)
    distrito: str | None = Field(None, max_length=120)
    clase: str | None = None
    via: str | None = None
    dirigido: str | None = Field(None, max_length=20)
    destinatarios_total: int | None = Field(None, ge=0, le=100000)
    remitente: str | None = Field(None, max_length=300)
    remitente_cargo: str | None = Field(None, max_length=300)
    remitente_persona_id: int | None = None
    remitente_institucion_id: int | None = None
    fecha_documento: str | None = None
    fecha_recepcion: str | None = None
    asunto: str | None = None
    referencia: str | None = None
    resumen: str | None = None
    atencion: str | None = None
    categoria: str | None = None
    requiere_revision: bool | None = None
    responde_a_documento_id: int | None = None
    responde_a_destinatario: str | None = Field(None, max_length=300)
    pedido: str | None = None
    responsable_id: int | None = None
    plazo: str | None = None
    campana: str | None = Field(None, max_length=160)
    nota: str | None = None
    estado: str | None = None
    origen_campos: dict | None = None
    # Lo corrige una persona en la ficha (2026-11-11): el tipo de remitente, su sede y si llegó impreso. Y la entidad del
    # membrete (2026-12-07, Edison: «arriba en las opciones no tengo para actualizar esa data, con el correcto»): es lo que
    # el aviso al chat y a Telegram nombra, y el prompt la lee del papel, así que puede estar mal.
    remitente_tipo: str | None = Field(None, max_length=40)
    remitente_departamento: str | None = Field(None, max_length=80)
    remitente_institucion: str | None = Field(None, max_length=300)
    recibido_impreso: bool | None = None
    # La extracción estructurada (esquema 12, 2026-11-14) también al editar: volver a pegar el resultado del prompt en un
    # recibido ya registrado la guarda (antes se descartaba en silencio y la respuesta era 200), y su mapa va al grafo.
    extraccion: dict | None = None
    # Lo del registro revisado (esquema 14, 2026-11-14) también al corregir una ficha ya registrada: la naturaleza, el tipo de
    # respuesta, la finalidad de lo que se nos remite y la delegación (REC-2026-00204: lo dirigimos al rector y respondió la
    # decana). Se SUMAN a `ficha_extra` (punku/registro.py `del_pegado`), sin reemplazar lo demás que guarda.
    naturaleza: str | None = Field(None, max_length=40)
    respuesta_tipo: str | None = Field(None, max_length=40)
    dirigido_finalidad: str | None = Field(None, max_length=40)
    responde_a_dirigido_a: str | None = Field(None, max_length=300)
    responde_por_delegacion: bool | None = None
    # Volver a pegar el resultado del prompt (2026-11-17, REC-2026-00224): lo que la lectura (`/pegar`) propone y no es del
    # formulario, {ficha_extra, identificadores, fichas_anexos: {id del anexo: su ficha}}. REEMPLAZA lo del pegado anterior.
    pegado: dict | None = None


@router.put("/{eid}")
async def actualizar(
    eid: int,
    cambio: Cambio,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Corrige la ficha o la asigna. Solo viaja lo que cambia (`null` en responsable o
    remitente lo quita). Asignar a alguien una entrada nueva la pone «en atención»."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    datos = cambio.model_dump(exclude_unset=True)
    estado = datos.pop("estado", None)
    await aplicar_cambio(sesion, e, datos, usuario, estado, pegado=datos.pop("pegado", None))
    nombres = await _nombres(sesion, [e])
    return _resumen(e, nombres, svc.hoy_lima())


async def aplicar_cambio(sesion: AsyncSession, e: Entrada, datos: dict, usuario, estado: str | None = None,
                         pegado: dict | None = None) -> None:
    """El cambio de una ficha, una sola vez para la web (`PUT /{eid}`) y para el contrato «recibidos.v1» (el bot):
    valida, guarda solo lo que viaja en `datos`, asigna con su aviso y su evento, y deja el archivo y el chat al día.
    `usuario` es quien lo hace (`id` y `nombre_completo`); el permiso lo comprueba quien llama. Hace commit.
    `pegado`, lo del resultado del prompt vuelto a pegar que no es del formulario (`Cambio.pegado`): reemplaza lo del anterior."""
    if pegado:
        from punku import registro as reg

        datos["ficha_extra"] = reg.extra_repegado(e.ficha_extra or {}, pegado.get("ficha_extra") or {})
    datos = await _validar(sesion, datos)
    remitente_dicho = datos.pop("_remitente", {})
    if remitente_dicho:
        # Lo corrige una persona (2026-11-11): manda sobre lo del prompt y lo deducido; quitar el tipo lo deja por deducir.
        # Al volver a pegar, la base es la ficha ya rehecha: lo del pegado anterior no vuelve.
        extra = dict(datos["ficha_extra"]) if pegado else {**(e.ficha_extra or {}), **(datos.get("ficha_extra") or {})}
        for k in ("remitente_tipo", "remitente_departamento"):
            if k in remitente_dicho:
                extra[f"{k}_origen"] = "persona"
        if "remitente_tipo" in remitente_dicho:
            extra["remitente_tipo_confianza"] = "alta"
        extra.update(remitente_dicho)
        if not extra.get("remitente_tipo"):
            for k in ("remitente_tipo", "remitente_tipo_confianza", "remitente_tipo_origen"):
                extra.pop(k, None)
        datos["ficha_extra"] = extra
    if "tipo_documental" in datos:
        if datos["tipo_documental"] and datos["tipo_documental"] not in tipologia.tipos():
            raise HTTPException(422, f"El tipo documental «{datos['tipo_documental']}» no está en la tipología.")
        # Lo decidió una persona: ninguna pasada de la regla ni el OCR lo pisan.
        datos["origen_campos"] = {"tipo_documental": "persona", **(datos.get("origen_campos") or {})}
    if "std_numero" in datos and datos["std_numero"] and datos["std_numero"] != e.std_numero:
        otra = (await sesion.execute(select(Entrada.id).where(Entrada.std_numero == datos["std_numero"], Entrada.id != e.id))).first()
        if otra:
            raise HTTPException(409, f"El número STD {datos['std_numero']} ya está registrado (entrada {otra[0]}).")
    responsable_antes = e.responsable_id
    responde_antes = e.responde_a_documento_id
    if "responde_a_documento_id" in datos:
        # Decidido por una persona (2026-10-28): la propuesta, si había, ya no hace falta y ninguna pasada lo pisa.
        datos["responde_a_propuesto"], datos["responde_a_motivo"] = None, ""
        datos["origen_campos"] = {"responde_a": "persona", **(datos.get("origen_campos") or {})}
    if "pedido" in datos:
        # Corregido o quitado por una persona (2026-10-27): la señal de la regla ya no vale y ninguna pasada lo pisa.
        datos["pedido"] = datos["pedido"] or ""
        datos["pedido_senal"] = ""
        datos["origen_campos"] = {"pedido": "persona", **(datos.get("origen_campos") or {})}
    if "plazo" in datos and (datos["plazo"] or "") != (e.plazo or ""):
        # Un plazo cambiado a mano es FIJADO: si pasa, vence (2026-11-25, punku/plazos.py).
        datos["origen_campos"] = {"plazo": "persona", **(datos.get("origen_campos") or {})}
    if "origen_campos" in datos:
        datos["origen_campos"] = {**(e.origen_campos or {}), **datos["origen_campos"]}
    if "ficha_extra" in datos and not pegado:
        # Lo que la Mesa de Partes guarda ahí por su cuenta (los roles de los documentos vinculados, el cargo conciliado con
        # el Directorio; 2026-11-08) no lo pisa una ficha pegada.
        propio = {k: v for k, v in (e.ficha_extra or {}).items() if k in ("roles_vinculo", "cargo_conciliado", "ficha_principal", "agenda_evento")
                  # Lo que la Mesa de Partes sabe del remitente, del impreso y del tema (2026-11-11), salvo que lo cambie quien edita.
                  or (k.startswith(("remitente_", "recibido_impreso", "tema_aviso", "tema_motivo", "indicio_impreso"))
                      and k not in (datos["ficha_extra"] or {}))}
        datos["ficha_extra"] = {**(datos["ficha_extra"] or {}), **propio}
    for k, v in datos.items():
        setattr(e, k, valor_de_cambio(k, v))
    if estado:
        _texto_valido(estado, svc.ESTADOS, "Estado")
        cerrado_antes = e.estado not in svc.ESTADOS_ABIERTOS
        if estado == "archivada" and e.estado != "archivada":
            e.archivada_en = datetime.now(timezone.utc)
        if estado == "respondida" and e.estado != "respondida":
            e.respondida_en = datetime.now(timezone.utc)
        estado_antes, e.estado = e.estado, estado
        svc.anunciar_archivada(sesion, e, estado_antes, usuario.id)   # «Atendidos · Para conocimiento» (2026-11-09)
        # Cerrar o volver a abrir POR AQUÍ tiene que hacer lo mismo que «Archivar» y «Reabrir», que son el camino de
        # siempre (2026-12-07: las tres fases de la ficha pasan por este PUT, y antes de ellas nadie cerraba desde la
        # web sin usar aquellos botones). Lo que no se puede olvidar es el SEGUIMIENTO PÚBLICO de la mesa virtual: si
        # no se dice ahí, el remitente sigue leyendo «En revisión» de un trámite ya atendido. Y al reabrir, las dos
        # fechas de cierre se borran: un recibido abierto con `archivada_en` puesto miente a las cifras y al archivo.
        if estado in svc.ESTADOS_ABIERTOS and cerrado_antes:
            e.archivada_en = e.respondida_en = None
            await _mesa_sigue(sesion, e, "en_revision", "reabierto", "", usuario)
        elif estado == "archivada" and estado_antes != "archivada":
            await _mesa_sigue(sesion, e, "archivado", "archivado", "", usuario)
    if e.responsable_id and e.responsable_id != responsable_antes:
        if e.estado == "nueva":
            e.estado = "en_atencion"
        _avisar_asignacion(sesion, e, usuario)
        await _mesa_sigue(sesion, e, "en_revision", "revision", "", usuario, solo_desde="recibido")
        punku_eventos.emitir(sesion, "entrada.asignada", f"entrada:{e.id}", _datos_evento(e),
                             clave=f"entrada:{e.id}:asignada:{e.responsable_id}", usuario_id=usuario.id)
    if "plazo" in datos:
        e.aviso_vencida_en = None  # un plazo nuevo vuelve a avisar si vence
    if "responde_a_documento_id" in datos:
        await _responde_a_existe(e)
    # El tema, al día con lo que cambió (2026-11-11): si es otro, el aviso pasa al suyo con `puertos.propagar` de abajo.
    if remitente_dicho or {"remitente", "remitente_cargo", "via", "departamento", "categoria", "pedido",
                           "responde_a_documento_id", "ficha_extra"} & set(datos):
        from punku import etiquetas as etq
        from punku import temas

        antes, ahora, _, _ = await temas.asentar(e)
        await etq.poner_tipo_remitente(sesion, e)
        if antes != ahora:
            punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {e.id}: tema {antes} → {ahora}")
    # La revisión de la ficha contra su PDF (2026-11-17), al día con lo corregido: se va si ya corresponde.
    if {"remitente", "asunto", "documento"} & set(datos) and "revision_ficha" in (e.ficha_extra or {}):
        arch.revisar_ficha(e)
    if pegado:
        # Los códigos del pegado anterior se van (los de la regla y los de una persona se quedan) y cada anexo toma su ficha.
        await guardar_identificadores(sesion, e.id, [i for i in (pegado.get("identificadores") or []) if isinstance(i, dict)],
                                      reemplazar_origen="pegado")
        await _fichas_repegadas(sesion, e, pegado.get("fichas_anexos") or {})
    await sesion.commit()
    if {"remitente", "asunto", "documento"} & set(datos):
        await arch.ordenar_y_guardar(sesion, e)   # el nombre del PDF dice su tipo y número (punku/archivo.py)
    await despues_de_vincular(e, responde_antes, usuario.id)
    if "ficha_extra" in datos:
        await registrar_mapa(e)    # lo que la ficha prueba, al grafo de Qillqa (2026-11-14)
    await puertos.propagar(f"entrada:{e.id}")  # los mensajes del chat sobre el recibido, al día (2026-10-18), por «etiquetas.v1»


# Columnas numéricas que admiten «ninguno» (None): las de `_id` y la propuesta de «responde a» (2026-10-28: un None
# que se volvía '' tumbó con 500 el guardado de la ficha que vinculaba un recibido a su documento).
_NUMERICAS_NULAS = {"responde_a_propuesto", "destinatarios_total"}


def valor_de_cambio(campo: str, valor):
    """El valor que se guarda de un campo del `PUT`: None se queda en None en las columnas numéricas que lo admiten;
    en las de texto, None es la cadena vacía (pura)."""
    if valor is None and not (campo.endswith("_id") or campo in _NUMERICAS_NULAS):
        return ""
    return valor


class Nota(BaseModel):
    nota: str = ""


@router.post("/{eid}/archivar")
async def archivar(
    eid: int,
    datos: Nota | None = None,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Archiva la entrada (atendida sin oficio, solo para conocimiento, repetida…). No
    borra nada: se reabre cuando haga falta."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    await archivar_recibido(sesion, e, usuario, datos.nota if datos else "")
    return {"ok": True, "estado": e.estado}


async def archivar_recibido(sesion: AsyncSession, e: Entrada, usuario, nota: str = "",
                            nota_publica: str | None = None) -> None:
    """Archivar, una sola vez para la web y para el contrato «recibidos.v1»: el estado, su fecha, el anuncio de lo
    que era solo para conocimiento, el motivo en la nota y el seguimiento público de la mesa virtual. Hace commit.
    En la mesa virtual el remitente lee `nota_publica`; si no viaja (la web), lee la misma `nota` («Motivo (lo lee el
    remitente)»). El contrato la manda aparte (2026-11-10): lo que se escribe en el chat no se publica sin pedirlo."""
    estado_antes = e.estado
    e.estado = "archivada"
    e.archivada_en = datetime.now(timezone.utc)
    svc.anunciar_archivada(sesion, e, estado_antes, usuario.id)   # «Atendidos · Para conocimiento» (2026-11-09)
    texto = (nota or "").strip()
    if texto:
        e.nota = (f"{e.nota}\n" if e.nota else "") + f"Archivada: {texto}"
    publico = texto if nota_publica is None else nota_publica.strip()
    await _mesa_sigue(sesion, e, "archivado", "archivado", publico, usuario)
    await sesion.commit()


async def _mesa_sigue(sesion: AsyncSession, e: Entrada, estado: str, accion: str, nota: str, usuario: Usuario,
                     solo_desde: str = "") -> None:
    """Archivar, reabrir o asignar un recibido de la mesa virtual también lo dice en su seguimiento
    público (asignar solo lo pasa de «Recibido» a «En revisión»)."""
    if e.via != "mesa_virtual":
        return
    from punku import mesa_virtual as mv

    t = await mv.tramite_de_entrada(sesion, e.id)
    if t is None or t.estado == estado or (solo_desde and t.estado != solo_desde):
        return
    mv.poner_estado(t, None, estado)
    mv.movimiento(sesion, t, accion, nota, usuario_id=usuario.id)


@router.post("/{eid}/reabrir")
async def reabrir(
    eid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    await reabrir_recibido(sesion, e, usuario)
    return {"ok": True, "estado": e.estado}


async def reabrir_recibido(sesion: AsyncSession, e: Entrada, usuario) -> None:
    """Reabrir, una sola vez para la web y para el contrato «recibidos.v1»: vuelve a «en atención» si tiene
    responsable o respuesta, a «nueva» si no, y lo dice en el seguimiento de la mesa virtual. Hace commit."""
    e.estado = "en_atencion" if e.responsable_id or e.respuesta_documento_id else "nueva"
    e.archivada_en = None
    e.respondida_en = None
    await _mesa_sigue(sesion, e, "en_revision", "reabierto", "", usuario)
    await sesion.commit()


# --- los archivos de un recibido: el principal y sus anexos (2026-10-31) ------------------------------------------
# Edison: «llegan 3, 4, 5 o más archivos y deben estar en un solo lugar, no repartidos como documentos individuales».


def titulo_de_archivo(documento: str, descripcion: str, nombre: str) -> str:
    """Cómo se llama un archivo en la pastilla del visor y en la lista (2026-11-08): el documento que es («Informe N°
    000106-2026-GRA/DREA-UGELSUC-A-GMO»), o su descripción, o el nombre con que llegó."""
    from punku.texto import nombre_documento

    return nombre_documento(documento or "") or (descripcion or "").strip() or Path(nombre or "").stem


def _archivo(a: EntradaArchivo, eid: int, propios: dict[str, dict] | None = None) -> dict:
    documento = (a.ficha or {}).get("documento", "")
    return {"id": a.id, "orden": a.orden, "nombre": a.nombre or Path(a.archivo).name, "descripcion": a.descripcion or "",
            "titulo": titulo_de_archivo(documento, a.descripcion or "", a.nombre or Path(a.archivo).name),
            # Un oficio NUESTRO que el remitente devolvió adjunto y que ya está vinculado (2026-11-08): no es un anexo de
            # tercero; la lista ofrece quitarlo.
            "propio": (propios or {}).get(_clave_numero(documento)),
            "bytes": a.bytes, "paginas": a.paginas, "ruta": f"/api/entradas/{eid}/archivos/{a.id}/pdf", "principal": False,
            "tipo": "pdf", "editable": True, "en_disco": Path(a.archivo).name,
            # Su ficha propia, su formato y su original (2026-11-07).
            "ficha": a.ficha or {}, "origen_campos": a.origen_campos or {}, "formato": a.formato or "pdf",
            "original": f"/api/entradas/{eid}/archivos/{a.id}/original" if a.original else "",
            # Enlazado a la norma de la biblioteca Calibre (2026-11-18): el mismo archivo, sin copia.
            "calibre_id": getattr(a, "calibre_id", None),
            "tipo_documental_etiqueta": tipologia.etiqueta_tipo((a.ficha or {}).get("tipo_documental", "")) if (a.ficha or {}).get("tipo_documental") else ""}


_ROTULO_MESA = {"anexo": "Anexo", "subsanacion": "Subsanación", "respuesta": "Respuesta de la entidad"}


async def _archivos(sesion: AsyncSession, e: Entrada) -> list[dict]:
    """El principal y sus anexos, en orden: lo que recorre el visor. Lo que llegó por la mesa virtual suma lo que
    presentó el remitente (anexos, subsanaciones) y la respuesta que se le entregó: se ven, no se editan (2026-10-31)."""
    anexos = (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id)
                                   .order_by(EntradaArchivo.orden, EntradaArchivo.id))).scalars().all()
    propios = await _propios(e)
    principal = {"id": 0, "orden": 0, "nombre": e.nombre_original or Path(e.archivo or "").name, "descripcion": "Documento principal",
                 "titulo": titulo_de_archivo(((e.ficha_extra or {}).get("ficha_principal") or {}).get("documento") or e.documento or "", "", ""),
                 # Un principal que es solo un enlace (2026-11-08, Edison: «no puede ser que el principal sea un enlace»).
                 "solo_enlace": solo_enlace(e.texto or ""),
                 "bytes": e.bytes, "paginas": e.paginas, "ruta": f"/api/entradas/{e.id}/pdf", "principal": True,
                 "tipo": "pdf", "editable": False, "en_disco": Path(e.archivo or "").name,
                 "formato": getattr(e, "formato", "") or "pdf", "original": f"/api/entradas/{e.id}/original" if getattr(e, "original", "") else ""}
    mesa, rutas_mesa = [], []
    if e.via == "mesa_virtual":
        t = (await sesion.execute(select(MesaTramite).where(MesaTramite.entrada_id == e.id))).scalar()
        if t is not None:
            filas = (await sesion.execute(select(MesaArchivo).where(MesaArchivo.tramite_id == t.id, MesaArchivo.clase != "principal")
                                          .order_by(MesaArchivo.creado_en, MesaArchivo.id))).scalars().all()
            mesa = [{"id": -m.id, "orden": 0, "nombre": m.nombre or Path(m.archivo).name,
                     "descripcion": _ROTULO_MESA.get(m.clase, m.clase.capitalize()) + (" · fuera de plazo" if m.fuera_de_plazo else ""),
                     "bytes": m.bytes, "paginas": m.paginas, "ruta": f"/api/mesa-virtual/archivos/{m.id}", "principal": False,
                     "tipo": m.tipo or "pdf", "editable": False, "en_disco": Path(m.archivo).name} for m in filas]
            rutas_mesa = [m.archivo for m in filas]
    salida = [principal, *mesa, *(_archivo(a, e.id, propios) for a in anexos)]
    # El tamaño que se muestra es el de DISCO (2026-11-30, el peso de lo recibido): el de la base se queda atrás cuando
    # el OCR reescribe el PDF, y lo que se revisa para comprimir no puede mentir.
    await _pesar_en_disco(salida, [e.archivo, *rutas_mesa, *(a.archivo for a in anexos)])
    return salida


async def _pesar_en_disco(filas: list[dict], rutas: list[str]) -> None:
    """Pone en cada fila lo que el archivo ocupa AHORA (`bytes`); si difiere de lo guardado, deja ese en `bytes_base`.
    Lo que la ficha nombra y no está en disco queda en 0 y con `falta`: no se inventa un tamaño."""
    import asyncio

    def pesar() -> list[tuple[int, bool] | None]:
        medidos: list[tuple[int, bool] | None] = []
        for r in rutas:
            ruta = arch.absoluta(r)
            try:
                st = ruta.stat() if ruta is not None else None
            except OSError:
                st = None
            # Un enlace duro (la norma que ya estaba en la biblioteca, 2026-11-18) no ocupa espacio propio.
            medidos.append((st.st_size, st.st_nlink > 1) if st is not None else None)
        return medidos

    for fila, medido in zip(filas, await asyncio.to_thread(pesar)):
        if medido is None:
            fila["bytes_base"], fila["bytes"], fila["falta"] = fila.get("bytes", 0), 0, True
            continue
        tam, enlazado = medido
        if enlazado:
            fila["enlazado"] = True
        if tam != fila.get("bytes"):
            fila["bytes_base"], fila["bytes"] = fila.get("bytes", 0), tam


def _clave_numero(documento: str) -> str:
    """«OFICIO MÚLTIPLE N°0014-2026-2027-ABC-CD/CRP» y «Oficio Múltiple N° 0014-2026-2027-ABC-CD/CRP» → la misma clave:
    el código tras el número, sin ceros a la izquierda ni signos (pura)."""
    import re

    from punku.texto import _sin_tilde

    m = re.search(r"\bN\s*[°º.o]*\s*[°º]?\s*(\S.*)$", documento or "", re.IGNORECASE)
    if not m:
        return ""
    tipo = re.sub(r"[^a-z]", "", _sin_tilde(documento[:m.start()]).lower())
    codigo = re.sub(r"[^0-9A-Z]", "", m.group(1).upper()).lstrip("0")
    return f"{tipo}:{codigo}" if len(codigo) >= 6 else ""


def solo_enlace(texto: str) -> bool:
    """El documento es solo un enlace (una hoja con la dirección de una carpeta en la nube): poco texto y una URL (pura)."""
    import re

    t = re.sub(r"\s+", " ", texto or "").strip()
    return bool(re.search(r"https?://", t)) and len(re.sub(r"https?://\S+", "", t)) < 160


async def _propios(e: Entrada) -> dict[str, dict]:
    """Los documentos propios vinculados al recibido (al que responde y los que lo atienden), por la clave de su número."""
    ids = {i for i in (e.responde_a_documento_id, e.respuesta_documento_id) if i}
    ids |= set(svc.roles_vinculo(e))
    if not ids:
        return {}
    try:
        breves = await puertos.documentos().breves(sorted(ids))
    except Exception:  # noqa: BLE001
        return {}
    return {k: {"id": d["id"], "numero": d.get("numero", "")} for d in breves.values()
            if (k := _clave_numero(d.get("numero", "")))}


# Lo que la ficha de un ARCHIVO dice de él como documento (2026-11-07): las mismas claves que la ficha del recibido.
CAMPOS_FICHA_ARCHIVO = svc.CAMPOS_FICHA_ARCHIVO


def ficha_de_entrada(e: Entrada) -> dict:
    """La ficha de un recibido como ficha de archivo (al unirlo a otro, el anexo sigue diciendo qué documento es)."""
    return {k: getattr(e, k) for k in CAMPOS_FICHA_ARCHIVO if isinstance(getattr(e, k, None), str) and getattr(e, k)}


class Parte:
    """Un archivo que se suma a un recibido: su PDF de lectura, el nombre con que llegó, qué contiene y, si no era PDF, su
    original, su formato y su texto fiel (2026-11-07); `ficha`, lo que se sabe de él como documento; `calibre_id`, el libro
    de la biblioteca al que se enlaza en vez de guardar la copia (una norma, 2026-11-18)."""

    def __init__(self, ruta: Path, nombre: str = "", descripcion: str = "", original: Path | None = None,
                 formato: str = "pdf", fiel: str = "", ficha: dict | None = None, calibre_id: int | None = None) -> None:
        self.ruta, self.nombre, self.descripcion = ruta, nombre, descripcion
        self.original, self.formato, self.fiel, self.ficha = original, formato or "pdf", fiel or "", dict(ficha or {})
        self.calibre_id = calibre_id


def _libro_para_enlazar(p: Parte) -> tuple[Path | None, str, str]:
    """(el PDF de la biblioteca, su título, por qué no) para la parte que pide enlazarse (2026-11-18). Solo un PDF que
    llegó como PDF; la ruta la da la biblioteca, nunca la web."""
    if not p.calibre_id or p.original is not None or p.formato != "pdf":
        return None, "", ""
    libro = puertos.pdf_de_biblioteca(p.calibre_id)
    if not libro:
        return None, "", f"La biblioteca no tiene el PDF del libro {p.calibre_id} (o no está disponible): se guardó la copia recibida."
    motivo = arch.por_que_no_enlazar(libro.get("ruta"))
    return (None if motivo else Path(libro["ruta"])), str(libro.get("titulo") or ""), motivo


async def _sumar_anexos(sesion: AsyncSession, e: Entrada, partes: list[Parte], usuario_id: int | None) -> int:
    """Suma al recibido los archivos de `partes` como anexos, después de los que ya tiene, en la carpeta del recibido y con
    su nombre de la convención (punku/archivo.py), con su original, su texto, su huella y sus identificadores. No hace
    commit."""
    import asyncio

    if not partes:
        return 0
    exp = await arch.expediente_de(sesion, e)
    # Sin número aún (lo registrado antes de la convención, hasta migrarlo): junto a su principal.
    carpeta = arch.carpeta_de(exp, *arch.fechas_de(e)) if exp else str(Path(e.archivo).parent)
    cabeza = exp or Path(e.archivo).stem.split("_")[0] or f"n{e.id}"
    ultimo = (await sesion.execute(select(func.max(EntradaArchivo.orden)).where(EntradaArchivo.entrada_id == e.id))).scalar() or 0
    textos = []
    for i, p in enumerate(partes, start=ultimo + 1):
        ruta, nombre, descripcion = p.ruta, p.nombre, p.descripcion
        # La norma que ya está en la biblioteca (2026-11-18): un enlace duro a su PDF, y sus datos son los de ese PDF.
        libro, libro_titulo, sin_enlace = await asyncio.to_thread(_libro_para_enlazar, p)
        leer = libro or ruta
        sha = await asyncio.to_thread(svc.huella, p.original or leer)
        paginas = await asyncio.to_thread(contar_paginas, leer)
        tam = leer.stat().st_size
        texto = await asyncio.to_thread(svc.texto_pdf, leer, 30)
        if p.fiel:
            texto = f"{texto}\n{p.fiel}" if texto.strip() else p.fiel
        textos.append(texto)
        destino = f"{carpeta}/{arch.nombre_derivado('anexo', cabeza, descripcion or Path(nombre or 'anexo').stem, i)}"
        rel, calibre_id = "", None
        if libro is not None:
            try:
                rel = await asyncio.to_thread(arch.enlazar_a, libro, destino)
                calibre_id = p.calibre_id
                recibido = await asyncio.to_thread(svc.huella, ruta)
                ruta.unlink(missing_ok=True)   # la copia en espera: lo guardado es la de la biblioteca
                punku_eventos.bitacora(sesion, usuario_id, "entradas", f"Recibido {e.id}: «{nombre}» enlazado a la biblioteca, "
                                       f"Calibre #{calibre_id} «{libro_titulo}»" + ("" if recibido == sha else " (la versión de la biblioteca; la recibida era otra)"))
            except OSError as error:
                sin_enlace = f"No se pudo enlazar a la biblioteca ({error.__class__.__name__}): se guardó la copia recibida."
                sha, tam = await asyncio.to_thread(svc.huella, ruta), ruta.stat().st_size
                paginas = await asyncio.to_thread(contar_paginas, ruta)
                texto = await asyncio.to_thread(svc.texto_pdf, ruta, 30)
                textos[-1] = texto
        if sin_enlace:
            log.warning("Mesa de Partes, recibido %s, «%s»: %s", e.id, nombre, sin_enlace)
            punku_eventos.bitacora(sesion, usuario_id, "entradas", f"Recibido {e.id}: «{nombre}» no se enlazó a la biblioteca. {sin_enlace}")
        if not rel:
            rel = await asyncio.to_thread(arch.mover_a, ruta, destino)
        rel_original = await asyncio.to_thread(arch.mover_a, p.original, arch.ruta_original(rel, p.formato)) if p.original else ""
        ficha = dict(p.ficha)
        if not ficha.get("tipo_documental"):
            tipo = ({"hoja": "hoja_calculo", "presentacion": "presentacion"}.get(formatos.familia_de(f".{p.formato}"), "") if not ficha.get("documento") else "") \
                or tipologia.proponer(texto, str(ficha.get("asunto") or descripcion or ""), "", str(ficha.get("documento") or ""))[0]
            if tipo:
                ficha["tipo_documental"] = tipo
        a = EntradaArchivo(entrada_id=e.id, orden=i, archivo=rel, nombre=(nombre or "")[:300],
                           descripcion=(descripcion or "")[:500], bytes=tam, paginas=paginas, sha256=sha, creado_por=usuario_id,
                           texto=texto[:200_000], texto_huella=dupl.huella_texto(texto), formato=p.formato, original=rel_original,
                           ficha=ficha, origen_campos={k: "pegado" for k in p.ficha} if p.ficha else {}, calibre_id=calibre_id)
        sesion.add(a)
        await sesion.flush()
        await guardar_identificadores(sesion, e.id, idents.extraer(texto), archivo_id=a.id)
    # Lo que dicen los anexos también se encuentra con el buscador (cada uno tras «\n\n\x1e»: el principal se sabe dónde acaba).
    e.texto = ((e.texto or "") + "".join(f"\n\n\x1e{t}" for t in textos if t))[:200_000]
    await sesion.flush()
    await arch.ordenar(sesion, e)   # el principal a la carpeta y cada número en su lugar
    return len(partes)


# --- separar un PDF con varios documentos y el expediente en un PDF (2026-11-08) ------------------------------------
# Edison: «una entidad envía varios documentos en un solo PDF: que se separen solos al subir»; «que la mesa de partes me
# permita descargar esos documentos en un solo PDF como expediente, eligiendo con qué adjuntos». punku/separar.py.


class SegmentoIn(BaseModel):
    desde: int
    hasta: int
    encabezado: str = ""
    propio: bool = False


class Separacion(BaseModel):
    segmentos: list[SegmentoIn]


def _ruta_de_archivo(e: Entrada, a: EntradaArchivo | None) -> Path:
    ruta = svc.ruta_de(a.archivo if a is not None else e.archivo)
    if ruta is None or ruta.suffix.lower() != ".pdf":
        raise HTTPException(404, "Ese archivo no está en el archivo documental o no es un PDF.")
    return ruta


async def _archivo_de(sesion: AsyncSession, e: Entrada, aid: int) -> EntradaArchivo | None:
    if not aid:
        return None
    a = await sesion.get(EntradaArchivo, aid)
    if a is None or a.entrada_id != e.id:
        raise HTTPException(404, "Ese archivo no es de este documento recibido.")
    return a


@router.get("/{eid}/archivos/{aid}/separacion")
async def propuesta_de_separacion(eid: int, aid: int, _: Usuario = Depends(usuario_actual),
                                  sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los documentos que trae el PDF (aid 0 = el principal), para revisarlos antes de separar."""
    import asyncio

    from punku import separar as sep

    e = await _entrada(sesion, eid)
    ruta = _ruta_de_archivo(e, await _archivo_de(sesion, e, aid))
    paginas = await asyncio.to_thread(sep.leer, ruta)
    segmentos = sep.proponer(paginas, config.siglas)
    return {"paginas": len(paginas), "segmentos": [s.como_dict() for s in segmentos], "separable": sep.separables(segmentos)}


async def separar_archivo(sesion: AsyncSession, e: Entrada, a: EntradaArchivo | None, segmentos: list, usuario_id: int | None) -> dict:
    """Separa el PDF (el principal o el anexo `a`) en sus documentos: el primero queda en su lugar, los demás entran como
    anexos justo después (con su número como nombre) y los de la entidad no se suman (ya están vinculados). El PDF tal como
    llegó queda como versión «Recibido completo». Sin commit."""
    import asyncio
    import shutil

    from punku import separar as sep

    segs = [s if isinstance(s, sep.Segmento) else sep.Segmento(s.desde, s.hasta, s.encabezado, s.propio) for s in segmentos]
    ruta = _ruta_de_archivo(e, a)
    total = await asyncio.to_thread(contar_paginas, ruta)
    if len(segs) < 2 or segs[0].desde != 1 or segs[-1].hasta != total or any(
            x.hasta < x.desde or (k and x.desde != segs[k - 1].hasta + 1) for k, x in enumerate(segs)):
        raise HTTPException(422, "Los documentos tienen que cubrir todas las páginas, en orden y sin cruzarse.")
    if segs[0].propio:
        raise HTTPException(422, "El primer documento no puede ser uno de la entidad.")
    tmpdir = svc.carpeta_por_confirmar()
    partes = await asyncio.to_thread(sep.cortar, ruta, segs, tmpdir)
    try:
        # 1) Lo que llegó, completo, como versión (no se pierde nada; la mesa virtual y el STD lo entregaron así).
        exp = await arch.expediente_de(sesion, e)
        cabeza = exp or Path(e.archivo).stem.split("_")[0]
        copia = tmpdir / f".completo-{uuid.uuid4().hex}.pdf"
        await asyncio.to_thread(shutil.copyfile, ruta, copia)
        que = "recibido-completo" if a is None else f"anexo-{a.orden:02d}-completo"
        rel_v = await asyncio.to_thread(arch.mover_a, copia, f"{Path(e.archivo).parent}/{arch.nombre_derivado('version', cabeza, que)}")
        sesion.add(EntradaVersion(entrada_id=e.id, archivo=rel_v, nombre=f"Recibido completo, antes de separar{'' if a is None else f' (anexo {a.orden})'}.pdf",
                                  bytes=copia.stat().st_size if copia.exists() else ruta.stat().st_size, paginas=total,
                                  sha256=await asyncio.to_thread(svc.huella, svc.ruta_de(rel_v) or ruta), creado_por=usuario_id))
        # 2) El primer documento queda en su lugar (la huella del recibido sigue siendo la de lo que llegó). Con un nombre
        # nuevo y un rename (2026-11-18): si era la norma enlazada a la biblioteca, el enlace se suelta y Calibre no cambia.
        await asyncio.to_thread(arch.reemplazar, partes[0], ruta)
        texto1 = await asyncio.to_thread(svc.texto_pdf, ruta, 30)
        if a is None:
            e.paginas, e.bytes = segs[0].hasta, ruta.stat().st_size
            principal_texto = texto1
            if segs[0].encabezado and nombre_documento(e.documento or "") != segs[0].encabezado:
                extra = dict(e.ficha_extra or {})
                extra["ficha_principal"] = {**(extra.get("ficha_principal") or {}), "documento": segs[0].encabezado}
                e.ficha_extra = extra
        else:
            a.paginas, a.bytes, a.texto = segs[0].hasta, ruta.stat().st_size, texto1[:200_000]
            if segs[0].encabezado and not (a.ficha or {}).get("documento"):
                a.ficha = {**(a.ficha or {}), "documento": segs[0].encabezado}
        # 3) Los demás documentos de la entidad, como anexos; los de la entidad, fuera.
        nuevas, propios = [], []
        for s, p in zip(segs[1:], partes[1:]):
            if s.propio:
                propios.append(s)
                p.unlink(missing_ok=True)
                continue
            descripcion = s.encabezado or f"Anexos de las páginas {s.desde} a {s.hasta}"
            nuevas.append(Parte(p, nombre=f"{descripcion}.pdf", descripcion="" if s.encabezado else descripcion,
                                ficha=await _ficha_de_parte(p, s.encabezado) if s.encabezado else {}))
        antes = [x.id for x in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id)
                                                     .order_by(EntradaArchivo.orden, EntradaArchivo.id))).scalars()]
        await _sumar_anexos(sesion, e, nuevas, usuario_id)
        todos = (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id))).scalars().all()
        nuevos_ids = [x.id for x in sorted(todos, key=lambda x: (x.orden, x.id)) if x.id not in antes]
        posicion = 0 if a is None else antes.index(a.id) + 1
        orden = antes[:posicion] + nuevos_ids + antes[posicion:]
        por_id = {x.id: x for x in todos}
        for i, x in enumerate(orden, start=1):
            por_id[x].orden = i
        # El texto del recibido: el principal y, tras «\x1e», cada anexo (lo que lee el buscador).
        if a is None:
            textos = [por_id[x].texto or "" for x in orden]
            e.texto = (principal_texto + "".join(f"\n\n\x1e{t}" for t in textos if t))[:200_000]
        nota = f"Separado en {len(segs) - len(propios)} documentos ({', '.join(s.encabezado or f'págs. {s.desde}-{s.hasta}' for s in segs if not s.propio)})"
        if propios:
            nota += "; no se sumó lo que es de la entidad: " + ", ".join(f"{s.encabezado} (págs. {s.desde}-{s.hasta})" for s in propios)
        e.nota = "\n".join(x for x in (e.nota, f"{nota}. El PDF tal como llegó está en Versiones ({datetime.now().date().isoformat()}).") if x)
        extra = dict(e.ficha_extra or {})
        extra.setdefault("separado", []).append({"archivo": 0 if a is None else a.id, "segmentos": [s.como_dict() for s in segs]})
        e.ficha_extra = extra
        await sesion.flush()
        await arch.ordenar(sesion, e)
        return {"separados": len(segs) - len(propios), "propios": len(propios)}
    finally:
        for p in partes:
            p.unlink(missing_ok=True)


def _clase_de_encabezado(encabezado: str) -> str:
    """«Informe Técnico N° …» → informe_tecnico; «Oficio Múltiple N° …» → oficio (pura)."""
    t = svc.normalizar(encabezado)
    for prefijo, clase in (("informe tecnico", "informe_tecnico"), ("oficio", "oficio"), ("informe", "informe"), ("memorand", "memorando"),
                           ("carta", "carta"), ("resolucion", "resolucion"), ("acta", "acta"), ("solicitud", "solicitud")):
        if t.startswith(prefijo):
            return clase
    return ""


async def _ficha_de_parte(ruta: Path, encabezado: str) -> dict:
    """Lo que se lee de un documento separado, por reglas (fecha, asunto literal sin gritos, referencia, clase): la ficha del
    anexo que sale de separar. El remitente no se adivina aquí (lo dice el prompt o una persona)."""
    import asyncio

    texto = await asyncio.to_thread(svc.texto_pdf, ruta, 6)
    ficha = {"documento": encabezado}
    # Solo lo que el documento DICE (el asunto rotulado, la referencia, la fecha): nada sale del nombre del archivo.
    valores = {"clase": _clase_de_encabezado(encabezado) or svc.clase_de(texto), "asunto": svc.extraer_asunto(texto),
               "referencia": svc.extraer_referencia(texto), "fecha_documento": svc.extraer_fecha(texto)}
    for k, v in valores.items():
        if v:
            ficha[k] = svc.normalizar_asunto(v) if k == "asunto" else v
    return ficha


@router.post("/{eid}/archivos/{aid}/separar")
async def separar(eid: int, aid: int, datos: Separacion, usuario: Usuario = Depends(usuario_actual),
                  sesion: AsyncSession = Depends(obtener_sesion_punku)) -> list[dict]:
    """Separa el PDF en los documentos que la persona confirmó (la propuesta, ajustada)."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    if e.via == "mesa_virtual" and not aid:
        raise HTTPException(409, "En la mesa virtual el principal lo declaró el remitente: se separan sus anexos, no él.")
    r = await separar_archivo(sesion, e, await _archivo_de(sesion, e, aid), datos.segmentos, usuario.id)
    await sesion.commit()
    return await _archivos(sesion, e) if r else []


async def separar_automatico(sesion: AsyncSession, e: Entrada) -> int:
    """Tras registrar (y tras el OCR), separa sola lo que trae varios documentos: el principal y cada anexo, una vez
    (2026-11-08). Lo de la mesa virtual, no (lo declaró el remitente). → cuántos archivos se separaron. Sin commit."""
    import asyncio

    from punku import separar as sep

    if e.via == "mesa_virtual" or (e.ficha_extra or {}).get("separado"):
        return 0
    hechos = 0
    objetivos: list[EntradaArchivo | None] = [None, *(await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id)
                                                                         .order_by(EntradaArchivo.orden))).scalars().all()]
    for a in objetivos:
        ruta = svc.ruta_de(a.archivo if a is not None else e.archivo)
        # Lo enlazado a la biblioteca (una norma, 2026-11-18) no se separa solo: separarlo lo copiaría.
        if ruta is None or ruta.suffix.lower() != ".pdf" or arch.enlazado(ruta):
            continue
        segs = sep.proponer(await asyncio.to_thread(sep.leer, ruta), config.siglas)
        if sep.separables(segs) and not segs[0].propio:
            await separar_archivo(sesion, e, a, segs, None)
            hechos += 1
    if not hechos:
        e.ficha_extra = {**(e.ficha_extra or {}), "separado": []}
    return hechos


@router.get("/{eid}/expediente")
async def expediente(eid: int, ids: str = "", usuario: Usuario = Depends(usuario_actual),
                     sesion: AsyncSession = Depends(obtener_sesion_punku)) -> Response:
    """Un PDF con el principal (id 0) y los anexos elegidos, en el orden en que vienen (Edison: «descargar los documentos
    en un solo PDF como expediente, eligiendo los adjuntos»). No se guarda: se arma y se entrega."""
    import asyncio

    import pymupdf

    e = await _entrada(sesion, eid)
    lista = await _archivos(sesion, e)
    pedidos = {int(x) for x in ids.split(",") if x.strip().lstrip("-").isdigit()} if ids else {x["id"] for x in lista}
    elegidos = [x for x in lista if x["id"] in pedidos and (x.get("tipo") or "pdf") == "pdf"]
    if not elegidos:
        raise HTTPException(422, "Elija al menos un archivo PDF.")
    rutas = []
    for x in elegidos:
        if x["id"] == 0:
            rutas.append(svc.ruta_de(e.archivo))
        elif x["id"] > 0:
            a = await sesion.get(EntradaArchivo, x["id"])
            rutas.append(svc.ruta_de(a.archivo) if a else None)
        else:
            m = await sesion.get(MesaArchivo, -x["id"])
            rutas.append(svc.ruta_de(m.archivo) if m else None)

    def unir() -> bytes:
        salida = pymupdf.open()
        for r in rutas:
            if r is not None and r.suffix.lower() == ".pdf":
                with pymupdf.open(r) as d:
                    salida.insert_pdf(d)
        datos_pdf = salida.tobytes(garbage=1, deflate=True)
        salida.close()
        return datos_pdf

    contenido = await asyncio.to_thread(unir)
    exp = await arch.expediente_de(sesion, e) or f"recibido-{e.id}"
    nombre = f"EXP-{exp}.pdf"
    return Response(contenido, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"', "Cache-Control": "no-store"})


class Reenvio(BaseModel):
    """«Volver a enviar a Telegram» (2026-11-15): lo que se revisó del aviso y de la ficha, dónde, cuándo y si cita uno anterior."""
    # naturaleza, respuesta_tipo, aviso_prioridad, aviso_accion: quedan en el recibido.
    ajuste: dict = Field(default_factory=dict)
    # atencion, plazo: la ficha misma (el aviso y lo registrado no se contradicen).
    cambios: dict = Field(default_factory=dict)
    # El texto escrito a mano (solo para este envío) y el tema (vacío: el que le da la Mesa de Partes).
    texto: str = Field("", max_length=4000)
    tema: str = Field("", max_length=60)
    responde_a_id: int | None = None
    # «AAAA-MM-DDTHH:MM», hora de aquí; vacío = ahora.
    programar_para: str = Field("", max_length=40)


async def _avisos_del_chat(eid: int) -> list[dict]:
    """Los avisos VIGENTES del chat sobre el recibido («redaccion.v1»), del más nuevo al más viejo; [] si no hay o si el
    anfitrión no los sabe. Un aviso que alguien borró del chat ya no está aquí: por eso la ficha puede decir que no hay."""
    redaccion = opcional("redaccion.v1")
    if redaccion is None or "avisos_de_recibido" not in dir(redaccion):
        return []
    try:
        return list(await redaccion.avisos_de_recibido(f"entrada:{eid}") or [])
    except Exception:  # noqa: BLE001
        log.warning("No se pudieron leer los avisos del chat del recibido %s.", eid, exc_info=True)
        return []


@router.get("/{eid}/aviso/mensajes")
async def avisos_anteriores(eid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los avisos del chat sobre el recibido (la línea de Telegram de la ficha y, al volver a enviarlo, cuál citar), lo
    programado si hay, y si su copia del grupo se puede quitar desde aquí."""
    e = await _entrada(sesion, eid)
    redaccion = opcional("redaccion.v1")
    from punku import aviso

    return {"mensajes": await _avisos_del_chat(e.id), "programado": (e.ficha_extra or {}).get(aviso.PROGRAMADO),
            "disponible": redaccion is not None and "reenviar_recibido" in dir(redaccion),
            # Si la copia del grupo se puede quitar desde aquí, y por qué no (2026-12-07): la línea de Telegram de la ficha.
            "telegram": await aviso.gobierno_telegram()}


class QuitarDeTelegram(BaseModel):
    """Cuál de los avisos del recibido deja de verse en el grupo de Telegram (2026-12-07)."""
    mensaje_id: int


@router.post("/{eid}/aviso/quitar")
async def quitar_aviso_de_telegram(eid: int, datos: QuitarDeTelegram, usuario: Usuario = Depends(usuario_actual),
                                   sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Saca del grupo de Telegram la copia de un aviso de este recibido y NO CAMBIA NADA MÁS: el aviso sigue en el chat y el
    documento, igual (2026-12-07, Edison, tras el «Delete all from Qillqa» que borró todos los mensajes del bot). Queda en la
    bitácora quién lo quitó. → {quitado, motivo}."""
    from punku import aviso

    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    try:
        r = await aviso.quitar_de_telegram(e.id, datos.mensaje_id)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if r["quitado"]:
        punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {e.id}: el aviso {datos.mensaje_id} se quitó de Telegram")
        await sesion.commit()
    return r


@router.post("/{eid}/aviso/reenviar")
async def reenviar_aviso(eid: int, datos: Reenvio, usuario: Usuario = Depends(usuario_actual),
                         sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Guarda lo revisado (la naturaleza, la prioridad y la acción del aviso; la atención y el plazo de la ficha) y manda el
    aviso ahora o lo deja programado. → {enviado: {mensaje_id, canal}} o {programado: {...}}."""
    from punku import aviso
    from punku import registro as reg

    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    momento = None
    if datos.programar_para.strip():
        try:
            momento = aviso.momento_programado(datos.programar_para)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
    ajuste = {k: v for k, v in (datos.ajuste or {}).items() if k in ("naturaleza", "respuesta_tipo", "aviso_prioridad", "aviso_accion")}
    extra = dict(e.ficha_extra or {})
    for k, v in ajuste.items():
        if str(v or "").strip():
            extra[k] = v
        else:
            extra.pop(k, None)
    extra = reg.aviso_valido(extra)
    if momento is not None:
        extra[aviso.PROGRAMADO] = {"para": momento.isoformat(), "tema": datos.tema, "texto": datos.texto.strip(),
                                   "responde_a_id": datos.responde_a_id, "por": usuario.id}
    e.ficha_extra = extra
    cambios = {k: v for k, v in (datos.cambios or {}).items() if k in ("atencion", "plazo")}
    await aplicar_cambio(sesion, e, cambios, usuario)
    if momento is not None:
        punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {e.id}: aviso programado para el {momento:%d/%m %H:%M}")
        await sesion.commit()
        return {"programado": extra[aviso.PROGRAMADO]}
    try:
        r = await aviso.reenviar(e.id, datos.tema, datos.texto, datos.responde_a_id)
    except LookupError as error:
        raise HTTPException(503, str(error)) from error
    punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {e.id}: aviso enviado otra vez a «{r.get('canal', '')}»")
    await sesion.commit()
    return {"enviado": r}


@router.delete("/{eid}/aviso/programado")
async def cancelar_programado(eid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    from punku import aviso

    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    if aviso.PROGRAMADO in (e.ficha_extra or {}):
        e.ficha_extra = {k: v for k, v in (e.ficha_extra or {}).items() if k != aviso.PROGRAMADO}
        punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibido {e.id}: se canceló el aviso programado")
        await sesion.commit()
    return {"ok": True}


@router.get("/{eid}/relacionados")
async def relacionados(eid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> list[dict]:
    """Los recibidos del MISMO TRÁMITE (2026-11-15, Edison: la ventana del PDF no mostraba los demás archivos del envío ni los
    documentos relacionados): los que comparten su registro del STD, los unidos a él y aquel al que se unió. Para la lista
    del visor completo: {id, registro, titulo, ruta, motivo}; sin los que no tienen PDF."""
    e = await _entrada(sesion, eid)
    cond = [Entrada.unida_a == e.id]
    if e.std_numero:
        cond.append(Entrada.std_numero == e.std_numero)
    if e.unida_a:
        cond.append(Entrada.id == e.unida_a)
    filas = (await sesion.execute(select(Entrada).where(or_(*cond), Entrada.id != e.id).order_by(Entrada.id).limit(30))).scalars().all()
    salida = []
    for o in filas:
        if not o.archivo:
            continue
        motivo = ("unido a este" if o.unida_a == e.id else "al que se unió" if o.id == e.unida_a else f"mismo registro STD {e.std_numero}")
        salida.append({"id": o.id, "registro": arch.texto_registro(o.registro_anio, o.registro_numero) if o.registro_numero else "",
                       "titulo": o.documento or o.asunto or o.nombre_original or f"Recibido {o.id}", "ruta": f"/api/entradas/{o.id}/pdf",
                       "motivo": motivo})
    return salida


@router.get("/{eid}/archivos")
async def archivos(
    eid: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> list[dict]:
    return await _archivos(sesion, await _entrada(sesion, eid))


@router.get("/{eid}/archivos/{aid}/pdf")
async def pdf_de_anexo(
    eid: int,
    aid: int,
    peticion: Request,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> Response:
    a = await sesion.get(EntradaArchivo, aid)
    if a is None or a.entrada_id != eid:
        raise HTTPException(404, "Ese archivo no es de este documento recibido.")
    ruta = svc.ruta_de(a.archivo)
    if ruta is None:
        raise HTTPException(404, "El archivo no está en el archivo documental.")
    return await _enviar_pdf(ruta, peticion)


@router.post("/{eid}/archivos", status_code=201)
async def agregar_archivos(
    eid: int,
    archivos: list[UploadFile] = File(...),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> list[dict]:
    """Suma archivos al recibido, después de los que tiene (PDF, Word o imágenes: estos se pasan a PDF)."""
    import asyncio

    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    tmp = _carpeta_de_trabajo()
    try:
        partes, rechazos = [], []
        for archivo in archivos[:30]:
            nombre = Path(archivo.filename or "anexo.pdf").name
            ruta, motivo = await _recibir(archivo, tmp)
            prep = None
            if ruta is not None:
                try:
                    prep = await asyncio.to_thread(formatos.preparar, ruta, nombre, tmp)
                except formatos.ErrorFormato as err:
                    ruta, motivo = None, str(err)
            if ruta is None or prep is None:
                rechazos.append(f"{nombre}: {motivo}")
                continue
            partes.append(Parte(prep.pdf, nombre, "", prep.original, prep.formato, prep.texto))
        if not partes:
            raise HTTPException(422, "; ".join(rechazos) or "No llegó ningún archivo.")
        await _sumar_anexos(sesion, e, partes, usuario.id)
        await sesion.commit()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return await _archivos(sesion, e)


class Orden(BaseModel):
    ids: list[int] = Field(max_length=200)


@router.put("/{eid}/archivos/orden")
async def ordenar_archivos(
    eid: int,
    datos: Orden,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> list[dict]:
    """El nuevo orden de los anexos (sus ids); el principal siempre va primero."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    anexos = {a.id: a for a in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == eid))).scalars()}
    if set(datos.ids) != set(anexos):
        raise HTTPException(422, "El orden debe nombrar, una vez, cada anexo del documento.")
    for i, aid in enumerate(datos.ids, start=1):
        anexos[aid].orden = i
    # En la carpeta, el número del nombre sigue al orden (punku/archivo.py, en dos pasos: ninguno pisa a otro).
    await sesion.flush()
    await arch.ordenar(sesion, e)
    await sesion.commit()
    return await _archivos(sesion, e)


class Descripcion(BaseModel):
    descripcion: str = Field("", max_length=500)


@router.get("/{eid}/original")
async def original_del_principal(eid: int, peticion: Request, _: Usuario = Depends(usuario_actual),
                                 sesion: AsyncSession = Depends(obtener_sesion_punku)) -> Response:
    """El archivo tal como llegó (el Word, el Excel, la foto), si no era PDF (2026-11-07)."""
    e = await _entrada(sesion, eid)
    ruta = svc.ruta_de(e.original) if e.original else None
    if ruta is None:
        raise HTTPException(404, "Este recibido llegó en PDF: su original es el mismo PDF.")
    return enviar_archivo(ruta, f"{Path(e.nombre_original or ruta.name).stem}{ruta.suffix}", formatos.media_type(ruta.suffix), peticion=peticion)


@router.get("/{eid}/archivos/{aid}/original")
async def original_de_anexo(eid: int, aid: int, peticion: Request, _: Usuario = Depends(usuario_actual),
                            sesion: AsyncSession = Depends(obtener_sesion_punku)) -> Response:
    a = await sesion.get(EntradaArchivo, aid)
    if a is None or a.entrada_id != eid:
        raise HTTPException(404, "Ese archivo no es de este documento recibido.")
    ruta = svc.ruta_de(a.original) if a.original else None
    if ruta is None:
        raise HTTPException(404, "Ese archivo llegó en PDF: su original es el mismo PDF.")
    return enviar_archivo(ruta, f"{Path(a.nombre or ruta.name).stem}{ruta.suffix}", formatos.media_type(ruta.suffix), peticion=peticion)


class FichaArchivo(BaseModel):
    """La ficha de UN archivo del envío (2026-11-07): lo que se sabe de él como documento; vacíos quitan el dato."""
    ficha: dict
    origen: str = "persona"


@router.put("/{eid}/archivos/{aid}/ficha")
async def ficha_de_archivo(eid: int, aid: int, datos: FichaArchivo, usuario: Usuario = Depends(usuario_actual),
                           sesion: AsyncSession = Depends(obtener_sesion_punku)) -> list[dict]:
    """Guarda la ficha de un anexo (Edison: «si selecciono el informe técnico, la ficha debe mostrar sus metadatos»). Solo
    las claves de la ficha de un archivo; cada una recuerda quién la puso (persona o pegado)."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    a = await sesion.get(EntradaArchivo, aid)
    if a is None or a.entrada_id != eid:
        raise HTTPException(404, "Ese archivo no es de este documento recibido.")
    origen = datos.origen if datos.origen in ("persona", "pegado") else "persona"
    if _poner_ficha_de_archivo(a, datos.ficha or {}, origen):   # el nombre en disco es el del documento (2026-11-08)
        await sesion.flush()
        await arch.ordenar(sesion, e)
    await sesion.commit()
    return await _archivos(sesion, e)


def _poner_ficha_de_archivo(a: EntradaArchivo, nueva: dict, origen: str) -> bool:
    """Guarda en el anexo `a` las claves de su ficha, cada una con quién la puso → ¿cambia su nombre en disco? Lo que llega
    del pegado no pisa lo que puso una persona ni borra lo que el bloque no trae."""
    ficha, oc = dict(a.ficha or {}), dict(a.origen_campos or {})
    for k, v in nueva.items():
        if k not in CAMPOS_FICHA_ARCHIVO or (origen == "pegado" and oc.get(k) == "persona"):
            continue
        v = ("; ".join(map(str, v)) if isinstance(v, list) else str(v if v is not None else "")).strip()[:4000]
        if k == "tipo_documental" and v and v not in tipologia.tipos():
            continue
        if k in ("fecha_documento", "plazo") and v:
            v = _fecha(v, "Fecha")
        if k == "documento" and v:
            v = nombre_documento(v)
        elif k == "asunto" and v:
            v = svc.normalizar_asunto(v)
        if v:
            ficha[k], oc[k] = v, origen
        elif origen != "pegado":
            ficha.pop(k, None)
            oc.pop(k, None)
    cambia_nombre = (a.ficha or {}).get("documento") != ficha.get("documento")
    a.ficha, a.origen_campos = ficha, oc
    if ficha.get("asunto") and not a.descripcion:
        a.descripcion = ficha["asunto"][:500]
        cambia_nombre = True
    return cambia_nombre


async def _fichas_repegadas(sesion: AsyncSession, e: Entrada, fichas: dict) -> None:
    """La ficha de cada anexo que trae el resultado vuelto a pegar ({id del anexo: su ficha}); solo los anexos de `e`."""
    cambia = False
    for aid, ficha in fichas.items():
        a = await sesion.get(EntradaArchivo, int(aid)) if str(aid).isdigit() else None
        if a is not None and a.entrada_id == e.id and isinstance(ficha, dict):
            cambia = _poner_ficha_de_archivo(a, ficha, "pegado") or cambia
    if cambia:
        await sesion.flush()
        await arch.ordenar(sesion, e)


@router.put("/{eid}/archivos/{aid}")
async def describir_archivo(
    eid: int,
    aid: int,
    datos: Descripcion,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> list[dict]:
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    a = await sesion.get(EntradaArchivo, aid)
    if a is None or a.entrada_id != eid:
        raise HTTPException(404, "Ese archivo no es de este documento recibido.")
    a.descripcion = datos.descripcion.strip()
    await sesion.flush()
    await arch.ordenar(sesion, e)   # el nombre del anexo dice lo que contiene
    await sesion.commit()
    return await _archivos(sesion, e)


@router.delete("/{eid}/archivos/{aid}")
async def quitar_archivo(
    eid: int,
    aid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> list[dict]:
    """Quita un anexo subido por error: el archivo pasa a `.retirados/` de la carpeta del recibido (no se borra), deja
    la lista y los demás se renumeran."""
    import asyncio

    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    a = await sesion.get(EntradaArchivo, aid)
    if a is None or a.entrada_id != eid:
        raise HTTPException(404, "Ese archivo no es de este documento recibido.")
    ruta = svc.ruta_de(a.archivo)
    if ruta is not None:
        await asyncio.to_thread(arch.mover_a, ruta, f"{Path(a.archivo).parent}/.retirados/{ruta.name}")
    await sesion.delete(a)
    await sesion.flush()
    restantes = (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == eid)
                                      .order_by(EntradaArchivo.orden, EntradaArchivo.id))).scalars().all()
    for i, x in enumerate(restantes, start=1):
        x.orden = i
    await sesion.flush()
    await arch.ordenar(sesion, e)
    await sesion.commit()
    return await _archivos(sesion, e)


class UnirRegistrados(BaseModel):
    otros: list[int] = Field(min_length=1, max_length=30)
    aplicar: bool = False


@router.post("/{eid}/unir")
async def unir_registrados(
    eid: int,
    datos: UnirRegistrados,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Une a este recibido otros que llegaron por separado y son del mismo envío (2026-10-31): SIMULA por omisión (los
    archivos que quedarían, en orden) y con `aplicar` sus PDF (y sus anexos) pasan a ser anexos de este, en la carpeta del
    envío, y cada uno queda archivado con «Unido a …» (`unida_a`): nada se borra."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    otros = []
    for oid in dict.fromkeys(datos.otros):
        o = await sesion.get(Entrada, oid)
        if o is None or o.id == e.id:
            raise HTTPException(422, f"El recibido {oid} no existe o es el mismo.")
        if o.unida_a:
            raise HTTPException(422, f"El recibido {oid} ya está unido a otro.")
        otros.append(o)
    actuales = await _archivos(sesion, e)
    sumarian = []
    for o in otros:
        sumarian.append({"de": o.id, "nombre": o.nombre_original or Path(o.archivo).name, "paginas": o.paginas})
        sumarian += [{"de": o.id, "nombre": a["nombre"], "paginas": a["paginas"]} for a in (await _archivos(sesion, o))[1:]]
    vista = {"principal": {"id": e.id, "asunto": e.asunto or e.documento, "remitente": e.remitente},
             "archivos": [{"nombre": a["nombre"], "paginas": a["paginas"]} for a in actuales] + sumarian,
             "se_archivan": [{"id": o.id, "asunto": o.asunto or o.documento, "remitente": o.remitente} for o in otros]}
    if not datos.aplicar:
        return {"aplicado": False, **vista}
    for o in otros:
        partes = []
        ruta = svc.ruta_de(o.archivo)
        if ruta is not None:
            # Su ficha viaja con él: al unirlo sigue diciendo qué documento es (2026-11-07).
            partes.append(Parte(ruta, o.nombre_original or ruta.name, o.asunto or o.documento or f"Antes recibido aparte (n.º {o.id})",
                                svc.ruta_de(o.original) if o.original else None, o.formato or "pdf", ficha=ficha_de_entrada(o)))
        for a in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == o.id)
                                       .order_by(EntradaArchivo.orden))).scalars().all():
            r = svc.ruta_de(a.archivo)
            if r is not None:
                partes.append(Parte(r, a.nombre, a.descripcion, svc.ruta_de(a.original) if a.original else None,
                                    a.formato or "pdf", ficha=a.ficha))
            await sesion.delete(a)
        await _sumar_anexos(sesion, e, partes, usuario.id)
        o.unida_a, o.archivo, o.estado = e.id, "", "archivada"
        o.archivada_en = datetime.now(timezone.utc)
        o.nota = (f"{o.nota}\n" if o.nota else "") + f"Unido como anexo al recibido n.º {e.id}."
    punku_eventos.bitacora(sesion, usuario.id, "entradas", f"Recibidos {', '.join(str(o.id) for o in otros)} unidos al {e.id}")
    await sesion.commit()
    return {"aplicado": True, **vista, "archivos": await _archivos(sesion, e)}


@router.get("/{eid}/pdf")
async def pdf(
    eid: int,
    peticion: Request,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> Response:
    e = await _entrada(sesion, eid)
    ruta = svc.ruta_de(e.archivo)
    if ruta is None:
        raise HTTPException(404, "El PDF de este documento recibido no está en el archivo documental.")
    return await _enviar_pdf(ruta, peticion)


async def _enviar_pdf(ruta: Path, peticion: Request) -> Response:
    """El PDF de un recibido. Con `?vista=1` (el visor, 2026-11-08), una copia sin acciones al abrirse: algunos PDF del
    Estado traen `this.print()` y el navegador abría el diálogo de impresión. La descarga sigue siendo el original."""
    import asyncio

    from punku.pdf_vista import sin_acciones

    if peticion.query_params.get("vista") and ruta.suffix.lower() == ".pdf":
        copia = await asyncio.to_thread(sin_acciones, ruta)
        if copia is not None:
            return Response(copia, media_type="application/pdf",
                            headers={"Cache-Control": "private, no-cache", "Content-Disposition": f'inline; filename="{ruta.name}"'})
    return enviar_archivo(ruta, ruta.name, peticion=peticion)


async def _destinatario(e: Entrada) -> dict:
    """Los campos del destinatario de un oficio dirigido al remitente de la entrada (Responder, Pedir ampliación)."""
    fichas = await puertos.fichas([e.remitente_persona_id] if e.remitente_persona_id else [],
                                  [e.remitente_institucion_id] if e.remitente_institucion_id else [])
    persona = fichas["personas"].get(e.remitente_persona_id)
    inst = fichas["instituciones"].get(e.remitente_institucion_id)
    campos: dict = {}
    if persona is not None:
        campos["destinatario_nombre"] = persona["nombre"]
        campos["destinatario_cargo"] = persona["cargo"] or e.remitente_cargo
        tratamiento = persona["tratamiento"] or ""
        if tratamiento:
            campos["destinatario_tratamiento"] = tratamiento if tratamiento.endswith(":") else f"{tratamiento}:"
    else:
        # Sin persona del directorio: la autoridad se completa a mano; la entidad, la del remitente.
        campos["destinatario_nombre"] = ""
        campos["destinatario_cargo"] = e.remitente_cargo
    if inst is not None:
        campos["destinatario_institucion"] = inst["nombre"]
    elif persona is None and e.remitente:
        campos["destinatario_institucion"] = e.remitente
    return campos


async def _campos_respuesta(e: Entrada) -> dict:
    """Los campos del oficio de respuesta desde la ficha: el destinatario, el asunto provisional y la referencia (Responder
    y el prompt de respuesta, que los lleva en su bloque actual para que la IA devuelva los mismos)."""
    campos = await _destinatario(e)
    if e.asunto:
        campos["asunto"] = f"Atención a lo solicitado: {e.asunto}"[:600] if e.atencion in ("responder", "interceder") else e.asunto
    campos["referencia"] = svc.texto_cita(e)
    return campos


@router.get("/{eid}/respuesta-ia")
async def respuesta_ia(
    eid: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """«Copiar el prompt de respuesta» (2026-11-16, punku/respuesta_ia.py): el contexto que va debajo del prompt 35, con
    todo lo que la Mesa de partes sabe del recibido. Si ya tiene un oficio de respuesta, el asunto del bloque actual es el
    guardado. `con_texto` dice si Qillqa leyó el texto (si no, la web pide adjuntar el PDF). Solo lee."""
    from punku import respuesta_ia as rsp
    from punku.api_analisis import _pedido_original
    from punku.api_casos import casos_de, identificadores_de

    e = await _entrada(sesion, eid)
    campos = await _campos_respuesta(e)
    if e.respuesta_documento_id:
        guardado = await puertos.documento_texto(e.respuesta_documento_id)
        if guardado and str(guardado.get("asunto") or "").strip():
            campos["asunto"] = guardado["asunto"]
    ficha = {
        "registro": await arch.expediente_de(sesion, e) or f"n.º {e.id}", "documento": e.documento,
        "clase_etiqueta": (e.clase or "").replace("_", " ").capitalize() if e.clase and e.clase != "otro" else "",
        "remitente": e.remitente, "remitente_cargo": e.remitente_cargo,
        "persona": campos.get("destinatario_nombre") or "", "entidad": campos.get("destinatario_institucion") or "",
        "fecha_documento": e.fecha_documento, "fecha_recepcion": e.fecha_recepcion, "asunto": e.asunto,
        "referencia": e.referencia, "resumen": e.resumen,
        "ubicacion": ", ".join(x for x in (e.distrito, e.provincia, e.departamento) if x),
        "atencion_etiqueta": svc.ETIQUETA_ATENCION.get(e.atencion, ""), "plazo": e.plazo,
        "pedido_etiqueta": svc.ETIQUETA_PEDIDO.get(e.pedido, ""), "pedido_senal": e.pedido_senal,
        "ampliaciones": e.ampliaciones or [],
    }
    anexos = [{"nombre": a.nombre, "descripcion": a.descripcion or "", "texto": a.texto or "",
               **{k: (a.ficha or {}).get(k) or "" for k in ("documento", "resumen")}}
              for a in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id)
                                             .order_by(EntradaArchivo.orden, EntradaArchivo.id))).scalars().all()]
    # Lo actuado: los oficios propios ya vinculados, sin el de ampliación ni el que se está redactando.
    vinculos = [v for v in await _vinculos(sesion, e) if not svc.es_ampliacion(e, v["id"]) and v["id"] != e.respuesta_documento_id]
    salida = rsp.contexto(
        campos=campos, ficha=ficha, extraccion=(e.ficha_extra or {}).get("extraccion"), pedido=await _pedido_original(e),
        casos=(await casos_de(sesion, e.id)).get("casos") or [], codigos=await identificadores_de(sesion, e.id),
        anexos=anexos, vinculos=vinculos, texto=_solo_principal(e.texto), hoy=svc.hoy_lima())
    return {**salida, "respuesta_id": e.respuesta_documento_id}


@router.post("/{eid}/responder")
async def responder(
    eid: int,
    modelo: str = "",
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Crea el BORRADOR del oficio de respuesta por el camino de siempre
    (`POST /api/documentos`: fecha, formato predeterminado y copias sugeridas) y le pone
    destinatario, asunto y referencia desde la ficha. Queda vinculado a la entrada; la
    entrada pasa a «en atención» y a «respondida» cuando el oficio se firme o se envíe.
    Si ya tiene un oficio de respuesta, devuelve ese. El borrador lo crea Qillqa («documentos.v1»; Punku P1b)."""
    _puede_escribir(usuario)
    documentos = puertos.documentos()
    e = await _entrada(sesion, eid)
    if e.respuesta_documento_id and e.respuesta_documento_id in await documentos.breves([e.respuesta_documento_id]):
        return {"id": e.respuesta_documento_id, "ya_existia": True}
    campos = await _campos_respuesta(e)
    parrafos = None
    if modelo == "inasistencia":
        # La invitación a la que no se asistirá se contesta con un oficio (2026-11-07, el audio del equipo): el borrador
        # agradece y excusa; la persona lo revisa y ajusta antes de generarlo (la sustancia es del autor).
        campos["asunto"] = f"Agradecimiento por la invitación: {e.asunto}"[:600] if e.asunto else "Agradecimiento por la invitación"
        parrafos = svc.parrafos_inasistencia(e)
    doc = await documentos.borrador_respuesta(
        usuario.id, campos, f"Borrador de respuesta al documento recibido «{(e.asunto or e.documento)[:120]}»", parrafos)
    await svc.vincular(sesion, e, doc, usuario.id, "responder")
    if not e.responsable_id:
        e.responsable_id = usuario.id
    await sesion.commit()
    await puertos.registrar_relaciones([svc.relacion_respuesta(e, doc["id"], "responder", usuario.id)])
    return {"id": doc["id"], "ya_existia": False}


class Ampliacion(BaseModel):
    dias: int = Field(ge=1, le=30)


@router.post("/{eid}/ampliacion")
async def pedir_ampliacion(
    eid: int,
    datos: Ampliacion,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """«Pedir ampliación» (2026-10-22): el BORRADOR del oficio al remitente que pide `dias` hábiles más para atender la
    entrada (como «Reiterar» de un oficio propio: mismo destinatario, la entrada en la Referencia, el texto de la casa) y
    el plazo de la entrada corrido esos días. El oficio no cuenta como respuesta (svc.es_ampliacion); el plazo anterior
    queda en `ampliaciones`."""
    _puede_escribir(usuario)
    from punku import mesa_virtual as mv

    documentos = puertos.documentos()
    e = await _entrada(sesion, eid)
    if e.estado not in svc.ESTADOS_ABIERTOS:
        raise HTTPException(409, "Este recibido ya no está abierto: reábralo para pedir más plazo.")
    if not e.plazo:
        raise HTTPException(409, "Ponga primero el plazo de atención.")
    cfg = await mv.cargar_config(sesion)
    nuevo = svc.plazo_ampliado(e.plazo, datos.dias, cfg)
    campos = await _destinatario(e)
    campos["referencia"] = svc.texto_cita(e)
    doc = await documentos.borrador_ampliacion(usuario.id, campos, e.documento or e.asunto or "documento de la referencia",
                                               e.fecha_recepcion, e.plazo, datos.dias, nuevo)
    e.ampliaciones = [*(e.ampliaciones or []), {"documento_id": doc["id"], "dias": datos.dias, "antes": e.plazo, "plazo": nuevo,
                                                "en": datetime.now(timezone.utc).isoformat(), "usuario_id": usuario.id}]
    e.plazo = nuevo
    e.aviso_vencida_en = None
    if e.estado == "nueva":
        e.estado = "en_atencion"
    if not e.responsable_id:
        e.responsable_id = usuario.id
    await sesion.commit()
    return {"id": doc["id"], "plazo": nuevo}


class Vinculo(BaseModel):
    documento_id: int
    # Cómo lo atiende (2026-11-08): respuesta (por omisión), traslado o consulta.
    rol: str = "respuesta"


@router.post("/{eid}/responde-a")
async def fijar_responde_a(
    eid: int,
    datos: Vinculo,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Este recibido responde a ese documento propio (2026-10-28): lo vincula una persona, o confirma la propuesta.
    Aparece en la pestaña «Respuesta» del documento con su actuación en el seguimiento."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    if datos.documento_id not in await puertos.breves([datos.documento_id]):
        raise HTTPException(404, "El documento no existe.")
    antes = e.responde_a_documento_id
    e.responde_a_documento_id, e.responde_a_propuesto, e.responde_a_motivo = datos.documento_id, None, ""
    e.origen_campos = {**(e.origen_campos or {}), "responde_a": "persona"}
    await sesion.commit()
    await despues_de_vincular(e, antes, usuario.id)
    return _resumen(e, await _nombres(sesion, [e]), svc.hoy_lima())


@router.delete("/{eid}/responde-a")
async def quitar_responde_a(
    eid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Deshace la vinculación (la automática o la de una persona) o descarta la propuesta: el recibido deja de
    responder a un documento propio y sale de su pestaña «Respuesta»; ninguna pasada lo vuelve a proponer."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    antes = e.responde_a_documento_id
    e.responde_a_documento_id, e.responde_a_propuesto, e.responde_a_motivo, e.responde_a_destinatario = None, None, "", ""
    e.origen_campos = {**(e.origen_campos or {}), "responde_a": "persona"}
    await sesion.commit()
    await despues_de_vincular(e, antes, usuario.id)
    return _resumen(e, await _nombres(sesion, [e]), svc.hoy_lima())


@router.post("/{eid}/vincular")
async def vincular(
    eid: int,
    datos: Vinculo,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Vincula a mano un documento propio como respuesta de la entrada (p. ej. un oficio
    que se redactó antes de registrar la entrada, o elegido en la Referencia)."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    doc = (await puertos.documentos().breves([datos.documento_id])).get(datos.documento_id)
    if doc is None:
        raise HTTPException(404, "El documento no existe.")
    if datos.rol != "respuesta":
        _guardar_rol(e, doc["id"], datos.rol)
    await svc.vincular(sesion, e, doc, usuario.id, "manual")
    await sesion.commit()
    await puertos.registrar_relaciones([svc.relacion_respuesta(e, doc["id"], "manual", usuario.id)])
    return {"ok": True, "estado": e.estado}


def _recalcular_atencion(e: Entrada, vinculos: list[dict]) -> None:
    """La respuesta y el estado del recibido según TODOS sus documentos vinculados y sus roles: una respuesta o un traslado
    firmados o enviados lo dejan atendido; una consulta, no; sin ninguno que lo cierre, vuelve a «en atención»."""
    roles = svc.roles_vinculo(e)
    respuestas = [v for v in vinculos if roles.get(v["id"], "respuesta") == "respuesta"]
    if e.respuesta_documento_id and (roles.get(e.respuesta_documento_id, "respuesta") != "respuesta"
                                     or not any(v["id"] == e.respuesta_documento_id for v in vinculos)):
        e.respuesta_documento_id = None
    if e.respuesta_documento_id is None and respuestas:
        e.respuesta_documento_id = respuestas[0]["id"]
    if e.estado != "archivada":
        cierra = any(roles.get(v["id"], "respuesta") in ("respuesta", "traslado") and str(v.get("estado", "")).upper() in svc.ESTADOS_DOC_RESPONDE
                     for v in vinculos)
        if cierra and e.estado != "respondida":
            e.estado, e.respondida_en = "respondida", datetime.now(timezone.utc)
        elif not cierra and e.estado == "respondida":
            e.estado, e.respondida_en = "en_atencion", None


def _guardar_rol(e: Entrada, documento_id: int, rol: str) -> None:
    if rol not in svc.ROLES_VINCULO:
        raise HTTPException(422, "El rol es respuesta, traslado o consulta.")
    extra = dict(e.ficha_extra or {})
    roles = {str(k): v for k, v in (extra.get("roles_vinculo") or {}).items()}
    if rol == "respuesta":
        roles.pop(str(documento_id), None)
    else:
        roles[str(documento_id)] = rol
    extra["roles_vinculo"] = roles
    e.ficha_extra = extra


class RolVinculo(BaseModel):
    rol: str


@router.put("/{eid}/vincular/{documento_id}/rol")
async def cambiar_rol(eid: int, documento_id: int, datos: RolVinculo, usuario: Usuario = Depends(usuario_actual),
                      sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Cómo atiende este documento propio al recibido (2026-11-08): lo responde, lo traslada a otra entidad para que ella
    atienda, o consulta antes de responder. El estado del recibido se recalcula con todos sus documentos: una respuesta o un
    traslado firmados o enviados lo dejan atendido; una consulta, no (falta responder)."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    vinculos = await _vinculos(sesion, e)
    if not any(v["id"] == documento_id for v in vinculos):
        raise HTTPException(404, "Ese documento no está vinculado a este recibido.")
    _guardar_rol(e, documento_id, datos.rol)
    _recalcular_atencion(e, vinculos)
    await sesion.commit()
    return {"ok": True, "estado": e.estado, "forma_atencion": svc.forma_atencion(e)}


@router.delete("/{eid}/vincular/{documento_id}")
async def desvincular(
    eid: int,
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    await puertos.quitar_relacion(f"doc:{documento_id}", f"entrada:{e.id}", "responde")   # «relaciones.v1»
    if str(documento_id) in ((e.ficha_extra or {}).get("roles_vinculo") or {}):
        _guardar_rol(e, documento_id, "respuesta")
    if e.respuesta_documento_id == documento_id:
        e.respuesta_documento_id = None
    # Con los que quedan (2026-11-08): quitar un traslado enviado también reabre el recibido, no solo quitar la respuesta.
    _recalcular_atencion(e, [v for v in await _vinculos(sesion, e) if v["id"] != documento_id])
    await sesion.commit()
    return {"ok": True, "estado": e.estado}
