"""QUIÉN ENVÍA un recibido y A QUÉ TEMA DEL CHAT va (2026-11-11, contrato común «Recibidos: temas, tipo de remitente y físico
confirmado», aprobado por Edison: «la elección de tema hay que reforzarla bien, no podemos confundirnos; asegurarnos con
varios datos»). Los casos que no deben repetirse: REC id 136 (la FENDUPP, una federación sindical, salió «del Congreso»
porque el bloque puso de remitente al destinatario) y REC id 139 (un particular fue «En físico» solo por la vía).

Lo que se guarda (en `ficha_extra`, como lo demás de la ficha):

- `remitente_tipo` (congreso, entidad_publica, organizacion, empresa, particular), `remitente_tipo_confianza` (alta, media,
  baja) y `remitente_tipo_origen` (pegado: lo leyó el prompt; deducido: la regla de abajo; persona);
- `remitente_departamento` (la SEDE de quien envía, nunca de qué trata) y `remitente_departamento_origen`;
- `remitente_evidencia` (lo que lo prueba, literal) y `remitente_institucion` (el membrete que leyó el prompt);
- `indicio_impreso` (pista del prompt de que llegó en papel: NO decide el tema) y `recibido_impreso` (lo CONFIRMA una
  persona: solo entonces «En físico»);
- `tema_aviso` (el tema en que está su aviso, hasta donde la Mesa de Partes sabe) y `tema_motivo` (por qué ese tema, o por
  qué no se pudo decidir con seguridad).

Todo lo de aquí es puro salvo `completar` (lee el directorio por «directorio.v1»). Lo usan `entradas.tema_chat`, el
registro, la confirmación del impreso y la reclasificación (`api_entradas.reclasificar_temas`).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

TIPOS = ("congreso", "entidad_publica", "organizacion", "empresa", "particular")
ETIQUETA_TIPO = {"congreso": "Congreso", "entidad_publica": "Entidad pública", "organizacion": "Organización",
                 "empresa": "Empresa", "particular": "Particular"}
# Las cuatro etiquetas automáticas (el Congreso no lleva: tiene su tema), su grupo y sus colores.
GRUPO_ETIQUETA = "Remitente"
ETIQUETAS = {"entidad_publica": ("Entidad pública", "#1967D2"), "organizacion": ("Organización", "#B06000"),
             "empresa": ("Empresa", "#5F6368"), "particular": ("Particular", "#00796B")}
CONFIANZAS = ("alta", "media", "baja")
# Cómo lo dice una persona o el bot («/recibidos organizacion|entidad|empresa|particular») → la clave.
_ALIAS_TIPO = {
    "congreso": "congreso", "interno": "congreso", "internos": "congreso",
    "entidad_publica": "entidad_publica", "entidad publica": "entidad_publica", "entidad": "entidad_publica",
    "entidades": "entidad_publica", "publica": "entidad_publica", "institucion": "entidad_publica",
    "institucion publica": "entidad_publica", "estado": "entidad_publica",
    "organizacion": "organizacion", "organizaciones": "organizacion", "org": "organizacion", "gremio": "organizacion",
    "sindicato": "organizacion", "organizacion social": "organizacion", "sociedad civil": "organizacion",
    "empresa": "empresa", "empresas": "empresa", "privada": "empresa", "empresa privada": "empresa",
    "particular": "particular", "particulares": "particular", "ciudadano": "particular", "ciudadana": "particular",
    "persona": "particular", "persona natural": "particular",
}
DEPARTAMENTOS = ("Amazonas", "Áncash", "Apurímac", "Arequipa", "Ayacucho", "Cajamarca", "Callao", "Cusco", "Huancavelica",
                 "Huánuco", "Ica", "Junín", "La Libertad", "Lambayeque", "Lima", "Loreto", "Madre de Dios", "Moquegua",
                 "Pasco", "Piura", "Puno", "San Martín", "Tacna", "Tumbes", "Ucayali")
# Las ciudades que firman una carta («Huamanga, 4 de noviembre…») y su departamento: las capitales y las más grandes.
_CIUDADES = {"huamanga": "Ayacucho", "huanta": "Ayacucho", "huancayo": "Junín", "trujillo": "La Libertad",
             "chiclayo": "Lambayeque", "iquitos": "Loreto", "pucallpa": "Ucayali", "huaraz": "Áncash", "chimbote": "Áncash",
             "juliaca": "Puno", "cerro de pasco": "Pasco", "abancay": "Apurímac", "andahuaylas": "Apurímac",
             "chachapoyas": "Amazonas", "moyobamba": "San Martín", "tarapoto": "San Martín", "puerto maldonado": "Madre de Dios",
             "huacho": "Lima", "tingo maria": "Huánuco", "jaen": "Cajamarca", "sullana": "Piura", "chincha": "Ica",
             "lima metropolitana": "Lima", "provincia constitucional del callao": "Callao"}


def normalizar(texto: str) -> str:
    """minúsculas, sin tildes ni signos, espacios simples (la de `entradas.normalizar`; aquí para no importarla)."""
    t = unicodedata.normalize("NFKD", (texto or "").replace("º", "°")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def tipo_valido(valor) -> str:
    """La clave del tipo de remitente que dijo el prompt, una persona o el bot; '' si no es ninguna (pura)."""
    n = normalizar(str(valor or ""))
    return n.replace(" ", "_") if n.replace(" ", "_") in TIPOS else _ALIAS_TIPO.get(n, "")


def tipo_de_filtro(valor) -> str:
    """El filtro `tipo_remitente` del listado y del bot: la clave, o `ValueError` con las opciones (pura)."""
    clave = tipo_valido(valor)
    if not clave:
        raise ValueError(f"El tipo de remitente «{valor}» no existe. Tipos: "
                         + "; ".join(f"{k} ({v})" for k, v in ETIQUETA_TIPO.items()) + ".")
    return clave


def departamento_valido(valor) -> str:
    """El nombre oficial del departamento («AYACUCHO», «Lima Metropolitana», «Prov. Const. del Callao» → «Ayacucho», «Lima»,
    «Callao»); '' si no es un departamento (pura)."""
    n = normalizar(str(valor or ""))
    if not n:
        return ""
    for d in DEPARTAMENTOS:
        if n == normalizar(d):
            return d
    if n in _CIUDADES:
        return _CIUDADES[n]
    n = re.sub(r"^(departamento|region|gobierno regional) (de )?", "", n)
    for d in DEPARTAMENTOS:
        if n == normalizar(d):
            return d
    return "Callao" if "callao" in n.split() else ""


def _bool_o_nada(valor) -> bool | None:
    if isinstance(valor, bool):
        return valor
    n = normalizar(str(valor if valor is not None else ""))
    return True if n in ("true", "si", "1") else False if n in ("false", "no", "0") else None


# --- lo que trae el bloque `documento-recibido` (esquema 10; el 9 no los trae y se lee igual) -------------------------

CAMPOS_PEGADO = ("remitente_tipo", "remitente_tipo_confianza", "remitente_departamento", "remitente_evidencia",
                 "indicio_impreso", "remitente_institucion")


def del_pegado(valores: dict | None, crudo: dict | None = None) -> dict:
    """Los campos del remitente que trae el bloque, para `ficha_extra` (pura). Lee lo que `pegado.v1` interpretó y, si el
    esquema aún no los declara (el 9), lo que vino tal cual (`crudo`). Solo lo válido; con su origen («pegado»)."""
    valores, crudo = dict(valores or {}), dict(crudo or {})

    def dato(k):
        v = valores.get(k)
        return v if v not in (None, "", [], {}) else crudo.get(k)

    salida: dict = {}
    tipo = tipo_valido(dato("remitente_tipo"))
    if tipo:
        salida["remitente_tipo"], salida["remitente_tipo_origen"] = tipo, "pegado"
        confianza = normalizar(str(dato("remitente_tipo_confianza") or ""))
        salida["remitente_tipo_confianza"] = confianza if confianza in CONFIANZAS else "media"
    sede = departamento_valido(dato("remitente_departamento"))
    if sede:
        salida["remitente_departamento"], salida["remitente_departamento_origen"] = sede, "pegado"
    for k, largo in (("remitente_evidencia", 400), ("remitente_institucion", 300)):
        texto = " ".join(str(dato(k) or "").split())
        if texto:
            salida[k] = texto[:largo]
    indicio = _bool_o_nada(dato("indicio_impreso"))
    if indicio is not None:
        salida["indicio_impreso"] = indicio
    return salida


# --- el membrete y el lugar de la fecha, del texto del PDF (puras) ----------------------------------------------------

_RE_FECHA_LUGAR = re.compile(r"^\s*([A-Za-zÁÉÍÓÚÑáéíóúñü .'\-]{3,40}?)\s*,\s*(?:a\s+)?(?:los\s+)?\d{1,2}\s*(?:de\s+)?[A-Za-záéíóú]+", re.I)
_RE_ALTO = re.compile(
    r"^\s*(se[ñn]or(a|es|as|\(a\)|\(es\)|\(as\))?\b|sr(a|es|s)?\.|sres\.|dr(a)?\.|doctor|a\s*:|para\s*:|dirigido\s+a|presente\b|"
    r"asunto|referencia|ref\.|of(icio)?\s*(circular|m[uú]ltiple)?\s*n|carta\s*(n|s/n)|memor[aá]ndum|memorando\s*n|"
    r"solicito|sumilla|de\s*:)", re.I)
_RE_RUIDO = re.compile(
    r"(a[ñn]o de|decenio de|firmado digitalmente|documento electr[oó]nico|firma digital|soft\b|\bfau\b|motivo\s*:|fecha\s*:|"
    r"tr[aá]mite documentario|mesa de partes|recibido|\bhora\b|folios?\b|verificad|firmaperu|https?://|soy el autor)", re.I)


def primera_pagina(texto: str) -> str:
    """El texto de la primera página (pdftotext separa las páginas con un salto de página) (pura)."""
    return (texto or "").split("\f", 1)[0]


def membrete(texto: str, maximo: int = 8) -> str:
    """Las líneas del MEMBRETE: lo de arriba de la primera página antes de la fecha, el número del documento, el saludo
    al destinatario o el asunto; sin los lemas del año, las firmas digitales ni el sello de recepción (que no dicen
    quién envía) (pura)."""
    salida: list[str] = []
    for linea in [ln.strip() for ln in primera_pagina(texto).splitlines() if ln.strip()][:18]:
        if _RE_ALTO.match(linea) or _RE_FECHA_LUGAR.match(linea) or len(linea) > 100 or len(linea.split()) >= 12:
            break   # la fecha, el destinatario, el número, el asunto o ya el cuerpo (un párrafo no es membrete)
        if _RE_RUIDO.search(linea) or not re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{3}", linea):
            continue
        salida.append(" ".join(linea.split()))
        if len(salida) >= maximo:
            break
    return "\n".join(salida)


def lugar_de_la_fecha(texto: str) -> str:
    """El lugar de la línea de la fecha («Ayacucho, 04 de noviembre de 2026» → «Ayacucho») en la primera página; '' si no
    hay (pura)."""
    for linea in [ln.strip() for ln in primera_pagina(texto).splitlines() if ln.strip()][:30]:
        m = _RE_FECHA_LUGAR.match(linea)
        if m and not re.search(r"\d", m.group(1)):
            return " ".join(m.group(1).split()).strip(" .-")
    return ""


# --- las pruebas del Congreso (puras) -----------------------------------------------------------------------------------

# Lo que NOMBRA al Congreso como institución. «Congreso» solo vale si sigue «de la República», «del Perú», «bicameral» o
# nada (fin del tramo): «Presidente del Congreso Nacional del SUTEP» es el congreso de un sindicato, no el Congreso.
_RE_CONGRESO_NOMBRE = re.compile(r"\b(camara de diputados|camara de senadores|senado de la republica|parlamento nacional)\b")
_RE_CONGRESO_COLA = re.compile(r"^(de la republica|del peru|bicameral|nacional de la republica|de la republica del peru)?$")
# Una DEPENDENCIA del Congreso (un órgano) y un CARGO parlamentario de quien firma. El cargo solo cuenta en el cargo o el
# remitente: en el membrete, «Diputado de la República» suele ser el destinatario (el titular de la entidad).
_RE_DEPENDENCIA = re.compile(
    r"\b(oficialia mayor|mesa directiva|junta de portavoces|despacho congresal|despacho parlamentario|grupo parlamentario|"
    r"bancada|presidencia del congreso|comision (ordinaria|especial|investigadora|de [a-z ]{4,80})|"
    r"direccion general parlamentaria|(?:departamento|direccion|area|oficina) de [a-z ]{3,60} del congreso|pleno de la camara)\b")
_RE_CARGO_PARLAMENTARIO = re.compile(r"\b(oficial mayor|diputad[oa]s?|senador(a|es|as)?|congresista|parlamentari[oa]s?)\b")
# Lo que dice que el membrete o el cargo es de OTRA entidad, organización o empresa. Sin las palabras que llevan los
# nombres de las comisiones del Congreso («… Micro y Pequeña Empresa y Cooperativas», «Fiscalización y Contraloría»).
_RE_AJENO = re.compile(
    r"\b(sindicato|federacion|confederacion|asociacion|colectivo|frente|comite|gremio|colegio|rondas?|"
    r"central unica|cgtp|sutep|club|fundacion|parroquia|iglesia|municipalidad|gobierno regional|consejo regional|"
    r"concejo|ministerio|ugel|universidad|instituto|superintendencia|defensoria|fiscalia|poder judicial|"
    r"hospital|red de salud|direccion regional|unidad ejecutora|sac|eirl|srl|consorcio|corporacion|junta de usuarios|"
    r"junta vecinal|junta directiva)\b")


def _nombra_congreso(texto: str) -> bool:
    """¿El texto nombra al Congreso como institución? (pura; ver `_RE_CONGRESO_COLA`)."""
    for tramo in re.split(r"[,;:\n()\[\]/–—«»\"“”]|\s-\s", texto or ""):
        t = normalizar(tramo)
        if _RE_CONGRESO_NOMBRE.search(t):
            return True
        for m in re.finditer(r"\bcongreso\b", t):
            if _RE_CONGRESO_COLA.match(t[m.end():].strip()):
                return True
    return False


def _dependencia(texto: str, con_cargo: bool = False) -> str:
    """La dependencia del Congreso (y, con `con_cargo`, el cargo parlamentario) que nombra el texto, si no es de otra entidad
    ('' si no) (pura)."""
    t = normalizar(texto)
    m = _RE_DEPENDENCIA.search(t) or (_RE_CARGO_PARLAMENTARIO.search(t) if con_cargo else None)
    if not m:
        return ""
    if _RE_AJENO.search(t) and not _nombra_congreso(texto):
        return ""   # «Comisión de Lucha del Sindicato…», «Presidente de la Comisión… del Consejo Regional»
    return m.group(1)


_RE_SIGLAS_CONGRESO = re.compile(r"[-/](CR|CD|CS)\s*$")


@dataclass
class Pruebas:
    """Las pruebas de que lo envía el Congreso y lo que las contradice, cada una legible."""
    a_favor: list[str] = field(default_factory=list)
    en_contra: list[str] = field(default_factory=list)

    @property
    def del_congreso(self) -> bool:
        """Al menos dos pruebas y ninguna en contra (la regla 2 del contrato)."""
        return len(self.a_favor) >= 2 and not self.en_contra


def pruebas_congreso(remitente: str = "", cargo: str = "", institucion: str = "", texto_membrete: str = "", documento: str = "",
                     tipo: str = "", confianza: str = "", tipo_origen: str = "") -> Pruebas:
    """Las pruebas de que un recibido lo envía el Congreso (pura). Solo miran QUIÉN ENVÍA: el remitente, su cargo, el
    membrete (el que leyó el prompt, `institucion`, y el del PDF, `texto_membrete`), la numeración del documento y el tipo
    que leyó el prompt. Nunca el destinatario, la vía ni el asunto (que nombran al Congreso porque el documento le llega).

    a) `tipo == congreso` (lo leyó el prompt o lo dedujo antes esta misma regla); b) el membrete o el cargo nombran una
    dependencia del Congreso o un cargo parlamentario; c) el remitente, su cargo o el membrete nombran al Congreso; d) el
    número del documento lleva las siglas del Congreso (…-CD, …-CS, …-CR). En contra: otro tipo con confianza alta; un
    membrete de otra entidad, organización o empresa."""
    p = Pruebas()
    if tipo == "congreso" and confianza != "baja":
        p.a_favor.append("el prompt lo leyó como del Congreso" if tipo_origen == "pegado" else
                         "una persona lo marcó como del Congreso" if tipo_origen == "persona" else "el remitente es del Congreso")
    elif tipo and tipo != "congreso" and confianza == "alta":
        p.en_contra.append(f"el remitente es {ETIQUETA_TIPO.get(tipo, tipo).lower()} (confianza alta)")
    dep = next((d for d in (_dependencia(institucion), _dependencia(texto_membrete), _dependencia(cargo, True),
                            _dependencia(remitente, True)) if d), "")
    if dep:
        p.a_favor.append(f"nombra «{dep}»")
    if any(_nombra_congreso(x) for x in (remitente, cargo, institucion, texto_membrete)):
        donde = ("el membrete" if _nombra_congreso(institucion) or _nombra_congreso(texto_membrete)
                 else "el cargo" if _nombra_congreso(cargo) else "el remitente")
        p.a_favor.append(f"{donde} nombra al Congreso")
    if _RE_SIGLAS_CONGRESO.search((documento or "").strip()):
        p.a_favor.append("el número lleva las siglas del Congreso")
    for texto in (institucion, texto_membrete):
        if texto and _RE_AJENO.search(normalizar(texto)) and not _nombra_congreso(texto) and not _dependencia(texto):
            linea = next((ln for ln in texto.split("\n") if _RE_AJENO.search(normalizar(ln))), texto)
            p.en_contra.append(f"el membrete es de otra entidad («{' '.join(linea.split())[:80]}»)")
            break
    return p


# --- el tipo de remitente cuando el prompt no lo dijo (puro) ---------------------------------------------------------

_RE_ORGANIZACION = re.compile(
    r"\b(sindicato|sindical|federacion|confederacion|asociacion|colectivo|frente|comite|gremio|colegio de|cooperativa|"
    r"comunidad campesina|comunidad nativa|rondas? campesinas?|central unica|cgtp|sutep|fentrasep|club|fundacion|ong|"
    r"parroquia|iglesia|junta de usuarios|junta vecinal|junta de estudiantes|movimiento|"
    r"organizacion|vaso de leche|comedor popular|mesa de concertacion)\b")
_RE_EMPRESA = re.compile(r"\b(s a c|s a|sac|eirl|e i r l|srl|s r l|empresa|consorcio|corporacion|compania|inversiones|contratistas)\b")
_RE_ENTIDAD = re.compile(
    r"\b(ministerio|ministr[oa]|viceministr[oa]|municipalidad|alcalde(sa)?|gobierno regional|gobernador(a)?|gerente (general )?regional|"
    r"gerencia regional|ugel|direccion regional|diresa|red de salud|hospital|unidad ejecutora|instituto nacional|"
    r"superintendencia|contraloria|defensoria|fiscalia|poder judicial|jurado nacional|onpe|reniec|inei|sunat|sunafil|"
    r"presidencia del consejo de ministros|pcm|universidad nacional|prefectura|policia|ejercito|procuraduria|"
    r"programa nacional|organismo|autoridad nacional|servicio nacional|essalud|banco de la nacion|agencia de|"
    r"tribunal|corte superior|juzgado|direccion general|oficina general|subprefect\w*)\b")
_RE_PARTICULAR = re.compile(r"\b(cesante|jubilad[oa]|ciudadan[oa]|por derecho propio|identificad[oa] con dni|con dni|dni n)\b")


def deducir_tipo(remitente: str = "", cargo: str = "", texto_membrete: str = "", institucion: dict | None = None,
                 congreso: Pruebas | None = None) -> tuple[str, str, str]:
    """(tipo, confianza, evidencia) del remitente por reglas deterministas cuando el prompt no lo dijo (pura). En orden: el
    Congreso con sus dos pruebas; lo que dice de sí un particular (cesante, ciudadano, DNI); las palabras del membrete, el
    remitente y su cargo (una organización antes que la entidad que nombra: «Sindicato… del Ministerio de Salud»); la
    institución del directorio a la que está vinculado (`institucion`: {nombre, tipo, del_congreso}); una persona sin cargo
    ni membrete, particular. Sin nada de eso: ('', 'baja', motivo)."""
    if congreso is not None and congreso.del_congreso:
        return "congreso", "alta", "; ".join(congreso.a_favor)
    junto = normalizar("\n".join(x for x in (texto_membrete, remitente, cargo) if x))
    m = _RE_PARTICULAR.search(normalizar(f"{remitente} {cargo}"))
    if m:
        return "particular", "media", f"el remitente se presenta como {m.group(1)}"
    for tipo, regla in (("organizacion", _RE_ORGANIZACION), ("empresa", _RE_EMPRESA), ("entidad_publica", _RE_ENTIDAD)):
        m = regla.search(junto)
        if m:
            donde = "el membrete" if texto_membrete and regla.search(normalizar(texto_membrete)) else "el remitente o su cargo"
            return tipo, "media", f"{donde} dice «{m.group(1)}»"
    if institucion and not institucion.get("del_congreso"):
        tipo = {"organizacion": "organizacion", "empresa": "empresa"}.get(str(institucion.get("tipo") or ""), "entidad_publica")
        return tipo, "media", f"vinculado en el directorio a {institucion.get('nombre') or 'su institución'}"
    from punku.entradas import es_nombre_de_persona

    if remitente and es_nombre_de_persona(remitente) and not cargo.strip() and not texto_membrete.strip():
        return "particular", "baja", "una persona sin cargo ni membrete"
    return "", "baja", "no se pudo deducir quién envía: ni el prompt ni el membrete ni el directorio lo dicen"


# --- el tema del chat (puro) ------------------------------------------------------------------------------------------

TEMAS_CHAT = ("recibidos", "recibidos-region", "recibidos-fisico", "recibidos-congreso",
              "respuestas-pedidos", "respuestas-congreso", "respuestas-externas")

# El nombre visible de cada uno (2026-11-13, el selector de la ficha): los de fábrica de Rimay (`rimay/chat.py`,
# `ESTRUCTURA` y `NOMBRES_RECIBIDOS`), para que quien registra elija sin conocer las claves. «Región» lleva el
# departamento de la entidad, como en el chat.
NOMBRE_TEMA = {
    "recibidos": "Recibidos · Nacional",
    "recibidos-region": "Recibidos · Región",
    "recibidos-fisico": "Recibidos · En físico",
    "recibidos-congreso": "Recibidos · Internos (Congreso)",
    "respuestas-pedidos": "Respuestas · Pedidos de información",
    "respuestas-congreso": "Respuestas · Del Congreso",
    "respuestas-externas": "Respuestas · De entidades externas",
}


def nombre_tema(clave: str, departamento_despacho: str = "") -> str:
    """El nombre visible de un tema de lo recibido (puro); una clave que no es de lo recibido, tal cual."""
    nombre = NOMBRE_TEMA.get(clave, clave)
    return f"{nombre} {departamento_despacho}" if clave == "recibidos-region" and departamento_despacho else nombre


@dataclass
class Tema:
    """El tema del chat que le toca a un recibido, por qué, y si no se pudo decidir con seguridad (`revision`)."""
    tema: str
    motivo: str
    revision: bool = False
    tipo: str = ""
    sede: str = ""


def _extra(e) -> dict:
    return dict(getattr(e, "ficha_extra", None) or {})


def decidir(e, departamento_despacho: str = "") -> Tema:
    """El tema del chat de un recibido con la regla del contrato, en orden (pura):

    1. lo que eligió una persona (`ficha_extra.tema_chat`) manda;
    2. las respuestas a lo que enviamos (de un pedido, del Congreso o de una entidad externa);
    3. «Internos» SOLO con dos pruebas del Congreso y ninguna en contra (`pruebas_congreso`); con una o contradichas, se
       marca para revisar y sigue;
    4. «En físico» SOLO si una persona confirmó que llegó impreso (`recibido_impreso`);
    5. «Región» si la SEDE de quien envía es el departamento de la entidad (sin sede, el departamento del que trata);
    6. «Nacional»: lo demás."""
    extra = _extra(e)
    elegido = str(extra.get("tema_chat") or "")
    tipo = tipo_valido(extra.get("remitente_tipo"))
    sede = departamento_valido(extra.get("remitente_departamento"))
    if elegido in TEMAS_CHAT:
        return Tema(elegido, "lo eligió una persona", tipo=tipo, sede=sede)
    pr = pruebas_congreso(getattr(e, "remitente", "") or "", getattr(e, "remitente_cargo", "") or "",
                          str(extra.get("remitente_institucion") or ""), membrete(getattr(e, "texto", "") or ""),
                          getattr(e, "documento", "") or "", tipo, str(extra.get("remitente_tipo_confianza") or ""),
                          str(extra.get("remitente_tipo_origen") or ""))
    congreso = pr.del_congreso
    dudosa = (bool(pr.a_favor) and not congreso) or (tipo == "congreso" and not congreso)
    duda = ""
    if dudosa:
        duda = ("No es Internos: " + ("solo una prueba del Congreso (" + "; ".join(pr.a_favor) + ")" if pr.a_favor and not pr.en_contra
                                      else "las pruebas se contradicen (" + "; ".join([*pr.a_favor, *pr.en_contra]) + ")"))
    if getattr(e, "pedido", "") or getattr(e, "categoria", "") == "respuesta" or getattr(e, "responde_a_documento_id", None):
        if getattr(e, "pedido", ""):
            return Tema("respuestas-pedidos", "responde un pedido de información de la entidad", tipo=tipo, sede=sede)
        if congreso:
            return Tema("respuestas-congreso", "responde a lo que enviamos y lo envía el Congreso: " + "; ".join(pr.a_favor),
                        tipo=tipo, sede=sede)
        return Tema("respuestas-externas", "responde a lo que enviamos" + (f". {duda}" if duda else ""), dudosa, tipo, sede)
    if congreso:
        return Tema("recibidos-congreso", "Internos: " + "; ".join(pr.a_favor), tipo=tipo or "congreso", sede=sede)
    if extra.get("recibido_impreso") is True:
        return Tema("recibidos-fisico", "En físico: quien lo registró confirmó que llegó impreso" + (f". {duda}" if duda else ""),
                    dudosa, tipo, sede)
    despacho = departamento_valido(departamento_despacho) or (departamento_despacho or "").strip()
    if sede:
        region = bool(despacho) and normalizar(sede) == normalizar(despacho)
        fuente = str(extra.get("remitente_departamento_fuente") or "")
        motivo = f"la sede de quien envía es {sede}" + (f" (por {fuente})" if fuente else "")
    else:
        trata = (getattr(e, "departamento", "") or "").strip()
        region = bool(despacho and trata) and normalizar(trata) == normalizar(despacho)
        motivo = (f"sin sede de quien envía, el documento trata de {trata}" if trata
                  else "no se sabe la sede de quien envía")
    tema = "recibidos-region" if region else "recibidos"
    nombre = f"Región {despacho}" if region else "Nacional"
    if not tipo:   # sin saber quién envía, el tema no es seguro (2026-11-11): se revisa
        duda = ". ".join(x for x in (duda, "Falta el tipo de remitente: " + str(extra.get("remitente_tipo_motivo")
                                                                                  or "ni el prompt ni la regla lo dijeron")) if x)
    return Tema(tema, f"{nombre}: {motivo}" + (f". {duda}" if duda else ""), dudosa or not tipo, tipo, sede)


# --- ¿parece un escaneo? (pura) ---------------------------------------------------------------------------------------

_RE_NOMBRE_ESCANER = re.compile(r"^(scan|scanned|escaneo|escaneado|img|image|dsc|pxl|camscanner|cam scanner|whatsapp image|"
                                r"documento escaneado|doc\d)", re.I)


def parece_escaneo(nombre: str = "", texto: str = "", via: str = "", indicio_impreso=None, formato: str = "pdf") -> tuple[bool, str]:
    """(¿hay que preguntar si llegó impreso?, por qué) (pura): un PDF sin texto propio en la primera página, el nombre que
    pone un escáner o un celular («Scan…», «IMG_…»), la pista del prompt (`indicio_impreso`) o la vía (a mano, mesa de
    partes)."""
    if indicio_impreso is True:
        return True, "el resultado del prompt dice que parece entregado en papel"
    if via in ("mano", "mesa_partes"):
        return True, "llegó por mesa de partes o a mano"
    tallo = re.sub(r"^\d{6,8}[\s_\-]+", "", (nombre or "").strip())
    if _RE_NOMBRE_ESCANER.match(tallo):
        return True, "el nombre del archivo es de un escáner o un celular"
    if (formato or "pdf").lower() in ("jpg", "jpeg", "png", "webp", "tif", "tiff", "bmp", "gif", "heic"):
        return True, "llegó como foto"
    if (formato or "pdf").lower() == "pdf" and len(re.sub(r"\s+", "", primera_pagina(texto))) < 40:
        return True, "el PDF no tiene texto propio (es un escaneo)"
    return False, ""


# --- lo que se completa con el directorio (async) ---------------------------------------------------------------------


def _del_congreso_en(inst: dict | None, por_id: dict[int, dict]) -> bool:
    """¿La institución es el Congreso o depende de él (por su cadena de `parent_id`)? (pura)."""
    vistos = set()
    while inst and inst.get("id") not in vistos:
        vistos.add(inst.get("id"))
        if _nombra_congreso(str(inst.get("nombre") or "")) or normalizar(str(inst.get("siglas") or "")) in ("cr", "cd", "cs"):
            return True
        inst = por_id.get(inst.get("parent_id")) if inst.get("parent_id") else None
    return False


def vinculo_confirmado(inst: dict | None, *textos: str) -> bool:
    """¿El texto del recibido confirma su vínculo con esa institución del directorio? Su nombre o sus siglas (3 letras o más)
    aparecen en el remitente, el cargo, el membrete o el número del documento (pura). Un vínculo sin eco en el texto (el
    cruce lo sacó del destinatario o de la entidad de la que habla) no da ni el tipo ni la sede."""
    if not inst:
        return False
    junto = f" {normalizar(' '.join(t or '' for t in textos))} "
    nombre, siglas = normalizar(str(inst.get("nombre") or "")), normalizar(str(inst.get("siglas") or ""))
    return bool((len(nombre) >= 8 and f" {nombre} " in junto) or (len(siglas) >= 3 and f" {siglas} " in junto))


async def instituciones_del_directorio() -> dict[int, dict]:
    """{id: {id, nombre, siglas, tipo, departamento, parent_id, del_congreso}} de «directorio.v1».instituciones; sin
    directorio, {}."""
    from tiqsi.modulo import opcional

    try:
        d = opcional("directorio.v1")
        if d is None or "instituciones" not in dir(d):
            return {}
        por_id = {int(i["id"]): dict(i) for i in await d.instituciones()}
    except Exception:  # noqa: BLE001 — sin directorio (o fuera de un anfitrión) se decide con el texto
        return {}
    for i in por_id.values():
        i["del_congreso"] = _del_congreso_en(i, por_id)
    return por_id


async def departamento_de_lugar(lugar: str) -> str:
    """El departamento de un lugar escrito («Huamanga», «Lima»): el nombre de un departamento o de una ciudad conocida; si
    no, «directorio.v1».ubigeo cuando el lugar es una provincia o un departamento (no un distrito suelto, que el catálogo
    resolvería con el departamento de la entidad ante un nombre repetido)."""
    directo = departamento_valido(lugar)
    if directo or not lugar:
        return directo
    from tiqsi.modulo import opcional

    try:
        d = opcional("directorio.v1")
        if d is None or "ubigeo" not in dir(d):
            return ""
        r = await d.ubigeo(lugar)
    except Exception:  # noqa: BLE001 — sin lugar no se pierde nada: queda sin sede
        return ""
    if r and normalizar(lugar) in (normalizar(r.get("provincia") or ""), normalizar(r.get("departamento") or "")):
        return departamento_valido(r.get("departamento")) or str(r.get("departamento") or "")
    return ""


async def completar(e, instituciones: dict[int, dict] | None = None, simular: bool = False) -> dict:
    """Lo que falta del remitente de un recibido, por reglas deterministas: su tipo (si el prompt o una persona no lo
    dijeron) y su sede (el lugar de la fecha del documento o el departamento de su institución en el directorio). Lo
    escribe en `ficha_extra` con su origen «deducido» (salvo `simular`) y → lo deducido ({} si nada)."""
    extra = _extra(e)
    nuevo: dict = {}
    insts = instituciones if instituciones is not None else await instituciones_del_directorio()
    inst = insts.get(getattr(e, "remitente_institucion_id", None) or -1)
    texto_m = membrete(getattr(e, "texto", "") or "")
    remitente, cargo = getattr(e, "remitente", "") or "", getattr(e, "remitente_cargo", "") or ""
    if inst and not inst.get("del_congreso") and not vinculo_confirmado(
            inst, remitente, cargo, texto_m, str(extra.get("remitente_institucion") or ""), getattr(e, "documento", "") or ""):
        inst = None
    if not tipo_valido(extra.get("remitente_tipo")):
        pr = pruebas_congreso(remitente, cargo, str(extra.get("remitente_institucion") or ""), texto_m, getattr(e, "documento", "") or "")
        # El directorio cuenta como prueba del Congreso solo si el remitente no es, él mismo, el nombre del Congreso (el
        # vínculo salió de ese mismo texto: REC id 136, «Congreso de la República» puesto como remitente).
        if inst and inst.get("del_congreso") and not _nombra_congreso(remitente):
            pr.a_favor.append(f"vinculado en el directorio a {inst.get('nombre')}")
        tipo, confianza, evidencia = deducir_tipo(remitente, cargo, texto_m or str(extra.get("remitente_institucion") or ""),
                                                  inst, pr)
        if tipo:
            nuevo.update(remitente_tipo=tipo, remitente_tipo_confianza=confianza, remitente_tipo_origen="deducido")
            if not extra.get("remitente_evidencia"):
                nuevo["remitente_evidencia"] = evidencia[:400]
        else:
            nuevo["remitente_tipo_motivo"] = evidencia
    if not departamento_valido(extra.get("remitente_departamento")):
        sede, de_donde = await departamento_de_lugar(lugar_de_la_fecha(getattr(e, "texto", "") or "")), "la fecha del documento"
        tipo_final = tipo_valido(nuevo.get("remitente_tipo") or extra.get("remitente_tipo"))
        # La institución del directorio no da la sede de un particular (su vínculo suele ser la entidad de la que habla).
        if not sede and inst and not inst.get("del_congreso") and tipo_final != "particular":
            sede, de_donde = departamento_valido(inst.get("departamento")), f"el directorio ({inst.get('nombre')})"
        if sede:
            nuevo.update(remitente_departamento=sede, remitente_departamento_origen="deducido",
                         remitente_departamento_fuente=de_donde)
    if nuevo and not simular:
        e.ficha_extra = {**extra, **nuevo}
    return nuevo
