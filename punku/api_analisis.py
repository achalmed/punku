"""API del ANÁLISIS DOCUMENTAL ESPECIALIZADO (2026-11-07; punku/analisis.py, prompt 26, esquema `analisis-documental`).

    GET  /api/entradas/{eid}/analisis                     los análisis del recibido (de todos sus archivos)
    GET  /api/entradas/{eid}/analisis/contexto            el perfil sugerido y el contexto para pegar bajo el prompt 26
                                                          (?perfil=&archivo_id=&caso_id=)
    POST /api/entradas/{eid}/analisis/leer                vista previa de lo que devolvió la IA (nada se guarda)
    POST /api/entradas/{eid}/analisis                     guarda el análisis (su texto íntegro y lo leído)
    GET  /api/entradas/analisis/{aid}                     un análisis con su propuesta frente al caso
    POST /api/entradas/analisis/{aid}/aplicar             lo que la persona aceptó, a la ficha del caso (con su historial)
    POST /api/entradas/analisis/{aid}/descartar

Nada de un análisis cambia una ficha sin la persona; la situación oficial, nunca.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario, usuario_actual

from punku import analisis as svc
from punku import archivo as arch
from punku import casos as casos_svc
from punku import identificadores as idents
from punku import eventos as punku_eventos
from punku import puertos, tipologia
from punku.api_casos import _documentos_de, _ficha, _vincular, casos_de_recibido, identificadores_de
from punku.db import obtener_sesion_punku
from punku.modelos import Analisis, Caso, CasoAccion, CasoHistorial, CasoVinculo, Entrada, EntradaArchivo

router = APIRouter(prefix="/api/entradas", tags=["analisis"])


def _puede_escribir(u: Usuario) -> None:
    if u.rol == "invitado":
        raise HTTPException(403, "La cuenta de invitado solo puede consultar.")


async def _entrada(sesion: AsyncSession, eid: int) -> Entrada:
    e = await sesion.get(Entrada, eid)
    if e is None:
        raise HTTPException(404, "El documento recibido no existe.")
    return e


async def _archivo(sesion: AsyncSession, e: Entrada, aid: int | None) -> EntradaArchivo | None:
    if not aid:
        return None
    a = await sesion.get(EntradaArchivo, aid)
    if a is None or a.entrada_id != e.id:
        raise HTTPException(422, "Ese archivo no es de este recibido.")
    return a


def _ficha_documento(e: Entrada, a: EntradaArchivo | None, registro: str) -> dict:
    """La ficha del archivo que se analiza: la del anexo si se eligió uno (y lo que no tenga, del recibido)."""
    base = {"registro": registro, "archivo": e.nombre_original, "documento": e.documento, "tipo_documental": e.tipo_documental,
            "remitente": e.remitente, "remitente_cargo": e.remitente_cargo, "fecha_documento": e.fecha_documento,
            "fecha_recepcion": e.fecha_recepcion, "asunto": e.asunto, "referencia": e.referencia, "resumen": e.resumen,
            "ubicacion": ", ".join(x for x in (e.distrito, e.provincia, e.departamento) if x)}
    if a is None:
        return base
    f = a.ficha or {}
    return {**base, "archivo": f"{a.nombre} (anexo {a.orden} del recibido)",
            **{k: f.get(k) or "" for k in ("documento", "tipo_documental", "fecha_documento", "asunto", "resumen", "referencia")},
            "remitente": f.get("remitente") or e.remitente, "remitente_cargo": f.get("remitente_cargo") or e.remitente_cargo}


async def _caso_de(sesion: AsyncSession, e: Entrada, a: EntradaArchivo | None, caso_id: int | None, perfil: str = "") -> Caso | None:
    """El caso del análisis: el elegido; si no, entre los casos en que está el documento (o su anexo), el del tipo que el
    perfil alimenta (un análisis de inversión va al proyecto aunque el documento también esté en un pedido de información;
    2026-11-07) y, si no hay de ese tipo, el más reciente."""
    if caso_id:
        c = await sesion.get(Caso, caso_id)
        if c is None:
            raise HTTPException(422, "Ese caso no existe.")
        return c
    refs = [f"archivo:{a.id}"] if a is not None else []
    refs.append(f"entrada:{e.id}")
    preferido = (tipologia.perfiles().get(perfil) or {}).get("ficha") or ""
    for ref in refs:
        filas = (await sesion.execute(select(Caso).join(CasoVinculo, CasoVinculo.caso_id == Caso.id)
                                      .where(CasoVinculo.ref == ref).order_by(Caso.actualizado_en.desc()))).scalars().all()
        if filas:
            return next((c for c in filas if preferido and c.tipo == preferido), filas[0])
    return None


def _analisis_dict(x: Analisis, nombres: dict | None = None) -> dict:
    r = x.resultado or {}
    return {"id": x.id, "entrada_id": x.entrada_id, "archivo_id": x.archivo_id, "caso_id": x.caso_id, "perfil": x.perfil,
            "perfil_etiqueta": (tipologia.perfiles().get(x.perfil) or {}).get("etiqueta", x.perfil), "estado": x.estado,
            "resumen": r.get("resumen", ""), "resultado": r, "aplicado": x.aplicado or {}, "texto": x.texto,
            "usuario": (nombres or {}).get(x.usuario_id, ""), "aplicado_por": (nombres or {}).get(x.aplicado_por, ""),
            "creado_en": x.creado_en.isoformat() if x.creado_en else None,
            "aplicado_en": x.aplicado_en.isoformat() if x.aplicado_en else None}


@router.get("/{eid}/analisis")
async def lista(eid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> list[dict]:
    await _entrada(sesion, eid)
    filas = (await sesion.execute(select(Analisis).where(Analisis.entrada_id == eid).order_by(Analisis.id.desc()))).scalars().all()
    nombres = await puertos.nombres_de({x.usuario_id for x in filas} | {x.aplicado_por for x in filas})
    return [_analisis_dict(x, nombres) for x in filas]


@router.get("/{eid}/analisis/contexto")
async def contexto(eid: int, perfil: str = Query("", max_length=40), archivo_id: int | None = None, caso_id: int | None = None,
                   _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El perfil sugerido y el contexto que va debajo del prompt 26. El texto del documento es el del archivo elegido."""
    e = await _entrada(sesion, eid)
    a = await _archivo(sesion, e, archivo_id)
    ficha = _ficha_documento(e, a, await arch.expediente_de(sesion, e) or f"n.º {e.id}")
    sugerido = tipologia.perfil_de(ficha.get("tipo_documental", ""), e.categoria if a is None else "",
                                   e.pedido if a is None else "", e.clase if a is None else "")
    perfil = perfil if perfil in tipologia.perfiles() else sugerido
    c = await _caso_de(sesion, e, a, caso_id, perfil)
    caso_dict, docs, acciones, anteriores = None, [], [], []
    if c is not None:
        f = await _ficha(sesion, c)
        caso_dict, docs = f, f["documentos"]
        acciones = [x for x in f["acciones"] if x["estado"] == "pendiente"]
        anteriores = f["analisis"]
    todos = await identificadores_de(sesion, eid)
    codigos = [x for x in todos if (x["archivo_id"] == (a.id if a else None))]
    texto = (a.texto if a is not None else (e.texto or "").split("\n\n\x1e", 1)[0]) or ""
    tipo_sugerido = tipologia.caso_de(ficha.get("tipo_documental", ""), e.categoria, e.clase if a is None else "", e.pedido if a is None else "")
    # Lo que el perfil necesita además (2026-11-07, la colección de prompts): los anexos del envío, el pedido original del
    # despacho al que responde y lo que sabe Inteligencia Legislativa (normas citadas con su vigencia, el proyecto de ley).
    necesita = set((tipologia.perfiles().get(perfil) or {}).get("necesita") or [])
    anexos = [{"nombre": x.nombre, "descripcion": x.descripcion or "", **{k: (x.ficha or {}).get(k) or "" for k in ("documento", "tipo_documental", "resumen")}}
              for x in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id).order_by(EntradaArchivo.orden))).scalars().all()]
    pedido = await _pedido_original(e) if "pedido_original" in necesita else None
    intel = await inteligencia_de(e.id, todos) if ("inteligencia" in necesita or any(x["tipo"] in ("pl", "norma") for x in todos)) else None
    return {"perfil": perfil, "sugerido": sugerido, "perfiles": {k: v.get("etiqueta", k) for k, v in tipologia.perfiles().items()},
            "tipo_documental": ficha.get("tipo_documental", ""), "identificadores": sorted({x["tipo"] for x in todos}),
            "caso": {"id": c.id, "titulo": c.titulo, "tipo": c.tipo, "clave": c.clave} if c else None,
            "contexto": svc.contexto(perfil, ficha, codigos, caso_dict, docs, acciones, anteriores, texto, tipo_sugerido,
                                     anexos=anexos, pedido=pedido, inteligencia=intel)}


async def _pedido_original(e: Entrada) -> dict | None:
    """El documento propio al que responde el recibido (su número, asunto, fecha y lo que pidió), por «documentos.v1»."""
    if not e.responde_a_documento_id:
        return None
    d = await puertos.documento_texto(e.responde_a_documento_id)
    if not d:
        return None
    # Los puntos del pedido: los párrafos numerados o con viñeta del cuerpo; si no los hay, el cuerpo entero va como texto.
    parrafos = d.get("parrafos") or []
    puntos = [x.strip(" -•·") for x in parrafos if re.match(r"^\s*(\d+[.)]|[a-z][.)]|[-•·])", x)][:30]
    return {"numero": d.get("numero"), "asunto": d.get("asunto"), "fecha": d.get("fecha"), "estado": d.get("estado"), "puntos": puntos,
            "texto": d.get("texto") or ""}


async def inteligencia_de(eid: int, identificadores: list[dict]) -> dict | None:
    """Lo que Inteligencia Legislativa sabe del recibido (2026-11-07, «normas.v1»): su ficha en el acervo con la clase y
    las miradas que le caben, las normas que cita con su vigencia, y cada proyecto de ley que trae como código, con su
    estado según el Congreso. None si el módulo no está montado. Nada se escribe en ninguno de los dos."""
    from tiqsi.modulo import opcional

    normas = opcional("normas.v1")
    if normas is None:
        return None
    salida: dict = {"acervo": None, "normas": [], "proyectos": [], "clase_nombre": "", "recomendadas": []}
    try:
        a = await normas.acervo(f"punku:entrada:{eid}")
    except Exception:  # noqa: BLE001 — un Yachay a medias no tumba la Mesa de Partes
        a = None
    if a:
        salida.update({"acervo": {"id": a["id"], "titulo": a["titulo"], "ruta": a["ruta"], "ruta_estudiar": a["ruta_estudiar"]},
                       "normas": a.get("normas") or [], "clase_nombre": a.get("clase_nombre") or "", "clase": a.get("clase") or "",
                       "recomendadas": a.get("recomendadas") or []})
    vistos: set[str] = set()
    for x in identificadores:
        if x.get("tipo") != "pl" or x["valor"] in vistos:
            continue
        vistos.add(x["valor"])
        try:
            pr = await normas.proyecto(x["valor"])
        except Exception:  # noqa: BLE001
            pr = None
        salida["proyectos"].append({"valor": x["valor"], **(pr or {"numero": "", "titulo": "", "estado": "", "ruta": "", "fecha": "", "proponente": ""}), "hallado": pr is not None})
    return salida


@router.get("/{eid}/inteligencia")
async def inteligencia(eid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """La conexión con Inteligencia Legislativa (2026-11-07; Edison: «no quiero que se creen dos fichas independientes para
    el mismo proyecto de ley… la Mesa de Partes debe actuar como un punto de recepción que alimenta las fichas y los
    análisis de Inteligencia Legislativa»): dónde está este recibido en el acervo, qué normas cita y con qué vigencia, y
    qué proyecto del Congreso corresponde a cada código de proyecto de ley que trae. Solo lectura."""
    e = await _entrada(sesion, eid)
    r = await inteligencia_de(e.id, await identificadores_de(sesion, eid))
    return {"disponible": r is not None, **(r or {})}


class Pegado(BaseModel):
    texto: str = Field(min_length=1, max_length=60000)
    archivo_id: int | None = None
    caso_id: int | None = None


def _leer(texto: str) -> dict:
    pegado = puertos.pegado()
    le = pegado.interpretar(texto, (svc.FORMATO,))
    if not le.valido:
        raise HTTPException(422, {"codigo": "pegado_invalido", "errores": le.errores, "avisos": le.avisos,
                                  "formatos": [f for f in pegado.formatos() if f["tipo"] == svc.FORMATO]})
    return {"valores": le.valores, "avisos": le.avisos, "dudas": le.dudas}


async def _caso_propuesto(sesion: AsyncSession, valores: dict, c: Caso | None) -> tuple[Caso | None, dict | None]:
    """El caso del análisis: el elegido o el del recibido; si no hay y el análisis trae una clave, el que la tiene o el que
    se propone crear (nunca se crea aquí)."""
    if c is not None:
        return c, None
    tipo, clave = valores.get("caso_tipo") or "", str(valores.get("caso_clave") or "").strip()
    if not casos_svc.tipo_valido(tipo) or tipo == "ninguno":
        return None, None
    clave_n = casos_svc.normalizar_clave(tipo, clave) if clave else ""
    if clave_n:
        ya = (await sesion.execute(select(Caso).where(Caso.tipo == tipo, Caso.clave == clave_n))).scalar()
        if ya is not None:
            return ya, None
    return None, {"tipo": tipo, "clave": clave_n, "etiqueta": (tipologia.casos().get(tipo) or {}).get("etiqueta", tipo),
                  "titulo": casos_svc.titulo_sugerido(tipo, clave_n, [{"asunto": valores.get("documento", "")}])}


async def _vista(sesion: AsyncSession, valores: dict, c: Caso | None) -> dict:
    c, crear = await _caso_propuesto(sesion, valores, c)
    caso_dict = casos_svc.como_dict(c) if c is not None else None
    return {"propuesta": svc.propuesta(valores, caso_dict or ({"tipo": crear["tipo"]} if crear else None)),
            "caso": caso_dict, "crear_caso": crear}


@router.post("/{eid}/analisis/leer")
async def leer(eid: int, datos: Pegado, usuario: Usuario = Depends(usuario_actual),
               sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    a = await _archivo(sesion, e, datos.archivo_id)
    lectura = _leer(datos.texto)
    return {**lectura, **await _vista(sesion, lectura["valores"], await _caso_de(sesion, e, a, datos.caso_id, str(lectura["valores"].get("perfil") or "")))}


@router.post("/{eid}/analisis", status_code=201)
async def guardar(eid: int, datos: Pegado, usuario: Usuario = Depends(usuario_actual),
                  sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Guarda el análisis tal como llegó (su texto íntegro) y lo leído; devuelve su propuesta frente al caso."""
    _puede_escribir(usuario)
    e = await _entrada(sesion, eid)
    a = await _archivo(sesion, e, datos.archivo_id)
    lectura = _leer(datos.texto)
    c = await _caso_de(sesion, e, a, datos.caso_id, str(lectura["valores"].get("perfil") or ""))
    v = lectura["valores"]
    x = Analisis(entrada_id=e.id, archivo_id=a.id if a else None, caso_id=c.id if c else None,
                 perfil=v.get("perfil") if v.get("perfil") in tipologia.perfiles() else "general", version=1,
                 texto=datos.texto, resultado=v, usuario_id=usuario.id)
    sesion.add(x)
    punku_eventos.bitacora(sesion, usuario.id, "analisis", f"Análisis {x.perfil} del recibido {e.id}")
    await sesion.commit()
    return {**_analisis_dict(x), **await _vista(sesion, v, c), "avisos": lectura["avisos"]}


async def _analisis(sesion: AsyncSession, aid: int) -> Analisis:
    x = await sesion.get(Analisis, aid)
    if x is None:
        raise HTTPException(404, "El análisis no existe.")
    return x


@router.get("/analisis/{aid}")
async def ver(aid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    x = await _analisis(sesion, aid)
    c = await sesion.get(Caso, x.caso_id) if x.caso_id else None
    nombres = await puertos.nombres_de({x.usuario_id, x.aplicado_por})
    return {**_analisis_dict(x, nombres), **await _vista(sesion, x.resultado or {}, c)}


class Aplicar(BaseModel):
    caso_id: int | None = None
    # Crear la ficha que el análisis propone (su tipo y su clave); si ya existe con esa clave, se usa esa.
    crear_caso: dict | None = None
    campos: list[int] = Field(default_factory=list, max_length=100)        # índices de `actualizar` aceptados
    acciones: list[int] = Field(default_factory=list, max_length=100)      # índices de `acciones` aceptados
    identificadores: bool = True
    texto_para_ficha: bool = False                                         # sumar el párrafo al resumen del caso
    vincular: bool = True                                                  # el documento analizado, al caso
    tipo_documental: bool = False                                          # el tipo que dijo el análisis, a la ficha del documento
    resumen_documento: bool = False                                        # su resumen, al del documento (si estaba vacío)


@router.post("/analisis/{aid}/aplicar")
async def aplicar(aid: int, datos: Aplicar, usuario: Usuario = Depends(usuario_actual),
                  sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Lleva a la ficha lo que la persona aceptó, con la fuente `analisis:N` en el historial del caso. Crear la ficha del
    caso solo si se pide; con una clave que ya existe, se usa la existente."""
    from punku.api_entradas import guardar_identificadores

    _puede_escribir(usuario)
    x = await _analisis(sesion, aid)
    if x.estado == "descartado":
        raise HTTPException(409, "Ese análisis se descartó.")
    e = await _entrada(sesion, x.entrada_id)
    a = await _archivo(sesion, e, x.archivo_id)
    v = x.resultado or {}
    fuente = f"analisis:{x.id}"
    c = await sesion.get(Caso, datos.caso_id) if datos.caso_id else (await sesion.get(Caso, x.caso_id) if x.caso_id else None)
    if c is None and datos.crear_caso:
        tipo = str(datos.crear_caso.get("tipo") or "")
        if not casos_svc.tipo_valido(tipo):
            raise HTTPException(422, "Ese tipo de caso no está en la tipología.")
        clave = casos_svc.normalizar_clave(tipo, str(datos.crear_caso.get("clave") or ""))
        c = (await sesion.execute(select(Caso).where(Caso.tipo == tipo, Caso.clave == clave))).scalar() if clave else None
        if c is None:
            c = Caso(tipo=tipo, clave=clave, titulo=str(datos.crear_caso.get("titulo") or casos_svc.titulo_sugerido(tipo, clave, []))[:2000],
                     creado_por=usuario.id)
            sesion.add(c)
            await sesion.flush()
            sesion.add(CasoHistorial(caso_id=c.id, campo="creado", despues=c.titulo, fuente=fuente, usuario_id=usuario.id))
    hecho: dict = {"campos": [], "acciones": [], "identificadores": 0}
    if c is not None:
        x.caso_id = c.id
        if datos.vincular:
            await _vincular(sesion, c, f"archivo:{a.id}" if a else f"entrada:{e.id}", "documento", "pegado", f"análisis {x.id}", usuario.id)
        prop = svc.propuesta(v, casos_svc.como_dict(c))
        aceptadas = [f for f in prop["actualizaciones"] if f["indice"] in set(datos.campos) and f["estado"] != "igual"]
        nuevos, datos_caso = {}, {}
        for f in aceptadas:
            (nuevos if f["campo"] in svc.COMUNES else datos_caso)[f["campo"]] = f["propuesto"]
        if datos.texto_para_ficha and v.get("texto_para_ficha"):
            nuevos["resumen"] = "\n\n".join(t for t in ((nuevos.get("resumen") or c.resumen or "").strip(), str(v["texto_para_ficha"]).strip()) if t)
        for campo, antes, despues in casos_svc.cambios(c, nuevos, datos_caso):
            sesion.add(CasoHistorial(caso_id=c.id, campo=campo, antes=antes[:4000], despues=despues[:4000], fuente=fuente, usuario_id=usuario.id))
        for k, val in nuevos.items():
            setattr(c, k, val)
        if datos_caso:
            c.datos = {**(c.datos or {}), **datos_caso}
        hecho["campos"] = [f["campo"] for f in aceptadas]
        for acc in prop["acciones"]:
            if acc["indice"] not in set(datos.acciones):
                continue
            tipo = acc.get("tipo") if acc.get("tipo") in casos_svc.TIPOS_ACCION else "accion"
            sesion.add(CasoAccion(caso_id=c.id, tipo=tipo, descripcion=str(acc.get("descripcion") or "")[:4000],
                                  quien=str(acc.get("quien") or "")[:300], fuente_ref=f"entrada:{e.id}", plazo=str(acc.get("plazo") or "")[:10],
                                  origen="pegado", creado_por=usuario.id))
            sesion.add(CasoHistorial(caso_id=c.id, campo="accion", despues=f"{casos_svc.ETIQUETA_ACCION.get(tipo, tipo)}: {str(acc.get('descripcion'))[:300]}",
                                     fuente=fuente, usuario_id=usuario.id))
            hecho["acciones"].append(acc["indice"])
        c.actualizado_en = casos_svc.ahora()
    if datos.identificadores and v.get("identificadores"):
        lista = [{**i, "origen": "pegado"} for i in idents.del_pegado(v["identificadores"])]
        hecho["identificadores"] = await guardar_identificadores(sesion, e.id, lista, archivo_id=a.id if a else None)
    if datos.tipo_documental and v.get("tipo_documental") in tipologia.tipos():
        if a is not None:
            a.ficha = {**(a.ficha or {}), "tipo_documental": v["tipo_documental"]}
        else:
            e.tipo_documental = v["tipo_documental"]
            e.origen_campos = {**(e.origen_campos or {}), "tipo_documental": "pegado"}
        hecho["tipo_documental"] = v["tipo_documental"]
    if datos.resumen_documento and v.get("resumen"):
        if a is not None and not (a.ficha or {}).get("resumen"):
            a.ficha = {**(a.ficha or {}), "resumen": str(v["resumen"])[:4000]}
            hecho["resumen_documento"] = True
        elif a is None and not e.resumen:
            e.resumen = str(v["resumen"])[:4000]
            e.origen_campos = {**(e.origen_campos or {}), "resumen": "pegado"}
            hecho["resumen_documento"] = True
    x.estado, x.aplicado, x.aplicado_por, x.aplicado_en = "aplicado", hecho, usuario.id, datetime.now(timezone.utc)
    await sesion.commit()
    return {"analisis": _analisis_dict(x), "caso": await _ficha(sesion, c) if c is not None else None,
            "recibido": await casos_de_recibido(e.id, usuario, sesion)}


@router.post("/analisis/{aid}/descartar")
async def descartar(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _puede_escribir(usuario)
    x = await _analisis(sesion, aid)
    x.estado = "descartado"
    await sesion.commit()
    return _analisis_dict(x)
