"""ETIQUETAS de lo recibido en la Mesa de Partes (2026-11-10). Edison: «la secretaria me decía: ¿esos códigos CUI ya están en
el consolidado? Quería un indicativo en Mesa de Partes, una etiqueta sutil que le indique que esos CUI ya están en el
consolidado… implementarlo para todos los documentos que llegan… etiquetas como las que tiene el modo Word en Gestión
documental, con colorcito, breves y exactas; que la secretaria también pueda ponerlas en las fichas… ya preparadas».

Dos clases, como en Gestión documental (qillqasqa/servicios/etiquetado.py):
- PUESTAS A MANO: del catálogo (`etiquetas_recibidos`), que nace con las preparadas (`POR_OMISION`) y que cualquiera del
  equipo amplía; el recibido guarda sus ids en `entradas.etiquetas`.
- AUTOMÁTICAS: no se guardan, se calculan al leer (`automaticas`, puro): si los CUI que trae ya están en el consolidado de
  CUI priorizados, si trae un proyecto de ley en seguimiento, si responde a un oficio de la entidad. Se pueden apagar en un
  recibido (`entradas.etiquetas_apagadas`, la clave `auto:<grupo>:<valor>`).
"""
from __future__ import annotations

import re

# (grupo, nombre, color): breves, distinguibles entre sí y legibles; el orden es el de los grupos en el menú.
POR_OMISION: tuple[tuple[str, str, str], ...] = (
    ("Prioridad", "Urgente", "#C5221F"),
    ("Prioridad", "Importante", "#E37400"),
    ("Trámite", "Para el diputado", "#8430CE"),
    ("Trámite", "Para asesoría", "#1967D2"),
    ("Trámite", "Espera documentos", "#00796B"),
    ("Trámite", "Para la Semana", "#3949AB"),
    ("Tema", "Inversión pública", "#188038"),
    ("Tema", "Salud", "#AD1457"),
    ("Tema", "Educación", "#283593"),
    ("Tema", "Agricultura", "#558B2F"),
    ("Tema", "Transportes", "#6D4C41"),
    ("Tema", "Trabajo", "#5F6368"),
    # Quién envía (2026-11-11, contrato de los temas de lo recibido): las pone la regla (`poner_tipo_remitente`).
    ("Remitente", "Entidad pública", "#1967D2"),
    ("Remitente", "Organización", "#B06000"),
    ("Remitente", "Empresa", "#5F6368"),
    ("Remitente", "Particular", "#00796B"),
    # LA PUERTA DE SALIDA DE LA CADUCIDAD (2026-12-03; punku/caducidad.py): un recibido con esta etiqueta no caduca
    # nunca, aunque sea la invitación a un acto que ya pasó. Una etiqueta y ese documento se queda.
    ("Trámite", "Conservar", "#2E7D32"),
)
GRIS = "#5F6368"

# Las preparadas que NACIERON después del catálogo y hay que agregar, por su nombre, a uno que ya existía (2026-11-11 las
# del tipo de remitente; 2026-12-03 «Conservar»). Las demás no se vuelven a insertar: una que el equipo retiró se queda
# retirada (`punku/db.py`).
TARDIAS = ("Entidad pública", "Organización", "Empresa", "Particular", "Conservar")

# Las automáticas: grupo, color y cómo se nombran.
AUTO_CONSOLIDADO = ("Consolidado", "#188038")
AUTO_POR_CONSOLIDAR = ("Consolidado", "#B06000")
AUTO_SEGUIMIENTO = ("Seguimiento", "#5E35B1")
AUTO_RESPUESTA = ("Seguimiento", "#1967D2")


def color_valido(color: str | None) -> str:
    return color if isinstance(color, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", color) else GRIS


def limpiar(ids, activas: list[int]) -> list[int]:
    """Los ids que existen y están activos, sin repetir, en el orden del catálogo (puro)."""
    pedidos = {int(i) for i in ids or [] if str(i).lstrip("-").isdigit()}
    return [i for i in activas if i in pedidos]


def _auto(grupo: str, valor: str, nombre: str, color: str, apagadas) -> dict:
    clave = f"auto:{grupo}:{valor}"
    return {"clave": clave, "nombre": nombre, "grupo": grupo, "color": color, "auto": True, "apagada": clave in set(apagadas or [])}


def automaticas(cuis: dict[str, bool], pl_en_seguimiento: int = 0, responde: bool = False, apagadas=()) -> list[dict]:
    """Las etiquetas automáticas de un recibido (puro). `cuis`: {CUI: ¿ya está en el consolidado?}. Breves y exactas:
    «CUI en el consolidado» (todos), «2 de 3 CUI en el consolidado» (algunos), «CUI por consolidar» (ninguno)."""
    salida = []
    if cuis:
        dentro, total = sum(1 for v in cuis.values() if v), len(cuis)
        if dentro == total:
            salida.append(_auto(AUTO_CONSOLIDADO[0], "cui", "CUI en el consolidado" if total == 1 else f"{total} CUI en el consolidado",
                                AUTO_CONSOLIDADO[1], apagadas))
        elif dentro:
            salida.append(_auto(AUTO_CONSOLIDADO[0], "cui", f"{dentro} de {total} CUI en el consolidado", AUTO_POR_CONSOLIDAR[1], apagadas))
        else:
            salida.append(_auto(AUTO_CONSOLIDADO[0], "cui", "CUI por consolidar" if total == 1 else f"{total} CUI por consolidar",
                                AUTO_POR_CONSOLIDAR[1], apagadas))
    if pl_en_seguimiento:
        salida.append(_auto(AUTO_SEGUIMIENTO[0], "pl", "PL en seguimiento", AUTO_SEGUIMIENTO[1], apagadas))
    if responde:
        salida.append(_auto(AUTO_RESPUESTA[0], "respuesta", "Responde a un oficio", AUTO_RESPUESTA[1], apagadas))
    return salida


def cuis_de_la_etiqueta(cuis, atencion: str = "", clase: str = "", pedido: str = "") -> list[str]:
    """Los CUI que cuentan para la etiqueta «… en el consolidado» / «… por consolidar» (2026-11-10, puro): los de un
    recibido que PIDE algo sobre ellos (`priorizacion.pide_sus_cui`), todos aunque sean muchos. Una citación o algo para
    conocimiento que nombra un CUI de paso (REC-2026-00078, el Pleno: el CUI 2192844 de una moción de la agenda adjunta)
    no lleva etiqueta de CUI: no hay nada que consolidar."""
    from punku import priorizacion

    if not priorizacion.pide_sus_cui(atencion, clase, pedido):
        return []
    return sorted({str(c) for c in cuis or []})


# LAS PREPARADAS QUE PONE LA REGLA AL REGISTRAR (2026-11-10, Edison: «¿al subir un recibido nuevo se le ponen solas las
# etiquetas correspondientes?»). Solo las que el código ya sabe decidir sin IA, con su motivo: la tipología (familia y
# tipo documental, punku/tipologia.yml) y los CUI que el recibido pide (`priorizacion.pide_sus_cui`). Las demás no tienen
# regla clara y las pone una persona: la prioridad (la del prompt es un juicio de la IA, alta/media/baja), «Para el
# diputado», «Para asesoría», «Espera documentos» y los temas Salud, Educación, Agricultura, Transportes y Trabajo (la
# tipología solo tiene «servicio público o sector», que los mezcla).
POR_REGLA_INVERSION = "Inversión pública"
POR_REGLA_SEMANA = "Para la Semana"


def sugeridas(tipo_documental: str, familia: str = "", cuis_pedidos: int = 0, clase: str = "") -> list[tuple[str, str]]:
    """[(nombre de la preparada, motivo)] que la regla pone sola a un recibido nuevo (puro). `familia`: la del tipo
    documental en la tipología; `cuis_pedidos`: cuántos CUI válidos trae que el recibido pide (0 si no pide nada);
    `clase`: una citación (a una sesión del Pleno o de una comisión) nunca es «Para la Semana», aunque su tipo diga
    representación (REC-2026-00078 lo traía así del prompt)."""
    salida = []
    if familia == "inversion":
        salida.append((POR_REGLA_INVERSION, f"el tipo documental ({tipo_documental}) es de inversión pública"))
    elif cuis_pedidos:
        salida.append((POR_REGLA_INVERSION, "pide algo sobre " + ("un CUI" if cuis_pedidos == 1 else f"{cuis_pedidos} CUI")))
    if (tipo_documental == "representacion" or familia == "representacion") and clase != "citacion":
        salida.append((POR_REGLA_SEMANA, "es un documento de la Semana de representación"))
    return salida


def ids_por_nombre(nombres: list[str], catalogo_activo: list[dict]) -> list[int]:
    """Los ids de las etiquetas ACTIVAS con esos nombres (sin distinguir mayúsculas; una retirada o renombrada no se
    pone) (puro)."""
    por_nombre = {str(t["nombre"]).strip().lower(): t["id"] for t in catalogo_activo if t.get("activa", True)}
    return [por_nombre[n.lower()] for n in nombres if n.lower() in por_nombre]


async def poner_por_regla(sesion, e, simular: bool = False) -> list[str]:
    """Pone a un recibido recién registrado (con sus códigos ya guardados) las preparadas de `sugeridas`, junto a las que
    ya traiga. → los nombres que puso, con su motivo (para la bitácora). `simular`: solo los dice. Nunca hace fallar el
    registro."""
    from sqlalchemy import select

    from punku import priorizacion, tipologia
    from punku.modelos import EntradaIdentificador

    try:
        cuis = [v for (v,) in (await sesion.execute(select(EntradaIdentificador.valor).where(
            EntradaIdentificador.entrada_id == e.id, EntradaIdentificador.tipo == "cui"))).all()]
        pedidos = priorizacion.pide_sus_cui(e.atencion or "", e.clase or "", e.pedido or "")
        n = len({c for c in cuis if priorizacion.idents_valido_cui(c)}) if pedidos else 0
        tipo = e.tipo_documental or ""
        reglas = sugeridas(tipo, (tipologia.tipos().get(tipo) or {}).get("familia", ""), n, e.clase or "")
        # Y la del tipo de remitente (2026-11-11) y la del presupuesto (2026-11-12), por la misma puerta.
        del_remitente = [f"{x} (el remitente es {x.lower()})" for x in await poner_tipo_remitente(sesion, e, simular)]
        del_remitente += await poner_presupuesto(sesion, e, simular)
        if not reglas:
            return del_remitente
        activas = await catalogo(sesion)
        nuevas = [i for i in ids_por_nombre([r[0] for r in reglas], activas) if i not in (e.etiquetas or [])]
        if not nuevas:
            return del_remitente
        if not simular:
            e.etiquetas = [*(e.etiquetas or []), *nuevas]
        nombres = {t["id"]: t["nombre"] for t in activas}
        return [f"{nombres[i]} ({next(m for r, m in reglas if r.lower() == nombres[i].lower())})" for i in nuevas] + del_remitente
    except Exception:  # noqa: BLE001 — una etiqueta nunca impide registrar
        import logging

        logging.getLogger(__name__).exception("Mesa de Partes: no se pudieron poner las etiquetas por regla al recibido %s", e.id)
        return []


async def asegurar_de_remitente(sesion) -> dict[str, int]:
    """{tipo de remitente: id de su etiqueta}: las cuatro del grupo «Remitente» (punku/remitente.py `ETIQUETAS`), creadas si
    faltan (por su nombre, sin duplicar; una retirada sigue retirada y no se pone)."""
    from sqlalchemy import func, select

    from punku import remitente as rem
    from punku.modelos import EtiquetaRecibido

    filas = {str(n).strip().lower(): (i, a) for i, n, a in (await sesion.execute(
        select(EtiquetaRecibido.id, EtiquetaRecibido.nombre, EtiquetaRecibido.activa))).all()}
    orden = (await sesion.execute(select(func.coalesce(func.max(EtiquetaRecibido.orden), 0)))).scalar_one()
    salida: dict[str, int] = {}
    for tipo, (nombre, color) in rem.ETIQUETAS.items():
        if nombre.lower() not in filas:
            orden += 1
            nueva = EtiquetaRecibido(nombre=nombre, grupo=rem.GRUPO_ETIQUETA, color=color, orden=orden, activa=True)
            sesion.add(nueva)
            await sesion.flush()
            filas[nombre.lower()] = (nueva.id, True)
        i, activa = filas[nombre.lower()]
        if activa:
            salida[tipo] = i
    return salida


async def poner_tipo_remitente(sesion, e, simular: bool = False) -> list[str]:
    """La etiqueta del tipo de remitente (Entidad pública, Organización, Empresa o Particular; el Congreso no lleva: tiene su
    tema), en lugar de otra de las cuatro que tuviera. → los nombres que puso. Nunca hace fallar a quien llama."""
    from punku import remitente as rem

    try:
        ids = await asegurar_de_remitente(sesion)
        tipo = rem.tipo_valido((e.ficha_extra or {}).get("remitente_tipo"))
        quiere = ids.get(tipo)
        actuales = list(e.etiquetas or [])
        otras = set(ids.values()) - {quiere}
        nuevas = [i for i in actuales if i not in otras] + ([quiere] if quiere and quiere not in actuales else [])
        if nuevas == actuales:
            return []
        if not simular:
            e.etiquetas = nuevas
        return [rem.ETIQUETAS[tipo][0]] if quiere and quiere not in actuales else []
    except Exception:  # noqa: BLE001 — una etiqueta nunca impide registrar
        import logging

        logging.getLogger(__name__).exception("Mesa de Partes: no se pudo poner la etiqueta del remitente al recibido %s", e.id)
        return []


async def asegurar(sesion, nombre: str, grupo: str, color: str) -> int | None:
    """El id de la etiqueta ACTIVA con ese nombre, creada si falta (sin duplicar por nombre; una retirada sigue retirada:
    None)."""
    from sqlalchemy import func, select

    from punku.modelos import EtiquetaRecibido

    fila = (await sesion.execute(select(EtiquetaRecibido.id, EtiquetaRecibido.activa)
                                 .where(func.lower(EtiquetaRecibido.nombre) == nombre.lower()))).first()
    if fila is not None:
        return fila[0] if fila[1] else None
    orden = (await sesion.execute(select(func.coalesce(func.max(EtiquetaRecibido.orden), 0)))).scalar_one()
    nueva = EtiquetaRecibido(nombre=nombre, grupo=grupo, color=color, orden=orden + 1, activa=True)
    sesion.add(nueva)
    await sesion.flush()
    return nueva.id


async def poner_presupuesto(sesion, e, simular: bool = False) -> list[str]:
    """La etiqueta «Presupuesto 2027» (el año que pide; 2026-11-12, punku/presupuesto.py) a un recibido que pide incluir
    articulado en la Ley de Presupuesto: lo reconoce el bloque del prompt (esquema 11) o, sin él, la regla del texto. →
    [«Presupuesto 2027 (motivo)»] si la puso. Nunca hace fallar a quien llama."""
    from punku import presupuesto as pres
    from punku.config import config
    from punku.entradas import hoy_lima

    try:
        pedido = pres.del_recibido(e.ficha_extra or {}, e.asunto or "", e.resumen or "", e.documento or "", e.texto or "")
        if not pedido:
            return []
        nombre = pres.etiqueta(pedido.get("anio_fiscal") or pres.anio_por_omision(hoy_lima(), config.presupuesto_anio))
        i = await asegurar(sesion, nombre, pres.GRUPO_ETIQUETA, pres.COLOR_ETIQUETA) if not simular else -1
        if i is None or (i in (e.etiquetas or [])):
            return []
        if not simular:
            e.etiquetas = [*(e.etiquetas or []), i]
        motivo = "la regla del asunto" if str(pedido.get("evidencia") or "").startswith("regla") else "lo reconoce el prompt"
        return [f"{nombre} (pide incluir articulado en la ley de presupuesto; {motivo})"]
    except Exception:  # noqa: BLE001 — una etiqueta nunca impide registrar
        import logging

        logging.getLogger(__name__).exception("Mesa de Partes: no se pudo poner la etiqueta del presupuesto al recibido %s", e.id)
        return []


def ficha(e) -> dict:
    return {"id": e.id, "nombre": e.nombre, "grupo": e.grupo, "color": e.color, "orden": e.orden, "activa": e.activa}


async def catalogo(sesion, todas: bool = False) -> list[dict]:
    from sqlalchemy import select

    from punku.modelos import EtiquetaRecibido

    q = select(EtiquetaRecibido).order_by(EtiquetaRecibido.orden, EtiquetaRecibido.id)
    if not todas:
        q = q.where(EtiquetaRecibido.activa.is_(True))
    return [ficha(e) for e in (await sesion.execute(q)).scalars()]


async def automaticas_de(sesion, entradas: list) -> dict[int, list[dict]]:
    """Las automáticas de varios recibidos a la vez (para la lista): sus CUI y si están en el consolidado (la ficha de
    proyecto de inversión existe y es de la región o de interés: lo que muestra «CUI priorizados»), sus proyectos de ley
    con ficha y si responden a un oficio."""
    from collections import defaultdict

    from sqlalchemy import select

    from punku import priorizacion
    from punku.config import config
    from punku.modelos import Caso, EntradaIdentificador

    ids = [e.id for e in entradas]
    if not ids:
        return {}
    idents = (await sesion.execute(select(EntradaIdentificador.entrada_id, EntradaIdentificador.tipo, EntradaIdentificador.valor)
                                   .where(EntradaIdentificador.entrada_id.in_(ids), EntradaIdentificador.tipo.in_(("cui", "pl"))))).all()
    cuis_de: dict[int, set[str]] = defaultdict(set)
    pls_de: dict[int, set[str]] = defaultdict(set)
    for eid, tipo, valor in idents:
        (cuis_de if tipo == "cui" else pls_de)[eid].add(valor)
    todos_cui = {v for s in cuis_de.values() for v in s}
    todos_pl = {v for s in pls_de.values() for v in s}
    casos_cui: dict[str, tuple[str, bool]] = {}
    region = ""
    if todos_cui:
        deps = [d for (d,) in (await sesion.execute(select(Caso.departamento).where(Caso.tipo == priorizacion.TIPO))).all()]
        region = priorizacion.region_del_despacho([{"tipo": priorizacion.TIPO, "departamento": d} for d in deps], config.region_despacho)
        for clave, dep, datos in (await sesion.execute(select(Caso.clave, Caso.departamento, Caso.datos)
                                                      .where(Caso.tipo == priorizacion.TIPO, Caso.clave.in_(todos_cui)))).all():
            casos_cui[clave] = (dep or "", priorizacion.es_de_interes((datos or {}).get("interes_despacho")))
    pls = set()
    if todos_pl:
        pls = {c for (c,) in (await sesion.execute(select(Caso.clave).where(Caso.tipo == "proyecto_ley", Caso.clave.in_(todos_pl)))).all()}
    salida = {}
    for e in entradas:
        cuis = {c: (c in casos_cui and priorizacion.al_agregar(True, casos_cui[c][0], casos_cui[c][1], region) == "listo")
                for c in cuis_de_la_etiqueta(cuis_de.get(e.id, ()), getattr(e, "atencion", "") or "",
                                             getattr(e, "clase", "") or "", getattr(e, "pedido", "") or "")}
        salida[e.id] = automaticas(cuis, len(pls_de.get(e.id, set()) & pls), bool(getattr(e, "responde_a_documento_id", None)),
                                   getattr(e, "etiquetas_apagadas", None) or [])
    return salida
