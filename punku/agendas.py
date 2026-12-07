"""punku/agendas.py — LAS AGENDAS DE PEDIDOS (2026-11-18; puro).

Edison (2026-11-18): «un consolidado de todos los tipos de pedido relacionados al presupuesto público 2027 de todos los
gremios u organizaciones que nos mandaron a Mesa de Partes, para luego contrastar con la oralización que están haciendo
los ministros y altos funcionarios de organismos autónomos, para saber si estas autoridades o instituciones están
considerando los pedidos de los ciudadanos… que la Mesa de Partes pueda identificar ello con etiquetas, de manera que más
adelante también nos pueda servir para otros casos similares».

Una AGENDA es un asunto público con su tiempo: el Presupuesto 2027 hoy; mañana el crédito suplementario o una reforma.
Se crea desde la pantalla (nombre, etiqueta, año, palabras y tipos de pedido) y la Mesa de Partes hace con ella cuatro
cosas, todas aquí y todas puras:

1. RECONOCER (`pertenece`): si un recibido le pide algo a la agenda: sus palabras y un verbo de pedir en el asunto, el
   resumen o lo que pide al despacho, y el año en el documento. Una respuesta a un pedido de la entidad no es un pedido.
2. CLASIFICAR (`clasificar`): de qué tipo es lo que pide (remuneraciones, nombramiento, deuda social…), por las señales
   de cada tipo; lo que no encaja queda «por revisar» y una persona lo corrige (la regla nunca pisa lo que ella decidió).
3. PRONUNCIAMIENTOS (`partir`, `leer_postura`): lo que dice una autoridad (una transcripción de la sesión, el documento
   que comparte), en trozos con su orador y su minuto, clasificados con los MISMOS tipos y con su postura (compromete,
   condiciona, descarta o solo menciona).
4. CONTRASTE (`contraste`): por pedido, si alguna autoridad lo nombró (por su entidad, su ley o su CUI) y con qué
   postura; por tipo, cuántos pedidos y cuántos pronunciamientos; y la matriz autoridad × tipo.

Lo prueba tests/test_agendas.py. La persistencia y la API, en punku/api_agendas.py.
"""
from __future__ import annotations

import re
import unicodedata

# --------------------------------------------------------------------------------------------------------------------
# Texto
# --------------------------------------------------------------------------------------------------------------------


def plano(texto: str) -> str:
    """Minúsculas, sin tildes ni signos, espacios simples: la forma en que se buscan las señales (pura)."""
    t = unicodedata.normalize("NFKD", str(texto or "").replace("º", "°")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def _patron(senal: str) -> re.Pattern | None:
    """La señal como palabra o frase completa; con «*» al final, también lo que empieza así («remunerac*»)."""
    prefijo = str(senal or "").strip().endswith("*")
    s = plano(str(senal or "").rstrip("*"))
    if not s:
        return None
    return re.compile(r"\b" + re.escape(s) + ("" if prefijo else r"\b"))


def _primera(senales, texto_plano: str) -> str:
    """La primera señal que aparece en el texto (ya plano), o ''."""
    for s in senales or ():
        p = _patron(s)
        if p and p.search(texto_plano):
            return str(s).rstrip("*")
    return ""


def _cuantas(senales, texto_plano: str) -> list[str]:
    return [str(s).rstrip("*") for s in senales or () if (p := _patron(s)) and p.search(texto_plano)]


# --------------------------------------------------------------------------------------------------------------------
# La agenda
# --------------------------------------------------------------------------------------------------------------------

# Los verbos con que se pide algo (una carta que solo informa no entra).
PIDE = ("solicit*", "pid*", "pedimos", "pedido*", "exig*", "incorpor*", "inclu*", "prioriz*", "financi*", "asign*", "oraliz*",
        "sustent*", "impuls*", "gestion*", "interced*", "intercesion", "intermedi*", "apoyo", "respaldo", "aprob*", "consider*",
        "garantiz*", "propuesta*", "propone*", "proponemos", "canaliz*", "articulacion", "modificacion", "reunion", "audiencia")

# Los tipos de pedido del Presupuesto (2026-11-18, leídos de los 65 pedidos de la Mesa de Partes): clave, nombre y señales.
# El orden es el de la pantalla; «otros» siempre va al final y lo pone la regla cuando ningún otro encaja.
OTROS = "otros"
TIPOS_PRESUPUESTO: tuple[dict, ...] = (
    {"clave": "remuneraciones", "nombre": "Remuneraciones, escalas y bonos",
     "senales": ["escala remunerativa", "escala salarial", "escalas remunerativas", "remunerac*", "bonificac*", "bono", "bonos",
                 "incremento salarial", "aumento salarial", "homologac*", "aguinaldo*", "compensacion por tiempo de servicios",
                 "cts", "grupo ocupacional", "cgo", "linea de carrera", "clc", "valorizacion", "incentivo*", "cafae", "salari*"]},
    {"clave": "nombramiento", "nombre": "Nombramiento y cambio de régimen laboral",
     "senales": ["nombramiento*", "nombrar", "cas", "728", "regimen laboral", "cambio de regimen", "pase al regimen", "pase del regimen",
                 "plazo indeterminado", "incorporacion progresiva", "plazas", "contratacion docente", "ascenso*", "carrera publica",
                 "estabilidad laboral", "reposicion", "regimen especial"]},
    {"clave": "deuda_social", "nombre": "Deuda social y sentencias judiciales",
     "senales": ["deuda social", "sentencia*", "mandato judicial", "mandatos judiciales", "judiciales firmes", "cosa juzgada",
                 "devengados", "intereses legales", "deudas pendientes", "pago de deuda*", "laudo*"]},
    {"clave": "institucional", "nombre": "Presupuesto de una institución o programa",
     "senales": ["presupuesto institucional", "pliego", "implementacion de la ley", "implementar la ley", "ministerio publico",
                 "poder judicial", "sector justicia", "programa presupuestal", "funcionamiento", "presupuesto suficiente",
                 "recursos para el", "partida presupuestal", "fortalecimiento institucional"]},
    {"clave": "inversion", "nombre": "Proyectos de inversión",
     "senales": ["proyecto de inversion", "proyectos de inversion", "inversion publica", "cui", "pi", "obra", "obras", "expediente tecnico",
                 "infraestructura", "saneamiento", "ioarr", "pistas y veredas", "carretera*", "puesto de salud", "agua potable",
                 "ejecucion del proyecto", "continuidad del proyecto", "continuidad de proyectos", "equipamiento"]},
    {"clave": "reglas", "nombre": "Reglas de gasto y texto de la ley",
     # «Disposición complementaria» y «articulado» son la FORMA del pedido (casi todos piden así), no su materia.
     "senales": ["texto sustitutorio", "modificacion del proyecto de ley", "modificacion del dictamen", "dictamen", "restriccion*",
                 "prohibicion*", "exoneracion*", "exonera", "excepcion presupuestaria", "excepcion"]},
    {"clave": "pensiones", "nombre": "Pensiones y jubilación",
     "senales": ["pension*", "jubilac*", "cesante*", "onp", "20530", "19990", "regimen previsional", "previsional"]},
    {"clave": "transferencias", "nombre": "Transferencias a gobiernos regionales y locales",
     "senales": ["transferencia financiera", "transferencias financieras", "transferencia de partidas", "foncomun", "canon",
                 "gobiernos locales", "a favor de los gobiernos"]},
)
TIPO_OTROS = {"clave": OTROS, "nombre": "Otros pedidos", "senales": []}

PALABRAS_PRESUPUESTO = ("presupuesto", "presupuestal*", "presupuestari*", "ley de presupuesto", "credito suplementario",
                        "partida presupuestal", "demanda adicional", "financiamiento", "financiar", "asignacion presupuestal",
                        "recursos", "espacio fiscal")


def presupuesto(anio: int | str, etiqueta: str = "") -> dict:
    """La agenda del Presupuesto de un año, con sus palabras y sus tipos de pedido (la que nace sola; pura)."""
    a = str(anio)
    return {"nombre": f"Presupuesto {a}", "etiqueta": etiqueta or f"Presupuesto {a}", "anio": a,
            "descripcion": f"Lo que piden gremios, organizaciones, entidades y ciudadanos para la Ley de Presupuesto del Sector Público {a}, "
                           "y lo que dicen de ello las autoridades.",
            "palabras": list(PALABRAS_PRESUPUESTO), "tipos": [dict(t, senales=list(t["senales"])) for t in TIPOS_PRESUPUESTO],
            # Lo que el prompt ya reconoce como pedido para la ley (punku/tipologia.yml) y el tiempo en que se pide: desde que el
            # Ejecutivo presenta el proyecto (agosto) hasta que la ley se publica (diciembre).
            "tipos_documentales": ["articulado_presupuestal"], "desde": f"{int(a) - 1}-08-01" if a.isdigit() else "",
            "hasta": f"{int(a) - 1}-12-31" if a.isdigit() else ""}


def _clave(texto: str) -> str:
    return plano(texto).replace(" ", "_")[:40]


def _lista_textos(v, n: int, largo: int) -> list[str]:
    if isinstance(v, str):
        v = re.split(r"[;\n]", v)
    salida: list[str] = []
    for x in v or []:
        s = re.sub(r"\s+", " ", str(x or "")).strip()[:largo]
        if s and s.lower() not in {y.lower() for y in salida}:
            salida.append(s)
    return salida[:n]


def validar(datos: dict) -> dict:
    """La agenda que manda la pantalla, limpia: nombre (obligatorio), etiqueta, año, descripción, palabras y tipos (cada uno
    con clave única, nombre y señales). «Otros» no se declara: siempre existe. Un error claro si falta lo esencial (pura)."""
    nombre = re.sub(r"\s+", " ", str((datos or {}).get("nombre") or "")).strip()[:60]
    if not nombre:
        raise ValueError("La agenda necesita un nombre.")
    anio = re.sub(r"\D", "", str(datos.get("anio") or ""))[:4]
    palabras = _lista_textos(datos.get("palabras"), 40, 80)
    if not palabras:
        raise ValueError("La agenda necesita al menos una palabra con que reconocer sus pedidos.")
    tipos, vistas = [], set()
    for t in (datos.get("tipos") or [])[:20]:
        if not isinstance(t, dict):
            continue
        tnombre = re.sub(r"\s+", " ", str(t.get("nombre") or "")).strip()[:80]
        clave = _clave(t.get("clave") or tnombre)
        if not tnombre or not clave or clave == OTROS or clave in vistas:
            continue
        vistas.add(clave)
        tipos.append({"clave": clave, "nombre": tnombre, "senales": _lista_textos(t.get("senales"), 40, 80)})
    fechas = {k: (str(datos.get(k) or "")[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(datos.get(k) or "")[:10]) else "")
              for k in ("desde", "hasta")}
    if fechas["desde"] and fechas["hasta"] and fechas["desde"] > fechas["hasta"]:
        raise ValueError("La fecha «desde» va antes que «hasta».")
    tipos_doc = [_clave(x) for x in _lista_textos(datos.get("tipos_documentales"), 10, 60)]
    return {"nombre": nombre, "etiqueta": re.sub(r"\s+", " ", str(datos.get("etiqueta") or nombre)).strip()[:60], "anio": anio,
            "descripcion": str(datos.get("descripcion") or "").strip()[:600], "palabras": palabras, "tipos": tipos,
            "tipos_documentales": [x for x in tipos_doc if x], **fechas}


def tipos_con_otros(agenda: dict) -> list[dict]:
    return [*(agenda.get("tipos") or []), TIPO_OTROS]


def nombres_de_tipos(agenda: dict) -> dict[str, str]:
    return {t["clave"]: t["nombre"] for t in tipos_con_otros(agenda)}


# --------------------------------------------------------------------------------------------------------------------
# 1. Reconocer
# --------------------------------------------------------------------------------------------------------------------


def _anio_en(anio: str, texto_plano: str) -> bool:
    return bool(anio) and bool(re.search(r"\b" + re.escape(anio) + r"\b", texto_plano))


_ES_RESPUESTA = re.compile(r"^(respuesta|remit[eo]|remision|atencion a|en atencion|absuelv|informe sobre|informacion sobre|se remite)\b")
_CITACION = re.compile(r"^(citacion|convocatoria|sesion(es)? del pleno|agenda del pleno)\b")


def en_ventana(agenda: dict, fecha: str) -> bool:
    """¿La fecha (de recepción) cae en el tiempo de la agenda? Sin fecha o sin ventana, sí (pura)."""
    f = str(fecha or "")[:10]
    return not f or ((not agenda.get("desde") or f >= agenda["desde"]) and (not agenda.get("hasta") or f <= agenda["hasta"]))


def pertenece(agenda: dict, asunto: str = "", resumen: str = "", pedidos=(), texto: str = "", es_respuesta: bool = False,
              con_etiqueta: bool = False, tipo_documental: str = "", fecha: str = "") -> dict | None:
    """¿ESTE RECIBIDO LE PIDE ALGO A LA AGENDA? → {confianza, motivo} o None (pura).

    - Alta: lleva la etiqueta de la agenda (la puso el prompt o una persona).
    - Fuera de la ventana de la agenda, o una respuesta a un pedido de la entidad («Remito información…»: un informe de
      ejecución nombra el presupuesto sin pedir nada) o una citación: no.
    - Media: su tipo documental es de la agenda (el prompt ya lo reconoció como pedido para la ley), o una palabra de la
      agenda Y un verbo de pedir en el asunto, el resumen o lo que pide (con una de las dos en el asunto), y el año (si la
      agenda tiene año) ahí o en las primeras páginas.
    - Baja: la palabra, el verbo y el año solo en las primeras páginas. NO entra sola: queda como posible y una persona la
      incluye o la descarta.
    """
    nombre = agenda.get("etiqueta") or agenda.get("nombre") or "la agenda"
    if con_etiqueta:
        return {"confianza": "alta", "motivo": f"lleva la etiqueta «{nombre}»"}
    asunto_p = plano(asunto)
    if es_respuesta or _ES_RESPUESTA.match(asunto_p) or _CITACION.match(asunto_p) or not en_ventana(agenda, fecha):
        return None
    pedidos_txt = " ".join(str(p) for p in (pedidos or []) if p)
    base = plano(" ".join(x for x in (asunto, resumen, pedidos_txt) if x))
    inicio = plano(str(texto or "")[:6000])
    anio = str(agenda.get("anio") or "")
    palabras = agenda.get("palabras") or ()
    if tipo_documental and tipo_documental in (agenda.get("tipos_documentales") or ()):
        return {"confianza": "media", "motivo": f"su tipo documental ({tipo_documental}) es de la agenda"}
    palabra, pide = _primera(palabras, base), _primera(PIDE, base)
    cabecera = asunto_p or plano(resumen)
    if palabra and pide and (_primera(palabras, cabecera) or _primera(PIDE, cabecera)):
        if not anio or _anio_en(anio, base) or _anio_en(anio, inicio):
            donde = "el asunto" if _anio_en(anio, base) or not anio else "el documento"
            return {"confianza": "media", "motivo": f"pide («{pide}») sobre «{palabra}»" + (f", {anio} en {donde}" if anio else "")}
        return None
    palabra_i, pide_i = _primera(palabras, inicio), _primera(PIDE, inicio)
    if palabra_i and pide_i and (not anio or _anio_en(anio, inicio)):
        return {"confianza": "baja", "motivo": f"solo en el documento: «{pide_i}» y «{palabra_i}»" + (f", {anio}" if anio else "")}
    return None


# --------------------------------------------------------------------------------------------------------------------
# 2. Clasificar
# --------------------------------------------------------------------------------------------------------------------


def clasificar(agenda: dict, asunto: str = "", resumen: str = "", pedidos=(), texto: str = "", maximo: int = 3) -> dict:
    """DE QUÉ TIPO ES LO QUE PIDE → {tipos: [clave…], motivo, por_revisar} (pura). Cada señal del asunto, el resumen o lo
    que pide vale 3; la de las primeras páginas, 1. Se quedan los tipos con más puntos (hasta `maximo`), en ese orden; sin
    ninguno, «otros» y por revisar."""
    pedidos_txt = " ".join(str(p) for p in (pedidos or []) if p)
    base = plano(" ".join(x for x in (asunto, resumen, pedidos_txt) if x))
    inicio = plano(str(texto or "")[:8000])
    puntos: list[tuple[int, int, str, list[str]]] = []
    for orden, t in enumerate(agenda.get("tipos") or []):
        en_base, en_texto = _cuantas(t.get("senales"), base), _cuantas(t.get("senales"), inicio)
        p = 3 * len(en_base) + len(en_texto)
        if p:
            puntos.append((p, -orden, t["clave"], en_base or en_texto))
    if not puntos:
        return {"tipos": [OTROS], "motivo": "ninguna señal de los tipos; por revisar", "por_revisar": True}
    puntos.sort(reverse=True)
    mejor = puntos[0][0]
    # Un tipo con muchos menos puntos que el primero es ruido (una «obra» de paso en un pedido de escala remunerativa).
    elegidos = [x for x in puntos if x[0] * 2 >= mejor][:maximo]
    motivo = "; ".join(f"{x[2]}: «{'», «'.join(x[3][:3])}»" for x in elegidos)
    return {"tipos": [x[2] for x in elegidos], "motivo": motivo, "por_revisar": mejor < 3}


# --------------------------------------------------------------------------------------------------------------------
# Quién pide
# --------------------------------------------------------------------------------------------------------------------

_CLASES_REMITENTE: tuple[tuple[str, str], ...] = (
    ("Sindicato o federación", r"\b(sindicato|sindical|federacion|confederacion|fentrasep|sutep|cgtp|fenutssa|central unica de trabajadores|trabajadores)\b"),
    ("Gremio, asociación o colegio", r"\b(asociacion|gremio|camara de comercio|colegio de|colegio regional|junta de usuarios|cooperativa|consejo nacional de decanos)\b"),
    ("Comunidad u organización de base", r"\b(comunidad campesina|comunidad nativa|centro poblado|junta vecinal|ronda campesina|frente de defensa|comite de|club de madres|vaso de leche|agentes municipales)\b"),
    ("Municipalidad", r"\b(municipalidad|alcalde|alcaldesa|alcaldia|concejo municipal)\b"),
    ("Gobierno regional", r"\b(gobierno regional|gerencia regional|gerente regional|gobernador regional|gobernadora regional|direccion regional)\b"),
    ("Universidad o instituto", r"\b(universidad|instituto|escuela superior|iestp|rector|rectora)\b"),
    ("Congreso", r"\b(congreso|congresista|diputad[oa]|senador[a]?|grupo parlamentario|bancada)\b"),
)
_POR_TIPO = {"entidad_publica": "Entidad del Estado", "organizacion": "Otra organización", "empresa": "Empresa",
             "particular": "Ciudadana o ciudadano", "congreso": "Congreso"}


def clase_remitente(remitente: str = "", institucion: str = "", cargo: str = "", tipo: str = "", membrete: str = "") -> str:
    """Qué clase de remitente pide (pura): sindicato o federación, gremio, municipalidad, gobierno regional… por su nombre,
    su institución y su cargo; si nada lo dice, por el membrete (el arranque del documento) y, al final, por el tipo de
    remitente de la Mesa de Partes."""
    for n, t in enumerate((plano(" ".join((remitente or "", institucion or "", cargo or ""))), plano(str(membrete or "")[:400]))):
        for nombre, patron in _CLASES_REMITENTE:
            # El membrete nombra al Congreso porque la carta va A él (el sello de recepción, el destinatario): no lo envía.
            if t and not (n and nombre == "Congreso") and re.search(patron, t):
                return nombre
    return _POR_TIPO.get(tipo or "", "Sin identificar")


# --------------------------------------------------------------------------------------------------------------------
# 3. Pronunciamientos: partir una transcripción o un documento
# --------------------------------------------------------------------------------------------------------------------

_TIEMPO = re.compile(r"(\d{1,2}:)?\d{1,2}:\d{2}([.,]\d{1,3})?\s*-->\s*(\d{1,2}:)?\d{1,2}:\d{2}([.,]\d{1,3})?")
_MARCA_TIEMPO = re.compile(r"^\s*[\[(]?((?:\d{1,2}:)?\d{1,2}:\d{2})[\])]?\s*[-–—]?\s*")
# «El señor MINISTRO DE ECONOMÍA Y FINANZAS (Fulano).— Texto», «Ministro de Economía: texto», «FULANO.- texto».
_ORADOR = re.compile(r"^\s*((?:(?:el|la)\s+(?:señor(?:a|ita)?|senor(?:a|ita)?)\s+)?[A-ZÁÉÍÓÚÑ][^\n:.—]{1,110}?(?:\([^)\n]{2,90}\))?)\s*(?:\.\s*[—–-]{1,2}|[—–]|:)\s+(.+)$")
_NO_ORADOR = {"asunto", "referencia", "ref", "fecha", "hora", "lugar", "nota", "sumilla", "presente", "atentamente", "tema",
              "agenda", "orden del dia", "objeto", "anexo", "anexos", "fuente", "titulo", "resumen", "conclusion", "conclusiones",
              "pregunta", "respuesta", "http", "https", "url", "base legal", "importante"}
_LARGO = 900


_CARGO_ORADOR = re.compile(r"\b(ministr|viceministr|president|jef[ea]\b|director|congresista|diputad|senador|senor|fiscal|defensor|"
                           r"contralor|superintendente|gerente|secretari|gobernador|alcalde|moderador|locutor|periodista|titular|"
                           r"vocero|vocera|representante|asesor|relator)")


def _es_orador(prefijo: str) -> bool:
    """¿Lo que va antes de «:» o «.—» es quien habla? Un cargo («Ministra de Salud»), un nombre propio («Raúl Pérez
    Reyes») o un rótulo en mayúsculas («EL PRESIDENTE»); nunca una frase («Lo que queremos decir es lo siguiente»)."""
    p = plano(prefijo)
    if not p or p in _NO_ORADOR or any(p.startswith(x + " ") for x in ("articulo", "inciso", "numeral", "item")):
        return False
    sin_paren = re.sub(r"\(.*?\)", "", prefijo)
    palabras = p.split()
    if not 1 <= len(palabras) <= 14 or re.search(r"\d", sin_paren):
        return False
    if _CARGO_ORADOR.search(p):
        return True
    letras = [c for c in sin_paren if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) / len(letras) >= 0.6:
        return True
    propias = [w for w in sin_paren.split() if w[:1].isalpha()]
    menores = {"de", "del", "la", "las", "los", "y", "e"}
    return 2 <= len(propias) <= 5 and all(w[:1].isupper() or w.lower() in menores for w in propias)


def _trozos(texto: str, largo: int = _LARGO) -> list[str]:
    """Un bloque largo, en trozos que terminan en punto (de unos `largo` caracteres)."""
    texto = re.sub(r"\s+", " ", texto).strip()
    if len(texto) <= largo:
        return [texto] if texto else []
    oraciones = re.split(r"(?<=[.!?…])\s+", texto)
    salida, actual = [], ""
    for o in oraciones:
        if actual and len(actual) + len(o) > largo:
            salida.append(actual.strip())
            actual = ""
        actual += " " + o
    if actual.strip():
        salida.append(actual.strip())
    return salida


def _subtitulos(texto: str) -> list[dict]:
    """Un SRT o un VTT: las líneas de cada señal de tiempo, unidas en trozos con el minuto de la primera."""
    salida, actual, minuto = [], "", ""
    lineas = texto.splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i].strip()
        m = _TIEMPO.search(linea)
        if m:
            inicio = linea.split("-->")[0].strip().replace(",", ".").split(".")[0]
            i += 1
            partes = []
            while i < len(lineas) and lineas[i].strip() and not _TIEMPO.search(lineas[i]):
                partes.append(re.sub(r"<[^>]+>", "", lineas[i]).strip())
                i += 1
            frase = " ".join(p for p in partes if p and not p.isdigit())
            if not actual:
                minuto = inicio
            actual = (actual + " " + frase).strip()
            if len(actual) >= _LARGO * 0.7 and re.search(r"[.!?…]$", actual) or len(actual) >= _LARGO * 1.4:
                salida.append({"orador": "", "minuto": minuto, "texto": actual})
                actual = ""
            continue
        i += 1
    if actual:
        salida.append({"orador": "", "minuto": minuto, "texto": actual})
    return salida


def partir(texto: str, orador_por_omision: str = "", minimo: int = 40) -> list[dict]:
    """UNA TRANSCRIPCIÓN O UN DOCUMENTO, EN PRONUNCIAMIENTOS (pura): → [{orador, minuto, texto}].

    - Subtítulos (SRT, VTT): por sus señales de tiempo, en trozos con el minuto de la primera.
    - Un acta o una transcripción con oradores («El señor MINISTRO DE ECONOMÍA.— …», «Ministra de Salud: …»): un trozo
      por intervención (y los largos, partidos en oraciones), cada uno con su orador.
    - Texto de corrido (Whisper, un documento): por párrafos y, los largos, por oraciones; el orador es el que se dio.
    Una marca de tiempo al empezar la línea («[01:23:45]», «12:05 -») se guarda como minuto. Lo muy breve se descarta.
    """
    texto = str(texto or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    if not texto.strip():
        return []
    if len(_TIEMPO.findall(texto)) >= 3:
        trozos = _subtitulos(texto)
        return [dict(t, orador=orador_por_omision) for t in trozos if len(t["texto"]) >= minimo]
    intervenciones: list[dict] = []
    actual = {"orador": orador_por_omision, "minuto": "", "lineas": []}

    def cerrar():
        cuerpo = " ".join(actual["lineas"]).strip()
        if cuerpo:
            intervenciones.append({"orador": actual["orador"], "minuto": actual["minuto"], "texto": cuerpo, "parrafo": actual.get("parrafo", False)})

    for linea in texto.split("\n"):
        crudo = linea.strip()
        if not crudo:
            # Un párrafo es un pronunciamiento: en un acta, el mismo orador sigue en el párrafo siguiente.
            if actual["lineas"]:
                cerrar()
                actual = {"orador": actual["orador"], "minuto": "", "lineas": []}
            continue
        minuto = ""
        mt = _MARCA_TIEMPO.match(crudo)
        if mt and len(crudo) > len(mt.group(0)):
            minuto, crudo = mt.group(1), crudo[mt.end():].strip()
        mo = _ORADOR.match(crudo)
        if mo and _es_orador(mo.group(1)):
            cerrar()
            actual = {"orador": re.sub(r"\s+", " ", mo.group(1)).strip(), "minuto": minuto, "lineas": [mo.group(2).strip()]}
            continue
        if minuto and not actual["lineas"]:
            actual["minuto"] = minuto
        actual["lineas"].append(crudo)
    cerrar()
    salida = []
    for i in intervenciones:
        for n, trozo in enumerate(_trozos(i["texto"])):
            if len(trozo) >= minimo:
                salida.append({"orador": i["orador"], "minuto": i["minuto"] if n == 0 else "", "texto": trozo})
    return salida


# La postura: primero lo que descarta (contiene frases de compromiso negadas), luego lo que compromete.
_DESCARTA = ("no es posible", "no se puede", "no podemos", "no hay espacio fiscal", "no existe espacio fiscal", "sin espacio fiscal",
             "no contamos con", "no esta considerado", "no estan considerados", "no se ha considerado", "no hemos considerado",
             "no se considera", "no se contempla", "no tenemos recursos", "no hay recursos", "no hay presupuesto", "inviable",
             "no procede", "no seria responsable", "no corresponde", "no es viable", "no se ha previsto", "no se incluye",
             "no se ha incluido", "no vamos a")
_COMPROMETE = ("hemos considerado", "se ha considerado", "esta considerado", "estan considerados", "esta considerada", "estan consideradas",
               "se considera", "se incluye", "se incluyen", "hemos incluido", "se ha incluido", "se incorpora", "se incorporan",
               "hemos incorporado", "se ha incorporado", "se asigna", "se asignan", "se ha asignado", "hemos asignado", "vamos a asignar",
               "se financiara", "se financia", "vamos a financiar", "garantizamos", "garantiza", "se destina", "se destinan", "se contempla",
               "contempla", "esta previsto", "se ha previsto", "hemos previsto", "estamos considerando", "se considerara", "vamos a incluir",
               "vamos a incorporar", "nos comprometemos", "me comprometo", "compromiso", "estamos atendiendo", "se atendera", "se ha atendido")
_CONDICIONA = ("siempre que", "siempre y cuando", "sujeto a", "sujeta a", "en la medida", "progresivamente", "de manera progresiva",
               "en el marco de la disponibilidad", "disponibilidad presupuestal", "espacio fiscal", "regla fiscal", "en los proximos anos",
               "evaluaremos", "estamos evaluando", "se evaluara", "vamos a evaluar", "mesa tecnica", "mesa de trabajo")
POSTURAS = {"compromete": "Se compromete o lo incluye", "condiciona": "Lo condiciona o lo evalúa",
            "descarta": "Lo descarta", "menciona": "Solo lo menciona"}


def leer_postura(texto: str) -> dict:
    """LA POSTURA de un pronunciamiento → {postura, evidencia} (pura): descarta (lo niega), compromete (lo incluye, lo
    asigna, lo financia), condiciona (sujeto a disponibilidad, lo evalúa, progresivamente) o solo lo menciona. Con
    compromiso y condición a la vez, condiciona."""
    t = plano(texto)
    negadas = _cuantas(_DESCARTA, t)
    limpio = t
    for n in negadas:
        limpio = limpio.replace(plano(n), " ")
    comprometidas, condiciones = _cuantas(_COMPROMETE, limpio), _cuantas(_CONDICIONA, limpio)
    if negadas and not comprometidas:
        return {"postura": "descarta", "evidencia": f"«{negadas[0]}»"}
    if comprometidas and (condiciones or negadas):
        return {"postura": "condiciona", "evidencia": f"«{comprometidas[0]}», «{(condiciones or negadas)[0]}»"}
    if comprometidas:
        return {"postura": "compromete", "evidencia": f"«{comprometidas[0]}»"}
    if condiciones:
        return {"postura": "condiciona", "evidencia": f"«{condiciones[0]}»"}
    return {"postura": "menciona", "evidencia": ""}


_MONTO = re.compile(r"(?:s/\.?|soles|s\s/)\s*([\d][\d\s.,]*\d|\d)(?:\s*(millones|millon|mil millones|mil))?", re.I)


def montos(texto: str) -> list[float]:
    """Los montos en soles que dice un pronunciamiento («S/ 1 200 millones», «S/ 350 000») (pura)."""
    salida = []
    for m in _MONTO.finditer(str(texto or "")):
        num = re.sub(r"\s", "", m.group(1))
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+([.,]\d{1,2})?", num) or re.fullmatch(r"\d+([.,]\d{1,2})?", num):
            entero = re.sub(r"[.,](?=\d{3}(\D|$))", "", num).replace(",", ".")
            try:
                v = float(entero)
            except ValueError:
                continue
            unidad = (m.group(2) or "").lower()
            v *= 1e9 if unidad == "mil millones" else 1e6 if unidad.startswith("millon") else 1e3 if unidad == "mil" else 1
            salida.append(v)
    return salida


# Los cargos de quien habla: para ordenar la matriz y filtrar «ministros y altos funcionarios de organismos autónomos».
TIPOS_AUTORIDAD = {"ministro": "Ministra o ministro", "viceministro": "Viceministra o viceministro",
                   "organismo_autonomo": "Titular de un organismo autónomo", "funcionario": "Alta funcionaria o alto funcionario",
                   "congreso": "Congreso (comisión o congresista)", "otro": "Otra autoridad"}
_AUTONOMOS = r"(reniec|onpe|jne|jurado nacional|defensoria|contraloria|bcr|banco central|sbs|superintendencia de banca|tribunal constitucional|" \
             r"junta nacional de justicia|jnj|ministerio publico|fiscal de la nacion|fiscalia|poder judicial|corte suprema|registro nacional)"


def tipo_autoridad(cargo: str = "", entidad: str = "") -> str:
    """Ministra, viceministro, titular de un organismo autónomo… por el cargo y la entidad (pura)."""
    t = plano(f"{cargo} {entidad}")
    if re.search(r"\bvice ?ministr", t):
        return "viceministro"
    if re.search(r"\b(ministr[oa]|premier|presidente del consejo de ministros|presidenta del consejo de ministros)\b", t):
        return "ministro"
    if re.search(_AUTONOMOS, t):
        return "organismo_autonomo"
    if re.search(r"\b(congresista|diputad[oa]|senador[a]?|comision|presidente de la comision|presidenta de la comision)\b", t):
        return "congreso"
    if re.search(r"\b(jef[ea]|director[a]?|president[ea]|gerente|secretari[oa] general|superintendente|titular)\b", t):
        return "funcionario"
    return "otro"


_MENORES = {"de", "del", "la", "las", "los", "y", "e", "el", "en", "para", "a"}
# Las siglas que se quedan en mayúsculas al pasar un rótulo de acta a tipo oración (las demás palabras, no).
SIGLAS_ORADOR = {"reniec", "onpe", "jne", "mef", "bcr", "bcrp", "sbs", "sunat", "sunafil", "servir", "jnj", "pcm", "minsa", "minedu",
                 "mtc", "mtpe", "midis", "minem", "minam", "produce", "ceplan", "indecopi", "inei", "essalud", "sis", "ugel", "ue"}


def nombre_orador(orador: str) -> str:
    """«El señor MINISTRO DE ECONOMÍA Y FINANZAS (Fulano de Tal)» → «Ministro de Economía y Finanzas (Fulano de Tal)»: sin
    el tratamiento del acta y, si viene en mayúsculas, en tipo oración con sus siglas (pura)."""
    t = re.sub(r"^\s*(?:el|la)\s+(?:señor(?:a|ita)?|senor(?:a|ita)?)\s+", "", str(orador or "").strip(), flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" .—–-")
    paren = re.search(r"\(.*?\)", t)
    fuera = re.sub(r"\s*\(.*?\)", "", t).strip()
    letras = [c for c in fuera if c.isalpha()]
    if not letras or sum(c.isupper() for c in letras) / len(letras) < 0.8:
        return t

    def palabra(m: re.Match) -> str:
        w = m.group(0).lower()
        if plano(w) in SIGLAS_ORADOR:
            return m.group(0).upper()
        return w if w in _MENORES and m.start() > 0 else w.capitalize()

    return re.sub(r"[^\W\d_]+", palabra, fuera) + (f" {paren.group(0)}" if paren else "")


def pronunciamientos(agenda: dict, trozos: list[dict], autoridad: str = "", cargo: str = "", entidad: str = "",
                     solo_de_la_agenda: bool = True) -> list[dict]:
    """Los trozos de una carga, LEÍDOS (pura): cada uno con sus tipos (las mismas señales de los pedidos), su postura, sus
    montos y quién lo dijo (el orador del trozo o la autoridad de la carga). Con `solo_de_la_agenda`, se quedan los que
    tocan algún tipo o alguna palabra de la agenda: lo demás de la sesión (saludos, otros temas) no es un pronunciamiento."""
    salida = []
    palabras = agenda.get("palabras") or ()
    for n, t in enumerate(trozos):
        txt = t.get("texto") or ""
        cl = clasificar(agenda, asunto=txt)
        de_la_agenda = cl["tipos"] != [OTROS] or bool(_primera(palabras, plano(txt)))
        if solo_de_la_agenda and not de_la_agenda:
            continue
        p = leer_postura(txt)
        orador = nombre_orador(t.get("orador") or "")
        # Un orador que es un cargo («Ministro de Economía y Finanzas») es también su cargo.
        propio = cargo if not orador or orador == autoridad else (orador if _CARGO_ORADOR.search(plano(orador)) else "")
        salida.append({"orden": n + 1, "orador": orador or autoridad, "cargo": propio,
                       "entidad": entidad if not orador or orador == autoridad else "", "minuto": t.get("minuto") or "", "texto": txt,
                       "tipos": cl["tipos"], "motivo": cl["motivo"], "postura": p["postura"], "evidencia": p["evidencia"],
                       "montos": montos(txt)})
    return salida


# --------------------------------------------------------------------------------------------------------------------
# 4. Contraste
# --------------------------------------------------------------------------------------------------------------------

# Lo que no distingue un pedido de otro (muchos piden por el CAS o por el 728): sirve al tema, no al pedido.
_GENERICAS = {"cas", "cts", "728", "276", "1057", "pl", "cd", "ley", "dl", "pi", "cui", "ugel", "ue", "pia", "pim", "mef", "peru", "sr",
              "sra", "dr", "dra", "ing", "lic", "prof", "adm", "tna", "oficio", "n", "nro", "cgo", "clc", "dleg", "rd", "rm", "ds", "ii", "iii", "iv"}
_SIGLA = re.compile(r"\b([A-ZÁÉÍÓÚÑ]{3,10})\b")
_LEY = re.compile(r"\bley\s*(?:n[°ºo.]*\s*)?(\d{5})\b", re.I)
_CUI = re.compile(r"\b(\d{7})\b")
_PL = re.compile(r"\b(\d{3,5})\s*/?\s*-?\s*20\d{2}\s*-?\s*20\d{2}\b")


def claves_de(*textos: str) -> list[str]:
    """LO QUE DISTINGUE UN PEDIDO, para buscarlo en lo que dice una autoridad (pura): las siglas de su entidad (RENIEC,
    ONPE, FENTRASEP), las leyes que cita («ley 32504»), sus CUI y sus proyectos de ley. Sin las genéricas."""
    vistas: list[str] = []

    def poner(c: str):
        c = plano(c)
        if c and c not in _GENERICAS and c not in vistas:
            vistas.append(c)

    for texto in textos:
        t = str(texto or "")
        for m in _SIGLA.finditer(t):
            s = m.group(1)
            if s == s.upper() and not (len(s) > 6 and plano(s) in _palabras_comunes()):
                poner(s)
        for m in _LEY.finditer(t):
            poner(f"ley {m.group(1)}")
        for m in _CUI.finditer(t):
            poner(m.group(1))
        for m in _PL.finditer(t):
            poner(m.group(1))
    return vistas[:20]


def _palabras_comunes() -> set[str]:
    # Una palabra en mayúsculas que es una palabra («EXIGENCIA», «SOLICITUD», «REUNIÓN») no es una sigla.
    return {"exigencia", "solicitud", "solicitamos", "reunion", "respaldo", "institucional", "presupuesto", "articulado", "articulos",
            "urgente", "considere", "aprobar", "partida", "presupuestal", "proposicion", "legislativa", "importante", "atencion",
            "propuesta", "nacional", "regional", "publico", "sector", "disposicion", "complementaria", "final", "gobierno",
            "trabajadores", "federacion", "sindicato", "ministerio", "comision", "congreso", "republica", "diputado", "diputados"}


def _nombra(claves: list[str], texto_plano: str) -> list[str]:
    return [c for c in claves if re.search(r"\b" + re.escape(c) + r"\b", texto_plano)]


_ORDEN_POSTURA = {"compromete": 0, "condiciona": 1, "descarta": 2, "menciona": 3}
ESTADOS_CONTRASTE = {"considerado": "Una autoridad lo incluye o se compromete", "condicionado": "Una autoridad lo condiciona o lo evalúa",
                     "descartado": "Una autoridad lo descarta", "mencionado": "Una autoridad lo nombra sin comprometerse",
                     "solo_tema": "Se habló de su tema, no de su pedido", "sin_pronunciamiento": "Ninguna autoridad habló de ello"}
_ESTADO_DE = {"compromete": "considerado", "condiciona": "condicionado", "descarta": "descartado", "menciona": "mencionado"}


def contraste(agenda: dict, pedidos: list[dict], pronuncias: list[dict]) -> dict:
    """EL CONTRASTE (pura). `pedidos`: [{id, tipos, claves, …}]; `pronuncias`: [{id, autoridad, tipo_autoridad, tipos,
    postura, texto, …}]. → {pedidos: [{id, estado, directos, por_tema, cita}], por_tipo, por_estado, matriz, autoridades}.

    Un pronunciamiento NOMBRA a un pedido si dice alguna de sus claves (su entidad, su ley, su CUI): es lo directo, y la
    mejor postura de lo directo da el estado del pedido. Si solo comparte el tipo, se habló de su tema."""
    nombres = nombres_de_tipos(agenda)
    planos = {p["id"]: plano(p.get("texto") or "") for p in pronuncias}
    salida_pedidos = []
    for pe in pedidos:
        directos, por_tema = [], []
        tipos_pe = set(pe.get("tipos") or [])
        for pr in pronuncias:
            nombradas = _nombra(pe.get("claves") or [], planos[pr["id"]])
            if nombradas:
                directos.append((pr, nombradas))
            elif tipos_pe & set(pr.get("tipos") or []) - {OTROS}:
                por_tema.append(pr)
        directos.sort(key=lambda x: (_ORDEN_POSTURA.get(x[0].get("postura"), 9), str(x[0].get("fecha") or "")))
        if directos:
            mejor, claves = directos[0]
            estado = _ESTADO_DE.get(mejor.get("postura"), "mencionado")
            cita = {"pronunciamiento": mejor["id"], "autoridad": mejor.get("autoridad") or "", "cargo": mejor.get("cargo") or "",
                    "postura": mejor.get("postura"), "texto": (mejor.get("texto") or "")[:600], "claves": claves,
                    "fecha": mejor.get("fecha") or "", "minuto": mejor.get("minuto") or ""}
        else:
            estado, cita = ("solo_tema" if por_tema else "sin_pronunciamiento"), None
        # Lo que se dijo de su tema (sin nombrar su pedido): la mejor postura, para leer «se habló de su tema: lo incluye en general».
        tema = sorted(por_tema, key=lambda x: _ORDEN_POSTURA.get(x.get("postura"), 9))
        salida_pedidos.append({"id": pe["id"], "estado": estado, "estado_etiqueta": ESTADOS_CONTRASTE[estado],
                               "directos": [d[0]["id"] for d in directos], "por_tema": [p["id"] for p in por_tema], "cita": cita,
                               "tema_postura": tema[0].get("postura") if tema else "",
                               "tema_autoridad": (tema[0].get("autoridad") or "") if tema else ""})
    estado_de = {p["id"]: p["estado"] for p in salida_pedidos}
    por_tipo = []
    for t in tipos_con_otros(agenda):
        clave = t["clave"]
        de_tipo = [p for p in pedidos if clave in (p.get("tipos") or [])]
        prs = [p for p in pronuncias if clave in (p.get("tipos") or [])]
        if not de_tipo and not prs:
            continue
        posturas = {k: sum(1 for p in prs if p.get("postura") == k) for k in POSTURAS}
        estados = {k: sum(1 for p in de_tipo if estado_de.get(p["id"]) == k) for k in ESTADOS_CONTRASTE}
        por_tipo.append({"clave": clave, "nombre": nombres.get(clave, clave), "pedidos": len(de_tipo), "pronunciamientos": len(prs),
                         "posturas": posturas, "estados": estados,
                         "atendidos": estados["considerado"] + estados["condicionado"],
                         "lectura": _lectura(len(de_tipo), len(prs), estados, posturas)})
    autoridades: dict[str, dict] = {}
    for p in pronuncias:
        a = (p.get("autoridad") or "Sin autoridad").strip()
        fila = autoridades.setdefault(a, {"autoridad": a, "cargo": p.get("cargo") or "", "tipo_autoridad": p.get("tipo_autoridad") or "otro",
                                          "n": 0, "tipos": {}})
        fila["n"] += 1
        for clave in p.get("tipos") or []:
            celda = fila["tipos"].setdefault(clave, {k: 0 for k in POSTURAS})
            celda[p.get("postura") or "menciona"] += 1
    orden_autoridad = list(TIPOS_AUTORIDAD)
    matriz = sorted(autoridades.values(), key=lambda f: (orden_autoridad.index(f["tipo_autoridad"]) if f["tipo_autoridad"] in orden_autoridad else 9, -f["n"]))
    for fila in matriz:
        fila["dominante"] = {k: max(v, key=lambda x: (v[x], -_ORDEN_POSTURA[x])) for k, v in fila["tipos"].items()}
    por_estado = [{"estado": k, "etiqueta": v, "n": sum(1 for p in salida_pedidos if p["estado"] == k)} for k, v in ESTADOS_CONTRASTE.items()]
    return {"pedidos": salida_pedidos, "por_tipo": por_tipo, "por_estado": por_estado, "matriz": matriz,
            "n_pedidos": len(pedidos), "n_pronunciamientos": len(pronuncias),
            "atendidos": sum(1 for p in salida_pedidos if p["estado"] in ("considerado", "condicionado"))}


def _lectura(n_pedidos: int, n_pron: int, estados: dict, posturas: dict) -> str:
    """Una línea que dice cómo está el tipo («12 pedidos; 3 los incluye una autoridad, 2 los descarta; 5 sin pronunciamiento»)."""
    if not n_pedidos:
        return f"Sin pedidos; {n_pron} pronunciamiento{'s' if n_pron != 1 else ''} de las autoridades."
    partes = [f"{n_pedidos} pedido{'s' if n_pedidos != 1 else ''}"]
    for clave, texto in (("considerado", "incluidos o con compromiso"), ("condicionado", "condicionados"), ("descartado", "descartados"),
                         ("mencionado", "solo mencionados"), ("solo_tema", "con su tema tratado"), ("sin_pronunciamiento", "sin pronunciamiento")):
        if estados.get(clave):
            partes.append(f"{estados[clave]} {texto}")
    if not n_pron:
        partes.append("ninguna autoridad habló del tema")
    else:
        dichas = [f"{posturas[k]} {t}" for k, t in (("compromete", "con compromiso"), ("condiciona", "condicionan"), ("descarta", "descartan"),
                                                     ("menciona", "solo mencionan")) if posturas.get(k)]
        partes.append(f"de las autoridades, {', '.join(dichas)}")
    return "; ".join(partes) + "."
