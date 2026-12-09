"""API de los CASOS y de los IDENTIFICADORES de lo recibido (2026-11-07; punku/casos.py, docs/arquitectura.md §Laboratorio).

    GET    /api/entradas/tipologia                       los tipos documentales, los perfiles de análisis y los tipos de caso
    GET    /api/entradas/casos                           el cuadro de casos (filtros combinables) · ?formato=xlsx|csv lo descarga
    POST   /api/entradas/casos                           crea una ficha (si ya existe una con ese tipo y clave, la devuelve)
    POST   /api/entradas/casos/importar                  una relación de proyectos (CUI) a las fichas: plan, y con aplicar=true lo hace
    POST   /api/entradas/casos/reclasificar              los recibidos sin caso, en los tipos de caso (simula; con aplicar=1, un administrador)
    GET    /api/entradas/casos/clave/{ident}/{valor}     la ficha por su clave (el CUI…): la que existe o la propuesta, con sus documentos
    GET    /api/entradas/casos/{id}                      la ficha: documentos, sugeridos, acciones, análisis e historial
    PUT    /api/entradas/casos/{id}                      cambia campos y datos (cada cambio, a su historial)
    POST   /api/entradas/casos/{id}/vinculos             vincula un documento (entrada:N, archivo:N, doc:N, sr:N…)
    DELETE /api/entradas/casos/{id}/vinculos/{vid}
    POST   /api/entradas/casos/{id}/acciones             una acción, compromiso o solicitud · PUT …/acciones/{aid}
    POST   /api/entradas/casos/{id}/oficio               el borrador del oficio del caso (Gestión documental, «documentos.v1»)
    GET    /api/entradas/casos/{id}/exportar             la ficha completa en Excel (xlsx) o Markdown (md)
    GET    /api/entradas/{eid}/casos                     los casos de un recibido, los que se propone crear y el tipo que se le propone
    GET/POST/DELETE /api/entradas/{eid}/identificadores  sus códigos (CUI, proyecto de ley, expediente…)

Se incluye ANTES que el router de recibidos (manifiesto.py): sus rutas fijas no deben caer en `/{eid}`.
"""
from __future__ import annotations

import io
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario, usuario_actual

from punku import busqueda as bsq
from punku import casos as svc
from punku import eventos as punku_eventos
from punku import identificadores as idents
from punku import remitente as rem
from punku import entradas as entradas_svc
from punku import oficios_cui, puertos, tipologia
from punku.entradas import hoy_lima
from punku.texto import sin_gritos
from punku.db import obtener_sesion_punku
from punku.modelos import Analisis, Caso, CasoAccion, CasoHistorial, CasoVinculo, Entrada, EntradaArchivo, EntradaIdentificador

# Campos de caso que son nombres propios (modo título al quitar las mayúsculas).
TITULO = frozenset({"unidad_ejecutora", "unidad_formuladora", "entidad_requerida", "entidad_competente", "solicitante", "autoria", "comision", "lugar"})

router = APIRouter(prefix="/api/entradas", tags=["casos"])


def _puede_escribir(u: Usuario) -> None:
    if u.rol == "invitado":
        raise HTTPException(403, "La cuenta de invitado solo puede consultar.")


async def _caso(sesion: AsyncSession, cid: int) -> Caso:
    c = await sesion.get(Caso, cid)
    if c is None:
        raise HTTPException(404, "El caso no existe.")
    return c


# --- tipología ---------------------------------------------------------------------------------------------------


@router.get("/tipologia")
async def tipologia_completa(_: Usuario = Depends(usuario_actual)) -> dict:
    """Lo extensible de la Mesa de Partes (tipologia.yml): para las listas de la ficha, del caso y del análisis."""
    # `forma`: el tipo solo dice la forma (oficio, memorando…), no una materia: la ficha no lo ofrece como «Materia» (2026-11-08).
    # `materias`: lo que se ofrece como «Materia» (el tema; 2026-11-08), sin las claves que dicen la forma o la relación.
    return {"tipos": {k: {**v, "forma": k not in tipologia.materias()} for k, v in tipologia.tipos().items()}, "materias": tipologia.materias(),
            "perfiles": tipologia.perfiles(), "casos": tipologia.casos(),
            "identificadores": idents.TIPOS, "acciones": svc.ETIQUETA_ACCION, "roles": list(svc.ROLES),
            # Quién envía (2026-12-07, Edison: «para Telegram sale la organización, pero arriba no tengo para actualizar esa
            # data»): las opciones del tipo de remitente y de su sede, para que la ficha deje corregir lo que leyó el prompt.
            "remitente": {"tipos": dict(rem.ETIQUETA_TIPO), "departamentos": list(rem.DEPARTAMENTOS)}}


# --- el cuadro de casos -----------------------------------------------------------------------------------------


async def _conteos(sesion: AsyncSession, ids: list[int]) -> tuple[dict, dict]:
    if not ids:
        return {}, {}
    docs = dict((await sesion.execute(select(CasoVinculo.caso_id, func.count()).where(CasoVinculo.caso_id.in_(ids))
                                      .group_by(CasoVinculo.caso_id))).all())
    pend = dict((await sesion.execute(select(CasoAccion.caso_id, func.count()).where(CasoAccion.caso_id.in_(ids),
                                                                                     CasoAccion.estado == "pendiente")
                                      .group_by(CasoAccion.caso_id))).all())
    return docs, pend


# Lo que una ficha de caso tiene que decir para salir en la búsqueda. Antes era un solo `ilike` con TODO lo escrito
# dentro de un «%…%»: «mina apurimac» no hallaba nada si las dos palabras no estaban pegadas, y «mina» salía en
# «deter­minación» (2026-12-09, Edison: «muestra documentos que nada tienen que ver»). Ahora es lo mismo que hace la
# bandeja de recibidos: cada palabra por su cuenta, por el PRINCIPIO de una palabra y con sus formas equivalentes
# —la sigla, el nombre entero, el sinónimo, la raíz de `punku/siglas.yml`—. Una ficha de caso es toda ficha: no hay
# aquí un «texto del documento» que separar, así que no hace falta la cascada de ámbitos de la bandeja.
CAMPOS_CASO = (Caso.titulo, Caso.clave, Caso.entidad, Caso.resumen, Caso.provincia, Caso.distrito)


def condiciones_de_busqueda(q: str) -> list:
    """Lo que exige cada palabra de lo buscado a una ficha de caso (pura; 2026-12-09): que empiece una palabra, sin
    tildes ni mayúsculas, en su título, su clave, su entidad, su resumen o su lugar. Todas las palabras (y); de cada
    una basta UNA de sus formas (o)."""
    def sin_tildes(col):
        return func.translate(func.lower(col), entradas_svc.CON_TILDE, entradas_svc.SIN_TILDE)

    return [or_(*[sin_tildes(c).op("~")(bsq.patron(f)) for c in CAMPOS_CASO for f in grupo])
            for grupo in bsq.grupos_de_busqueda(q)]


async def _filtrar(sesion: AsyncSession, tipo: str, estado: str, q: str, provincia: str, distrito: str, semaforo: str,
                   pendientes: bool, limite: int) -> list[dict]:
    consulta = select(Caso)
    if tipo:
        consulta = consulta.where(Caso.tipo == tipo)
    if estado == "abiertos":
        consulta = consulta.where(Caso.estado != "cerrado")
    elif estado and estado != "todos":
        consulta = consulta.where(Caso.estado == estado)
    if provincia:
        consulta = consulta.where(func.lower(Caso.provincia) == provincia.lower())
    if distrito:
        consulta = consulta.where(func.lower(Caso.distrito) == distrito.lower())
    if semaforo:
        consulta = consulta.where(Caso.semaforo == semaforo)
    if q.strip():
        consulta = consulta.where(*condiciones_de_busqueda(q))
    filas = (await sesion.execute(consulta.order_by(Caso.actualizado_en.desc()).limit(limite))).scalars().all()
    docs, pend = await _conteos(sesion, [c.id for c in filas])
    salida = [svc.como_dict(c, docs.get(c.id, 0), pend.get(c.id, 0)) for c in filas]
    # Los filtros de la lista usan los datos del MEF separados (2026-11-10, fase 3): la ficha que aún no se actualizó con el
    # MEF desde que se separan los lee de su resumen en texto (solo en la lista; la ficha guarda lo que tiene).
    from punku.mef import separados_de_resumen
    from punku.mef_detalle import contratistas_de

    for c in salida:
        if c["tipo"] == "proyecto_inversion":
            # El detalle del laboratorio no viaja en la lista (pesa; lo trae la ficha, `/casos/{id}/laboratorio`).
            detalle = c["datos"].get("mef_detalle")
            c["datos"] = {k: v for k, v in {**separados_de_resumen(c["datos"]), **c["datos"]}.items() if k != "mef_detalle"}
            if not c["datos"].get("contratistas") and isinstance(detalle, dict) and contratistas_de(detalle):
                c["datos"]["contratistas"] = contratistas_de(detalle)
    return [c for c in salida if c["n_pendientes"]] if pendientes else salida


@router.get("/casos")
async def lista_casos(
    tipo: str = Query("", max_length=40), estado: str = Query("", max_length=20), q: str = Query("", max_length=200),
    provincia: str = Query("", max_length=80), distrito: str = Query("", max_length=80), semaforo: str = Query("", max_length=10),
    pendientes: bool = False, limite: int = Query(500, ge=1, le=5000), formato: str = Query("", max_length=4),
    _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku),
):
    """El cuadro de casos con sus filtros combinados; con `formato=xlsx|csv`, ese mismo cuadro para descargar (las columnas
    propias de su tipo, si se filtró por tipo)."""
    filas = await _filtrar(sesion, tipo, estado, q, provincia, distrito, semaforo, pendientes, limite)
    if formato in ("xlsx", "csv"):
        from punku import exportar

        campos = (tipologia.casos().get(tipo) or {}).get("campos") or {}
        columnas = [("id", "N.º"), ("tipo_etiqueta", "Tipo"), ("clave", "Clave"), ("titulo", "Título"), ("entidad", "Entidad"),
                    ("departamento", "Departamento"), ("provincia", "Provincia"), ("distrito", "Distrito"), ("estado", "Estado"),
                    ("semaforo", "Semáforo"), ("situacion", "Situación oficial"), ("situacion_fuente", "Fuente de la situación"),
                    *[(f"datos.{k}", v) for k, v in campos.items()], ("n_documentos", "Documentos"),
                    ("n_pendientes", "Acciones pendientes"), ("resumen", "Resumen"), ("actualizado_en", "Actualizado")]
        datos = [{**f, **{f"datos.{k}": (f["datos"] or {}).get(k, "") for k in campos}} for f in filas]
        nombre = f"casos{'-' + tipo if tipo else ''}-{datetime.now().strftime('%Y%m%d')}"
        return exportar.respuesta(formato, nombre, "Casos", columnas, datos)
    return {"total": len(filas), "items": filas}


class NuevoCaso(BaseModel):
    tipo: str = Field(min_length=1, max_length=40)
    clave: str = Field("", max_length=120)
    titulo: str = Field("", max_length=2000)
    entidad: str = Field("", max_length=300)
    institucion_id: int | None = None
    departamento: str = Field("", max_length=80)
    provincia: str = Field("", max_length=80)
    distrito: str = Field("", max_length=80)
    resumen: str = ""
    datos: dict = {}
    # Los documentos que la ficha nace reuniendo (entrada:N, archivo:N, doc:N…).
    vincular: list[str] = Field(default_factory=list, max_length=200)


class TextoCui(BaseModel):
    texto: str = Field("", max_length=400_000)
    # Un documento propio de Gestión documental: su texto lo da «documentos.v1» (asunto, referencia y cuerpo).
    documento_id: int | None = None


@router.post("/casos/cui/detectar")
async def detectar_cui(datos: TextoCui, _: Usuario = Depends(usuario_actual)) -> dict:
    """LOS CUI DE UN TEXTO o de un documento propio, con su ficha si la tiene (2026-11-14): lo usa el oficio de Gestión
    documental para ofrecer «Crear la ficha» de los que no están (`POST /casos/cui/agregar`). No escribe."""
    from punku import contrato

    texto = datos.texto
    if datos.documento_id:
        doc = await puertos.documento_texto(datos.documento_id) or {}
        texto = "\n".join(x for x in (texto, str(doc.get("texto") or "")) if x)
    return {"items": await contrato.cuis_del_texto(texto)}


class AgregarCui(BaseModel):
    cui: str = Field(min_length=1, max_length=30)
    confirmar: bool = False
    # El lugar y los datos de la relación de la entidad (`consolidados.agregar`: departamento, provincia, distrito…).
    extra: dict = Field(default_factory=dict)
    # Los documentos que la ficha suma al crearse o al hallarse (entrada:N, doc:N…).
    vincular: list[str] = Field(default_factory=list, max_length=20)


@router.post("/casos/cui/agregar")
async def agregar_cui(datos: AgregarCui, usuario: Usuario = Depends(usuario_actual),
                      sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """AGREGAR UN CUI desde un documento (2026-11-14: un recibido de la Mesa de Partes, un oficio de Gestión documental):
    el mismo camino del consolidado (`consolidados.agregar`, con los datos del MEF y el lugar que confirma la persona) y,
    si quedó la ficha, le suma los documentos de `vincular`. Sin `confirmar` no escribe: devuelve lo que hará."""
    from punku import consolidados

    _puede_escribir(usuario)
    extra = {k: str(v)[:120] for k, v in (datos.extra or {}).items() if isinstance(v, (str, int, float)) and k.isidentifier()}
    r = await consolidados.agregar("casos", datos.cui, datos.confirmar, extra, usuario.id)
    if r.get("estado") == "listo" and r.get("id") and datos.vincular:
        c = await _caso(sesion, int(r["id"]))
        for ref in dict.fromkeys(datos.vincular):
            if re.fullmatch(r"(entrada|archivo|doc|sr):\d+", ref) and not (await sesion.execute(select(CasoVinculo.id).where(
                    CasoVinculo.caso_id == c.id, CasoVinculo.ref == ref))).first():
                await _vincular(sesion, c, ref, "documento", "persona", f"tiene el CUI {c.clave}", usuario.id)
        await sesion.commit()
    return r


@router.post("/casos", status_code=201)
async def crear_caso(datos: NuevoCaso, usuario: Usuario = Depends(usuario_actual),
                     sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Crea la ficha. Si ya hay una del mismo tipo con la misma clave, NO crea otra: la devuelve (`ya_existia`) y le suma
    los documentos pedidos."""
    _puede_escribir(usuario)
    if not svc.tipo_valido(datos.tipo):
        raise HTTPException(422, f"El tipo de caso «{datos.tipo}» no está en la tipología.")
    clave = svc.normalizar_clave(datos.tipo, datos.clave)
    if svc.clave_de_tipo(datos.tipo) == "cui" and clave and not idents.valido("cui", clave):
        raise HTTPException(422, "Un CUI tiene siete dígitos.")
    existente = (await sesion.execute(select(Caso).where(Caso.tipo == datos.tipo, Caso.clave == clave))).scalar() if clave else None
    c = existente
    if c is None:
        # Sin título, el que dicen sus documentos (el asunto del recibido que la hace nacer), no solo «tipo + clave».
        asuntos = []
        eids = [int(r[8:]) for r in datos.vincular if r.startswith("entrada:") and r[8:].isdigit()]
        if eids:
            asuntos = [{"asunto": a or d} for a, d in (await sesion.execute(select(Entrada.asunto, Entrada.documento).where(Entrada.id.in_(eids)))).all()]
        c = Caso(tipo=datos.tipo, clave=clave, titulo=sin_gritos(datos.titulo.strip()) or svc.titulo_sugerido(datos.tipo, clave, asuntos),
                 entidad=sin_gritos(datos.entidad.strip(), "titulo"), institucion_id=datos.institucion_id, departamento=datos.departamento.strip(),
                 provincia=datos.provincia.strip(), distrito=datos.distrito.strip(), resumen=datos.resumen.strip(),
                 datos=_datos_validos(datos.tipo, datos.datos), creado_por=usuario.id)
        sesion.add(c)
        await sesion.flush()
        sesion.add(CasoHistorial(caso_id=c.id, campo="creado", despues=c.titulo, fuente="persona", usuario_id=usuario.id))
    for ref in datos.vincular:
        await _vincular(sesion, c, ref, "documento", "persona", "", usuario.id)
    if c.tipo == "pedido_informacion" and c.clave:
        # El pedido nace con su oficio (2026-11-11): el que nombra su clave, si se encuentra con certeza.
        doc = await oficio_del_pedido(c)
        if doc:
            await _vincular(sesion, c, f"doc:{doc['id']}", "oficio_enviado", "regla", MOTIVO_OFICIO_DEL_PEDIDO, usuario.id)
    punku_eventos.bitacora(sesion, usuario.id, "casos", f"Caso {c.id} ({c.tipo} {c.clave}) {'ampliado' if existente else 'creado'}")
    await sesion.commit()
    return {**svc.como_dict(c), "ya_existia": existente is not None}


def _datos_validos(tipo: str, datos: dict) -> dict:
    """Los datos propios del tipo: solo los campos que su tipología declara, como texto de a lo sumo 4000 caracteres."""
    campos = (tipologia.casos().get(tipo) or {}).get("campos") or {}
    return {k: str(v)[:4000] for k, v in (datos or {}).items() if k in campos and v is not None and str(v).strip() != ""}


# --- una ficha -----------------------------------------------------------------------------------------------------


_RE_REF = __import__("re").compile(r"^(entrada|archivo|doc|sr|evento|tarea|caso):\d{1,9}$")


async def _vincular(sesion: AsyncSession, c: Caso, ref: str, rol: str, origen: str, motivo: str, usuario_id: int | None) -> CasoVinculo | None:
    ref = (ref or "").strip()
    if not _RE_REF.match(ref):
        raise HTTPException(422, "El documento se cita como entrada:N, archivo:N, doc:N, sr:N, evento:N o tarea:N.")
    if ref == f"caso:{c.id}":
        raise HTTPException(422, "Un caso no se vincula consigo mismo.")
    tipo, _, num = ref.partition(":")
    if tipo == "entrada" and await sesion.get(Entrada, int(num)) is None:
        raise HTTPException(422, f"El recibido {num} no existe.")
    if tipo == "archivo" and await sesion.get(EntradaArchivo, int(num)) is None:
        raise HTTPException(422, f"El archivo {num} no existe.")
    ya = (await sesion.execute(select(CasoVinculo).where(CasoVinculo.caso_id == c.id, CasoVinculo.ref == ref))).scalar()
    if ya is not None:
        return ya
    v = CasoVinculo(caso_id=c.id, ref=ref, rol=rol if rol in svc.ROLES else "documento", origen=origen,
                    motivo=(motivo or "")[:300], creado_por=usuario_id)
    sesion.add(v)
    sesion.add(CasoHistorial(caso_id=c.id, campo="vinculo", despues=f"{ref} ({v.rol})", fuente=origen, usuario_id=usuario_id))
    c.actualizado_en = svc.ahora()
    return v


async def _documentos_de(sesion: AsyncSession, vinculos: list[CasoVinculo]) -> list[dict]:
    """Cada vínculo con lo que se ve de su documento (recibido, anexo, documento propio)."""
    from punku.entradas import ETIQUETA_ESTADO

    eids = [int(v.ref[8:]) for v in vinculos if v.ref.startswith("entrada:")]
    aids = [int(v.ref[8:]) for v in vinculos if v.ref.startswith("archivo:")]
    dids = [int(v.ref[4:]) for v in vinculos if v.ref.startswith("doc:")]
    ents = {e.id: e for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(eids)))).scalars()} if eids else {}
    arcs = {a.id: a for a in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.id.in_(aids)))).scalars()} if aids else {}
    docs = await puertos.breves(dids) if dids else {}
    salida = []
    for v in vinculos:
        tipo, _, num = v.ref.partition(":")
        d = {"vinculo_id": v.id, "ref": v.ref, "rol": v.rol, "origen": v.origen, "motivo": v.motivo,
             "creado_en": v.creado_en.isoformat() if v.creado_en else None, "titulo": v.ref, "detalle": "", "fecha": ""}
        if tipo == "entrada" and int(num) in ents:
            e = ents[int(num)]
            d.update(titulo=e.asunto or e.documento or e.nombre_original, detalle=" · ".join(
                x for x in (e.documento, e.remitente, ETIQUETA_ESTADO.get(e.estado, e.estado)) if x), fecha=e.fecha_recepcion,
                entrada_id=e.id, resumen=e.resumen, tipo_documental=e.tipo_documental)
        elif tipo == "archivo" and int(num) in arcs:
            a = arcs[int(num)]
            f = a.ficha or {}
            d.update(titulo=f.get("asunto") or a.descripcion or a.nombre, detalle=" · ".join(
                x for x in (f.get("documento"), f"anexo del recibido n.º {a.entrada_id}") if x), fecha=f.get("fecha_documento", ""),
                entrada_id=a.entrada_id, archivo_id=a.id, resumen=f.get("resumen", ""), tipo_documental=f.get("tipo_documental", ""))
        elif tipo == "sr":
            d.update(titulo=f"Semana de representación n.º {num}", detalle="Semana de representación")
        elif tipo == "doc" and int(num) in docs:
            x = docs[int(num)]
            d.update(titulo=x.get("asunto", ""), detalle=" · ".join(str(y) for y in (x.get("numero"), str(x.get("estado", "")).lower()) if y),
                     documento_id=int(num), numero=x.get("numero") or "", estado=x.get("estado") or "")
        salida.append(d)
    salida.sort(key=lambda d: d.get("fecha") or "", reverse=True)
    return salida


async def _con_identificador(sesion: AsyncSession, tipo_ident: str, valor: str) -> list[dict]:
    """Los recibidos (y anexos) que traen ese identificador."""
    filas = (await sesion.execute(select(EntradaIdentificador.entrada_id, EntradaIdentificador.archivo_id, EntradaIdentificador.origen)
                                  .where(EntradaIdentificador.tipo == tipo_ident, EntradaIdentificador.valor == valor))).all()
    eids = sorted({f[0] for f in filas})
    if not eids:
        return []
    ents = {e.id: e for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(eids)))).scalars()}
    salida = []
    for eid, aid, origen in filas:
        e = ents.get(eid)
        if e is None:
            continue
        salida.append({"ref": f"archivo:{aid}" if aid else f"entrada:{eid}", "entrada_id": eid, "archivo_id": aid,
                       "asunto": e.asunto or e.documento, "remitente": e.remitente, "fecha": e.fecha_recepcion, "origen": origen,
                       "estado": e.estado, "provincia": e.provincia, "distrito": e.distrito})
    return salida


async def _ficha(sesion: AsyncSession, c: Caso) -> dict:
    vinculos = (await sesion.execute(select(CasoVinculo).where(CasoVinculo.caso_id == c.id).order_by(CasoVinculo.id))).scalars().all()
    documentos = await _documentos_de(sesion, vinculos)
    ya = {v.ref for v in vinculos} | {f"entrada:{d['entrada_id']}" for d in documentos if d.get("archivo_id")}
    sugeridos = []
    ident = svc.clave_de_tipo(c.tipo)
    if ident and c.clave:
        # Un anexo cuyo recibido ya está en el caso no se vuelve a proponer: ya está, con su recibido.
        en_caso = {int(r[8:]) for r in ya if r.startswith("entrada:")}
        vistos: set[str] = set()
        for s_ in await _con_identificador(sesion, ident, c.clave):
            if s_["ref"] in ya or s_["entrada_id"] in en_caso or f"entrada:{s_['entrada_id']}" in vistos:
                continue
            vistos.add(f"entrada:{s_['entrada_id']}")
            sugeridos.append({**s_, "ref": f"entrada:{s_['entrada_id']}"} if s_["archivo_id"] else s_)
    acciones = (await sesion.execute(select(CasoAccion).where(CasoAccion.caso_id == c.id)
                                     .order_by(CasoAccion.estado != "pendiente", CasoAccion.plazo, CasoAccion.id))).scalars().all()
    analisis = (await sesion.execute(select(Analisis).where(Analisis.caso_id == c.id).order_by(Analisis.id.desc()))).scalars().all()
    historial = (await sesion.execute(select(CasoHistorial).where(CasoHistorial.caso_id == c.id)
                                      .order_by(CasoHistorial.id.desc()).limit(200))).scalars().all()
    nombres = await puertos.nombres_de({h.usuario_id for h in historial} | {a.responsable_id for a in acciones}
                                       | {a.usuario_id for a in analisis})
    pendientes = sum(1 for a in acciones if a.estado == "pendiente")
    return {
        **svc.como_dict(c, len(documentos), pendientes),
        "documentos": documentos, "sugeridos": sugeridos,
        "acciones": [{**svc.accion_dict(a), "responsable": nombres.get(a.responsable_id, "")} for a in acciones],
        "analisis": [{"id": a.id, "perfil": a.perfil, "perfil_etiqueta": (tipologia.perfiles().get(a.perfil) or {}).get("etiqueta", a.perfil),
                      "estado": a.estado, "entrada_id": a.entrada_id, "archivo_id": a.archivo_id,
                      "resumen": str((a.resultado or {}).get("resumen") or "")[:600], "usuario": nombres.get(a.usuario_id, ""),
                      "creado_en": a.creado_en.isoformat() if a.creado_en else None} for a in analisis],
        "historial": [{"id": h.id, "campo": h.campo, "antes": h.antes, "despues": h.despues, "fuente": h.fuente,
                       "usuario": nombres.get(h.usuario_id, ""), "creado_en": h.creado_en.isoformat() if h.creado_en else None}
                      for h in historial],
        "enlaces": enlaces_externos(c) + await enlaces_inteligencia(c),
    }


def enlaces_externos(c: Caso) -> list[dict]:
    """Dónde consultar el caso fuera de Qillqa (lo verifica una persona: aquí no se lee nada de esas páginas)."""
    if c.tipo == "proyecto_inversion" and c.clave:
        return [{"etiqueta": "Consulta de la inversión en el MEF (SSI)", "url": f"https://ofi5.mef.gob.pe/ssi/Ssi/Index?codigo={c.clave}&tipo=2"}]
    return []


async def enlaces_inteligencia(c: Caso) -> list[dict]:
    """La ficha del mismo proyecto de ley en Inteligencia Legislativa (2026-11-07; Edison: «no quiero que se creen dos fichas
    independientes para el mismo proyecto de ley»): el caso de la Mesa de Partes es el expediente de la entidad (lo
    recibido, lo pedido, las acciones); la ficha del Congreso vive en Yachay y aquí solo se enlaza. Sin el módulo, nada."""
    from tiqsi.modulo import opcional

    if c.tipo != "proyecto_ley" or not c.clave:
        return []
    normas = opcional("normas.v1")
    if normas is None:
        return []
    try:
        pr = await normas.proyecto(c.clave)
    except Exception:  # noqa: BLE001
        return []
    if not pr:
        return [{"etiqueta": f"Proyecto de ley {c.clave}: aún no está en el Congreso indexado por Yachay", "url": "", "interno": "/inteligencia/congreso"}]
    return [{"etiqueta": f"Ficha del Congreso en Yachay: PL {pr['numero']} · {pr.get('estado') or 'sin estado'}", "url": "", "interno": pr["ruta"]}]


# --- una relación de proyectos (2026-11-08; punku/importar_casos.py) ------------------------------------------------


class Importacion(BaseModel):
    """La tabla pegada (CSV, TSV o Markdown con la columna CUI), el Presupuesto al que se proponen y de dónde sale."""

    texto: str = Field(min_length=1, max_length=200_000)
    presupuesto: str = Field("", max_length=40)
    fuente: str = Field("relación de la entidad", max_length=120)
    aplicar: bool = False
    mef: bool = False


@router.post("/casos/importar")
async def importar_casos(datos: Importacion, usuario: Usuario = Depends(usuario_actual)) -> dict:
    """Una relación de proyectos de inversión entra a las fichas (2026-11-08; punku/importar_casos.py): sin `aplicar`
    devuelve el plan (qué crearía, qué llenaría en las que existen, qué CUI no vale); con `aplicar` lo hace y deja cada
    cambio en el historial con la fuente `lista:<fuente>`; con `mef`, verifica cada CUI en el MEF y anota las discrepancias.
    Nunca duplica una ficha ni pisa el monto del MEF ni la situación oficial."""
    from punku import importar_casos as imp

    if datos.aplicar:
        _puede_escribir(usuario)
    try:
        return await imp.importar(datos.texto, datos.presupuesto or str(datetime.now().year + 1), datos.fuente.strip() or "relación de la entidad",
                                  usuario.id, datos.aplicar, datos.mef)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


# --- la consulta del MEF (2026-11-07; punku/mef.py) ----------------------------------------------------------------


def _hoy() -> str:
    from punku.entradas import hoy_lima

    return hoy_lima()


async def _aplicar_mef(sesion: AsyncSession, c: Caso, r: dict, usuario_id: int | None) -> list[str]:
    """Lleva lo del MEF a la ficha: los campos del MEF siempre, los demás si están vacíos; cada cambio a su historial con
    la fuente «mef:<fecha>». La situación oficial no se toca (se ofrece aparte). → los campos que cambiaron."""
    from punku import mef

    cambios = mef.cambios_mef(c.datos or {}, r["campos"])
    fuente = f"mef:{_hoy()}"
    d = dict(c.datos or {})
    for k, (antes, despues) in cambios.items():
        sesion.add(CasoHistorial(caso_id=c.id, campo=f"datos.{k}", antes=antes[:4000], despues=despues[:4000], fuente=fuente, usuario_id=usuario_id))
        d[k] = despues
    d["consulta_mef"] = f"{_hoy()} · {r['resumen']}"[:4000]
    # El detalle del laboratorio (2026-11-11; punku/mef_detalle.py): se reemplaza entero con cada consulta (no va al
    # historial campo por campo; la fecha de la consulta va dentro).
    if r.get("detalle"):
        d["mef_detalle"] = r["detalle"]
    c.datos = d
    if not c.entidad and r.get("entidad"):
        sesion.add(CasoHistorial(caso_id=c.id, campo="entidad", despues=r["entidad"], fuente=fuente, usuario_id=usuario_id))
        c.entidad = r["entidad"]
    etiqueta = (tipologia.casos().get(c.tipo) or {}).get("etiqueta", "")
    # El título automático («Proyecto de inversión 2483904: <asunto del primer documento>») cede al nombre oficial; uno
    # que escribió una persona (en el historial), no.
    puesto_a_mano = (await sesion.execute(select(CasoHistorial.id).where(CasoHistorial.caso_id == c.id, CasoHistorial.campo == "titulo",
                                                                         CasoHistorial.fuente == "persona"))).first()
    if r.get("titulo") and not puesto_a_mano and (not c.titulo or c.titulo.strip().startswith(f"{etiqueta} {c.clave}".strip())):
        sesion.add(CasoHistorial(caso_id=c.id, campo="titulo", antes=c.titulo, despues=r["titulo"], fuente=fuente, usuario_id=usuario_id))
        c.titulo = r["titulo"]
    c.actualizado_en = svc.ahora()
    return list(cambios)


@router.get("/casos/{cid}/laboratorio")
async def laboratorio_de_inversion(cid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """EL LABORATORIO DE LA INVERSIÓN (2026-11-11; punku/laboratorio_cui.py): indicadores, alertas, línea de tiempo, grupos a
    los que pertenece y el detalle del MEF (ejecución por año, mes y fuente; contratos del SEACE; obras de INFOBRAS;
    control; brechas), con la fecha de la consulta. Nada se consulta aquí: es lo que guardó el último «Actualizar del MEF»."""
    from punku import laboratorio_cui as lab
    from punku import mef
    from punku.mef import separados_de_resumen

    c = await _caso(sesion, cid)
    if c.tipo != "proyecto_inversion":
        raise HTTPException(422, "El laboratorio es de los proyectos de inversión.")
    datos = {**separados_de_resumen(c.datos or {}), **(c.datos or {})}
    detalle = datos.get("mef_detalle") or {}
    ficha = await _ficha(sesion, c)
    otros = [{"provincia": o.provincia, "distrito": o.distrito, "datos": o.datos or {}} for o in (await sesion.execute(
        select(Caso).where(Caso.tipo == "proyecto_inversion", Caso.id != c.id))).scalars()]
    documentos = [{"fecha": d.get("fecha"), "titulo": d.get("titulo"), "detalle": d.get("detalle", "")} for d in ficha.get("documentos") or []]
    hoy = _hoy()
    consultado = detalle.get("consultado") or str(datos.get("consulta_mef") or "")[:10]
    # Las fuentes en APA 7, con el CUI y el día de la consulta (2026-11-16).
    del_mef, de_qillqa = lab.fuentes(c.clave, consultado)
    return {"id": c.id, "cui": c.clave, "titulo": c.titulo, "consultado": consultado, "fuente": del_mef,
            "enlace": mef.FICHA.format(cui=c.clave) if c.clave else "", "con_detalle": bool(detalle),
            "indicadores": lab.indicadores(datos, del_mef, de_qillqa), "alertas": lab.alertas(datos, hoy, del_mef, de_qillqa),
            "linea": lab.linea_de_tiempo(datos, documentos),
            "grupos": lab.grupos({"provincia": c.provincia, "distrito": c.distrito}, datos, otros),
            "detalle": {k: detalle.get(k) or [] for k in ("anual", "mensual", "fuentes", "contratos", "obras", "control", "brechas", "paralizaciones")},
            "sin_respuesta": detalle.get("sin_respuesta") or []}


class IdsTablero(BaseModel):
    ids: list[int] = Field(default_factory=list, max_length=2000)


@router.post("/casos/tablero")
async def tablero_de_inversiones(datos: IdsTablero, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """EL LABORATORIO DE VARIOS CUI (2026-11-11; punku/laboratorio_cui.py `tablero`): de las fichas pedidas (las de un
    consolidado), solo los proyectos de inversión: totales, alertas con cuántos y cuáles, distribuciones por provincia,
    función, fase, estado, nivel de gobierno, sector y UEI, la ejecución por año de todos y los de menor avance."""
    from punku import laboratorio_cui as lab
    from punku.mef import separados_de_resumen

    filas = (await sesion.execute(select(Caso).where(Caso.id.in_(datos.ids), Caso.tipo == "proyecto_inversion"))).scalars().all() if datos.ids else []
    fichas = [{"id": c.id, "clave": c.clave, "titulo": c.titulo, "provincia": c.provincia, "distrito": c.distrito,
               "datos": {**separados_de_resumen(c.datos or {}), **(c.datos or {})}} for c in filas]
    return lab.tablero(fichas, _hoy())


class IdsRegistros(BaseModel):
    fuente: str = Field(max_length=40)
    ids: list[str] = Field(default_factory=list, max_length=5000)


async def oficio_del_pedido(c: Caso) -> dict | None:
    """EL OFICIO DE UN PEDIDO DE INFORMACIÓN (2026-11-11, Edison: «vincúlalas»): el documento propio cuyo número es la clave
    del pedido. Solo por un identificador verificable: la cita trae serie, número, año y las siglas de la entidad, y el
    documento hallado tiene ese número completo y la serie que nombra el título (sin título que lo nombre, la de oficio o
    la de oficio múltiple). Si dos documentos lo cumplen, no se vincula ninguno."""
    from punku import entradas
    from punku.config import config

    del_titulo, de_la_clave = svc.citas_del_pedido(c.titulo, c.clave)
    refs = [del_titulo] if del_titulo else de_la_clave
    series = {x["serie"] for x in (entradas.referencia_citada(r) for r in refs) if x}

    def es_el(doc: dict | None) -> bool:
        """El documento tiene EXACTAMENTE el número de la clave (con sus siglas) y es de la serie que se busca."""
        numero = str((doc or {}).get("numero") or "")
        cita = entradas.referencia_citada(svc.numero_separado(numero))
        return bool(numero) and idents.normalizar("pedido", numero) == c.clave and bool(cita) and cita["serie"] in series

    hallados: dict[int, dict] = {}
    for ref in refs:
        cita = entradas.referencia_citada(ref)
        if cita and entradas.cita_propia_segura(cita, ref, config.siglas):
            doc = await puertos.documento_citado(cita)
            if es_el(doc):
                hallados[int(doc["id"])] = doc
    if not hallados:
        # La búsqueda por número da el más reciente con ese número (otro emisor puede tenerlo): entre los oficios que
        # esperan respuesta, el que tiene el número completo.
        hallados = {int(d["id"]): d for d in await puertos.esperan_respuesta() if es_el(d)}
    return next(iter(hallados.values())) if len(hallados) == 1 else None


MOTIVO_OFICIO_DEL_PEDIDO = "el número del oficio es la clave del pedido"


@router.post("/casos/pedidos/vincular-oficios")
async def vincular_oficios_de_pedidos(aplicar: bool = Query(False), usuario: Usuario = Depends(usuario_actual),
                                      sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Vincula a cada ficha de pedido de información el oficio que nombra su clave, si aún no lo tiene. SIMULA por omisión
    (dice qué vincularía); con `aplicar=true`, vincula (origen «regla», con su motivo en el historial)."""
    _puede_escribir(usuario)
    salida = []
    for c in (await sesion.execute(select(Caso).where(Caso.tipo == "pedido_informacion", Caso.clave != "").order_by(Caso.id))).scalars().all():
        doc = await oficio_del_pedido(c)
        if not doc:
            continue
        ref = f"doc:{doc['id']}"
        if (await sesion.execute(select(CasoVinculo.id).where(CasoVinculo.caso_id == c.id, CasoVinculo.ref == ref))).first():
            continue
        salida.append({"caso_id": c.id, "clave": c.clave, "titulo": c.titulo, "documento_id": doc["id"], "numero": doc.get("numero", "")})
        if aplicar:
            await _vincular(sesion, c, ref, "oficio_enviado", "regla", MOTIVO_OFICIO_DEL_PEDIDO, usuario.id)
    if aplicar and salida:
        await sesion.commit()
    return {"aplicado": aplicar, "vinculos": salida}


@router.post("/casos/tablero-registros")
async def tablero_de_registros(datos: IdsRegistros, _: Usuario = Depends(usuario_actual)) -> dict:
    """EL MISMO LABORATORIO PARA LO QUE NO ES UN CUI (2026-11-11; etapa 4; punku/laboratorio_registros.py): el tablero de
    los oficios enviados o de los recibidos que muestra un consolidado, con las MISMAS filas del Generador."""
    from punku import laboratorio_registros as lab
    from punku.consolidados import consolidado

    calcular = lab.TABLEROS.get(datos.fuente)
    if calcular is None:
        raise HTTPException(422, "Esa fuente no tiene tablero.")
    pedidos = set(datos.ids)
    return calcular([f for f in await consolidado(datos.fuente) if str(f.get("_id")) in pedidos])


@router.get("/casos/{cid}/laboratorio-caso")
async def laboratorio_del_caso(cid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """EL LABORATORIO DE UNA FICHA QUE NO ES UN CUI (2026-11-11; etapa 4): sus oficios enviados con sus respuestas, sus
    recibidos y sus acciones, con los mismos tableros del Generador sobre lo vinculado a la ficha."""
    from punku import laboratorio_registros as lab
    from punku.consolidados import consolidado

    c = await _caso(sesion, cid)
    refs = [v.ref for v in (await sesion.execute(select(CasoVinculo).where(CasoVinculo.caso_id == c.id))).scalars()]
    dids = {r[4:] for r in refs if r.startswith("doc:")}
    eids = {r[8:] for r in refs if r.startswith("entrada:")}
    oficios = [f for f in await consolidado("enviados_seguimiento") if str(f.get("_id")) in dids] if dids else []
    # Los vinculados que Gestión documental no sigue (sin «espera respuesta»): con su estado y las respuestas que llegaron.
    faltan = {int(d) for d in dids if d.isdigit()} - {int(f["_id"]) for f in oficios}
    if faltan:
        respuestas: dict[int, list[str]] = {}
        for did, fecha in (await sesion.execute(select(Entrada.responde_a_documento_id, Entrada.fecha_recepcion)
                                                .where(Entrada.responde_a_documento_id.in_(faltan)))).all():
            respuestas.setdefault(did, []).append(str(fecha or ""))
        breves = await puertos.breves(faltan)
        oficios += [lab.oficio_sin_seguimiento(breves[d], respuestas.get(d, [])) for d in sorted(faltan) if d in breves]
    recibidos = [f for f in await consolidado("recibidos") if str(f.get("_id")) in eids] if eids else []
    acciones = [svc.accion_dict(a) for a in (await sesion.execute(select(CasoAccion).where(CasoAccion.caso_id == c.id))).scalars()]
    return {"id": c.id, "oficios": lab.tablero_oficios(oficios) if oficios else None,
            "recibidos": lab.tablero_recibidos(recibidos) if recibidos else None, "acciones": lab.acciones_del_caso(acciones, _hoy())}


@router.get("/casos/territorio")
async def inversiones_del_territorio(_: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """LAS INVERSIONES DEL TERRITORIO (2026-11-11; etapa 3 del laboratorio; punku/mef_abiertos.py): el departamento, cuántas
    hay, de qué fecha es el archivo del MEF y si se está trayendo."""
    from punku import mef_abiertos

    return await mef_abiertos.resumen(sesion)


@router.post("/casos/territorio/actualizar", status_code=202)
async def actualizar_territorio(_: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Trae el archivo de datos abiertos del MEF en segundo plano (unos minutos: son 250 MB que se leen en flujo y no se
    guardan). Una descarga a la vez; lo que había se conserva si falla."""
    import asyncio

    from punku import mef_abiertos

    if not mef_abiertos.ESTADO["en_curso"]:
        tarea = asyncio.create_task(mef_abiertos.actualizar())
        _TAREAS.add(tarea)
        tarea.add_done_callback(_TAREAS.discard)
        await asyncio.sleep(0)
    return await mef_abiertos.resumen(sesion)


# Las tareas en segundo plano vivas (sin una referencia, el recolector podría llevárselas a medias).
_TAREAS: set = set()


@router.get("/casos/{cid}/mef")
async def consultar_mef(cid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Lo que dice hoy la consulta de inversiones del MEF del CUI del caso y qué cambiaría en la ficha (nada se guarda)."""
    from punku import mef

    c = await _caso(sesion, cid)
    if svc.clave_de_tipo(c.tipo) != "cui" or not c.clave:
        raise HTTPException(422, "Solo un proyecto de inversión con su CUI se consulta en el MEF.")
    try:
        r = await mef.consultar(c.clave, _hoy())
    except mef.ErrorMef as e:
        raise HTTPException(502, str(e)) from None
    campos = (tipologia.casos().get(c.tipo) or {}).get("campos") or {}
    return {**{k: v for k, v in r.items() if k != "crudo"},
            "cambios": [{"campo": k, "etiqueta": campos.get(k, k), "antes": a, "despues": b}
                        for k, (a, b) in mef.cambios_mef(c.datos or {}, r["campos"]).items()],
            "situacion_sugerida": r["campos"].get("situacion_invierte", "")}


@router.post("/casos/{cid}/mef")
async def aplicar_mef(cid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Consulta el MEF y lleva a la ficha lo que es del MEF (con su fuente en el historial)."""
    from punku import mef

    _puede_escribir(usuario)
    c = await _caso(sesion, cid)
    if svc.clave_de_tipo(c.tipo) != "cui" or not c.clave:
        raise HTTPException(422, "Solo un proyecto de inversión con su CUI se consulta en el MEF.")
    try:
        r = await mef.consultar(c.clave, _hoy())
    except mef.ErrorMef as e:
        raise HTTPException(502, str(e)) from None
    cambiados = await _aplicar_mef(sesion, c, r, usuario.id)
    await sesion.commit()
    return {"cambiados": cambiados, "resumen": r["resumen"], "fuente": r["fuente"], "caso": await _ficha(sesion, c)}


@router.post("/casos/mef")
async def aplicar_mef_a_todos(usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """«Actualizar del MEF» para todo el cuadro de proyectos de inversión abiertos: uno por uno, con una pausa breve
    (el servidor del MEF es de todos). → por caso, lo que cambió o por qué no se pudo."""
    import asyncio

    from punku import mef

    _puede_escribir(usuario)
    filas = (await sesion.execute(select(Caso).where(Caso.tipo == "proyecto_inversion", Caso.clave != "",
                                                     Caso.estado != "cerrado").order_by(Caso.id))).scalars().all()
    salida = []
    for c in filas[:200]:
        try:
            r = await mef.consultar(c.clave, _hoy())
            salida.append({"id": c.id, "clave": c.clave, "cambiados": await _aplicar_mef(sesion, c, r, usuario.id), "resumen": r["resumen"]})
            await sesion.commit()
        except mef.ErrorMef as e:
            salida.append({"id": c.id, "clave": c.clave, "error": str(e)})
        await asyncio.sleep(0.4)
    punku_eventos.bitacora(sesion, usuario.id, "casos", f"Consulta del MEF de {len(salida)} proyecto(s) de inversión")
    await sesion.commit()
    return {"total": len(salida), "items": salida}


@router.get("/casos/clave/{ident}/{valor}")
async def caso_por_clave(ident: str, valor: str, _: Usuario = Depends(usuario_actual),
                         sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """La ficha por su clave (Edison: «ingresar el CUI y abrir la ficha»): la que existe, o la que se propone crear con
    los recibidos que traen ese código. Nunca crea nada."""
    valor_n = idents.normalizar(ident, valor)
    tipo = svc.tipos_por_identificador().get(ident)
    if not tipo:
        raise HTTPException(422, f"«{ident}» no es la clave de ningún tipo de caso.")
    if ident in idents.TIPOS and not idents.valido(ident, valor_n):
        raise HTTPException(422, f"«{valor}» no tiene la forma de un {idents.etiqueta(ident)}.")
    c = (await sesion.execute(select(Caso).where(Caso.tipo == tipo, Caso.clave == valor_n))).scalar()
    if c is not None:
        return {"caso": await _ficha(sesion, c), "propuesta": None}
    recibidos = await _con_identificador(sesion, ident, valor_n)
    return {"caso": None, "propuesta": {"tipo": tipo, "clave": valor_n, "titulo": svc.titulo_sugerido(tipo, valor_n, recibidos),
                                        "recibidos": recibidos,
                                        "etiqueta": (tipologia.casos().get(tipo) or {}).get("etiqueta", tipo)}}


@router.get("/casos/{cid}")
async def ver_caso(cid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    return await _ficha(sesion, await _caso(sesion, cid))


class CambioCaso(BaseModel):
    titulo: str | None = Field(None, max_length=2000)
    entidad: str | None = Field(None, max_length=300)
    institucion_id: int | None = None
    departamento: str | None = Field(None, max_length=80)
    provincia: str | None = Field(None, max_length=80)
    distrito: str | None = Field(None, max_length=80)
    estado: str | None = None
    semaforo: str | None = None
    situacion: str | None = None
    situacion_fuente: str | None = Field(None, max_length=300)
    resumen: str | None = None
    nota: str | None = None
    datos: dict | None = None
    # De dónde salió el cambio: una persona o un análisis aplicado («analisis:N»).
    fuente: str = Field("persona", max_length=60)


@router.put("/casos/{cid}")
async def cambiar_caso(cid: int, datos: CambioCaso, usuario: Usuario = Depends(usuario_actual),
                       sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Cambia la ficha; cada cambio queda en su historial con su fuente. La situación OFICIAL exige su fuente."""
    _puede_escribir(usuario)
    c = await _caso(sesion, cid)
    nuevos = datos.model_dump(exclude={"datos", "fuente"}, exclude_none=True)
    if "estado" in nuevos and nuevos["estado"] not in svc.ESTADOS:
        raise HTTPException(422, "Estado: abierto, en_seguimiento o cerrado.")
    if "semaforo" in nuevos and nuevos["semaforo"] not in svc.SEMAFOROS:
        raise HTTPException(422, "Semáforo: verde, ambar, rojo o vacío.")
    if nuevos.get("situacion") and not (nuevos.get("situacion_fuente") or c.situacion_fuente):
        raise HTTPException(422, "La situación oficial necesita su fuente (el documento o la consulta que la dice).")
    fuente = datos.fuente if datos.fuente == "persona" or datos.fuente.startswith("analisis:") else "persona"
    datos_nuevos = None
    if datos.datos is not None:
        campos = (tipologia.casos().get(c.tipo) or {}).get("campos") or {}
        datos_nuevos = {k: (str(v)[:4000] if v is not None else None) for k, v in datos.datos.items() if k in campos}
    lista = svc.cambios(c, nuevos, datos_nuevos)
    for campo, antes, despues in lista:
        sesion.add(CasoHistorial(caso_id=c.id, campo=campo, antes=antes[:4000], despues=despues[:4000], fuente=fuente, usuario_id=usuario.id))
    # Nada en mayúsculas (2026-11-08): el título y los datos en modo oración; la entidad y las unidades, en modo título.
    for k, v in nuevos.items():
        setattr(c, k, (sin_gritos(v.strip(), "titulo") if k == "entidad" else sin_gritos(v.strip()) if k == "titulo" else v.strip()) if isinstance(v, str) else v)
    if datos_nuevos:
        d = dict(c.datos or {})
        for k, v in datos_nuevos.items():
            if v in (None, ""):
                d.pop(k, None)
            else:
                d[k] = sin_gritos(v, "titulo") if k in TITULO else sin_gritos(v)
        c.datos = d
    c.actualizado_en = svc.ahora()
    await sesion.commit()
    return await _ficha(sesion, c)


class NuevoVinculo(BaseModel):
    ref: str = Field(min_length=3, max_length=40)
    rol: str = "documento"
    motivo: str = Field("", max_length=300)


@router.post("/casos/{cid}/vinculos", status_code=201)
async def vincular(cid: int, datos: NuevoVinculo, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _puede_escribir(usuario)
    c = await _caso(sesion, cid)
    await _vincular(sesion, c, datos.ref, datos.rol, "persona", datos.motivo, usuario.id)
    await sesion.commit()
    return await _ficha(sesion, c)


@router.delete("/casos/{cid}/vinculos/{vid}")
async def desvincular(cid: int, vid: int, usuario: Usuario = Depends(usuario_actual),
                      sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _puede_escribir(usuario)
    c = await _caso(sesion, cid)
    v = await sesion.get(CasoVinculo, vid)
    if v is None or v.caso_id != c.id:
        raise HTTPException(404, "Ese documento no está en el caso.")
    sesion.add(CasoHistorial(caso_id=c.id, campo="vinculo", antes=f"{v.ref} ({v.rol})", despues="", fuente="persona", usuario_id=usuario.id))
    await sesion.delete(v)
    await sesion.commit()
    return await _ficha(sesion, c)


class NuevaAccion(BaseModel):
    tipo: str = "accion"
    descripcion: str = Field(min_length=2, max_length=4000)
    quien: str = Field("", max_length=300)
    fuente_ref: str = Field("", max_length=40)
    responsable_id: int | None = None
    plazo: str = Field("", max_length=10)
    origen: str = "persona"


def _plazo(texto: str) -> str:
    t = (texto or "").strip()
    if not t:
        return ""
    try:
        return datetime.strptime(t, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise HTTPException(422, "El plazo va como AAAA-MM-DD.") from None


@router.post("/casos/{cid}/acciones", status_code=201)
async def nueva_accion(cid: int, datos: NuevaAccion, usuario: Usuario = Depends(usuario_actual),
                       sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _puede_escribir(usuario)
    c = await _caso(sesion, cid)
    await registrar_accion(sesion, c, datos, usuario)
    return await _ficha(sesion, c)


async def registrar_accion(sesion: AsyncSession, c: Caso, datos: NuevaAccion, usuario) -> CasoAccion:
    """Una acción, compromiso o solicitud de un caso, una sola vez para la web y para el contrato «recibidos.v1» (el
    bot): la valida, la guarda con su línea en el historial del caso y avisa a quien se le encarga. `usuario` es quien
    la registra (`id` y `nombre_completo`); el permiso lo comprueba quien llama. Hace commit."""
    if datos.tipo not in svc.TIPOS_ACCION:
        raise HTTPException(422, "Ese tipo de acción no existe.")
    if datos.responsable_id and not await puertos.cuenta_activa(datos.responsable_id):
        raise HTTPException(422, "El responsable no es una cuenta activa.")
    a = CasoAccion(caso_id=c.id, tipo=datos.tipo, descripcion=datos.descripcion.strip(), quien=datos.quien.strip(),
                   fuente_ref=datos.fuente_ref.strip(), responsable_id=datos.responsable_id, plazo=_plazo(datos.plazo),
                   origen=datos.origen if datos.origen in ("persona", "pegado") else "persona", creado_por=usuario.id)
    sesion.add(a)
    sesion.add(CasoHistorial(caso_id=c.id, campo="accion", despues=f"{svc.ETIQUETA_ACCION.get(a.tipo, a.tipo)}: {a.descripcion[:300]}",
                             fuente="persona", usuario_id=usuario.id))
    if a.responsable_id:
        punku_eventos.avisar(sesion, a.responsable_id, f"{usuario.nombre_completo} le encargó en el caso «{c.titulo[:100]}»: {a.descripcion[:160]}"
                             + (f" (plazo {a.plazo})" if a.plazo else ""), tipo="entrada", evitar=usuario.id)
    c.actualizado_en = svc.ahora()
    await sesion.commit()
    return a


async def acciones_pendientes(sesion: AsyncSession, responsable_id: int | None = None, caso_ids: list[int] | None = None,
                              limite: int = 200) -> list[dict]:
    """Las acciones PENDIENTES de los casos (2026-11-10, para el bot): todas, las de una persona o las de unos casos,
    primero las que tienen plazo (la más próxima arriba). Cada una con el caso al que pertenece. `caso_ids=[]` es
    «ninguna»; `None`, sin ese filtro."""
    if caso_ids is not None and not caso_ids:
        return []
    consulta = select(CasoAccion, Caso).join(Caso, Caso.id == CasoAccion.caso_id).where(CasoAccion.estado == "pendiente")
    if responsable_id:
        consulta = consulta.where(CasoAccion.responsable_id == responsable_id)
    if caso_ids is not None:
        consulta = consulta.where(CasoAccion.caso_id.in_(caso_ids))
    filas = (await sesion.execute(consulta.order_by(CasoAccion.id).limit(5000))).all()
    filas = sorted(filas, key=lambda f: (not f[0].plazo, f[0].plazo or "", f[0].id))[:limite]
    nombres = await puertos.nombres_de({a.responsable_id for a, _ in filas if a.responsable_id})
    hoy = hoy_lima()
    return [{**svc.accion_dict(a), "responsable": nombres.get(a.responsable_id, "") if a.responsable_id else "",
             "vencida": bool(a.plazo) and a.plazo < hoy, "caso_tipo": c.tipo,
             "caso_tipo_etiqueta": (tipologia.casos().get(c.tipo) or {}).get("etiqueta", c.tipo), "caso_clave": c.clave,
             "caso_titulo": c.titulo, "entidad": c.entidad, "provincia": c.provincia, "distrito": c.distrito} for a, c in filas]


class CambioAccion(BaseModel):
    estado: str | None = None
    descripcion: str | None = Field(None, max_length=4000)
    plazo: str | None = Field(None, max_length=10)
    responsable_id: int | None = None


@router.put("/casos/{cid}/acciones/{aid}")
async def cambiar_accion(cid: int, aid: int, datos: CambioAccion, usuario: Usuario = Depends(usuario_actual),
                         sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _puede_escribir(usuario)
    c = await _caso(sesion, cid)
    a = await sesion.get(CasoAccion, aid)
    if a is None or a.caso_id != c.id:
        raise HTTPException(404, "Esa acción no es de este caso.")
    if datos.estado is not None:
        if datos.estado not in svc.ESTADOS_ACCION:
            raise HTTPException(422, "Estado: pendiente, hecha o descartada.")
        if datos.estado != a.estado:
            sesion.add(CasoHistorial(caso_id=c.id, campo="accion", antes=f"{a.descripcion[:200]} ({a.estado})",
                                     despues=datos.estado, fuente="persona", usuario_id=usuario.id))
            a.estado = datos.estado
            a.cerrada_por, a.cerrada_en = (None, None) if datos.estado == "pendiente" else (usuario.id, datetime.now(timezone.utc))
    if datos.descripcion is not None and datos.descripcion.strip():
        a.descripcion = datos.descripcion.strip()
    if datos.plazo is not None:
        a.plazo = _plazo(datos.plazo)
    if "responsable_id" in datos.model_fields_set:
        if datos.responsable_id and not await puertos.cuenta_activa(datos.responsable_id):
            raise HTTPException(422, "El responsable no es una cuenta activa.")
        a.responsable_id = datos.responsable_id
    c.actualizado_en = svc.ahora()
    await sesion.commit()
    return await _ficha(sesion, c)


class OficioCaso(BaseModel):
    asunto: str = Field(min_length=3, max_length=600)
    destinatario: str = Field("", max_length=300)
    cargo: str = Field("", max_length=300)
    entidad: str = Field("", max_length=300)
    referencia: str = Field("", max_length=2000)
    con_copia: str = Field("", max_length=2000)
    parrafos: list[str] = Field(default_factory=list, max_length=40)
    accion_id: int | None = None
    # El modelo del catálogo con que se armó (punku/modelos_oficio.yml), para la bitácora del documento.
    modelo: str = Field("", max_length=60)


@router.get("/casos/{cid}/modelos-oficio")
async def modelos_oficio(cid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los MODELOS DE OFICIO de un proyecto de inversión (2026-11-08; punku/modelos_oficio.yml): la lista ordenada que se ve
    al pulsar «Generar oficio», los sugeridos por su situación primero y cada uno ya armado con la ficha. Se crea con
    POST /casos/{id}/oficio (el camino de siempre); aquí no se escribe nada."""
    c = await _caso(sesion, cid)
    if c.tipo != "proyecto_inversion" or not c.clave:
        raise HTTPException(422, "Los modelos de oficio son de un proyecto de inversión con su CUI.")
    ficha = await _ficha(sesion, c)
    return {"caso": {"id": c.id, "clave": c.clave, "titulo": c.titulo}, "modelos": oficios_cui.modelos_para(ficha, hoy_lima())}


@router.post("/casos/{cid}/oficio")
async def oficio_del_caso(cid: int, datos: OficioCaso, usuario: Usuario = Depends(usuario_actual),
                          sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El BORRADOR del oficio del caso (el audio: «tienen que estar haciendo oficios por cada uno de esos CUI»): lo crea
    Gestión documental por su camino de siempre, con el asunto, la referencia y los párrafos dados; queda vinculado al
    caso como «oficio_enviado» y, si viene de una acción «oficiar», esa acción queda hecha. Nada se numera aquí."""
    _puede_escribir(usuario)
    c = await _caso(sesion, cid)
    documentos = puertos.documentos()
    campos = {"asunto": datos.asunto.strip()}
    if datos.referencia.strip():
        campos["referencia"] = datos.referencia.strip()
    if datos.destinatario.strip():
        campos["destinatario_nombre"] = datos.destinatario.strip()
    if datos.cargo.strip():
        campos["destinatario_cargo"] = datos.cargo.strip()
    if datos.entidad.strip():
        campos["destinatario_institucion"] = datos.entidad.strip()
    if datos.con_copia.strip():
        campos["con_copia"] = datos.con_copia.strip()
    nombre_modelo = (oficios_cui.catalogo().get("modelos", {}).get(datos.modelo) or {}).get("nombre", "") if datos.modelo else ""
    nota = f"Borrador del caso «{c.titulo[:120]}»" + (f", modelo «{oficios_cui.llenar(nombre_modelo, oficios_cui.datos_de(svc.como_dict(c), hoy_lima())) or nombre_modelo}»" if nombre_modelo else "")
    try:
        doc = await documentos.borrador_respuesta(usuario.id, campos, nota,
                                                  [p.strip() for p in datos.parrafos if p.strip()] or None)
    except TypeError:   # un anfitrión sin párrafos en su contrato: el borrador sale sin cuerpo
        doc = await documentos.borrador_respuesta(usuario.id, campos, nota)
    await _vincular(sesion, c, f"doc:{doc['id']}", "oficio_enviado", "persona", "creado desde el caso", usuario.id)
    if datos.accion_id:
        a = await sesion.get(CasoAccion, datos.accion_id)
        if a is not None and a.caso_id == c.id and a.estado == "pendiente":
            a.estado, a.cerrada_por, a.cerrada_en = "hecha", usuario.id, datetime.now(timezone.utc)
    await sesion.commit()
    return {"id": doc["id"], "caso": await _ficha(sesion, c)}


class CasosElegidos(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=300)


async def _fichas_cui(sesion: AsyncSession, ids: list[int]) -> list[Caso]:
    """Las fichas de proyecto de inversión pedidas, en el orden dado (el de la tabla priorizada); 422 si alguna no lo es."""
    casos = {c.id: c for c in (await sesion.execute(select(Caso).where(Caso.id.in_(ids)))).scalars()}
    faltan = [i for i in ids if i not in casos or casos[i].tipo != "proyecto_inversion" or not casos[i].clave]
    if faltan:
        raise HTTPException(422, f"No son fichas de proyecto de inversión con CUI: {', '.join(map(str, faltan[:10]))}.")
    vistos: set[int] = set()
    return [casos[i] for i in ids if not (i in vistos or vistos.add(i))]


async def _region(sesion: AsyncSession) -> str:
    from punku import priorizacion
    from punku.config import config

    todas = [{"tipo": t, "departamento": d} for t, d in (await sesion.execute(select(Caso.tipo, Caso.departamento))).all()]
    return priorizacion.region_del_despacho(todas, config.region_despacho)


@router.post("/casos/modelos-oficio-varios")
async def modelos_oficio_varios(datos: CasosElegidos, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los modelos de un oficio con VARIOS CUI (2026-11-09; punku/modelos_oficio.yml `varios`), armados con las fichas
    elegidas, y esas fichas en breve para mostrarlas. Aquí no se escribe nada (POST por la lista de ids)."""
    fichas = [svc.como_dict(c) for c in await _fichas_cui(sesion, datos.ids)]
    return {"casos": [{"id": f["id"], "clave": f["clave"], "titulo": f["titulo"], "distrito": f["distrito"], "monto": oficios_cui._monto_de(f)} for f in fichas],
            "modelos": oficios_cui.modelos_varios_para(fichas, hoy_lima(), await _region(sesion)),
            # Las columnas que puede llevar el cuadro, las de siempre y el texto de cada celda (2026-11-10).
            "columnas": [{"clave": k, "etiqueta": e, "alinear": a, "suma": t} for k, (e, a, t) in oficios_cui.COLUMNAS_CUADRO.items()],
            "predeterminadas": list(oficios_cui.COLUMNAS_PREDETERMINADAS), "vista": oficios_cui.vista_previa(fichas)}


@router.post("/casos/cui-de-recibidos")
async def cui_de_recibidos(aplicar: bool = False, ids: str = "", usuario: Usuario = Depends(usuario_actual),
                           sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los CUI de lo YA recibido que aún no están en el consolidado (2026-11-10; lo nuevo pasa solo al registrarse): sin
    `aplicar`, la lista (recibido, CUI y si tiene ficha); con `aplicar`, cada uno como «Agregar un CUI» confirmado, de a uno
    y con una pausa breve (el MEF es de todos). `ids`: solo esos recibidos (separados por coma), con todos sus CUI; sin
    `ids`, los que la regla automática deja pasar (`cuis_para_consolidar`), y cada uno dice si pasaría (`pasaria`)."""
    import asyncio

    from punku import consolidados, priorizacion
    from punku.config import config
    from punku.modelos import Entrada, EntradaIdentificador

    if aplicar:
        _puede_escribir(usuario)
    pares = (await sesion.execute(select(EntradaIdentificador.entrada_id, EntradaIdentificador.valor, Entrada.registro_anio, Entrada.registro_numero)
                                  .join(Entrada, Entrada.id == EntradaIdentificador.entrada_id)
                                  .where(EntradaIdentificador.tipo == "cui").order_by(EntradaIdentificador.entrada_id))).all()
    casos = {c.clave: c for c in (await sesion.execute(select(Caso).where(Caso.tipo == priorizacion.TIPO))).scalars()}
    region = await _region(sesion)
    faltan: dict[int, dict] = {}
    for eid, cui, anio, numero in pares:
        c = casos.get(cui)
        dentro = c is not None and priorizacion.al_agregar(True, c.departamento, priorizacion.es_de_interes((c.datos or {}).get("interes_despacho")),
                                                           region) == "listo"
        if not dentro and priorizacion.idents_valido_cui(cui):
            f = faltan.setdefault(eid, {"id": eid, "registro": f"REC-{anio}-{numero:05d}" if numero else f"recibido {eid}", "cuis": []})
            if cui not in [x["cui"] for x in f["cuis"]]:
                f["cuis"].append({"cui": cui, "con_ficha": c is not None})
    elegidos = {int(x) for x in ids.split(",") if x.strip().isdigit()}
    entradas = {e.id: e for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(list(faltan))))).scalars()} if faltan else {}
    for f in faltan.values():
        e = entradas.get(f["id"])
        f["asunto"] = (e.asunto or e.documento or "")[:160] if e else ""
        f["pasaria"] = bool(e and priorizacion.cuis_para_consolidar([x["cui"] for x in f["cuis"]], e.atencion or "", e.clase or "", e.pedido or ""))
    if elegidos:
        faltan = {k: v for k, v in faltan.items() if k in elegidos}
    if not aplicar:
        return {"total": len(faltan), "items": list(faltan.values()), "automatico": config.cui_al_consolidado}
    salida = []
    for f in faltan.values():
        if not elegidos and not f["pasaria"]:
            continue
        salida.append({**f, "resultado": await consolidados.cui_de_recibido(f["id"], usuario.id, automatico=not elegidos)})
        await asyncio.sleep(0.4)
    return {"total": len(salida), "items": salida}


class OficioVarios(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=300)
    modelo: str = Field("", max_length=60)
    asunto: str = Field(min_length=3, max_length=600)
    destinatario: str = Field("", max_length=300)
    cargo: str = Field("", max_length=300)
    entidad: str = Field("", max_length=300)
    referencia: str = Field("", max_length=2000)
    con_copia: str = Field("", max_length=2000)
    antes: list[str] = Field(default_factory=list, max_length=40)
    despues: list[str] = Field(default_factory=list, max_length=40)
    # Las columnas del cuadro, en su orden (sin ninguna, las de siempre: distrito, proyecto, CUI y monto).
    columnas: list[str] = Field(default_factory=list, max_length=20)


@router.post("/casos/oficio-varios")
async def oficio_varios(datos: OficioVarios, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """El BORRADOR de un oficio con varios CUI (2026-11-09): los párrafos de antes, el CUADRO de los proyectos (lo arma el
    sistema con las fichas, en el orden dado, con su total) y los de después; lo crea Gestión documental por su camino de
    siempre y queda vinculado a cada caso como «oficio_enviado». Nada se numera aquí."""
    _puede_escribir(usuario)
    casos = await _fichas_cui(sesion, datos.ids)
    fichas = [svc.como_dict(c) for c in casos]
    campos = {"asunto": datos.asunto.strip()}
    for clave, valor in (("referencia", datos.referencia), ("destinatario_nombre", datos.destinatario), ("destinatario_cargo", datos.cargo),
                         ("destinatario_institucion", datos.entidad), ("con_copia", datos.con_copia)):
        if valor.strip():
            campos[clave] = valor.strip()
    nombre = ((oficios_cui.catalogo().get("varios") or {}).get(datos.modelo) or {}).get("nombre", "") if datos.modelo else ""
    nota = f"Borrador de un oficio con {len(casos)} CUI" + (f", modelo «{oficios_cui.llenar(nombre, oficios_cui.datos_varios(fichas, hoy_lima(), ''))}»" if nombre else "")
    cuerpo = [p.strip() for p in datos.antes if p.strip()] + [oficios_cui.cuadro(fichas, datos.columnas)] + [p.strip() for p in datos.despues if p.strip()]
    doc = await puertos.documentos().borrador_respuesta(usuario.id, campos, nota, cuerpo)
    for c in casos:
        await _vincular(sesion, c, f"doc:{doc['id']}", "oficio_enviado", "persona", f"oficio con {len(casos)} CUI", usuario.id)
    await sesion.commit()
    return {"id": doc["id"], "casos": len(casos)}


@router.get("/casos/{cid}/exportar")
async def exportar_caso(cid: int, formato: str = Query("xlsx", pattern="^(xlsx|md)$"), _: Usuario = Depends(usuario_actual),
                        sesion: AsyncSession = Depends(obtener_sesion_punku)):
    """La ficha completa para llevarla fuera: Excel con una hoja por sección, o Markdown para leer o pegar."""
    from punku import exportar

    f = await _ficha(sesion, await _caso(sesion, cid))
    nombre = f"caso-{f['id']}-{(f['clave'] or f['tipo'])}"
    if formato == "md":
        return Response(exportar.caso_markdown(f), media_type="text/markdown; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{nombre}.md"'})
    return exportar.caso_xlsx(f, nombre)


# --- los casos y los códigos de un recibido -----------------------------------------------------------------------


async def casos_existentes(sesion: AsyncSession) -> dict[tuple[str, str], int]:
    return {(t, k): i for i, t, k in (await sesion.execute(select(Caso.id, Caso.tipo, Caso.clave).where(Caso.clave != ""))).all()}


async def identificadores_de(sesion: AsyncSession, eid: int) -> list[dict]:
    filas = (await sesion.execute(select(EntradaIdentificador).where(EntradaIdentificador.entrada_id == eid)
                                  .order_by(EntradaIdentificador.archivo_id.nulls_first(), EntradaIdentificador.id))).scalars().all()
    return [{"id": i.id, "tipo": i.tipo, "etiqueta": idents.etiqueta(i.tipo), "valor": i.valor, "texto": i.texto,
             "origen": i.origen, "archivo_id": i.archivo_id} for i in filas]


async def vincular_por_regla(sesion: AsyncSession, eid: int) -> int:
    """Tras registrar o releer un recibido: lo vincula a los casos que YA existen con la misma clave (el mismo CUI, el
    mismo proyecto de ley). Sin commit. → cuántos vínculos nuevos."""
    lista = await identificadores_de(sesion, eid)
    n = 0
    for v in svc.vinculos_por_regla(lista, await casos_existentes(sesion)):
        c = await sesion.get(Caso, v["caso_id"])
        ref = f"entrada:{eid}"
        if c is None or (await sesion.execute(select(CasoVinculo.id).where(CasoVinculo.caso_id == c.id, CasoVinculo.ref == ref))).first():
            continue
        await _vincular(sesion, c, ref, "documento", "regla", v["motivo"], None)
        n += 1
    return n


@router.get("/{eid}/casos")
async def casos_de_recibido(eid: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los casos en que está el recibido (o alguno de sus anexos), sus códigos y las fichas que se propone crear."""
    if await sesion.get(Entrada, eid) is None:
        raise HTTPException(404, "El documento recibido no existe.")
    return await casos_de(sesion, eid)


async def casos_de(sesion: AsyncSession, eid: int) -> dict:
    """Los casos de un recibido que existe, una sola vez para la web y para el contrato «recibidos.v1»."""
    aids = [a for (a,) in (await sesion.execute(select(EntradaArchivo.id).where(EntradaArchivo.entrada_id == eid))).all()]
    refs = [f"entrada:{eid}", *[f"archivo:{a}" for a in aids]]
    filas = (await sesion.execute(select(Caso, CasoVinculo).join(CasoVinculo, CasoVinculo.caso_id == Caso.id)
                                  .where(CasoVinculo.ref.in_(refs)))).all()
    vistos, casos = set(), []
    for c, v in filas:
        if c.id in vistos:
            continue
        vistos.add(c.id)
        casos.append({**svc.como_dict(c), "rol": v.rol, "origen": v.origen, "motivo": v.motivo, "ref": v.ref})
    lista = await identificadores_de(sesion, eid)
    existentes = await casos_existentes(sesion)
    # Lo que trae y es clave de una ficha que existe pero aún no lo reúne: se propone vincularla.
    por_vincular = [{**svc.como_dict(await sesion.get(Caso, v["caso_id"])), "motivo": v["motivo"]}
                    for v in svc.vinculos_por_regla(lista, existentes) if v["caso_id"] not in vistos]
    e = await sesion.get(Entrada, eid)
    propuestos = []
    for p in await propuestas_de(sesion, e, {c["tipo"] for c in casos}):
        cid = existentes.get((p["tipo"], p["clave"])) if p["clave"] else None
        if cid in vistos:
            continue
        propuestos.append({**p, "caso_id": cid, "accion": "vincular" if cid else "crear"})
    return {"casos": casos, "identificadores": lista, "por_vincular": por_vincular,
            "por_crear": svc.propuestas_de_caso(lista, existentes), "propuestos": propuestos}


async def clave_pedido_de(e: Entrada) -> str:
    """La clave del pedido de información al que responde un recibido: el número del oficio propio («documentos.v1»), como
    lo normaliza la clave del caso. '' si no responde a un pedido o si no se sabe a qué documento."""
    if not (e.pedido and e.responde_a_documento_id):
        return ""
    doc = (await puertos.breves([e.responde_a_documento_id])).get(e.responde_a_documento_id) or {}
    return idents.normalizar("pedido", str(doc.get("numero") or "")) if doc.get("numero") else ""


async def propuestas_de(sesion: AsyncSession, e: Entrada | None, ya_en: set[str] | None = None) -> list[dict]:
    """LA REGLA QUE PROPONE EL CASO de un recibido (2026-11-14; `casos.proponer_casos`): con lo que propuso el registro
    (`ficha_extra.tipo_caso`), su materia, sus señales, sus códigos y el pedido al que responde."""
    if e is None:
        return []
    return svc.proponer_casos(
        asunto=e.asunto or "", resumen=e.resumen or "", texto=e.texto or "", tipo_documental=e.tipo_documental or "",
        clase=e.clase or "", categoria=e.categoria or "", pedido=e.pedido or "",
        identificadores=[{"tipo": i["tipo"], "valor": i["valor"]} for i in await identificadores_de(sesion, e.id)],
        propuesto=str((e.ficha_extra or {}).get("tipo_caso") or ""), clave_pedido=await clave_pedido_de(e),
        ya_en=frozenset(ya_en or ()))


@router.post("/casos/reclasificar")
async def reclasificar_casos(aplicar: bool = False, usuario: Usuario = Depends(usuario_actual),
                             sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """LO YA REGISTRADO EN LOS TIPOS DE CASO (2026-11-14; punku/reclasificar_casos.py). SIMULA por omisión: {total, resumen
    (por tipo: recibidos, fichas nuevas y existentes), filas (cada recibido sin caso: tipo, clave, motivo, si se crea o se
    suma, lo que cabe además), grupos}. Con `?aplicar=1` (un administrador; en producción, con el «sí» de Edison y un
    respaldo antes) crea las fichas y los vínculos, y devuelve sus ids (`creados`, `vinculados`) para deshacerlo."""
    from punku import reclasificar_casos as rc

    _puede_escribir(usuario)
    if aplicar and usuario.rol != "administrador":
        raise HTTPException(403, "Aplicar la reclasificación es de un administrador.")
    r = await rc.reclasificar(sesion, aplicar, usuario.id)
    if aplicar:
        await sesion.commit()
    else:
        await sesion.rollback()
    return r


class NuevoIdentificador(BaseModel):
    tipo: str = Field(min_length=1, max_length=40)
    valor: str = Field(min_length=1, max_length=120)
    archivo_id: int | None = None


@router.post("/{eid}/identificadores", status_code=201)
async def nuevo_identificador(eid: int, datos: NuevoIdentificador, usuario: Usuario = Depends(usuario_actual),
                              sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Un código que pone una persona (el CUI que la regla no leyó). Después vincula por regla con los casos que existen."""
    from punku.api_entradas import guardar_identificadores

    _puede_escribir(usuario)
    if await sesion.get(Entrada, eid) is None:
        raise HTTPException(404, "El documento recibido no existe.")
    tipo = datos.tipo.strip().lower()
    valor = idents.normalizar(tipo, datos.valor)
    if tipo in idents.TIPOS and not idents.valido(tipo, valor):
        raise HTTPException(422, f"«{datos.valor}» no tiene la forma de un {idents.etiqueta(tipo)}.")
    if datos.archivo_id is not None:
        a = await sesion.get(EntradaArchivo, datos.archivo_id)
        if a is None or a.entrada_id != eid:
            raise HTTPException(422, "Ese archivo no es de este recibido.")
    await guardar_identificadores(sesion, eid, [{"tipo": tipo, "valor": valor, "texto": datos.valor, "origen": "persona"}],
                                  archivo_id=datos.archivo_id)
    await sesion.flush()
    await vincular_por_regla(sesion, eid)
    await sesion.commit()
    return await casos_de_recibido(eid, usuario, sesion)


@router.delete("/{eid}/identificadores/{iid}")
async def quitar_identificador(eid: int, iid: int, usuario: Usuario = Depends(usuario_actual),
                               sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _puede_escribir(usuario)
    await sesion.execute(delete(EntradaIdentificador).where(EntradaIdentificador.id == iid, EntradaIdentificador.entrada_id == eid))
    await sesion.commit()
    return await casos_de_recibido(eid, usuario, sesion)
