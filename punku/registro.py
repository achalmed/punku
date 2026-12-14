"""EL REGISTRO REVISADO ANTES DE REGISTRAR (2026-11-14, Edison; Qillqa docs/plataforma/propuesta-registro-recibidos.md).

Lo que el bloque `documento-recibido` 14 trae para el registro y la persona confirma antes de registrar, todo PURO (lo prueba
tests/test_registro.py):

- `del_pegado(val)`: lo que va a `ficha_extra` (la evidencia del canal, la finalidad de lo que se nos remite, la naturaleza,
  el tipo de respuesta y la delegación);
- `ingreso(val, campos)`: el canal y el destino que se proponen, con su evidencia y si hay que confirmarlos;
- `dirigido_de(dirigido, total)`: la distribución masiva por el número de destinatarios, aunque el prompt no lo diga;
- `aviso_valido(extra)`: lo que la persona ajustó del aviso (naturaleza, prioridad, acción, texto), sin valores ajenos;
- `codigos_repetidos(documentos)`: dos documentos del mismo envío con el mismo código (REC-2026-00203);
- `remitente_en_texto(nombre, texto)`: ¿el remitente se lee en el documento? (2026-11-15: el Oficio N° 1153-2026-D-FCSYH
  salió con el nombre de quien mandó el correo, no de quien firma);
- `delegacion(extra, remitente, cargo)`: «Respondió X a lo que dirigimos a: Y», para «Relaciones» y el aviso.
"""
from __future__ import annotations

import re
from pathlib import Path

from punku import entradas as svc

# Lo que viaja tal cual a `ficha_extra` (con su vocabulario cuando lo tiene).
_VOCABULARIOS = {"naturaleza": svc.NATURALEZAS, "respuesta_tipo": svc.RESPUESTA_TIPOS, "dirigido_finalidad": svc.FINALIDADES,
                 "via_confianza": ("alta", "media", "baja")}
# `enviado_por` (esquema 15, 2026-11-15): quien envió el correo o el mensaje, que no es quien firma.
_TEXTOS = {"via_evidencia": 400, "responde_a_dirigido_a": 300, "anexo_de": 300, "enviado_por": 300}


def del_pegado(val: dict) -> dict:
    """Lo del bloque que va a `ficha_extra` (2026-11-14), sin lo vacío ni lo que no es del vocabulario."""
    salida: dict = {}
    for k, valores in _VOCABULARIOS.items():
        v = str(val.get(k) or "").strip()
        if v in valores:
            salida[k] = v
    for k, largo in _TEXTOS.items():
        v = " ".join(str(val.get(k) or "").split())
        if v:
            salida[k] = v[:largo]
    if isinstance(val.get("responde_por_delegacion"), bool):
        salida["responde_por_delegacion"] = val["responde_por_delegacion"]
    return salida


def dirigido_de(dirigido: str, total) -> str:
    """El destino con la regla de la distribución masiva: 80 destinatarios o más es `masivo` aunque el prompt dijera otra
    cosa que no sea `despacho` explícito con pocos; sin dato, '' (puro)."""
    d = dirigido if dirigido in svc.DIRIGIDOS else ""
    try:
        n = int(total) if total not in (None, "") else 0
    except (TypeError, ValueError):
        n = 0
    if n >= svc.MASIVO_DESDE and d in ("", "despacho", "copia"):
        return "masivo"
    return d


def ingreso(val: dict, campos: dict) -> dict:
    """Lo que la ventana muestra para confirmar el canal y el destino: {via, via_etiqueta, via_evidencia, via_confianza,
    dirigido, dirigido_etiqueta, finalidad, destinatarios_total, confirmar}. `confirmar` si el prompt propuso algo (la
    persona lo confirma siempre) (puro)."""
    via = str(campos.get("via") or "")
    dirigido = str(campos.get("dirigido") or "")
    total = campos.get("destinatarios_total")
    return {
        "enviado_por": " ".join(str(val.get("enviado_por") or "").split())[:300],
        "via": via, "via_etiqueta": svc.ETIQUETA_VIA.get(via, ""), "via_evidencia": " ".join(str(val.get("via_evidencia") or "").split())[:400],
        "via_confianza": str(val.get("via_confianza") or "") if val.get("via_confianza") in ("alta", "media", "baja") else "",
        "dirigido": dirigido, "dirigido_etiqueta": svc.ETIQUETA_DIRIGIDO.get(dirigido, ""),
        "finalidad": str(val.get("dirigido_finalidad") or "") if val.get("dirigido_finalidad") in svc.FINALIDADES else "",
        "destinatarios_total": total if isinstance(total, int) else None,
        "confirmar": bool(via or dirigido),
    }


def aviso_valido(extra: dict) -> dict:
    """Lo que la persona ajustó del aviso, validado: una naturaleza, una prioridad o un tipo de respuesta que no existe se
    cae; la acción y el texto, recortados (puro). No toca lo demás de la ficha."""
    salida = dict(extra or {})
    for k, valores in (("naturaleza", svc.NATURALEZAS), ("aviso_prioridad", svc.PRIORIDADES_AVISO),
                       ("respuesta_tipo", svc.RESPUESTA_TIPOS), ("dirigido_finalidad", svc.FINALIDADES)):
        if k in salida and salida[k] not in valores:
            salida.pop(k)
    for k, largo in (("aviso_accion", 300), ("aviso_texto", 4000)):
        if k in salida:
            v = str(salida[k] or "").strip()
            if v:
                salida[k] = v[:largo]
            else:
                salida.pop(k)
    return salida


def _plano(texto: str) -> str:
    return svc.normalizar(texto)


def codigos_repetidos(documentos: list[str]) -> list[str]:
    """Los códigos que se repiten entre los documentos de un mismo envío (2026-11-14, REC-2026-00203: cinco informes salieron
    con «Informe N° 001-2026-PARA»): cada uno, una vez, como lo trajo el primero. Solo los que traen cifras (puro)."""
    vistos: dict[str, str] = {}
    repetidos: list[str] = []
    for d in documentos:
        clave = _plano(d)
        if not re.search(r"\d", clave):
            continue
        if clave in vistos and vistos[clave] not in repetidos:
            repetidos.append(vistos[clave])
        vistos.setdefault(clave, d)
    return repetidos


# LA RESPUESTA QUE CONCEDE UNA REUNIÓN (2026-12-11, Edison, por el oficio de una UGEL que concedía la reunión que el
# despacho pidió y salió como «solicitud de reunión, por confirmar»: «no es solicitud, es reunión confirmada a nuestro
# documento»). El recibido que CONTESTA un oficio nuestro y trae una actividad no pide nada: contesta. A la Agenda le va
# dicho a qué documento nuestro responde (`responde_a`, con el vínculo seguro) y si lo concede (`confirma`), para que
# reconozca la actividad que ese oficio dejó por confirmar y la confirme, en vez de proponer otra.
RESPUESTAS_QUE_CONCEDEN = ("autoriza", "confirma")
# Sin tipo de respuesta (o con uno que no dice ni sí ni no), concede si nuestro documento pedía la reunión.
RESPUESTAS_NEUTRAS = ("", "informa", "atiende", "otro")
_PEDIA_REUNION = re.compile(
    r"\b(?:solicit\w*|pid\w*|pedimos|requier\w*)\b[^.;]{0,80}"
    r"\b(?:reunion|audiencia|cita de trabajo|entrevista|mesa de trabajo|mesa tecnica|visita)\b")


def actividad_de_respuesta(agenda: dict, val: dict, doc: dict | None) -> dict:
    """El bloque `agenda` del recibido tal como va a la Agenda («agenda.v1».cambio_propuesto): si contesta con seguridad un
    documento nuestro (`doc`: {id, numero, asunto}), con `responde_a` («doc:N»), `documento` (el recibido, para la nota) y
    `confirma` cuando la respuesta concede lo pedido (autoriza o confirma; o no dice su tipo y nuestro documento pedía
    la reunión). Lo que niega, deriva, pide más plazo o solo acusa recibo no confirma nada. Sin `doc`, el bloque igual.
    Pura."""
    act = dict(agenda or {})
    if not act or not (doc or {}).get("id"):
        return act
    act["responde_a"] = f"doc:{int(doc['id'])}"
    if val.get("documento") and not act.get("documento"):
        act["documento"] = " ".join(str(val["documento"]).split())[:200]
    tipo = svc.normalizar(str(val.get("respuesta_tipo") or "")).replace(" ", "_")
    pedia = bool(_PEDIA_REUNION.search(svc.normalizar(str(doc.get("asunto") or ""))))
    act["confirma"] = tipo in RESPUESTAS_QUE_CONCEDEN or (tipo in RESPUESTAS_NEUTRAS and pedia)
    return act


def delegacion(extra: dict, remitente: str, cargo: str = "") -> str:
    """«Respondió Ana Quispe, Decana de la Facultad…, a lo que dirigimos al Rector de la Universidad…» si la respuesta es por
    delegación (lo dice el prompt o lo dirigido no es quien firma); '' si no hay nada que decir (puro)."""
    dirigido_a = " ".join(str((extra or {}).get("responde_a_dirigido_a") or "").split())
    if not dirigido_a:
        return ""
    quien = ", ".join(x for x in (" ".join((remitente or "").split()), " ".join((cargo or "").split())) if x)
    delegada = (extra or {}).get("responde_por_delegacion")
    if delegada is None and quien:
        a, b = _plano(dirigido_a), _plano(quien)
        delegada = not (a and b and (a in b or b in a))
    if not delegada:
        return ""
    # Con dos puntos: «dirigimos a: Rector…» se lee bien sin adivinar el artículo ni el género del cargo.
    return f"Respondió {quien or 'otra persona'} a lo que dirigimos a: {dirigido_a}"


# Los tratamientos que no identifican a nadie al buscar un nombre en el texto.
_TRATAMIENTOS = {"dr", "dra", "lic", "ing", "mg", "mag", "msc", "phd", "abog", "abg", "sr", "sra", "srta", "prof", "arq", "cpc",
                 "econ", "don", "dona", "del", "los", "las"}


def remitente_en_texto(nombre: str, texto: str) -> bool | None:
    """¿El nombre del remitente se lee en el texto del documento? Basta la mitad de sus palabras (al menos dos) sin
    tratamientos («Dra.», «Lic.»), sin tildes ni mayúsculas. None si no hay con qué comprobarlo (un escaneo sin texto, un
    nombre vacío) (puro)."""
    t = f" {_plano(texto)} "
    palabras = [x for x in _plano(nombre).split() if x not in _TRATAMIENTOS and len(x) >= 3]
    if len(t.strip()) < 40 or not palabras:
        return None
    halladas = sum(1 for x in palabras if f" {x} " in t)
    return halladas >= min(2, len(palabras)) and halladas * 2 >= len(palabras)


# Quien firma, leído del final del texto (2026-11-15): el nombre con tratamiento («Dra. Liliana Castillo») o el que va justo
# antes de un cargo («DECANA», «Gerente General»). Para proponer a quien firma cuando el remitente del prompt no está en el
# documento; nunca lo pone solo.
_TRATAMIENTO = re.compile(r"^(dr|dra|lic|ing|mg|mag|abog|abg|prof|arq|cpc|econ|sr|sra|srta|msc|ph\.?d)\.?\s+\S", re.I)
_CARGO = re.compile(r"\b(decan[oa]|rector[a]?|vicerrector[a]?|director[a]?|gerente|subgerente|alcalde(sa)?|jef[ea]|presidente|"
                    r"presidenta|secretari[oa]|coordinador[a]?|gobernador[a]?|ministr[oa]|viceministr[oa]|administrador[a]?|"
                    r"congresista|diputad[oa]|senador[a]?|teniente alcalde|regidor[a]?|consejer[oa]|procurador[a]?|fiscal|juez|"
                    r"comandante|general|prefect[oa]|apoderad[oa]|representante|dirigente)\b", re.I)


def _parece_nombre(linea: str) -> bool:
    palabras = [x for x in re.split(r"\s+", linea.strip()) if x]
    if not 2 <= len(palabras) <= 7 or re.search(r"\d|@|:", linea):
        return False
    letras = [x for x in palabras if re.match(r"^[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñü.'-]*$", x)]
    return len(letras) >= len(palabras) - 1 and not _CARGO.search(linea)


def firmante_del_texto(texto: str) -> str:
    """El nombre de quien firma, del final del texto, o "" si no se reconoce (puro)."""
    lineas = [" ".join(x.split()) for x in (texto or "").splitlines() if x.strip()][-25:]
    for i in range(len(lineas) - 1, -1, -1):
        linea = lineas[i]
        if _TRATAMIENTO.match(linea) and _parece_nombre(re.sub(r"^\S+\s+", "", linea)):
            return linea[:120]
        if i + 1 < len(lineas) and _CARGO.search(lineas[i + 1]) and len(lineas[i + 1]) <= 80 and _parece_nombre(linea):
            return linea[:120]
    return ""



# --- quién firma, por la firma digital (2026-11-17) --------------------------------------------------------------------
# El REC-2026-00224 (Oficio N° 002600-2026-GRA/GG-GRDS-DRSA-DG, de la DIRESA Ayacucho) salió con remitente «Juana Gisela
# Ticona Cohaila, Senadora de la República»: se pegó el resultado de la IA de OTRO documento (un correo de la entidad de la
# senadora) y nada lo detuvo. Edison: «el remitente es quien firma el documento, no quien manda por WhatsApp o por correo,
# ni su secretaria ni su asistente». El sello de la firma digital (FirmaPerú, ReFirma) dice quién es el AUTOR:
#
#     Firmado digitalmente por GARCIA
#     APAICO Vanessa FAU 20181079968 soft
#     Cargo: Directora Encargada
#     Motivo: Soy el autor del documento
#
# («Motivo: Doy V° B°» es un visto bueno, no quien firma), y el pie del sistema de trámite lo repite en el orden natural:
#
#     DOCUMENTO FIRMADO DIGITALMENTE POR:
#     VANESSA GARCIA APAICO
#     DIRECTORA ENCARGADA
#
# Lo que no es limpio (un sello leído por OCR con columnas mezcladas: «QUISPE MAMANI Wilson GRATUIDAD EDUCATIVA Rusbel») no
# cuenta; tampoco la firma del destinatario que declara el bloque (el despacho adjunta a veces su propio oficio, firmado por
# el titular).

_RE_PIE_FIRMA = re.compile(r"DOCUMENTO\s+FIRMADO\s+DIGITALMENTE\s+POR\s*:?[ \t]*\n((?:[^\n]*\n?){1,3})", re.I)
_RE_SELLO = re.compile(r"Firmado\s+digitalmente\s+por\s*:?\s*", re.I)
_PARTICULAS = {"de", "del", "la", "las", "los", "y", "e", "da", "van", "von"}
_RE_PALABRA_NOMBRE = re.compile(r"^[A-Za-zÁÉÍÓÚÑáéíóúñü'-]{2,}$")


def _titulo(texto: str) -> str:
    """«VANESSA GARCIA APAICO» → «Vanessa Garcia Apaico»; las partículas («de la», «del»), en minúscula (puro)."""
    palabras = " ".join((texto or "").split()).split(" ")
    return " ".join(p.lower() if i and p.lower() in _PARTICULAS else p[:1].upper() + p[1:].lower()
                    for i, p in enumerate(palabras) if p)


def _nombre_limpio(palabras: list[str]) -> bool:
    """¿Las palabras forman un nombre de persona leído limpio? De tres a seis, cada una de dos letras o más (o una
    partícula), sin cifras ni signos (puro)."""
    return 3 <= len(palabras) <= 6 and all(_RE_PALABRA_NOMBRE.match(p) or p.lower() in _PARTICULAS for p in palabras)


def _en_orden_del_texto(nombre: str, texto: str) -> str:
    """El nombre como lo escribe el propio documento («RICARDO ELÍAS VEGA SOTO», con sus tildes y en orden natural) si
    alguna línea trae exactamente sus palabras; si no, el que se dio (puro)."""
    clave = sorted(_plano(nombre).split())
    for linea in (texto or "").splitlines():
        linea = " ".join(linea.split())
        if 2 <= len(linea.split()) <= 7 and sorted(_plano(linea).split()) == clave and linea.split() != nombre.split():
            return _titulo(linea)
    return nombre


def firmas_digitales(texto: str) -> list[dict]:
    """Los sellos de firma digital del texto, en orden: {nombre, cargo, motivo, autor, limpio, pos}. `nombre` en el orden
    natural («MATOS LOPE Zahina Abey» → «Zahina Abey Matos Lope»); `autor` si el motivo es «Soy el autor del documento»;
    `limpio` si el nombre se leyó entero (APELLIDOS y luego Nombres, o todo en mayúsculas) (puro)."""
    t = _RE_PIE_FIRMA.sub(lambda m: " " * len(m.group(0)), texto or "")   # el pie no es un sello (y no corre las posiciones)
    inicios = list(_RE_SELLO.finditer(t))
    salida: list[dict] = []
    for k, m in enumerate(inicios):
        fin = inicios[k + 1].start() if k + 1 < len(inicios) else len(t)
        trozo = t[m.end():min(fin, m.end() + 400)]
        motivo = re.search(r"Motivo\s*:\s*([^\n]+)", trozo, re.I)
        cargo = re.search(r"Cargo\s*:\s*(.+?)\s*(?=Motivo\s*:|Fecha\s*:|$)", trozo, re.I | re.S)
        # El nombre: hasta el tipo de firma (FAU/FIR con su RUC o DNI), el cargo, el motivo o la fecha.
        cabeza = re.split(r"\b(?:FAU|FIR)\b|\bCargo\s*:|\bMotivo\s*:|\bFecha\s*:|\d{6,}", trozo, maxsplit=1, flags=re.I)[0]
        palabras = re.sub(r"\b(soft|hard)\b", " ", cabeza, flags=re.I).split()
        if not palabras:
            continue
        # FirmaPerú: APELLIDOS en mayúsculas y luego los Nombres («GARCIA APAICO Vanessa»).
        n_ap = next((i for i, p in enumerate(palabras) if not p.isupper()), len(palabras))
        apellidos, nombres = palabras[:n_ap], palabras[n_ap:]
        formato = bool(apellidos) and (not nombres or all(p[:1].isupper() and not p.isupper() for p in nombres))
        orden = nombres + apellidos if nombres else palabras
        motivo_txt = " ".join(motivo.group(1).split()) if motivo else ""
        nombre = _titulo(" ".join(orden))
        salida.append({"nombre": _en_orden_del_texto(nombre, texto) if not nombres else nombre,
                       "cargo": _titulo(" ".join(cargo.group(1).split()))[:200] if cargo else "",
                       "motivo": motivo_txt[:120], "autor": "autor" in _plano(motivo_txt),
                       "limpio": formato and _nombre_limpio(palabras), "pos": m.start()})
    return salida


def _pies_de_firma(texto: str) -> list[dict]:
    """Los pies «DOCUMENTO FIRMADO DIGITALMENTE POR: / NOMBRE / CARGO» del texto, en orden: {nombre, cargo, pos} (puro)."""
    salida: list[dict] = []
    for m in _RE_PIE_FIRMA.finditer(texto or ""):
        lineas = [" ".join(x.split()) for x in m.group(1).splitlines() if x.strip()]
        if lineas and _nombre_limpio(lineas[0].split()) and not _CARGO.search(lineas[0]):
            # La línea que sigue al nombre es su cargo («ESPECIALISTA EN SALUD AMBIENTAL I»).
            salida.append({"nombre": _titulo(lineas[0]), "cargo": _titulo(lineas[1])[:200] if len(lineas) > 1 else "",
                           "pos": m.start()})
    return salida


def mismo_nombre(a: str, b: str) -> bool:
    """¿Dos nombres son de la misma persona? Al menos dos palabras en común (sin tratamientos), o todas las del más corto
    si tiene una sola; sin tildes ni mayúsculas (puro)."""
    pa = {x for x in _plano(a).split() if x not in _TRATAMIENTOS and len(x) >= 3}
    pb = {x for x in _plano(b).split() if x not in _TRATAMIENTOS and len(x) >= 3}
    if not pa or not pb:
        return False
    return len(pa & pb) >= min(2, len(pa), len(pb))


# El encabezado de OTRO documento al empezar una página («OFICIO N° …», «INFORME N° …»): desde ahí, lo que se firma ya no
# es el principal. Un escaneo con la firma en imagen no trae sello; el primero que aparezca sería el de un anexo.
_RE_ENCABEZADO = re.compile(r"^\s*(oficio|informe|carta|memor[aá]ndum|memorando|resoluci[oó]n|solicitud|acta|proveido|"
                            r"proveído|nota|hoja de (ruta|env[ií]o)|expediente|dictamen)\b[^\n]{0,40}\bn\s*[°º.ro]", re.I | re.M)


def _paginas_del_principal(paginas: list[str], desde: int = 0) -> int:
    """Hasta qué página (sin incluirla) llega el documento que empieza en `desde`: hasta la primera, después de ella, que
    empieza con el encabezado de otro documento; todas si ninguna (puro)."""
    for i in range(desde + 1, len(paginas)):
        cabeza = "\n".join([x for x in paginas[i].splitlines() if x.strip()][:20])
        if _RE_ENCABEZADO.search(cabeza):
            return i
    return len(paginas)


def firmante(texto: str, excluir: list[str] | tuple = (), siglas_propias: str = "") -> dict:
    """Quien firma el documento principal: {nombre, cargo, fuente}. Lo primero que aparece, en el orden del texto, entre el
    AUTOR de un sello de firma digital limpio («firma_digital») y un pie «DOCUMENTO FIRMADO DIGITALMENTE POR:»
    («pie_de_firma»): el principal va primero y sus anexos después. Nunca quien está en `excluir`, el destinatario del
    documento según el bloque (el titular de la entidad firma el oficio propio que a veces viene adjunto). No se deduce del
    «Señor:» del texto: el oficio propio adjunto nombra ahí justo a quien responde. Sin ninguno, la regla del nombre junto a
    su cargo («regla»), página por página desde la primera. Solo cuenta lo de las páginas del principal (hasta el encabezado
    de otro documento) y nunca una página con las siglas de la entidad (`siglas_propias`: su oficio adjunto, que firma el
    titular). {} si no se reconoce (puro)."""
    ajenos = list(excluir)
    paginas = (texto or "").split("\f")
    sig = _plano(siglas_propias)
    # Una página es de la entidad si su ENCABEZADO («OFICIO N° …-SIGLAS») lleva sus siglas; en la «Referencia» de una
    # respuesta también están, y esa página es de quien responde.
    propias = {i for i, p in enumerate(paginas) if sig and len(sig) >= 4
               and any(_RE_ENCABEZADO.search(x) and sig in _plano(x) for x in [y for y in p.splitlines() if y.strip()][:25])}
    # El principal: desde la primera página que no es de la entidad hasta el encabezado de otro documento.
    desde = next((i for i in range(len(paginas)) if i not in propias), 0)
    hasta = _paginas_del_principal(paginas, desde)
    hojas = paginas[desde:hasta]
    propias = {i - desde for i in propias if i >= desde}
    texto = "\f".join(hojas)
    inicios = [0, *(m.end() for m in re.finditer("\f", texto))]
    pagina = lambda pos: sum(1 for x in inicios if x <= pos) - 1   # noqa: E731
    propio = lambda n: not any(mismo_nombre(n, x) for x in ajenos if x)   # noqa: E731
    # Si la primera página no trae ningún rastro de firma digital, el principal es un escaneo (firma en tinta): los sellos de
    # las páginas siguientes son de lo que adjunta (un dictamen, un oficio de otra entidad), no de quien remite.
    digital = bool(re.search(r"firmado\s+digitalmente", texto.split("\f", 1)[0], re.I))
    valida = lambda pos: pagina(pos) not in propias and (digital or pagina(pos) == 0)   # noqa: E731
    autores = [f for f in firmas_digitales(texto) if f["autor"] and f["limpio"] and valida(f["pos"])]
    sellos = [f for f in autores if propio(f["nombre"])]
    pies = [p for p in _pies_de_firma(texto) if propio(p["nombre"]) and valida(p["pos"])]
    candidatos = sorted([*({**s, "fuente": "firma_digital"} for s in sellos), *({**p, "fuente": "pie_de_firma"} for p in pies)],
                        key=lambda c: c["pos"])
    if candidatos:
        c = candidatos[0]
        # El otro registro de la misma firma completa lo que falta: el pie trae el orden con tildes; el sello, el cargo.
        par = next((x for x in candidatos[1:] if x["fuente"] != c["fuente"] and mismo_nombre(x["nombre"], c["nombre"])), None)
        nombre = par["nombre"] if par and c["fuente"] == "firma_digital" else c["nombre"]
        return {"nombre": nombre, "cargo": c["cargo"] or (par or {}).get("cargo", ""), "fuente": c["fuente"]}
    # El primer documento lo firma el destinatario (el oficio propio adjunto, sin siglas reconocibles): es el siguiente.
    if autores and hasta < len(paginas):
        return firmante("\f".join(paginas[hasta:]), excluir, siglas_propias)
    for i, hoja in enumerate(texto.split("\f")):
        nombre = firmante_del_texto(hoja) if i not in propias else ""
        if nombre and propio(nombre):
            return {"nombre": nombre, "cargo": "", "fuente": "regla"}
    return {}


# --- ¿el resultado pegado es de ESTE documento? (2026-11-17) --------------------------------------------------------------
# REC-2026-00224: el bloque pegado describía otro documento entero (otro remitente, otro asunto, otro número, otro
# departamento). Se compara con el texto del PDF: si NADA de lo que identifica al documento se lee en él (ni el número, ni
# el remitente, ni las palabras del asunto) y el texto es legible (no un escaneo con letras rotas), el resultado es de otro.
# Calibrado con los 216 recibidos del 2026-11-17: solo el REC-2026-00224 sale ajeno.

_COMUNES = frozenset("de la el en y que los las del a por con para se al su una un es no lo como sus o ha mas este esta "
                     "dicho dicha sobre entre".split())
_VACIAS_ASUNTO = frozenset("para con por del las los una que sus este esta como sobre entre desde ante segun hacia hasta "
                           "solicita solicitud solicito remite remito oficio carta informe documento senor senora "
                           "respecto atencion asunto referencia".split())
_RE_OCR_ROTO = re.compile(r"[a-záéíóúñ][A-ZÁÉÍÓÚÑ]|[\[\]{}!|]")


def legible(texto: str) -> bool:
    """¿El texto se lee como castellano? Al menos 300 palabras, una de cada ocho de las más comunes («de», «la», «que»…) y
    menos de una de cada veinte rota por el OCR («lnBumplimiE!ntD»: el 52 % en un escaneo malo, menos del 2 % en uno
    bueno) (puro)."""
    palabras = _plano(texto).split()
    crudas = [p for p in (texto or "").split() if re.search(r"[A-Za-z]", p)]
    if len(palabras) < 300 or not crudas:
        return False
    rotas = sum(1 for p in crudas if _RE_OCR_ROTO.search(p))
    return sum(1 for p in palabras if p in _COMUNES) * 8 >= len(palabras) and rotas * 20 < len(crudas)


def _numeros(texto: str) -> set[str]:
    """Los números de tres cifras o más, sin ceros a la izquierda («002600» → «2600») (puro)."""
    return {n.lstrip("0") for n in re.findall(r"\d{3,}", texto or "") if n.strip("0")}


def coherencia(val: dict, texto: str) -> dict:
    """Cuánto del bloque pegado se lee en el texto del documento: {legible, asunto (fracción de sus palabras propias),
    documento (¿su número está?), remitente (¿su nombre está?), ajeno}. `ajeno` solo si el texto es legible y NADA coincide:
    menos de un tercio del asunto, ni el número ni el remitente; con una sola señal que coincida, no lo es (puro)."""
    t = f" {_plano(texto)} "
    es_legible = legible(texto)
    palabras = [p for p in _plano(str(val.get("asunto") or "")).split() if len(p) >= 5 and p not in _VACIAS_ASUNTO]
    asunto = (sum(1 for p in palabras if f" {p} " in t) / len(palabras)) if len(palabras) >= 3 else None
    # El número propio del documento (el primero con tres cifras o más que no sea el año).
    numeros = [n for n in re.findall(r"\d{3,}", str(val.get("documento") or "")) if n.strip("0") and not re.fullmatch(r"20\d\d", n)]
    documento = (numeros[0].lstrip("0") in _numeros(texto)) if numeros else None
    remitente = remitente_en_texto(str(val.get("remitente") or ""), texto)
    ajeno = bool(es_legible and asunto is not None and asunto < 1 / 3 and documento is not True and remitente is False)
    return {"legible": es_legible, "asunto": round(asunto, 2) if asunto is not None else None, "documento": documento,
            "remitente": remitente, "ajeno": ajeno}


def coincide(co: dict) -> bool:
    """¿La coherencia dice que el bloque SÍ es de ese texto? Una señal positiva: su número, su remitente o la mitad de las
    palabras de su asunto (puro)."""
    return co.get("documento") is True or co.get("remitente") is True or (co.get("asunto") or 0) >= 0.5


def archivo_del_resultado(val: dict, textos: list[str]) -> int | None:
    """Varios archivos en un envío (2026-11-18, Edison: llegó la matriz de aportes de EsSalud con la ley, una resolución y
    el oficio que los remite; la matriz quedó de principal por llegar primero y el resultado del oficio se rechazó como «de
    otro documento»): ¿en cuál de los `textos` se lee el bloque pegado? → la posición del que más coincide (el número pesa
    más que el remitente, y este más que el asunto), o None si en ninguno se lee (puro)."""
    mejor, puntos_mejor = None, 0.0
    for i, texto in enumerate(textos):
        co = coherencia(val, texto)
        if not coincide(co):
            continue
        puntos = 4 * (co["documento"] is True) + 2 * (co["remitente"] is True) + (co["asunto"] or 0)
        if puntos > puntos_mejor:
            mejor, puntos_mejor = i, puntos
    return mejor


# --- cuál de los archivos de un envío es el principal (2026-11-18) ----------------------------------------------------------
# Los archivos de un envío llegaban en el orden en que se soltaron y el primero quedaba de principal: una matriz, una ley de
# El Peruano o un cuadro pasaban adelante del oficio que los remite. El que se dirige a alguien (un oficio, una carta, una
# solicitud, con su saludo y su «Atentamente») va primero; una norma publicada, una matriz, un cuadro o un anexo, después.
# Es solo el orden de partida: el resultado del prompt lo corrige y la persona lo cambia con las flechas.

# QUÉ CLASE DE DOCUMENTO ES (2026-12-08, Edison: «este es el doc principal pero lo puso como anexo 2»): el que REMITE
# (un oficio, una carta, una solicitud) pesa más que lo que suele ir REMITIDO (un informe, un escrito). Hasta hoy valían
# lo mismo, así que en un envío de un oficio y dos informes del MEF «Informe-1052-2022-EF-53.04.pdf» ganaba por decir
# «informe» y el oficio, llamado con el nombre del destinatario, sacaba cero.
_RE_NOMBRE_REMITE = re.compile(r"\b(?:oficio|of|carta|solicitud|memorando|memorandum|memo|pedido|"
                               r"invitacion|citacion|requerimiento)\b")
_RE_NOMBRE_REMITIDO = re.compile(r"\b(?:escrito|informe)\b")
_RE_NOMBRE_ANEXO = re.compile(r"\b(?:anexo|anexos|matriz|cuadro|formato|ficha|plano|planos|panel|fotos?|ley|leyes|decreto|"
                              r"resolucion|reglamento|ordenanza|peruano|norma|normas|separata|directiva|presupuesto|"
                              r"planilla|padron|listado|relacion|expediente|consolidado|consolidacion|reporte|tabla)\b")
# Y lo dice el MEMBRETE, no solo el nombre del archivo: el que llega como «DIPUTADO RAMOS TINEO, CÉSAR AUGUSTO.pdf»
# dice «OFICIO N° 022-2026» en su primera plana. Solo en la cabecera (`_CABEZA`), con su número al lado y MANDA EL
# PRIMERO: un informe que en su referencia cita un oficio sigue siendo el informe, porque su propio código va antes.
_SERIE = r"\s*(?:n|nro|num)?\s*\d"
_RE_CABEZA_REMITE = re.compile(_RE_NOMBRE_REMITE.pattern + _SERIE)
_RE_CABEZA_REMITIDO = re.compile(_RE_NOMBRE_REMITIDO.pattern + _SERIE)
_CABEZA = 400
# Las fórmulas con que un documento se dirige a alguien, en singular y en PLURAL (2026-12-08: una confederación escribe
# «De nuestra mayor consideración» y «Le hacemos llegar nuestros saludos», y ninguna de las dos se reconocía).
_RE_TEXTO_REMITE = re.compile(r"\b(?:de (?:mi|nuestra) (?:mayor |especial )?consideracion|(?:me dirijo|nos dirigimos) a usted|"
                              r"es grato dirigir(?:me|nos)|(?:tengo|tenemos) el (?:agrado|honor)|(?:me|nos) es grato|"
                              r"(?:hago|hacemos) llegar|atentamente|sin otro particular|hago propicia la oportunidad|"
                              r"senor(?:a)? congresista|senor(?:a)? diputad[oa]|diputad[oa] del congreso|"
                              r"presente\.?\s+asunto)\b")
_RE_TEXTO_NORMA = re.compile(r"\b(?:normas legales|diario oficial el peruano|el presidente de la republica por cuanto|"
                             r"ha dado la ley siguiente|se resuelve|registrese,? comuniquese)\b")


def _puntos_del_membrete(cabeza: str) -> int:
    """Qué documento dice ser, por el PRIMER código que aparece en su cabecera: 3 si es de los que remiten, 1 si es de los
    que suelen ir remitidos, 0 si no dice ninguno (puro)."""
    remite, remitido = _RE_CABEZA_REMITE.search(cabeza), _RE_CABEZA_REMITIDO.search(cabeza)
    if remite and (not remitido or remite.start() < remitido.start()):
        return 3
    return 1 if remitido else 0


def puntaje_principal(nombre: str, texto: str) -> int:
    """¿Cuánto parece el documento que remite a los demás? Por el nombre del archivo, por lo que dice su MEMBRETE y por la
    primera parte del texto: más si es un oficio, una carta o una solicitud y si se dirige a alguien; menos si es una
    norma, una matriz o un anexo (puro)."""
    n = _plano(Path(nombre or "").stem.replace("_", " ").replace("-", " "))
    t = _plano((texto or "")[:4000])
    puntos = 0
    puntos += 3 if _RE_NOMBRE_REMITE.search(n) else (1 if _RE_NOMBRE_REMITIDO.search(n) else 0)
    puntos -= 3 if _RE_NOMBRE_ANEXO.search(n) else 0
    puntos += _puntos_del_membrete(t[:_CABEZA])
    puntos += 2 * min(2, len(_RE_TEXTO_REMITE.findall(t)))
    puntos -= 3 if _RE_TEXTO_NORMA.search(t) else 0
    return puntos


# --- la ficha contra el texto, DESPUÉS del OCR (2026-11-17) ----------------------------------------------------------------
# Edison: «¿y qué pasa con los documentos escaneados que no tienen OCR?». Un escaneo no trae texto al pegar: la coherencia
# y la firma no se pueden comprobar entonces. El OCR corre tras registrar (`archivo.ocr_despues`); con su texto, la ficha
# guardada se compara con la misma regla. No cambia ningún dato: deja `ficha_extra.revision_ficha` y «Por revisar», y la
# persona corrige. Lo que una persona ya puso no se discute.

def revision_de_ficha(campos: dict, origen: dict | None, extra: dict | None, texto: str, siglas_propias: str = "") -> dict | None:
    """¿La ficha guardada corresponde a su PDF? `campos`: remitente, asunto y documento; `origen`: `origen_campos`; `extra`:
    `ficha_extra` (el destinatario del bloque). → {motivo («ajeno» o «no_firma»), mensaje, remitente, asunto, firma,
    firma_cargo, firma_fuente} o None si no hay nada que decir o no se puede juzgar (un escaneo ilegible) (puro)."""
    origen, extra = dict(origen or {}), dict(extra or {})
    remitente = " ".join(str(campos.get("remitente") or "").split())
    asunto = " ".join(str(campos.get("asunto") or "").split())
    excluir = [str(extra.get("dirigido_a") or ""),
               *[str(p.get("nombre") or "") for p in (extra.get("personas") or []) if isinstance(p, dict) and p.get("rol") == "destinatario"]]
    quien = firmante(texto, [x for x in excluir if x.strip()], siglas_propias)
    segura = quien.get("fuente") in ("firma_digital", "pie_de_firma")
    base = {"remitente": remitente, "asunto": asunto, "firma": quien.get("nombre", "") if segura else "",
            "firma_cargo": quien.get("cargo", "") if segura else "", "firma_fuente": quien.get("fuente", "") if segura else ""}
    firma = f" Firma {quien['nombre']}{', ' + quien['cargo'] if quien.get('cargo') else ''}." if segura else ""
    a_mano = lambda k: origen.get(k) == "persona"   # noqa: E731
    if not (a_mano("asunto") and a_mano("remitente")) and coherencia(campos, texto)["ajeno"]:
        return {**base, "motivo": "ajeno", "mensaje": "La ficha no corresponde a este PDF: ni el asunto, ni el número, ni el "
                f"remitente se leen en él (¿se pegó el resultado de otro documento?).{firma} Vuelva a pegar el resultado de un "
                "chat nuevo con este archivo."}
    if remitente and segura and not a_mano("remitente") and not mismo_nombre(remitente, quien["nombre"]):
        return {**base, "motivo": "no_firma", "mensaje": f"«{remitente}» no es quien firma el documento.{firma} El remitente es "
                "quien firma."}
    return None


# --- volver a pegar sobre una ficha ya registrada (2026-11-17) --------------------------------------------------------------
# REC-2026-00224: se pegó el resultado de otro documento; al pegar el bueno encima, la ficha conservó las personas, quién lo
# envió, los pedidos y las observaciones del primero, y la nota sumó las líneas de los dos («Prioridad: media» y «Prioridad:
# baja»). Lo que trae el bloque REEMPLAZA lo que trajo el pegado anterior; lo que puso una persona se queda.

# Las claves de `ficha_extra` que escribe el pegado (`api_entradas._leer_recibido`, `remitente.del_pegado`, `del_pegado`).
CLAVES_DEL_PEGADO = frozenset({
    "relaciones", "personas", "compromisos", "pedidos_al_despacho", "actividad_representacion", "observaciones",
    "dirigido_a", "accion_requerida", "norma", "prioridad", "relacion", "tipo_caso", "extraccion",
    "remitente_tipo", "remitente_tipo_origen", "remitente_tipo_confianza", "remitente_departamento",
    "remitente_departamento_origen", "remitente_evidencia", "remitente_institucion", "indicio_impreso",
    *_VOCABULARIOS, *_TEXTOS, "responde_por_delegacion",
})


def extra_repegado(viejo: dict, nuevo: dict) -> dict:
    """`ficha_extra` tras volver a pegar: lo de un pegado anterior se va y entra lo del bloque nuevo (`nuevo`, el
    `propuestas.ficha_extra` de la lectura); lo demás (lo que la Mesa de Partes guarda por su cuenta, el aviso ajustado, el
    impreso confirmado) y lo que una persona fijó (`<clave>_origen: persona`) se quedan. El pedido de presupuesto solo se
    reemplaza si el bloque trae uno: «no es un pedido» lo dice una persona (puro)."""
    viejo, nuevo = dict(viejo or {}), dict(nuevo or {})
    de_persona = {k for k in viejo if viejo.get(f"{k}_origen") == "persona"}
    de_persona |= {f"{k}_origen" for k in de_persona}
    queda = {k: v for k, v in viejo.items() if k not in CLAVES_DEL_PEGADO or k in de_persona}
    return {**queda, **{k: v for k, v in nuevo.items() if k not in de_persona}}


def nota_repegada(actual: str, lineas: list[str], etiquetas: list[str]) -> str:
    """La nota tras volver a pegar: se van las líneas que puso un pegado anterior («Prioridad: …», «Origen: …», las de
    `etiquetas`) y entran las del bloque nuevo (`lineas`); lo demás que alguien escribió se queda, en su orden (puro)."""
    prefijos = tuple(f"{e}:" for e in etiquetas if e)
    quedan = [ln for ln in str(actual or "").splitlines() if not (prefijos and ln.strip().startswith(prefijos))]
    while quedan and not quedan[-1].strip():
        quedan.pop()
    return "\n".join([*quedan, *[ln for ln in lineas if ln not in quedan]])
