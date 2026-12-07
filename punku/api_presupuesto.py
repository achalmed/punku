"""punku/api_presupuesto.py — los PEDIDOS DE ARTICULADO PARA LA LEY DE PRESUPUESTO (2026-11-12; punku/presupuesto.py).

    GET    /api/entradas/presupuesto/estado            el año, si pasan solos al consolidado y el nombre de la etiqueta
    POST   /api/entradas/presupuesto/de-recibidos      los recibidos que piden articulado y aún no tienen ficha (simula;
                                                       aplicar=true crea las fichas, una por artículo)
    POST   /api/entradas/presupuesto/tablero           el laboratorio de las fichas dadas (indicadores, por entidad…)
    POST   /api/entradas/presupuesto/ayuda-memoria     la tabla para oralizar (y la del PDF de informes de Qillqa)
    POST   /api/entradas/presupuesto/modelos-oficio    los modelos del oficio a la Comisión de Presupuesto, armados
    POST   /api/entradas/presupuesto/oficio            el BORRADOR del oficio con el articulado (Gestión documental)
    POST   /api/entradas/presupuesto/estado-pedido     el estado de varios pedidos a la vez (presentado, oralizado…)

Va antes que los recibidos en el manifiesto: sus rutas fijas no deben caer en `/{eid}`. Nada se numera aquí: el oficio es
un borrador de Gestión documental, que da el número al generarlo.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario, usuario_actual

from punku import casos as casos_svc
from punku import presupuesto as pres
from punku import puertos
from punku.db import obtener_sesion_punku
from punku.modelos import Caso, CasoHistorial, Entrada

router = APIRouter(prefix="/api/entradas", tags=["presupuesto"])


def _anio() -> int:
    from punku.config import config
    from punku.entradas import hoy_lima

    return pres.anio_por_omision(hoy_lima(), config.presupuesto_anio)


def _registro(e: Entrada) -> str:
    from punku import archivo

    return archivo.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else f"recibido {e.id}"


def pedido_de(e: Entrada) -> dict | None:
    """Lo que pide un recibido para la Ley de Presupuesto: el bloque guardado o la regla (pura sobre el recibido)."""
    return pres.del_recibido(e.ficha_extra or {}, e.asunto or "", e.resumen or "", e.documento or "", e.texto or "")


def _recibido(e: Entrada) -> dict:
    extra = e.ficha_extra or {}
    return {"registro": _registro(e), "documento": e.documento or "", "asunto": e.asunto or "", "remitente": e.remitente or "",
            "institucion": str(extra.get("remitente_institucion") or "").strip(),
            "departamento": str(extra.get("remitente_departamento") or e.departamento or "").strip(),
            "fecha": str(e.fecha_documento or e.fecha_recepcion or "")[:10]}


async def consolidar_recibido(sesion: AsyncSession, e: Entrada, usuario_id: int | None, fuente: str = "") -> list[dict]:
    """Las fichas `articulo_presupuesto` de un recibido que pide articulado, las que faltan (una por artículo; la misma
    clave es la misma ficha: volver a pasarlo no duplica), vinculadas al recibido. Sin commit. → [{id, clave, titulo,
    creado}]."""
    from punku.api_casos import _vincular

    pedido = pedido_de(e)
    if not pedido:
        return []
    fuente = fuente or f"regla:{_registro(e)}"
    salida = []
    for f in pres.fichas_de(pedido, _recibido(e), _anio()):
        c = (await sesion.execute(select(Caso).where(Caso.tipo == pres.TIPO, Caso.clave == f["clave"]))).scalar()
        creado = c is None
        if creado:
            c = Caso(tipo=pres.TIPO, clave=f["clave"], titulo=f["titulo"][:2000], entidad=f["entidad"], departamento=f["departamento"][:80],
                     creado_por=usuario_id, datos=f["datos"])
            sesion.add(c)
            await sesion.flush()
            sesion.add(CasoHistorial(caso_id=c.id, campo="creado", despues=c.titulo, fuente=fuente[:60], usuario_id=usuario_id))
        await _vincular(sesion, c, f"entrada:{e.id}", "solicitud", "regla", "pide incluir este artículo en la ley de presupuesto", usuario_id)
        salida.append({"id": c.id, "clave": c.clave, "titulo": c.titulo, "creado": creado})
    return salida


async def al_registrar(sesion: AsyncSession, e: Entrada, usuario_id: int | None) -> list[dict]:
    """Tras registrar un recibido (en su transacción): si pide articulado, sus fichas al consolidado (se apaga con
    PRESUPUESTO_AL_CONSOLIDADO=false). Nunca hace fallar el registro."""
    from punku.config import config

    if not config.presupuesto_al_consolidado:
        return []
    try:
        async with sesion.begin_nested():
            return await consolidar_recibido(sesion, e, usuario_id)
    except Exception:  # noqa: BLE001 — el recibido se registra igual; se pasa después con «de-recibidos»
        import logging

        logging.getLogger(__name__).exception("Mesa de Partes: no se pudieron pasar al presupuesto los artículos del recibido %s", e.id)
        return []


def _puede_escribir(u: Usuario) -> None:
    if u.rol == "invitado":
        raise HTTPException(403, "La cuenta de invitado solo puede consultar.")


@router.get("/presupuesto/estado")
async def estado(_: Usuario = Depends(usuario_actual)) -> dict:
    from punku.config import config

    anio = _anio()
    return {"anio": anio, "etiqueta": pres.etiqueta(anio), "automatico": config.presupuesto_al_consolidado,
            "estados": [{"clave": k, "etiqueta": v} for k, v in pres.ESTADOS.items()],
            "instrumentos": [{"clave": k, "etiqueta": v} for k, v in pres.INSTRUMENTOS.items()]}


@router.post("/presupuesto/de-recibidos")
async def de_recibidos(aplicar: bool = Query(False), ids: str = "", usuario: Usuario = Depends(usuario_actual),
                       sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los recibidos YA registrados que piden articulado para la Ley de Presupuesto y aún no tienen todas sus fichas. SIMULA
    por omisión: la lista, con cómo se reconoció (prompt o regla) y cuántos artículos; `aplicar=true` las crea. `ids`: solo
    esos recibidos (separados por coma)."""
    if aplicar:
        _puede_escribir(usuario)
    elegidos = {int(x) for x in ids.split(",") if x.strip().isdigit()}
    q = select(Entrada).order_by(Entrada.id)
    if elegidos:
        q = q.where(Entrada.id.in_(elegidos))
    ya = {k for (k,) in (await sesion.execute(select(Caso.clave).where(Caso.tipo == pres.TIPO))).all()}
    items = []
    for e in (await sesion.execute(q)).scalars():
        pedido = pedido_de(e)
        if not pedido:
            continue
        fichas = pres.fichas_de(pedido, _recibido(e), _anio())
        faltan = [f for f in fichas if f["clave"] not in ya]
        if not faltan:
            continue
        item = {"id": e.id, "registro": _registro(e), "asunto": (e.asunto or e.documento or "")[:200],
                "entidad": fichas[0]["entidad"], "articulos": len(fichas), "faltan": len(faltan),
                "reconocido_por": "prompt" if pedido.get("articulos") else "regla", "evidencia": pedido.get("evidencia") or "",
                "anio": pedido.get("anio_fiscal") or _anio()}
        if aplicar:
            item["fichas"] = await consolidar_recibido(sesion, e, usuario.id, f"persona:{_registro(e)}")
        items.append(item)
    if aplicar:
        await sesion.commit()
    return {"total": len(items), "items": items, "aplicado": aplicar}


class Elegidos(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=300)


async def _fichas(sesion: AsyncSession, ids: list[int]) -> list[Caso]:
    """Las fichas de artículo pedidas, en el orden dado (el de la tabla); 422 si alguna no lo es."""
    casos = {c.id: c for c in (await sesion.execute(select(Caso).where(Caso.id.in_(ids)))).scalars()}
    faltan = [i for i in ids if i not in casos or casos[i].tipo != pres.TIPO]
    if faltan:
        raise HTTPException(422, f"No son pedidos de articulado para el Presupuesto: {', '.join(map(str, faltan[:10]))}.")
    vistos: set[int] = set()
    return [casos[i] for i in ids if not (i in vistos or vistos.add(i))]


async def _todas(sesion: AsyncSession, ids: list[int]) -> list[dict]:
    """Las fichas dadas como diccionario; las que no son de artículo se ignoran (el tablero recibe la tabla tal cual)."""
    casos = {c.id: c for c in (await sesion.execute(select(Caso).where(Caso.id.in_(ids), Caso.tipo == pres.TIPO))).scalars()}
    return [casos_svc.como_dict(casos[i]) for i in dict.fromkeys(ids) if i in casos]


@router.post("/presupuesto/tablero")
async def tablero(datos: Elegidos, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    return {"anio": _anio(), **pres.tablero(await _todas(sesion, datos.ids))}


@router.post("/presupuesto/ayuda-memoria")
async def ayuda_memoria(datos: Elegidos, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """La ayuda memoria para oralizar, en el orden dado, y la misma como tabla para el PDF de informes de Qillqa."""
    am = pres.ayuda_memoria(await _todas(sesion, datos.ids), _anio())
    return {**am, "tabla": pres.tabla_ayuda_memoria(am)}


def _valores(proyecto_ley: str = "", anio: int | None = None) -> dict:
    from punku import oficios_cui

    cat = oficios_cui.catalogo()
    return {"anio": str(anio or _anio()), "proyecto_ley": proyecto_ley.strip(), "apertura": cat.get("apertura", ""), "cierre": cat.get("cierre", "")}


def _anio_de(fichas: list[dict]) -> int | None:
    anios = sorted({str((f.get("datos") or {}).get("anio_fiscal_pedido") or "") for f in fichas} - {""})
    return int(anios[0]) if len(anios) == 1 and anios[0].isdigit() else None


def _proyecto_ley_de(fichas: list[dict]) -> str:
    pls = {str((f.get("datos") or {}).get("proyecto_ley_presupuesto") or "").strip() for f in fichas} - {""}
    return next(iter(pls)) if len(pls) == 1 else ""


class ModelosOficio(Elegidos):
    proyecto_ley: str = Field("", max_length=120)


@router.post("/presupuesto/modelos-oficio")
async def modelos_oficio(datos: ModelosOficio, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los modelos del oficio con el articulado (punku/modelos_oficio.yml `presupuesto_articulado`), armados con las fichas
    elegidas: asunto, destino y los párrafos de antes y de después; el articulado lo pone el sistema al crear el borrador
    (aquí, su vista previa). Nada se escribe (POST por la lista de ids)."""
    from punku import oficios_cui

    fichas = [casos_svc.como_dict(c) for c in await _fichas(sesion, datos.ids)]
    cat = oficios_cui.catalogo()
    proyecto_ley = datos.proyecto_ley or _proyecto_ley_de(fichas)
    valores = _valores(proyecto_ley, _anio_de(fichas))
    instrumentos = {str((f.get("datos") or {}).get("instrumento") or "") for f in fichas}
    destinos = cat.get("destinos") or {}
    salida = []
    for clave, m in (cat.get("presupuesto_articulado") or {}).items():
        o = pres.oficio(fichas, m, valores)
        if not o["asunto"]:
            continue    # el que necesita el número del proyecto de ley, sin él
        d = destinos.get(m.get("destino"), {})
        salida.append({"clave": clave, "nombre": oficios_cui.llenar(m.get("nombre", clave), valores) or m.get("nombre", clave),
                       "descripcion": m.get("descripcion", ""), "asunto": o["asunto"], "referencia": o["referencia"],
                       "entidad": d.get("entidad", ""), "cargo": d.get("cargo", ""), "destinatario": "", "con_copia": "",
                       "antes": [p for p in (oficios_cui.llenar(t, {**valores, **_llaves_de(fichas)}) for t in m.get("antes") or []) if p],
                       "despues": [p for p in (oficios_cui.llenar(t, {**valores, **_llaves_de(fichas)}) for t in m.get("despues") or []) if p],
                       "sugerido": (clave == "credito_suplementario") == ("credito_suplementario" in instrumentos and len(instrumentos) == 1)})
    salida.sort(key=lambda x: not x["sugerido"])
    vista = pres.articulado([pres._fila(f) for f in fichas])
    return {"modelos": salida, "proyecto_ley": proyecto_ley, "anio": valores["anio"],
            "articulado": [x if isinstance(x, str) else {"negrita": x["content"][0]["text"]} for x in vista],
            "tablero": pres.tablero(fichas)}


def _llaves_de(fichas: list[dict]) -> dict:
    o = pres.oficio(fichas, {}, {})
    tot = o["total"]
    entidades = sorted({pres._fila(f)["entidad"] for f in fichas} - {""})
    refs = sorted({pres._fila(f)["oficio"] for f in fichas} - {""})
    from punku import oficios_cui

    return {"n": str(o["n"]), "n_entidades": str(len(entidades)), "entidades": ", ".join(entidades),
            **({"total": pres.soles(tot), "total_letras": oficios_cui.monto_en_letras(tot)} if tot else {}),
            **({"referencias": "; ".join(refs)} if refs else {})}


class OficioPresupuesto(Elegidos):
    modelo: str = Field("", max_length=60)
    asunto: str = Field(min_length=3, max_length=600)
    destinatario: str = Field("", max_length=300)
    cargo: str = Field("", max_length=300)
    entidad: str = Field("", max_length=300)
    referencia: str = Field("", max_length=2000)
    con_copia: str = Field("", max_length=2000)
    antes: list[str] = Field(default_factory=list, max_length=40)
    despues: list[str] = Field(default_factory=list, max_length=40)
    numerar: str = Field("x", pattern="^(x|n)$")


async def _historial(sesion: AsyncSession, c: Caso, campo: str, nuevo: str, usuario_id: int | None, fuente: str = "persona") -> None:
    d = dict(c.datos or {})
    antes = str(d.get(campo) or "")
    if antes == nuevo:
        return
    sesion.add(CasoHistorial(caso_id=c.id, campo=f"datos.{campo}", antes=antes, despues=nuevo, fuente=fuente, usuario_id=usuario_id))
    d[campo] = nuevo
    c.datos = d


@router.post("/presupuesto/oficio")
async def oficio(datos: OficioPresupuesto, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El BORRADOR del oficio a la Comisión de Presupuesto: los párrafos de antes, el ARTICULADO (lo arma el sistema con las
    fichas, en el orden dado: título en negrita y su texto) y los de después; lo crea Gestión documental por su camino de
    siempre y queda vinculado a cada ficha como «oficio_enviado»; un pedido «recibido» pasa a «en el oficio». Nada se
    numera aquí."""
    from punku.api_casos import _vincular

    _puede_escribir(usuario)
    casos = await _fichas(sesion, datos.ids)
    fichas = [casos_svc.como_dict(c) for c in casos]
    campos = {"asunto": datos.asunto.strip()}
    for clave, valor in (("referencia", datos.referencia), ("destinatario_nombre", datos.destinatario), ("destinatario_cargo", datos.cargo),
                         ("destinatario_institucion", datos.entidad), ("con_copia", datos.con_copia)):
        if valor.strip():
            campos[clave] = valor.strip()
    cuerpo = [p.strip() for p in datos.antes if p.strip()] + pres.articulado([pres._fila(f) for f in fichas], datos.numerar) \
        + [p.strip() for p in datos.despues if p.strip()]
    nota = f"Borrador de un oficio con {len(casos)} artículo{'s' if len(casos) != 1 else ''} para la Ley de Presupuesto"
    doc = await puertos.documentos().borrador_respuesta(usuario.id, campos, nota, cuerpo)
    for c in casos:
        await _vincular(sesion, c, f"doc:{doc['id']}", "oficio_enviado", "persona", f"oficio con {len(casos)} artículos para el Presupuesto", usuario.id)
        await _historial(sesion, c, "oficio_presupuesto", f"doc:{doc['id']}", usuario.id)
        if ((c.datos or {}).get("estado_pedido") or "recibido") == "recibido":
            await _historial(sesion, c, "estado_pedido", "en_oficio", usuario.id)
    await sesion.commit()
    return {"id": doc["id"], "articulos": len(casos)}


class CambioEstado(Elegidos):
    estado: str = Field(min_length=3, max_length=30)


@router.post("/presupuesto/estado-pedido")
async def estado_pedido(datos: CambioEstado, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El estado de varios pedidos a la vez (tras la sesión: «oralizado»; tras el dictamen: «incorporado» o no), con su
    historial."""
    _puede_escribir(usuario)
    if datos.estado not in pres.ESTADOS:
        raise HTTPException(422, f"Estado desconocido: {datos.estado}.")
    casos = await _fichas(sesion, datos.ids)
    for c in casos:
        await _historial(sesion, c, "estado_pedido", datos.estado, usuario.id)
        c.actualizado_en = datetime.now(timezone.utc)
    await sesion.commit()
    return {"cambiados": len(casos), "estado": datos.estado, "etiqueta": pres.ESTADOS[datos.estado]}
