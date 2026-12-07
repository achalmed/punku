"""punku/oficios_cui.py — los MODELOS DE OFICIO de un proyecto de inversión (CUI), llenados con su ficha (2026-11-08; puro
salvo la lectura del YAML).

El catálogo vive en `punku/modelos_oficio.yml`. `modelos_para(ficha, hoy)` devuelve la lista ORDENADA que ve la persona al
pulsar «Generar oficio» (primero los que la situación del CUI sugiere, con su motivo; luego los demás), cada uno ya armado
(asunto, referencia, destinatario, copia y párrafos), para revisarlo y crear el borrador por el camino de siempre
(`POST /api/entradas/casos/{id}/oficio` → Gestión documental `borrador_respuesta`). Nada se numera ni se inventa: un
párrafo cuyo dato falta no se escribe.
"""
from __future__ import annotations

import string
from functools import lru_cache
from pathlib import Path

import yaml

from punku import priorizacion as pri

RUTA = Path(__file__).with_name("modelos_oficio.yml")


@lru_cache(maxsize=1)
def catalogo() -> dict:
    return yaml.safe_load(RUTA.read_text(encoding="utf-8")) or {}


# --- el monto en letras («(VEINTISIETE MILLONES … Y 16/100 SOLES)», como en los articulados) ---------------------------

_UNIDADES = ("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete "
             "dieciocho diecinueve veinte veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete "
             "veintiocho veintinueve").split()
_DECENAS = ("", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa")
_CENTENAS = ("", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos", "seiscientos", "setecientos",
             "ochocientos", "novecientos")


def _menor_mil(n: int) -> str:
    if n == 100:
        return "cien"
    c, r = divmod(n, 100)
    partes = [_CENTENAS[c]] if c else []
    if r:
        if r < 30:
            partes.append(_UNIDADES[r])
        else:
            d, u = divmod(r, 10)
            partes.append(_DECENAS[d] + (f" y {_UNIDADES[u]}" if u else ""))
    return " ".join(partes)


def _apocopar(texto: str) -> str:
    """«uno» ante «mil» o «millones»: «veintiuno mil» → «veintiún mil»."""
    if texto.endswith("veintiuno"):
        return texto[:-9] + "veintiún"
    return texto[:-3] + "un" if texto.endswith("uno") else texto


def numero_en_letras(n: int) -> str:
    """Entero no negativo en palabras, en minúsculas («doscientos un mil»). Hasta los miles de millones."""
    if n < 30:
        return _UNIDADES[n]
    if n < 1000:
        return _menor_mil(n)
    millones, resto = divmod(n, 1_000_000)
    partes = []
    if millones:
        partes.append("un millón" if millones == 1 else f"{_apocopar(numero_en_letras(millones))} millones")
    miles, unidades = divmod(resto, 1000)
    if miles:
        partes.append("mil" if miles == 1 else f"{_apocopar(_menor_mil(miles))} mil")
    if unidades:
        partes.append(_menor_mil(unidades))
    return " ".join(partes)


def monto_en_letras(valor: float) -> str:
    """27165634.16 → «VEINTISIETE MILLONES CIENTO SESENTA Y CINCO MIL SEISCIENTOS TREINTA Y CUATRO Y 16/100 SOLES»."""
    centimos = round(float(valor) * 100)
    entero, cent = divmod(centimos, 100)
    return f"{numero_en_letras(entero)} y {cent:02d}/100 soles".upper()


# --- los datos de la ficha que llenan las llaves -------------------------------------------------------------------------

def lugares(f: dict) -> tuple[str, str]:
    """(«en el distrito de Tambo, provincia de La Mar, departamento de Ayacucho», «del distrito de …»): el lugar con su
    artículo, para «ubicado {en_lugar}» y «la población {del_lugar}»; ('', '') si la ficha no lo tiene."""
    piezas = [(n, art, v) for n, art, v in (("distrito", "el", f.get("distrito")), ("provincia", "la", f.get("provincia")),
                                             ("departamento", "el", f.get("departamento"))) if str(v or "").strip()]
    if not piezas:
        return "", ""
    resto = "".join(f", {n} de {v}" for n, _, v in piezas[1:])
    n, art, v = piezas[0]
    return f"en {art} {n} de {v}{resto}", f"{'del' if art == 'el' else 'de la'} {n} de {v}{resto}"


def cargo_de(entidad: str) -> str:
    """El cargo del titular por la forma del nombre de la entidad (lo corrige la persona si no es así)."""
    e = pri.plano(entidad)
    if e.startswith("gobierno regional"):
        return "Gobernador regional"
    if e.startswith("municipalidad"):
        return "Alcalde"
    if e.startswith("ministerio"):
        return "Ministro"
    return "Titular de la entidad"


def _estado_mef(d: dict) -> str:
    """Una oración con lo que dice la consulta del MEF, con solo lo que hay ('' si nada)."""
    piezas = []
    if d.get("situacion_invierte"):
        piezas.append(f"figura como {str(d['situacion_invierte']).lower().replace(' · ', ' y ')} en el Banco de Inversiones")
    if d.get("fase"):
        piezas.append(f"se encuentra en la fase de {str(d['fase'])[:1].lower()}{str(d['fase'])[1:]}")
    if d.get("estado_expediente"):
        et = str(d["estado_expediente"]).strip().rstrip(".")
        if pri.plano(et).startswith("sin "):
            piezas.append("no tiene " + et[4:])
        elif pri.plano(et).startswith("expediente tecnico registrado"):
            piezas.append("tiene " + et[:1].lower() + et[1:])
        else:
            piezas.append(f"sobre su expediente técnico se registra: {et[:1].lower()}{et[1:]}")
    if d.get("monto_inversion"):
        piezas.append(f"tiene un costo de inversión de {d['monto_inversion']}")
    if not piezas:
        return ""
    fecha = str(d.get("consulta_mef") or "")[:10]
    cuando = f" (consulta del {fecha[8:10]}/{fecha[5:7]}/{fecha[:4]})" if len(fecha) == 10 and fecha[4] == "-" else ""
    cuerpo = ", ".join(piezas[:-1]) + (" y " if len(piezas) > 1 else "") + piezas[-1]
    return f"Según la Consulta de Inversiones del Ministerio de Economía y Finanzas{cuando}, el proyecto {cuerpo}."


def _ejecucion_mef(d: dict) -> str:
    piezas = []
    if d.get("pim"):
        piezas.append(f"un presupuesto institucional modificado (PIM) de {d['pim']}")
    if d.get("devengado"):
        piezas.append(f"un devengado de {d['devengado']}")
    if d.get("avance_financiero"):
        piezas.append(f"un avance financiero de {d['avance_financiero']}")
    if d.get("avance_fisico") and pri.porcentaje(d["avance_fisico"]):
        piezas.append(f"un avance físico de {d['avance_fisico']}")
    if not piezas:
        return ""
    return "En cuanto a su ejecución, registra " + ", ".join(piezas[:-1]) + (" y " if len(piezas) > 1 else "") + piezas[-1] + "."


def datos_de(ficha: dict, hoy: str) -> dict[str, str]:
    """Los valores de las llaves de los modelos (puro): todos texto; '' lo que la ficha no tiene."""
    d = ficha.get("datos") or {}
    anio = int(hoy[:4])
    propuesto = pri.anio_entre_parentesis(f"({str(d.get('presupuesto_propuesto') or '')[:4]})")
    valor = pri.monto(d.get("monto_despacho")) or pri.monto(d.get("monto_inversion"))
    monto_txt = (d.get("monto_despacho") or d.get("monto_inversion") or "") if valor else ""
    beneficiarios = str(d.get("beneficiarios") or "").strip()
    # El último oficio de la entidad que salió (firmado, enviado o archivado): un borrador no se reitera.
    oficios = sorted((x for x in ficha.get("documentos") or [] if str(x.get("ref", "")).startswith("doc:") and x.get("numero")
                      and str(x.get("estado") or "").upper() in ("FIRMADO", "ENVIADO", "ARCHIVADO")),
                     key=lambda x: int(str(x["ref"])[4:]) if str(x["ref"])[4:].isdigit() else 0, reverse=True)
    return {
        "cui": str(ficha.get("clave") or ""), "nombre": str(d.get("nombre_proyecto") or ficha.get("titulo") or "").strip(),
        "entidad": str(ficha.get("entidad") or d.get("unidad_ejecutora") or "").strip(),
        "en_lugar": lugares(ficha)[0], "del_lugar": lugares(ficha)[1],
        "anio": str(anio), "presupuesto": str(propuesto if propuesto and propuesto >= anio else anio + 1),
        "monto": str(monto_txt), "monto_letras": monto_en_letras(valor) if valor else "",
        "beneficiarios_texto": f"sus {beneficiarios} beneficiarios" if beneficiarios else "la población beneficiaria",
        "estado_mef": _estado_mef(d), "ejecucion_mef": _ejecucion_mef(d),
        "oficio_previo": str(oficios[0]["numero"]) if oficios else "",
        "apertura": catalogo().get("apertura", ""), "cierre": catalogo().get("cierre", ""),
    }


def _llaves(texto: str) -> list[str]:
    return [campo for _, campo, _, _ in string.Formatter().parse(texto) if campo]


# Llaves que pueden quedar vacías sin que el párrafo se pierda (una frase añadida al final).
OPCIONALES = ("condicion",)


def llenar(texto: str, valores: dict[str, str]) -> str | None:
    """El texto con sus llaves llenas; None si alguna llave no tiene valor (el párrafo no se escribe), salvo las opcionales."""
    if any(not valores.get(k) and k not in OPCIONALES for k in _llaves(texto)):
        return None
    return " ".join(texto.format_map({k: valores.get(k, "") for k in _llaves(texto)} | valores).split())


def sugeridos(ficha: dict, hoy: str) -> list[tuple[str, str]]:
    """[(clave del modelo, motivo)] en el orden en que la situación del CUI los sugiere (puro)."""
    d = ficha.get("datos") or {}
    anio = int(hoy[:4])
    color, motivo = pri.viabilidad_calculada(d)
    puntos, motivos = pri.urgencia(d, 0, anio)
    salida: list[tuple[str, str]] = []
    if "obra paralizada" in motivos:
        salida.append(("reactivacion", "la obra está paralizada"))
    propuesto = next((m for m in motivos if m.startswith("propuesto para")), "")
    if propuesto and color == pri.VERDE:
        salida.append(("credito_suplementario", f"viable, con expediente técnico, y {propuesto}"))
    if propuesto:
        salida.append(("presupuesto", propuesto))
    riesgo = next((m for m in motivos if m.startswith("PIM")), "")
    if riesgo:
        salida.append(("seguimiento", riesgo))
    if color != pri.VERDE and "paralizada" not in motivo:
        salida.append(("informacion", motivo))
    if datos_de(ficha, hoy)["oficio_previo"]:
        salida.append(("reiterativo", "ya hay un oficio de la entidad sobre este CUI"))
    vistos: set[str] = set()
    return [(k, m) for k, m in salida if not (k in vistos or vistos.add(k))]


def modelos_para(ficha: dict, hoy: str) -> list[dict]:
    """La lista que ve la persona: cada modelo armado con la ficha, los sugeridos primero (puro salvo el YAML). Un modelo
    sin lo que necesita (el reiterativo sin oficio previo) no se ofrece."""
    cat = catalogo()
    valores = datos_de(ficha, hoy)
    destinos = cat.get("destinos") or {}
    motivo_de = dict(sugeridos(ficha, hoy))
    opciones = destinos_varios(valores)
    orden = [k for k in motivo_de] + [k for k in cat.get("modelos", {}) if k not in motivo_de]
    salida = []
    for clave in orden:
        m = cat["modelos"][clave]
        asunto, referencia = llenar(m["asunto"], valores), llenar(m.get("referencia", ""), valores)
        if asunto is None or referencia is None:
            continue
        if m.get("destino") == "entidad":
            entidad, cargo = valores["entidad"], cargo_de(valores["entidad"])
        else:
            dest = destinos.get(m.get("destino"), {})
            entidad, cargo = dest.get("entidad", ""), dest.get("cargo", "")
        copia = destinos.get(m.get("copia"), {}).get("entidad", "") if m.get("copia") else ""
        parrafos = [p for p in (llenar(t, valores) for t in m.get("parrafos") or []) if p]
        salida.append({"clave": clave, "nombre": llenar(m["nombre"], valores) or m["nombre"], "descripcion": m.get("descripcion", ""),
                       "sugerido": clave in motivo_de, "motivo": motivo_de.get(clave, ""), "asunto": asunto, "referencia": referencia,
                       "destinatario": "", "cargo": cargo, "entidad": entidad, "con_copia": copia, "parrafos": parrafos,
                       "destino": m.get("destino", ""), "destinos": opciones})
    return salida


# --- un oficio con VARIOS CUI (2026-11-09) --------------------------------------------------------------------------------

def _monto_de(ficha: dict) -> float | None:
    """El monto de un CUI en un oficio (2026-11-12, Edison: los montos de los documentos son el «Costo total de la inversión
    actualizado (a+b+c+d)» de la fase de ejecución del SSI): ese costo; sin formato 8, el de la relación de la entidad; si no,
    el costo según el MEF (actualizado o viable)."""
    d = ficha.get("datos") or {}
    return pri.monto(d.get("costo_total_actualizado")) or pri.monto(d.get("monto_despacho")) or pri.monto(d.get("monto_inversion"))


def _soles(valor: float) -> str:
    return f"{valor:,.2f}"


def _celda(texto: str, cabecera: bool = False, align: str = "left", negrita: bool = False, colspan: int = 1, vacia: bool = False) -> dict:
    nodo = {"type": "text", "text": texto or "—"}
    if negrita:
        nodo["marks"] = [{"type": "bold"}]
    return {"type": "tableHeader" if cabecera else "tableCell", "attrs": {"colspan": colspan, "rowspan": 1, "colwidth": None, "align": align},
            "content": [{"type": "paragraph"} if vacia else {"type": "paragraph", "content": [nodo]}]}


# Las COLUMNAS que puede llevar el cuadro de un oficio con varios CUI (2026-11-10, Edison: «de forma predeterminada…
# número, distrito, proyecto de inversión, código único de inversión y monto… pero el usuario puede elegir más»):
# clave → (rótulo, alineación, si es un monto que se suma). El N° va siempre primero.
COLUMNAS_CUADRO: dict[str, tuple[str, str, bool]] = {
    "distrito": ("Distrito", "left", False),
    "provincia": ("Provincia", "left", False),
    "proyecto": ("Proyecto de inversión", "left", False),
    "cui": ("Código único de inversión", "center", False),
    "monto": ("Monto (S/)", "right", True),
    "monto_mef": ("Costo actualizado según el MEF (S/)", "right", True),
    "pim": ("PIM del año (S/)", "right", True),
    "entidad": ("Entidad o unidad ejecutora", "left", False),
    "fase": ("Fase", "left", False),
    "situacion": ("Situación en Invierte.pe", "left", False),
    "expediente": ("Expediente técnico", "left", False),
    "viabilidad": ("Semáforo", "center", False),
}
COLUMNAS_PREDETERMINADAS = ("distrito", "proyecto", "cui", "monto")


def _valor_columna(f: dict, clave: str) -> tuple[str, float | None]:
    """El texto de una celda y, si la columna suma, su número (puro)."""
    d = f.get("datos") or {}
    if clave == "monto":
        n = _monto_de(f)
        return (_soles(n) if n else "—"), n
    if clave in ("monto_mef", "pim"):
        n = pri.monto(d.get("monto_inversion" if clave == "monto_mef" else "pim"))
        return (_soles(n) if n else "—"), n
    texto = {
        "distrito": f.get("distrito"), "provincia": f.get("provincia"), "cui": f.get("clave"),
        "proyecto": d.get("nombre_proyecto") or f.get("titulo"), "entidad": d.get("unidad_ejecutora") or f.get("entidad"),
        "fase": d.get("fase"), "situacion": d.get("situacion_invierte"), "expediente": d.get("estado_expediente"),
        "viabilidad": pri.viabilidad(f.get("semaforo") or "", d)[0],
    }.get(clave)
    return (str(texto or "").strip() or "—"), None


def columnas_validas(columnas: list[str] | None) -> list[str]:
    """Las columnas pedidas que existen, sin repetir y en su orden; sin ninguna, las predeterminadas."""
    salida = [c for i, c in enumerate(columnas or []) if c in COLUMNAS_CUADRO and c not in (columnas or [])[:i]]
    return salida or list(COLUMNAS_PREDETERMINADAS)


def cuadro(fichas: list[dict], columnas: list[str] | None = None) -> dict:
    """El CUADRO de los proyectos (un nodo «table» del editor, puro): N° y las columnas elegidas (por defecto distrito,
    proyecto de inversión, CUI y monto), en el orden dado, y la fila del total de las columnas que suman. La primera fila
    es de cabecera: en el PDF se repite en cada página (longtable, `\\endhead`). El ancho va por su contenido. El monto es el
    de la relación de la entidad o, si falta, el del MEF; sin ninguno, «—» y no suma."""
    cols = columnas_validas(columnas)
    cabecera = [_celda("N°", True, "center")] + [_celda(COLUMNAS_CUADRO[c][0], True, COLUMNAS_CUADRO[c][1]) for c in cols]
    filas = [{"type": "tableRow", "content": cabecera}]
    totales = {c: 0.0 for c in cols if COLUMNAS_CUADRO[c][2]}
    for i, f in enumerate(fichas, start=1):
        celdas = [_celda(str(i), align="center")]
        for c in cols:
            texto, n = _valor_columna(f, c)
            if c in totales:
                totales[c] += n or 0
            celdas.append(_celda(texto, align=COLUMNAS_CUADRO[c][1]))
        filas.append({"type": "tableRow", "content": celdas})
    if totales:
        primera = next(k for k, c in enumerate(cols) if c in totales)
        total = [_celda("Total", negrita=True, colspan=primera + 1)]
        for c in cols[primera:]:
            total.append(_celda(_soles(totales[c]), align="right", negrita=True) if c in totales else _celda("", vacia=True))
        filas.append({"type": "tableRow", "content": total})
    return {"type": "table", "attrs": {"titulo": "", "fuente": "", "anchos": "contenido"}, "content": filas}


def vista_previa(fichas: list[dict]) -> list[dict]:
    """Por ficha, el texto de cada columna posible: la ventana muestra el cuadro tal como saldrá al elegir columnas."""
    return [{"id": f.get("id"), **{c: _valor_columna(f, c)[0] for c in COLUMNAS_CUADRO}} for f in fichas]


def datos_varios(fichas: list[dict], hoy: str, region: str) -> dict[str, str]:
    """Las llaves de los modelos de varios CUI (puro): la región (la de todos, si comparten departamento; si no, la del
    despacho), cuántos, el total en cifras y en letras, cuántos son viables con expediente según el MEF y la entidad común."""
    anio = int(hoy[:4])
    departamentos = {str(f.get("departamento") or "").strip() for f in fichas} - {""}
    total = sum(_monto_de(f) or 0 for f in fichas)
    verdes = sum(1 for f in fichas if pri.viabilidad_calculada(f.get("datos") or {})[0] == pri.VERDE)
    n = len(fichas)
    condicion = ("Según la Consulta de Inversiones del Ministerio de Economía y Finanzas, todos cuentan con viabilidad y expediente técnico registrado."
                 if n and verdes == n else
                 f"Según la Consulta de Inversiones del Ministerio de Economía y Finanzas, {verdes} de ellos cuentan con viabilidad y expediente técnico registrado."
                 if verdes else "")
    entidades = {str(f.get("entidad") or "").strip() for f in fichas} - {""}
    propuestos = [pri.anio_entre_parentesis(f"({str((f.get('datos') or {}).get('presupuesto_propuesto') or '')[:4]})") for f in fichas]
    vigentes = sorted(a for a in propuestos if a and a >= anio)
    return {
        "region": next(iter(departamentos)) if len(departamentos) == 1 else region, "n": str(n),
        "total": f"S/ {_soles(total)}" if total else "", "total_letras": monto_en_letras(total) if total else "", "condicion": condicion,
        "entidad": next(iter(entidades)) if len(entidades) == 1 else "", "anio": str(anio),
        "presupuesto": str(vigentes[0] if vigentes else anio + 1),
        "apertura": catalogo().get("apertura", ""), "cierre": catalogo().get("cierre", ""),
    }


def modelos_varios_para(fichas: list[dict], hoy: str, region: str) -> list[dict]:
    """Los modelos de un oficio con varios CUI, armados (puro salvo el YAML): asunto, destinatario, los párrafos de antes y
    de después del cuadro. El cuadro lo pone el sistema al crear el borrador (`cuadro`)."""
    cat = catalogo()
    valores = datos_varios(fichas, hoy, region)
    destinos = cat.get("destinos") or {}
    opciones = destinos_varios(valores)
    salida = []
    for clave, m in (cat.get("varios") or {}).items():
        asunto = llenar(m["asunto"], valores)
        if asunto is None:
            continue
        if m.get("destino") == "entidad":
            entidad = valores["entidad"]
            cargo = cargo_de(entidad) if entidad else ""
        else:
            dest = destinos.get(m.get("destino"), {})
            entidad, cargo = dest.get("entidad", ""), dest.get("cargo", "")
        salida.append({"clave": clave, "nombre": llenar(m["nombre"], valores) or m["nombre"], "descripcion": m.get("descripcion", ""),
                       "asunto": asunto, "referencia": "", "destinatario": "", "cargo": cargo, "entidad": entidad, "con_copia": "",
                       "destino": m.get("destino", ""), "destinos": opciones,
                       "antes": [p for p in (llenar(t, valores) for t in m.get("antes") or []) if p],
                       "despues": [p for p in (llenar(t, valores) for t in m.get("despues") or []) if p]})
    return salida


def destinos_varios(valores: dict) -> list[dict]:
    """A QUIÉN puede ir un oficio con varios CUI (2026-11-10, Edison: «me sale como destinatario MEF pero ellos quieren
    enviar a la Comisión de Presupuesto de la Cámara de Diputados… más opciones»): los destinos del catálogo y, si todos
    los proyectos son de la misma entidad, esa entidad. → [{clave, nombre, entidad, cargo}]; el modelo dice cuál va primero."""
    salida = []
    for clave, d in (catalogo().get("destinos") or {}).items():
        entidad = llenar(d.get("entidad", ""), valores) or ""
        if entidad:
            salida.append({"clave": clave, "nombre": llenar(d.get("nombre") or entidad, valores) or entidad, "entidad": entidad,
                           "cargo": d.get("cargo", "")})
    if valores.get("entidad"):
        salida.append({"clave": "entidad", "nombre": valores["entidad"], "entidad": valores["entidad"], "cargo": cargo_de(valores["entidad"])})
    return salida
