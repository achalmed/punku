"""punku/presupuesto.py — los PEDIDOS DE ARTICULADO PARA LA LEY DE PRESUPUESTO (2026-11-12; puro salvo `config`).

Edison (2026-11-12): «la Mesa de Partes y su prompt de registro deben IDENTIFICAR los documentos que piden incorporar
artículos al presupuesto 2027 y ETIQUETARLOS… un consolidado del presupuesto 2027 como un verdadero laboratorio, igual que
el de inversión: reúne esos pedidos (entidad, artículo propuesto, monto, sustento, oficio de origen) y genera el oficio a
la Comisión de Presupuesto… una tabla de ayuda memoria para el diputado: oficio, entidad que solicita, articulado, monto,
estado, para leer en su intervención».

El camino, de punta a punta:

1. RECONOCER. El prompt 13 (esquema `documento-recibido` 11) trae el bloque `pedido_presupuesto` con los artículos que
   pide la entidad (`del_pegado`). Un bloque de la versión 10 o anterior no lo trae: la regla lo reconoce por el texto
   (`detectar`), sin artículos, y una persona los completa en la ficha.
2. ETIQUETAR. «Presupuesto 2027» (el año que pide), por la misma puerta de las preparadas (`etiquetas.poner_por_regla`).
3. CONSOLIDAR. Cada artículo pedido es una ficha de caso `articulo_presupuesto` (punku/tipologia.yml), con la entidad, el
   pliego, el texto, el monto, el CUI, el sustento y el recibido de origen (`fichas_de`). Así el motor de consolidados de
   Qillqa los lee como lee los CUI (la fuente «casos») y el predefinido «Artículos para el Presupuesto 2027» los reúne.
4. LABORATORIO. `tablero`: cuántos, por cuánto, de quién y en qué estado; lo que falta para oficiar (sin monto, sin texto).
5. OFICIO. `oficio`: el borrador a la Comisión de Presupuesto con el articulado (Gestión documental lo crea; nada se
   numera aquí), con la estructura del oficio de pedido de inclusión de articulados (destinatario, asunto, motivación,
   los artículos uno tras otro con su título en negrita, el pedido de evaluación y el de tiempo para oralizar).
6. AYUDA MEMORIA. `ayuda_memoria`: la tabla breve para leer en la sesión (oficio, entidad, artículo, monto, estado).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

TIPO = "articulo_presupuesto"
# Los estados del pedido, en el orden en que avanza (la ficha los muestra así; lo que falta va a «Recibido»).
ESTADOS: dict[str, str] = {
    "recibido": "Recibido",
    "en_oficio": "En el oficio a la comisión",
    "presentado": "Presentado a la comisión",
    "oralizado": "Oralizado en la sesión",
    "incorporado": "Incorporado en el dictamen",
    "no_incorporado": "No incorporado",
}
INSTRUMENTOS: dict[str, str] = {
    "ley_presupuesto": "Ley de Presupuesto del Sector Público",
    "credito_suplementario": "Ley de crédito suplementario",
    "otro": "Otra ley o dispositivo presupuestal",
}
GRUPO_ETIQUETA = "Tema"
COLOR_ETIQUETA = "#7B1FA2"


def _plano(texto: str) -> str:
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", t)


def anio_por_omision(hoy: str, configurado: int | str | None = None) -> int:
    """El año fiscal de la Ley de Presupuesto que se pide: el del .env (PRESUPUESTO_ANIO) o el siguiente al de hoy (la ley
    del año que viene es la que se debate en el segundo semestre)."""
    if str(configurado or "").strip().isdigit():
        return int(str(configurado).strip())
    try:
        return date.fromisoformat(str(hoy)[:10]).year + 1
    except ValueError:
        return date.today().year + 1


def etiqueta(anio: int | str) -> str:
    return f"Presupuesto {anio}"


# --- montos -----------------------------------------------------------------------------------------------------------

_MILLONES = re.compile(r"(\d+(?:[.,]\d+)?)\s*(millones|millon|mill\.?|mm)\b")


def monto(valor) -> float | None:
    """Un monto en soles de lo que escribe un oficio: «S/ 14 000 000,00», «S/ 14,000,000.00», «14 000 000», «S/. 2.5
    millones», 14000000. None si no hay cifra. (pura)"""
    if valor is None or valor == "":
        return None
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return float(valor) if valor >= 0 else None
    t = _plano(str(valor)).replace("s/.", " ").replace("s/", " ").replace("soles", " ")
    m = _MILLONES.search(t)
    if m:
        return round(float(m.group(1).replace(",", ".")) * 1_000_000, 2)
    m = re.search(r"\d[\d\s.,']*", t)
    if not m:
        return None
    cifra = re.sub(r"[\s']", "", m.group(0)).rstrip(".,")
    if not cifra:
        return None
    # El separador decimal es el último «,» o «.» seguido de una o dos cifras; los demás son de miles.
    dec = re.search(r"[.,](\d{1,2})$", cifra)
    if dec:
        entero, decimales = cifra[: dec.start()], dec.group(1)
    else:
        entero, decimales = cifra, "0"
    entero = re.sub(r"[.,]", "", entero)
    if not entero.isdigit():
        return None
    return round(float(f"{entero}.{decimales}"), 2)


def soles(valor: float | None) -> str:
    """«S/ 14 000 000,00», como lo escribe el oficio (espacio de miles y coma decimal); «sin monto» si no hay. (pura)"""
    if valor is None:
        return "sin monto"
    entero, dec = f"{valor:,.2f}".split(".")
    return f"S/ {entero.replace(',', ' ')},{dec}"


def soles_corto(valor: float | None) -> str:
    """«S/ 14 M», «S/ 850 mil»: para la tarjeta del celular y la lectura en voz alta. (pura)"""
    if valor is None:
        return "sin monto"
    if valor >= 1_000_000:
        m = valor / 1_000_000
        return f"S/ {m:,.1f} M".replace(".0 M", " M").replace(",", " ").replace(".", ",")
    if valor >= 1000:
        return f"S/ {valor / 1000:,.0f} mil".replace(",", " ")
    return soles(valor)


# --- reconocer -----------------------------------------------------------------------------------------------------------

# El contexto presupuestal: la ley del presupuesto anual, la de crédito suplementario o el año fiscal que se presupuesta.
_CONTEXTO = re.compile(r"ley de presupuesto|presupuesto (?:del|para el) sector publico|presupuesto publico para el (?:ano|año) fiscal"
                       r"|credito suplementario|ley anual de presupuesto|presupuesto (?:institucional )?(?:para el |del )?(?:ano|año) fiscal 20\d\d"
                       r"|proyecto de (?:ley de )?presupuesto")
# Lo que piden: artículos o disposiciones en el texto de la ley (no informar la ejecución ni pedir información).
_ARTICULADO = re.compile(r"articulad|articulo|disposicion(?:es)? complementaria|texto normativo|propuesta normativa|"
                         r"clausula|disposicion(?:es)? (?:final|transitoria)")
_PIDE = re.compile(r"inclu|incorpor|consider|agreg|insert|prever|contempl|autoric|propon")
_ANIO = re.compile(r"(?:ano|año) fiscal\s*(20\d\d)|presupuesto(?: del sector publico)?(?: para el (?:ano|año) fiscal)?\s*(20\d\d)|\b(20\d\d)\b")
_CREDITO = re.compile(r"credito suplementario")


def _anio_en(texto: str) -> int | None:
    """El año fiscal que nombra el texto: el de «año fiscal 2027» o «presupuesto 2027» antes que un año suelto. (pura)"""
    t = _plano(texto)
    for m in _ANIO.finditer(t):
        if m.group(1) or m.group(2):
            return int(m.group(1) or m.group(2))
    sueltos = [int(m.group(3)) for m in _ANIO.finditer(t) if m.group(3)]
    return max(sueltos) if sueltos else None


def detectar(asunto: str = "", resumen: str = "", documento: str = "", pedidos=(), texto: str = "") -> dict | None:
    """¿PIDE INCLUIR ARTICULADO EN LA LEY DE PRESUPUESTO? La regla, para lo que llega sin el bloque `pedido_presupuesto`
    (esquema 10 o anterior, o a mano). Exige las TRES pruebas en el asunto, el resumen o lo que pide al despacho: el
    contexto presupuestal, que se trata de artículos o disposiciones y el verbo de pedir. El texto completo solo aporta el
    año, nunca decide (un informe de ejecución nombra la ley de presupuesto sin pedir nada). → {pide, anio_fiscal,
    instrumento, confianza: media, evidencia, articulos: []} o None. (pura)"""
    pedidos_txt = " ".join(str(p) for p in (pedidos or []) if p)
    base = _plano(" ".join(x for x in (asunto, resumen, pedidos_txt) if x))
    if not base:
        return None
    contexto, articulado, pide = _CONTEXTO.search(base), _ARTICULADO.search(base), _PIDE.search(base)
    if not (contexto and articulado and pide):
        return None
    anio = _anio_en(" ".join((asunto, resumen, pedidos_txt))) or _anio_en(documento) or _anio_en(texto[:4000] if texto else "")
    instrumento = "credito_suplementario" if _CREDITO.search(base) else "ley_presupuesto"
    return {"pide": True, "anio_fiscal": anio, "instrumento": instrumento, "confianza": "media",
            "evidencia": f"regla: «{contexto.group(0)}», «{articulado.group(0)}…» y «{pide.group(0)}…» en el asunto o el resumen",
            "proyecto_ley": "", "articulos": []}


def _texto(v, largo: int) -> str:
    return re.sub(r"[ \t]+", " ", str(v or "").strip())[:largo]


def _articulo(a: dict, n: int) -> dict | None:
    if not isinstance(a, dict):
        return None
    titulo, cuerpo = _texto(a.get("titulo"), 400), str(a.get("texto") or "").strip()[:12000]
    if not (titulo or cuerpo):
        return None
    cui = re.sub(r"\D", "", str(a.get("cui") or ""))
    return {"numero": _texto(a.get("numero"), 20) or str(n), "titulo": titulo, "texto": cuerpo,
            "entidad": _texto(a.get("entidad"), 300), "pliego": _texto(a.get("pliego"), 300),
            "monto": monto(a.get("monto")), "monto_texto": _texto(a.get("monto_texto") or a.get("monto"), 120),
            "cui": cui if len(cui) == 7 else "", "sustento": str(a.get("sustento") or "").strip()[:4000]}


def del_pegado(val: dict) -> dict | None:
    """El bloque `pedido_presupuesto` del prompt (esquema 11), validado: solo si `pide` es verdadero o trae artículos. Un
    año que no es un año queda vacío (la ficha usa el de omisión). (pura)"""
    b = (val or {}).get("pedido_presupuesto")
    if not isinstance(b, dict):
        return None
    articulos = [x for i, a in enumerate(b.get("articulos") or [], 1) if (x := _articulo(a, i))]
    pide = b.get("pide")
    if pide is False or (pide is None and not articulos):
        return None
    anio = str(b.get("anio_fiscal") or "").strip()
    instrumento = str(b.get("instrumento") or "").strip()
    confianza = str(b.get("confianza") or "").strip()
    return {"pide": True, "anio_fiscal": int(anio) if re.fullmatch(r"20\d\d", anio) else None,
            "instrumento": instrumento if instrumento in INSTRUMENTOS else "ley_presupuesto",
            "proyecto_ley": _texto(b.get("proyecto_ley"), 200),
            "confianza": confianza if confianza in ("alta", "media", "baja") else "media",
            "evidencia": _texto(b.get("evidencia"), 400), "articulos": articulos}


def del_recibido(extra: dict, asunto: str = "", resumen: str = "", documento: str = "", texto: str = "") -> dict | None:
    """Lo que se sabe de un recibido: el bloque guardado en `ficha_extra.pedido_presupuesto` (del prompt o de una persona)
    o, sin él, la regla. Una persona que dijo «no es un pedido de presupuesto» (`pide: false`) manda. (pura)"""
    guardado = (extra or {}).get("pedido_presupuesto")
    if isinstance(guardado, dict):
        if guardado.get("pide") is False:
            return None
        return guardado if guardado.get("pide") else None
    return detectar(asunto, resumen, documento, (extra or {}).get("pedidos_al_despacho") or (), texto)


# --- consolidar: una ficha por artículo ----------------------------------------------------------------------------------

def clave_de(registro: str, n: int) -> str:
    """La clave de la ficha de un artículo: el recibido de origen y su orden («REC-2026-00140/2»). Volver a pasar el mismo
    recibido no duplica: la misma clave es la misma ficha."""
    return f"{registro}/{n}"


def fichas_de(pedido: dict, recibido: dict, anio: int) -> list[dict]:
    """Las fichas `articulo_presupuesto` de un recibido que pide articulado (pura). `recibido`: {registro, documento,
    asunto, remitente, institucion, departamento, fecha}. Sin artículos (la regla lo reconoció, o el prompt no los leyó),
    una sola ficha con el asunto, que la persona completa: nada se inventa."""
    entidad = recibido.get("institucion") or recibido.get("remitente") or ""
    comun = {"anio_fiscal_pedido": str(pedido.get("anio_fiscal") or anio), "instrumento": pedido.get("instrumento") or "ley_presupuesto",
             "proyecto_ley_presupuesto": pedido.get("proyecto_ley") or "", "entidad_solicitante": entidad,
             "oficio_origen": recibido.get("documento") or "", "recibido_origen": recibido.get("registro") or "",
             "fecha_pedido": recibido.get("fecha") or "", "estado_pedido": "recibido",
             "reconocido_por": "prompt" if pedido.get("articulos") else "regla"}
    articulos = pedido.get("articulos") or [{"numero": "1", "titulo": "", "texto": "", "entidad": "", "pliego": "", "monto": None,
                                             "monto_texto": "", "cui": "", "sustento": ""}]
    salida = []
    for n, a in enumerate(articulos, 1):
        titulo = a.get("titulo") or (recibido.get("asunto") or "Artículo propuesto")[:300]
        datos = {**comun, "titulo_articulo": a.get("titulo") or "", "texto_articulo": a.get("texto") or "",
                 "pliego": a.get("pliego") or "", "monto_pedido": a.get("monto"), "cui_relacionado": a.get("cui") or "",
                 "sustento": a.get("sustento") or ""}
        if a.get("entidad"):
            datos["entidad_solicitante"] = a["entidad"]
        salida.append({"clave": clave_de(recibido.get("registro") or "recibido", n), "titulo": titulo,
                       "entidad": datos["entidad_solicitante"][:300], "departamento": recibido.get("departamento") or "",
                       "datos": {k: v for k, v in datos.items() if v not in (None, "")}})
    return salida


# --- el laboratorio ------------------------------------------------------------------------------------------------------

def _fila(c: dict) -> dict:
    """Lo que el laboratorio usa de una ficha (`casos.como_dict`): sus datos propios con nombre corto. (pura)"""
    d = c.get("datos") or {}
    estado = d.get("estado_pedido") or "recibido"
    return {"id": c.get("id"), "clave": c.get("clave") or "", "titulo": d.get("titulo_articulo") or c.get("titulo") or "",
            "texto": d.get("texto_articulo") or "", "entidad": d.get("entidad_solicitante") or c.get("entidad") or "",
            "pliego": d.get("pliego") or "", "monto": monto(d.get("monto_pedido")), "cui": d.get("cui_relacionado") or "",
            "sustento": d.get("sustento") or "", "oficio": d.get("oficio_origen") or "", "recibido": d.get("recibido_origen") or "",
            "estado": estado if estado in ESTADOS else "recibido", "anio": str(d.get("anio_fiscal_pedido") or ""),
            "instrumento": d.get("instrumento") or "ley_presupuesto", "departamento": c.get("departamento") or "",
            "oficio_despacho": d.get("oficio_presupuesto") or ""}


def _por(filas: list[dict], clave: str, etiquetas: dict | None = None) -> list[dict]:
    grupos: dict[str, dict] = {}
    for f in filas:
        v = f.get(clave) or "(sin dato)"
        g = grupos.setdefault(v, {"valor": v, "etiqueta": (etiquetas or {}).get(v, v), "n": 0, "monto": 0.0})
        g["n"] += 1
        g["monto"] += f["monto"] or 0
    orden = list(etiquetas) if etiquetas else None
    return sorted(grupos.values(), key=lambda g: (orden.index(g["valor"]) if orden and g["valor"] in orden else 99, -g["monto"], -g["n"], g["etiqueta"]))


def tablero(casos: list[dict]) -> dict:
    """EL LABORATORIO DEL PRESUPUESTO (pura): de las fichas `articulo_presupuesto` dadas, los indicadores (artículos,
    entidades, recibidos, monto pedido), por entidad, por estado, por instrumento y por pliego, y lo que falta para oficiar
    (sin texto, sin monto, sin entidad). Las fichas de otro tipo se ignoran."""
    filas = [_fila(c) for c in casos if c.get("tipo") == TIPO]
    con_monto = [f for f in filas if f["monto"] is not None]
    total = round(sum(f["monto"] for f in con_monto), 2)
    faltan = {"sin_texto": [f["id"] for f in filas if not f["texto"].strip()],
              "sin_monto": [f["id"] for f in filas if f["monto"] is None],
              "sin_entidad": [f["id"] for f in filas if not f["entidad"]]}
    return {"n": len(filas), "entidades": len({f["entidad"] for f in filas if f["entidad"]}),
            "recibidos": len({f["recibido"] for f in filas if f["recibido"]}), "monto_total": total, "n_con_monto": len(con_monto),
            "listos": sum(1 for f in filas if f["texto"].strip() and f["entidad"]),
            "anios": sorted({f["anio"] for f in filas if f["anio"]}),
            "por_entidad": _por(filas, "entidad"), "por_estado": _por(filas, "estado", ESTADOS),
            "por_instrumento": _por(filas, "instrumento", INSTRUMENTOS), "por_pliego": _por(filas, "pliego"),
            "faltan": faltan, "filas": filas}


def ayuda_memoria(casos: list[dict], anio: int | str = "") -> dict:
    """LA AYUDA MEMORIA PARA ORALIZAR (pura): una fila por artículo, en el orden dado (el de la tabla), con lo que el
    diputado lee: el oficio de origen, la entidad que lo pide, el artículo (título; el texto, aparte), el monto en cifras y
    dicho corto, y el estado. Con el total y una frase de apertura para la intervención."""
    filas = [_fila(c) for c in casos if c.get("tipo") == TIPO]
    total = round(sum(f["monto"] or 0 for f in filas), 2)
    anio = anio or next((f["anio"] for f in filas if f["anio"]), "")
    entidades = sorted({f["entidad"] for f in filas if f["entidad"]})
    n = len(filas)
    apertura = (f"Señor presidente: {('traigo ' + str(n) + ' pedidos') if n != 1 else 'traigo un pedido'} de "
                f"{len(entidades) if len(entidades) != 1 else 'una'} {'entidades' if len(entidades) != 1 else 'entidad'} para el "
                f"Presupuesto {anio}" + (f", por un total de {soles_corto(total)}" if total else "") + ".") if n else ""
    return {"titulo": f"Ayuda memoria: articulado para el Presupuesto {anio}".strip(), "anio": str(anio), "apertura": apertura,
            "total": total, "total_texto": soles(total) if total else "", "total_corto": soles_corto(total) if total else "",
            "filas": [{"n": i, "id": f["id"], "oficio": f["oficio"] or f["recibido"], "recibido": f["recibido"], "entidad": f["entidad"],
                       "articulo": f["titulo"], "texto": f["texto"], "pliego": f["pliego"], "monto": f["monto"],
                       "monto_texto": soles(f["monto"]), "monto_corto": soles_corto(f["monto"]), "cui": f["cui"],
                       "sustento": f["sustento"], "estado": f["estado"], "estado_etiqueta": ESTADOS[f["estado"]]}
                      for i, f in enumerate(filas, 1)]}


def tabla_ayuda_memoria(am: dict) -> dict:
    """La ayuda memoria como la tabla del PDF de informes de Qillqa (`/api/consolidados/pdf`): cabecera y filas. (pura)"""
    filas = [[str(f["n"]), f["oficio"], f["entidad"], f["articulo"] + (f" (CUI {f['cui']})" if f["cui"] else ""), f["monto_texto"],
              f["estado_etiqueta"]] for f in am["filas"]]
    if am["filas"]:
        filas.append(["", "", "Total", "", am["total_texto"] or "sin monto", ""])
    return {"titulo": am["titulo"], "cabecera": ["N°", "Oficio", "Entidad que solicita", "Artículo propuesto", "Monto", "Estado"], "filas": filas}


# --- el oficio a la Comisión de Presupuesto -----------------------------------------------------------------------------

def _negrita(texto: str) -> dict:
    return {"type": "paragraph", "content": [{"type": "text", "text": texto, "marks": [{"type": "bold"}]}]}


def _numero_romano(n: int) -> str:
    return "X" * n if n <= 5 else f"X{n}"


def articulado(filas: list[dict], numerar: str = "x") -> list[str | dict]:
    """El ARTICULADO del oficio, uno tras otro (pura): el título en negrita «Artículo X. …» y su texto en párrafos (una línea
    en blanco separa párrafos). `numerar`: «x» (X, XX, XXX…, como lo pide el oficio modelo: la comisión numera) o «n»
    (1, 2, 3). Un artículo sin texto lleva su título y el aviso de completarlo: nunca se inventa la norma."""
    cuerpo: list[str | dict] = []
    for i, f in enumerate(filas, 1):
        etiqueta_n = _numero_romano(i) if numerar == "x" else str(i)
        titulo = (f.get("titulo") or "").strip().rstrip(".")
        cuerpo.append(_negrita(f"Artículo {etiqueta_n}. {titulo}." if titulo else f"Artículo {etiqueta_n}."))
        texto = (f.get("texto") or "").strip()
        if texto:
            cuerpo += [re.sub(r"\s*\n\s*", " ", p).strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]
        else:
            cuerpo.append(f"[Texto del artículo por completar: pedido de {f.get('entidad') or 'la entidad'}"
                          + (f", {f.get('oficio')}" if f.get("oficio") else "") + ".]")
    return cuerpo


def oficio(casos: list[dict], modelo: dict, valores: dict) -> dict:
    """El BORRADOR del oficio con el articulado (pura): {asunto, referencia, cuerpo, n, total}. `modelo`: el de
    punku/modelos_oficio.yml `presupuesto_articulado` (asunto, referencia, antes, despues); `valores`: lo que llenan sus
    llaves (apertura, cierre, anio, proyecto_ley…). Un párrafo con una llave sin valor no se escribe (nada se inventa)."""
    from punku import oficios_cui

    filas = [_fila(c) for c in casos if c.get("tipo") == TIPO]
    total = round(sum(f["monto"] or 0 for f in filas), 2)
    entidades = sorted({f["entidad"] for f in filas if f["entidad"]})
    v = {**{k: str(x) for k, x in valores.items() if x not in (None, "")}, "n": str(len(filas)),
         "n_entidades": str(len(entidades)), "entidades": ", ".join(entidades)}
    if total:
        v["total"], v["total_letras"] = soles(total), oficios_cui.monto_en_letras(total)
    referencias = sorted({f["oficio"] for f in filas if f["oficio"]})
    if referencias:
        v["referencias"] = "; ".join(referencias)

    def llenar(t: str) -> str | None:
        return oficios_cui.llenar(t, v)

    antes = [p for t in modelo.get("antes") or [] if (p := llenar(t))]
    despues = [p for t in modelo.get("despues") or [] if (p := llenar(t))]
    return {"asunto": llenar(modelo.get("asunto") or "") or "", "referencia": llenar(modelo.get("referencia") or "") or "",
            "cuerpo": [*antes, *articulado(filas, modelo.get("numerar") or "x"), *despues], "n": len(filas), "total": total}
