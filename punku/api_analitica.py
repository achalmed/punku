"""ANALÍTICA de la Mesa de Partes (2026-11-07): tablas con filtros combinados, indicadores, cuadros cruzados y exportación.

Edison: «transformar la información en tablas, gráficos, indicadores y reportes; combinar filtros (los expedientes técnicos
recibidos en un periodo, de una provincia, que aún tienen acciones pendientes); descargar lo filtrado».

    GET /api/entradas/analitica              indicadores, cuadros por dimensión y el cruce de dos dimensiones (con los filtros)
    GET /api/entradas/analitica/registros    los recibidos filtrados, con sus códigos y casos · ?formato=xlsx|csv los descarga
    GET /api/entradas/analitica/seguimiento  los documentos ENVIADOS que esperan respuesta: situación, días, respuestas · ?formato=

Todo se calcula de lo registrado; nada se estima. `agrupar` y `cruzar` son puras (tests/test_analitica.py).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario, usuario_actual

from punku import entradas as svc
from punku import identificadores as idents
from punku import plazos, puertos, tipologia
from punku.db import obtener_sesion_punku
from punku.modelos import Caso, CasoAccion, CasoVinculo, Entrada, EntradaArchivo, EntradaIdentificador

router = APIRouter(prefix="/api/entradas", tags=["analitica"])

# Las dimensiones por las que se agrupa (clave → etiqueta). `mes` sale de la fecha de recepción.
DIMENSIONES = {
    # La clase es la forma (oficio, memorando…) y `tipo_documental`, de qué trata (2026-11-08).
    "mes": "Mes de recepción", "tipo_documental": "Materia", "categoria": "Categoría", "clase": "Tipo documental",
    "entidad": "Entidad remitente", "departamento": "Departamento", "provincia": "Provincia", "distrito": "Distrito",
    "via": "Vía de ingreso", "estado": "Estado", "pedido": "Respuesta a pedido", "atencion": "Atención",
    "responsable": "Responsable", "campana": "Campaña", "caso_tipo": "Tipo de caso", "con_cui": "Trae CUI",
}
ETIQUETAS_VALOR = {
    "categoria": {"comunicacion": "Comunicación", "respuesta": "Respuesta", "invitacion": "Invitación", "seguimiento": "Seguimiento",
                  "pronunciamiento": "Pronunciamiento", "anexo": "Anexo", "proyecto_ley": "Proyecto de ley"},
    "estado": svc.ETIQUETA_ESTADO, "atencion": svc.ETIQUETA_ATENCION,
    "pedido": {"atiende": "Atiende el pedido", "parcial": "Atiende en parte", "deriva": "Deriva o no la tiene", "prorroga": "Pide más plazo"},
    "via": {"std": "STD", "correo": "Correo", "mesa_partes": "Mesa de partes", "mano": "En mano", "otro": "Otro",
            "mesa_virtual": "Mesa virtual", "telegram": "Telegram", "whatsapp": "WhatsApp"},
    "con_cui": {"si": "Con CUI", "no": "Sin CUI"},
}


def etiqueta_valor(dimension: str, valor: str) -> str:
    if not valor:
        return "(sin dato)"
    if dimension == "tipo_documental":
        return tipologia.etiqueta_tipo(valor)
    if dimension == "caso_tipo":
        return (tipologia.casos().get(valor) or {}).get("etiqueta", valor)
    return ETIQUETAS_VALOR.get(dimension, {}).get(valor, valor)


def agrupar(filas: list[dict], dimension: str, limite: int = 40) -> list[dict]:
    """[{valor, etiqueta, total}] de mayor a menor (el mes, en orden de calendario), puro. Una fila con varios valores
    (varios casos) cuenta en cada uno."""
    c: Counter = Counter()
    for f in filas:
        v = f.get(dimension)
        for x in (v if isinstance(v, (list, tuple, set)) else [v]):
            c[str(x or "")] += 1
    items = sorted(c.items()) if dimension == "mes" else c.most_common(limite)
    return [{"valor": k, "etiqueta": etiqueta_valor(dimension, k), "total": n} for k, n in items]


def cruzar(filas: list[dict], dim_filas: str, dim_columnas: str, limite: int = 25) -> dict:
    """La tabla dinámica de dos dimensiones (puro): las filas y las columnas más frecuentes y el conteo de cada celda."""
    celdas: dict = defaultdict(Counter)
    totf, totc = Counter(), Counter()

    def valores(f, d):
        v = f.get(d)
        return [str(x or "") for x in (v if isinstance(v, (list, tuple, set)) else [v])]

    for f in filas:
        for a in valores(f, dim_filas):
            for b in valores(f, dim_columnas):
                celdas[a][b] += 1
                totf[a] += 1
                totc[b] += 1
    orden_f = sorted(totf) if dim_filas == "mes" else [k for k, _ in totf.most_common(limite)]
    orden_c = sorted(totc) if dim_columnas == "mes" else [k for k, _ in totc.most_common(limite)]
    return {"filas": [{"valor": k, "etiqueta": etiqueta_valor(dim_filas, k)} for k in orden_f],
            "columnas": [{"valor": k, "etiqueta": etiqueta_valor(dim_columnas, k)} for k in orden_c],
            "celdas": {a: {b: celdas[a][b] for b in orden_c if celdas[a][b]} for a in orden_f},
            "totales_filas": {k: totf[k] for k in orden_f}, "totales_columnas": {k: totc[k] for k in orden_c}}


def _dias(desde: str, hasta) -> int | None:
    try:
        d0 = date.fromisoformat(desde[:10])
        d1 = hasta.date() if isinstance(hasta, datetime) else date.fromisoformat(str(hasta)[:10])
        return (d1 - d0).days
    except (TypeError, ValueError):
        return None


class Filtros:
    """Los filtros combinables de la analítica (también los de la exportación)."""

    def __init__(self, desde: str = Query("", max_length=10), hasta: str = Query("", max_length=10),
                 tipo_documental: str = Query("", max_length=60), categoria: str = Query("", max_length=30),
                 clase: str = Query("", max_length=20), via: str = Query("", max_length=20), estado: str = Query("", max_length=20),
                 pedido: str = Query("", max_length=20), entidad: str = Query("", max_length=300),
                 departamento: str = Query("", max_length=80), provincia: str = Query("", max_length=80),
                 distrito: str = Query("", max_length=80), identificador: str = Query("", max_length=40),
                 valor: str = Query("", max_length=120), caso_tipo: str = Query("", max_length=40), caso_id: int | None = None,
                 pendientes: bool = False, vencidas: bool = False, campana: str = Query("", max_length=160),
                 q: str = Query("", max_length=200), atencion: str = Query("", max_length=20),
                 responsable: str = Query("", max_length=12), por_vencer: bool = False,
                 asunto: str = Query("", max_length=200), documento: str = Query("", max_length=200)) -> None:
        # `responsable` (2026-11-10): el id de una cuenta o «sin» (los que no tienen); `por_vencer`, los que vencen en
        # `svc.DIAS_POR_VENCER` días o menos. `asunto` y `documento` (2026-11-12): todas sus palabras en ese campo y en
        # ningún otro (`q` busca también en el remitente y en el resumen, que son datos de quien escribe).
        self.__dict__.update({k: v for k, v in locals().items() if k != "self"})

    def descripcion(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v not in ("", None, False)}

    @classmethod
    def vacios(cls) -> "Filtros":
        """Sin ningún filtro (para leer TODO fuera de FastAPI, como hace el motor de consolidados): los valores por defecto
        de `__init__` son objetos `Query` y no sirven fuera de una petición."""
        f = cls.__new__(cls)
        f.__dict__.update({k: "" for k in cls._DE_TEXTO})
        f.__dict__.update({"caso_id": None, **{k: False for k in cls._DE_SI_NO}})
        return f

    _DE_TEXTO = ("desde", "hasta", "tipo_documental", "categoria", "clase", "via", "estado", "pedido", "entidad", "departamento",
                 "provincia", "distrito", "identificador", "valor", "caso_tipo", "campana", "q", "atencion", "responsable", "asunto", "documento")
    _DE_SI_NO = ("pendientes", "vencidas", "por_vencer")

    @classmethod
    def de(cls, valores: dict | None) -> "Filtros":
        """Los filtros desde un diccionario (2026-11-10: el contrato «recibidos.v1», para el bot), fuera de FastAPI.
        Lo que no viaja queda sin filtrar; una clave o un valor que no existe se rechaza con un `ValueError` que la
        persona entiende (puro)."""
        f = cls.vacios()
        for clave, valor in (valores or {}).items():
            if clave in cls._DE_TEXTO:
                f.__dict__[clave] = str(valor if valor is not None else "").strip()
            elif clave in cls._DE_SI_NO:
                f.__dict__[clave] = svc.si_no(valor, clave)   # «no» o «false» no valen por sí (2026-11-10)
            elif clave == "caso_id":
                texto = "" if valor is None else str(valor).strip()
                if texto and not svc.es_numero(texto):
                    raise ValueError(f"El caso se indica con su número: «{valor}» no lo es.")
                f.caso_id = int(texto) if texto else None
            else:
                raise ValueError(f"El filtro «{clave}» no existe. Filtros: {', '.join((*cls._DE_TEXTO, *cls._DE_SI_NO, 'caso_id'))}.")
        for clave, rotulo in (("desde", "Desde"), ("hasta", "Hasta")):
            if getattr(f, clave):
                try:
                    # Se guarda en AAAA-MM-DD (2026-11-12): `fromisoformat` también acepta «20261110», y la comparación
                    # con `fecha_recepcion` (texto AAAA-MM-DD) dejaría fuera días que sí entran.
                    setattr(f, clave, date.fromisoformat(getattr(f, clave)).isoformat())
                except ValueError:
                    raise ValueError(f"{rotulo}: «{getattr(f, clave)}» no es una fecha; va como AAAA-MM-DD.") from None
        if f.desde and f.hasta and f.desde > f.hasta:
            raise ValueError(f"El rango de fechas está al revés: {f.desde} es posterior a {f.hasta}.")
        for clave, rotulo, permitidos in (("estado", "Estado", ("abiertas", *svc.ESTADOS)), ("via", "Vía de ingreso", svc.VIAS),
                                          ("atencion", "Tipo de atención", svc.ATENCIONES)):
            if getattr(f, clave) and getattr(f, clave) not in permitidos:
                raise ValueError(f"{rotulo} no válido: «{getattr(f, clave)}». Opciones: {', '.join(permitidos)}.")
        if f.responsable and f.responsable != "sin" and not svc.es_numero(f.responsable):
            raise ValueError(f"El responsable se indica con el número de su cuenta o con «sin»: «{f.responsable}» no lo es.")
        return f


def palabras_de(texto) -> list[str]:
    """Las palabras de un filtro por campo, sin «%» ni «_» que hagan de comodín en el LIKE. Pura."""
    return [p.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") for p in str(texto or "").split()]


async def _filas(sesion: AsyncSession, f: Filtros) -> list[dict]:
    """Los recibidos (no unidos a otro) con lo que la analítica agrupa: sus códigos, sus casos y sus acciones pendientes."""
    consulta = select(Entrada).where(Entrada.unida_a.is_(None))
    if f.desde:
        consulta = consulta.where(Entrada.fecha_recepcion >= f.desde)
    if f.hasta:
        consulta = consulta.where(Entrada.fecha_recepcion <= f.hasta)
    for campo in ("tipo_documental", "categoria", "clase", "via", "campana", "atencion"):
        if getattr(f, campo):
            consulta = consulta.where(getattr(Entrada, campo) == getattr(f, campo))
    if f.responsable == "sin":
        consulta = consulta.where(Entrada.responsable_id.is_(None))
    elif svc.es_numero(f.responsable):   # «²» pasa `isdigit()` y rompe `int()` (2026-11-10)
        consulta = consulta.where(Entrada.responsable_id == int(f.responsable))
    if f.estado == "abiertas":
        consulta = consulta.where(Entrada.estado.in_(("nueva", "en_atencion")), Entrada.requiere_atencion.is_(True))
    elif f.estado:
        consulta = consulta.where(Entrada.estado == f.estado)
    if f.pedido == "todos":
        consulta = consulta.where(Entrada.pedido != "")
    elif f.pedido:
        consulta = consulta.where(Entrada.pedido == f.pedido)
    for campo in ("departamento", "provincia", "distrito"):
        if getattr(f, campo):
            consulta = consulta.where(getattr(Entrada, campo).ilike(getattr(f, campo)))
    for campo in ("asunto", "documento"):
        for palabra in palabras_de(getattr(f, campo, "")):
            consulta = consulta.where(getattr(Entrada, campo).ilike(f"%{palabra}%"))
    if f.q.strip():
        t = f"%{f.q.strip()}%"
        consulta = consulta.where((Entrada.asunto.ilike(t)) | (Entrada.remitente.ilike(t)) | (Entrada.documento.ilike(t))
                                  | (Entrada.resumen.ilike(t)))
    entradas = (await sesion.execute(consulta.order_by(Entrada.id.desc()).limit(5000))).scalars().all()
    ids = [e.id for e in entradas]
    if not ids:
        return []
    codigos: dict[int, list] = defaultdict(list)
    for eid, tipo, valor in (await sesion.execute(select(EntradaIdentificador.entrada_id, EntradaIdentificador.tipo,
                                                         EntradaIdentificador.valor).where(EntradaIdentificador.entrada_id.in_(ids)))).all():
        codigos[eid].append((tipo, valor))
    aids = dict((await sesion.execute(select(EntradaArchivo.id, EntradaArchivo.entrada_id).where(EntradaArchivo.entrada_id.in_(ids)))).all())
    refs = [f"entrada:{i}" for i in ids] + [f"archivo:{a}" for a in aids]
    casos_de: dict[int, set] = defaultdict(set)
    tipos_caso: dict[int, set] = defaultdict(set)
    claves_caso: dict[int, list] = defaultdict(list)
    caso_ids: set[int] = set()
    for ref, cid, tipo, clave, titulo in (await sesion.execute(
            select(CasoVinculo.ref, Caso.id, Caso.tipo, Caso.clave, Caso.titulo).join(Caso, Caso.id == CasoVinculo.caso_id)
            .where(CasoVinculo.ref.in_(refs)))).all():
        num = int(ref.split(":")[1])
        eid = num if ref.startswith("entrada:") else aids.get(num)
        if eid is None or cid in casos_de[eid]:
            continue
        casos_de[eid].add(cid)
        tipos_caso[eid].add(tipo)
        claves_caso[eid].append(f"{(tipologia.casos().get(tipo) or {}).get('etiqueta', tipo)} {clave}".strip())
        caso_ids.add(cid)
    # Lo que dice la ficha de cada CUI que traen (2026-11-14, Edison: «filtrar los recibidos con CUI por departamento,
    # provincia, entidad o sector»): el lugar y la entidad del proyecto, no los del remitente.
    fichas_cui = await _fichas_cui(sesion, {v for cods in codigos.values() for t, v in cods if t == "cui"})
    pendientes = dict((await sesion.execute(select(CasoAccion.caso_id, CasoAccion.id).where(
        CasoAccion.caso_id.in_(caso_ids), CasoAccion.estado == "pendiente"))).all()) if caso_ids else {}
    con_pend = set(pendientes)
    nombres = await puertos.nombres_de({e.responsable_id for e in entradas if e.responsable_id})
    hoy = svc.hoy_lima()
    filas = []
    for e in entradas:
        cods = codigos.get(e.id, [])
        if f.identificador and not any(t == f.identificador and (not f.valor or v == idents.normalizar(t, f.valor)) for t, v in cods):
            continue
        if f.caso_tipo and f.caso_tipo not in tipos_caso.get(e.id, set()):
            continue
        if f.caso_id and f.caso_id not in casos_de.get(e.id, set()):
            continue
        # «Por atender» (2026-11-09): abierta y que requiere atención (punku/atencion.py).
        abierta = e.estado in ("nueva", "en_atencion") and bool(e.requiere_atencion)
        situacion = plazos.situacion(e, hoy)   # la misma decisión que la lista y el chat (2026-11-25)
        vencida, demorada = situacion == "vencida", situacion == "demorada"
        tiene_pend = bool(casos_de.get(e.id, set()) & con_pend)
        if f.pendientes and not (tiene_pend or abierta):
            continue
        if f.vencidas and not vencida:
            continue
        por_vencer = situacion == "por_vencer"
        if f.por_vencer and not por_vencer:
            continue
        entidad = e.remitente or ""
        if f.entidad and f.entidad.lower() not in entidad.lower():
            continue
        filas.append({
            "id": e.id, "registro": f"REC-{e.registro_anio}-{e.registro_numero:05d}" if e.registro_numero else "",
            "fecha_recepcion": e.fecha_recepcion, "fecha_documento": e.fecha_documento, "mes": (e.fecha_recepcion or "")[:7],
            "documento": e.documento, "asunto": e.asunto, "resumen": e.resumen, "entidad": entidad, "remitente_cargo": e.remitente_cargo,
            "tipo_documental": e.tipo_documental or "", "categoria": e.categoria or "", "clase": e.clase, "via": e.via,
            "estado": e.estado, "pedido": e.pedido or "", "atencion": e.atencion, "campana": e.campana or "",
            "departamento": e.departamento or "", "provincia": e.provincia or "", "distrito": e.distrito or "",
            "responsable": nombres.get(e.responsable_id, "") if e.responsable_id else "", "plazo": e.plazo, "vencida": vencida, "demorada": demorada,
            "abierta": abierta, "std_numero": e.std_numero,
            # Para el bot (2026-11-10): de quién es, si está por vencer y a qué tema del chat va.
            "responsable_id": e.responsable_id, "por_vencer": por_vencer, "tema_chat": svc.tema_chat_de(e),
            # Quién envía y su sede (2026-11-11): el filtro `tipo_remitente` del bot y la línea «🏷️ Organización · Junín».
            "tipo_remitente": svc.tipo_remitente_de(e),
            "remitente_departamento": str((e.ficha_extra or {}).get("remitente_departamento") or ""),
            # Sin repetir: el mismo CUI lo traen a veces el principal y sus anexos.
            "cui": sorted({v for t, v in cods if t == "cui"}), "pl": sorted({v for t, v in cods if t == "pl"}),
            "codigos": sorted({f"{idents.etiqueta(t)} {v}" for t, v in cods if t not in ("norma",)}),
            "con_cui": "si" if any(t == "cui" for t, _ in cods) else "no",
            **datos_de_los_cui(sorted({v for t, v in cods if t == "cui"}), fichas_cui),
            "caso_tipo": sorted(tipos_caso.get(e.id, set())), "casos": claves_caso.get(e.id, []),
            "acciones_pendientes": tiene_pend,
            "dias_atencion": _dias(e.fecha_recepcion, e.respondida_en) if e.respondida_en else None,
            "dias_abierta": _dias(e.fecha_recepcion, hoy) if abierta else None,
        })
    return filas


# Lo que la fila de un recibido toma de la ficha de sus CUI (la misma clave en la fuente «recibidos» y en el panel).
CAMPOS_CUI = (("cui_departamento", "departamento"), ("cui_provincia", "provincia"), ("cui_distrito", "distrito"),
              ("cui_entidad", "entidad"), ("cui_sector", "sector"), ("cui_nivel_gobierno", "nivel_gobierno"),
              ("cui_funcion", "funcion"), ("cui_estado_mef", "estado_inversion"))
CON_FICHA, SIN_FICHA = "Con ficha en Qillqa", "Sin ficha"


async def _fichas_cui(sesion: AsyncSession, cuis: set[str]) -> dict[str, dict]:
    """{cui: {departamento, provincia, distrito, entidad, sector, nivel_gobierno, funcion, estado_inversion}} de las fichas
    de proyecto de inversión que existen; un CUI sin ficha no está."""
    if not cuis:
        return {}
    from punku.priorizacion import TIPO

    filas = (await sesion.execute(select(Caso.clave, Caso.departamento, Caso.provincia, Caso.distrito, Caso.entidad, Caso.datos)
                                  .where(Caso.tipo == TIPO, Caso.clave.in_(cuis)))).all()
    salida = {}
    for clave, dep, prov, dist, ent, datos in filas:
        d = datos or {}
        salida[clave] = {"departamento": dep or "", "provincia": prov or "", "distrito": dist or "",
                         "entidad": ent or str(d.get("unidad_ejecutora") or ""), "sector": str(d.get("sector") or ""),
                         "nivel_gobierno": str(d.get("nivel_gobierno") or ""), "funcion": str(d.get("funcion") or ""),
                         "estado_inversion": str(d.get("estado_inversion") or d.get("estado") or "")}
    return salida


def datos_de_los_cui(cuis: list[str], fichas: dict[str, dict]) -> dict:
    """Los campos `cui_*` de un recibido (puro): por cada dato, los valores distintos de las fichas de sus CUI (un oficio
    con proyectos de dos provincias está en las dos), y `cui_ficha`: si sus CUI tienen ficha en Qillqa."""
    salida: dict = {k: sorted({str(fichas[c].get(campo) or "") for c in cuis if c in fichas} - {""}) for k, campo in CAMPOS_CUI}
    salida["cui_ficha"] = sorted({CON_FICHA if c in fichas else SIN_FICHA for c in cuis})
    salida["cui_sin_ficha"] = [c for c in cuis if c not in fichas]
    return salida


@router.get("/analitica")
async def analitica(dimension: str = Query("mes", max_length=30), filas_por: str = Query("", max_length=30),
                    columnas_por: str = Query("", max_length=30), filtros: Filtros = Depends(),
                    _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Los indicadores de lo filtrado, el cuadro por `dimension` y, con `filas_por` y `columnas_por`, la tabla dinámica."""
    filas = await _filas(sesion, filtros)
    atendidas = [x["dias_atencion"] for x in filas if x["dias_atencion"] is not None and x["dias_atencion"] >= 0]
    cuis = {c for x in filas for c in x["cui"]}
    casos = (await sesion.execute(select(Caso.tipo, Caso.semaforo, Caso.estado))).all()
    pend = (await sesion.execute(select(CasoAccion.tipo).where(CasoAccion.estado == "pendiente"))).all()
    indicadores = {
        "recibidos": len(filas),
        "abiertos": sum(1 for x in filas if x["abierta"]),
        "vencidos": sum(1 for x in filas if x["vencida"]),
        "respuestas_a_pedidos": sum(1 for x in filas if x["pedido"]),
        "respuestas_parciales": sum(1 for x in filas if x["pedido"] in ("parcial", "deriva", "prorroga")),
        "con_cui": sum(1 for x in filas if x["cui"]),
        "cui_distintos": len(cuis),
        "con_proyecto_de_ley": sum(1 for x in filas if x["pl"] or x["categoria"] == "proyecto_ley"),
        "dias_promedio_atencion": round(sum(atendidas) / len(atendidas), 1) if atendidas else None,
        "entidades": len({x["entidad"] for x in filas if x["entidad"]}),
        "casos": len(casos),
        "casos_por_tipo": dict(Counter(t for t, _, _ in casos)),
        "casos_semaforo": dict(Counter(s or "sin" for _, s, _ in casos)),
        "acciones_pendientes": len(pend),
        "acciones_por_tipo": dict(Counter(t for (t,) in pend)),
    }
    salida = {"indicadores": indicadores, "dimension": dimension, "dimensiones": DIMENSIONES,
              "cuadro": agrupar(filas, dimension if dimension in DIMENSIONES else "mes"), "filtros": filtros.descripcion()}
    if filas_por in DIMENSIONES and columnas_por in DIMENSIONES:
        salida["cruce"] = {"filas_por": filas_por, "columnas_por": columnas_por, **cruzar(filas, filas_por, columnas_por)}
    return salida


COLUMNAS_REGISTROS = [
    ("registro", "Registro"), ("fecha_recepcion", "Recibido"), ("fecha_documento", "Fecha del documento"), ("documento", "Documento"),
    ("entidad", "Remitente"), ("remitente_cargo", "Cargo"), ("asunto", "Asunto"), ("resumen", "Resumen"),
    ("tipo_documental_etiqueta", "Tipo documental"), ("categoria_etiqueta", "Categoría"), ("via_etiqueta", "Vía"),
    ("estado_etiqueta", "Estado"), ("pedido_etiqueta", "Respuesta a pedido"), ("atencion_etiqueta", "Atención"), ("plazo", "Plazo"),
    ("responsable", "Responsable"), ("departamento", "Departamento"), ("provincia", "Provincia"), ("distrito", "Distrito"),
    ("cui", "CUI"), ("pl", "Proyecto de ley"), ("codigos", "Códigos"), ("casos", "Casos"), ("campana", "Campaña"),
    ("std_numero", "N.º STD"), ("dias_atencion", "Días hasta atender"), ("dias_abierta", "Días abierto"),
]


def _legibles(filas: list[dict]) -> list[dict]:
    return [{**x, "tipo_documental_etiqueta": etiqueta_valor("tipo_documental", x["tipo_documental"]) if x["tipo_documental"] else "",
             "categoria_etiqueta": etiqueta_valor("categoria", x["categoria"]) if x["categoria"] else "",
             "via_etiqueta": etiqueta_valor("via", x["via"]), "estado_etiqueta": etiqueta_valor("estado", x["estado"]),
             "pedido_etiqueta": etiqueta_valor("pedido", x["pedido"]) if x["pedido"] else "",
             "atencion_etiqueta": etiqueta_valor("atencion", x["atencion"])} for x in filas]


@router.get("/analitica/registros")
async def registros(formato: str = Query("", max_length=4), limite: int = Query(300, ge=1, le=5000), filtros: Filtros = Depends(),
                    _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)):
    """Los recibidos filtrados (para la tabla); con `formato=xlsx|csv`, TODOS los filtrados para descargar."""
    filas = _legibles(await _filas(sesion, filtros))
    if formato in ("xlsx", "csv"):
        from punku import exportar

        nombre = f"mesa-de-partes-{datetime.now().strftime('%Y%m%d-%H%M')}"
        return exportar.respuesta(formato, nombre, "Recibidos", COLUMNAS_REGISTROS, filas,
                                  {f"Filtro: {k}": v for k, v in filtros.descripcion().items()})
    return {"total": len(filas), "items": filas[:limite], "columnas": COLUMNAS_REGISTROS}


SITUACIONES = {"respondido": "Respondido", "vencido": "Vencido sin respuesta", "por_vencer": "Por vencer", "en_plazo": "En plazo"}


async def filas_seguimiento(sesion: AsyncSession, situacion: str = "", entidad: str = "") -> list[dict]:
    """Los documentos ENVIADOS que esperan respuesta (Gestión documental, «documentos.v1»), con las respuestas que llegaron
    a la Mesa de Partes y los días que lleva cada uno. Lo usan el seguimiento y el motor de consolidados (punku/consolidados.py)."""
    enviados = await puertos.esperan_respuesta()
    ids = [d["id"] for d in enviados]
    respuestas: dict[int, list] = defaultdict(list)
    if ids:
        for eid, did, fecha, documento, pedido in (await sesion.execute(
                select(Entrada.id, Entrada.responde_a_documento_id, Entrada.fecha_recepcion, Entrada.documento, Entrada.pedido)
                .where(Entrada.responde_a_documento_id.in_(ids)))).all():
            respuestas[did].append({"entrada_id": eid, "fecha": fecha, "documento": documento, "pedido": pedido})
    hoy = date.fromisoformat(svc.hoy_lima())
    filas = []
    for d in enviados:
        r = sorted(respuestas.get(d["id"], []), key=lambda x: x["fecha"] or "")
        inst = d.get("institucion") or "; ".join(d.get("destinatarios") or [])
        if entidad and entidad.lower() not in inst.lower():
            continue
        sit = d.get("situacion") or ""
        if situacion and sit != situacion:
            continue
        filas.append({"id": d["id"], "numero": d.get("numero", ""), "asunto": d.get("asunto", ""), "estado": d.get("estado", ""),
                      "entidad": inst, "destinatarios": d.get("destinatarios") or [], "multiple": d.get("multiple", False),
                      "situacion": sit, "situacion_etiqueta": SITUACIONES.get(sit, sit), "vence": d.get("vence") or "",
                      "dias_para_vencer": (date.fromisoformat(d["vence"][:10]) - hoy).days if d.get("vence") else None,
                      "respuestas": r, "n_respuestas": len(r), "primera_respuesta": r[0]["fecha"] if r else "",
                      "ultima_respuesta_tipo": etiqueta_valor("pedido", r[-1]["pedido"]) if r and r[-1]["pedido"] else ""})
    return filas


@router.get("/analitica/seguimiento")
async def seguimiento(formato: str = Query("", max_length=4), situacion: str = Query("", max_length=20),
                      entidad: str = Query("", max_length=300), _: Usuario = Depends(usuario_actual),
                      sesion: AsyncSession = Depends(obtener_sesion_punku)):
    """El seguimiento de lo enviado (el audio: «no puedo dar seguimiento a los oficios»). Nada se inventa: sin respuesta
    registrada, dice «sin respuesta»; la ruta en la entidad es la que el equipo registró en el seguimiento del documento."""
    filas = await filas_seguimiento(sesion, situacion, entidad)
    if formato in ("xlsx", "csv"):
        from punku import exportar

        columnas = [("numero", "Documento"), ("asunto", "Asunto"), ("entidad", "Entidad o destinatarios"), ("estado", "Estado"),
                    ("situacion_etiqueta", "Situación"), ("vence", "Vence"), ("dias_para_vencer", "Días para vencer"),
                    ("n_respuestas", "Respuestas recibidas"), ("primera_respuesta", "Primera respuesta"),
                    ("ultima_respuesta_tipo", "Tipo de la última respuesta")]
        return exportar.respuesta(formato, f"seguimiento-enviados-{datetime.now().strftime('%Y%m%d')}", "Seguimiento", columnas, filas)
    resumen = Counter(x["situacion"] for x in filas)
    por_entidad = Counter(x["entidad"] for x in filas if x["situacion"] in ("vencido", "por_vencer", "en_plazo") and x["entidad"])
    return {"total": len(filas), "items": filas, "situaciones": {k: {"etiqueta": SITUACIONES.get(k, k), "total": n} for k, n in resumen.items()},
            "entidades_pendientes": [{"entidad": k, "total": n} for k, n in por_entidad.most_common(15)]}
