"""BANDEJA DE ENTRADA (2026-10-06): documentos RECIBIDOS (modelos.Entrada).

La brecha que cierra: lo que llega al despacho —cartas de gremios, pedidos de
municipios, invitaciones, citaciones, respuestas de entidades— quedaba sin registro,
sin responsable y sin plazo; el equipo pegaba a mano «fichas» (remitente, fecha, n.º
STD, asunto) en el chat. Aquí esa ficha sale sola del PDF y queda como un registro con
estado.

Tres partes:

1. FICHA AUTOMÁTICA (puras, probadas en tests/test_entradas.py): del nombre del
   archivo y del texto del PDF se leen, por reglas deterministas, el número de
   registro STD, la fecha, el documento de origen («Oficio N° …»), el asunto, la
   referencia, la clase (oficio, carta, invitación…), el tipo de atención que pide y
   el remitente (cruzado con el directorio). Sin modelos de IA ni dependencias nuevas:
   el texto lo da `pdftotext` (poppler, el mismo del conteo de folios).
2. DUPLICADOS: por huella (SHA-256 del PDF) y por número STD. Avisa y no duplica.
3. CONCILIACIÓN con los documentos propios: un oficio que cita en su Referencia el
   número STD (o el número del documento de origen) de una entrada queda vinculado a
   ella (`relaciones`: `doc:N` → `entrada:M`, tipo `responde`); cuando ese oficio se
   firma o se envía, la entrada pasa a «respondida». Además, el aviso de plazo vencido.
4. EL RESUMEN DEL GRUPO (puras): el mensaje que el equipo escribe con el prompt de
   recepción se pega en la ficha y la llena; si es AGENDA, propone el evento.
5. WORD E IMÁGENES A PDF y UNIÓN de las partes de un mismo envío en un solo PDF.
6. EL PROYECTO DE LEY QUE TRAE UN RECIBIDO (prompt 25, 2026-11-03): la ficha leída del pegado se guarda en el
   recibido y se cuenta por la bandeja (`entrada.proyecto_ley`: el canal Proyectos de ley y el grupo de Telegram).
"""

from __future__ import annotations

import hashlib
import logging
import re
import subprocess
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import or_, select

from punku.texto import sin_gritos
from sqlalchemy.ext.asyncio import AsyncSession

log = logging.getLogger("qillqa.entradas")

ESTADOS = ("nueva", "en_atencion", "respondida", "archivada")
ESTADOS_ABIERTOS = ("nueva", "en_atencion")
ATENCIONES = ("responder", "agendar", "emitir_opinion", "interceder", "conocimiento")
# La CLASE es el tipo documental en sentido estricto, la FORMA del documento (2026-11-08, Edison: «“respuesta a un pedido
# de información” no es un tipo documental como oficio o memorando»); de qué trata lo dice `tipo_documental` (la materia,
# punku/tipologia.yml).
CLASES = ("oficio", "memorando", "carta", "solicitud", "invitacion", "citacion", "comunicado", "informe", "informe_tecnico", "acta", "resolucion",
          "expediente_tecnico", "contrato", "proyecto_ley", "hoja_calculo", "presentacion", "fotografia", "otro")

def normalizar_asunto(texto: str) -> str:
    """El asunto LITERAL pero sin gritar (2026-11-08, Edison: «debe ser el mismo asunto sin resumir ni cambiar, pero no todo en
    mayúscula»): `texto.sin_gritos` en modo oración; un asunto normal no se toca."""
    return sin_gritos(texto, "oracion")
# Qué es para el despacho (2026-10-18, Edison: «distinguir comunicaciones nuevas, respuestas a oficios previos,
# invitaciones, seguimiento de expedientes, respuestas de instituciones o gremios, anexos e informes»).
# `proyecto_ley` (2026-11-03): trae una propuesta o un proyecto de ley; su ficha la hace el prompt 25 («Proyecto de ley»).
CATEGORIAS = ("comunicacion", "respuesta", "invitacion", "seguimiento", "pronunciamiento", "anexo", "proyecto_ley")
# Las series propias y cómo las nombra un documento ajeno en su referencia («Oficio N.° 0123-2026-…»).
SERIES_PROPIAS = {
    "oficio multiple": "OM", "oficio múltiple": "OM", "oficio": "OF", "memorando": "MEM", "memorándum": "MEM",
    "carta": "CARTA", "informe": "INF", "solicitud": "SOL", "acta": "ACT",
    "of": "OF", "om": "OM", "mem": "MEM", "car": "CARTA", "inf": "INF", "sol": "SOL", "act": "ACT",
}
# `mesa_virtual`: lo presentado por la página pública de la mesa de partes virtual (2026-10-12, servicios/mesa_virtual.py).
# `telegram` y `whatsapp` (2026-11-07): lo que llega por esos canales (el puente de Telegram de Rimay; docs/arquitectura.md §Laboratorio).
VIAS = ("std", "correo", "mesa_partes", "mano", "otro", "mesa_virtual", "telegram", "whatsapp")
ETIQUETA_VIA = {"correo": "Correo", "mesa_partes": "Mesa de partes física", "mesa_virtual": "Mesa de partes virtual",
                "std": "STD del Congreso", "whatsapp": "WhatsApp", "telegram": "Telegram", "mano": "Entregado en mano", "otro": "Otro"}

# EL REGISTRO REVISADO ANTES DE REGISTRAR (2026-11-14, Edison; Qillqa docs/plataforma/propuesta-registro-recibidos.md).
# A quién va dirigido (columna `dirigido`): lo que no va al despacho y se nos manda para conocimiento, revisión o
# consideración, y la distribución masiva en que el despacho es uno más.
DIRIGIDOS = ("despacho", "copia", "traslado", "masivo")
ETIQUETA_DIRIGIDO = {"despacho": "Al despacho", "copia": "Con copia al despacho", "traslado": "Se nos remite",
                     "masivo": "Distribución masiva"}
FINALIDADES = ("conocimiento", "revision", "consideracion", "opinion")
ETIQUETA_FINALIDAD = {"conocimiento": "para conocimiento", "revision": "para revisión", "consideracion": "para consideración",
                      "opinion": "para opinión"}
# Desde cuántos destinatarios un correo es una distribución masiva aunque el prompt no lo diga.
MASIVO_DESDE = 80
# Qué es en realidad (`ficha_extra.naturaleza`), para el aviso: no todo lo que invita es una solicitud de reunión.
NATURALEZAS = ("invitacion_evento", "invitacion_actividad", "invitacion_ceremonia", "solicitud_reunion", "citacion", "pedido",
               "informacion", "denuncia", "respuesta", "proyecto_ley", "otro")
ETIQUETA_NATURALEZA = {
    "invitacion_evento": "Invitación a un evento", "invitacion_actividad": "Invitación a una actividad",
    "invitacion_ceremonia": "Invitación a una ceremonia", "solicitud_reunion": "Solicitud de reunión", "citacion": "Citación",
    "pedido": "Pedido al despacho", "informacion": "Información", "denuncia": "Denuncia o queja", "respuesta": "Respuesta",
    "proyecto_ley": "Proyecto de ley", "otro": "Otro",
}
# Qué hace una respuesta a lo nuestro (`ficha_extra.respuesta_tipo`): no toda responde un pedido de información.
RESPUESTA_TIPOS = ("autoriza", "confirma", "informa", "atiende", "parcial", "niega", "deriva", "prorroga", "acusa_recibo",
                   "pide_datos", "otro")
ETIQUETA_RESPUESTA_TIPO = {
    "autoriza": "Autoriza", "confirma": "Confirma", "informa": "Informa", "atiende": "Atiende lo pedido",
    "parcial": "Atiende en parte", "niega": "Lo niega", "deriva": "Lo deriva", "prorroga": "Pide más plazo",
    "acusa_recibo": "Acusa recibo", "pide_datos": "Pide más datos", "otro": "Otra respuesta",
}
# La prioridad del aviso que fija una persona (`ficha_extra.aviso_prioridad`); sin ella, la regla del plazo.
PRIORIDADES_AVISO = ("alta", "media", "informativo")

ETIQUETA_ESTADO = {"nueva": "Nueva", "en_atencion": "En atención", "respondida": "Respondida", "archivada": "Archivada"}
ETIQUETA_ATENCION = {
    "responder": "Responder", "agendar": "Agendar", "emitir_opinion": "Emitir opinión",
    "interceder": "Interceder", "conocimiento": "Para conocimiento",
}

# Estados del oficio propio con los que la entrada ya se da por respondida.
ESTADOS_DOC_RESPONDE = {"FIRMADO", "ENVIADO", "OBSERVADO_ENVIADO"}

# CÓMO ATIENDE el despacho un recibido con un documento propio (2026-11-08, Edison: «no respondimos directamente: enviamos
# un documento a otra institución para que responda; y otro caso: que esas instituciones nos respondan y luego respondamos
# nosotros»). El rol de cada documento vinculado vive en `ficha_extra.roles_vinculo` ({doc_id: rol}); sin rol, «respuesta».
#   respuesta: nuestro documento responde al remitente (lo de siempre; al firmarse o enviarse, el recibido queda respondido);
#   traslado:  lo enviamos a OTRA entidad para que ella atienda o responda al remitente (al firmarse o enviarse, el recibido
#              queda atendido por traslado; se sigue si esa entidad responde);
#   consulta:  pedimos a otra entidad información u opinión ANTES de responder (no cierra el recibido: falta la respuesta).
ROLES_VINCULO = {"respuesta": "Responde al remitente", "traslado": "Traslado a otra entidad", "consulta": "Consulta antes de responder"}


def roles_vinculo(entrada) -> dict[int, str]:
    """{doc_id: rol} de los documentos propios vinculados a un recibido (sin rol guardado, «respuesta»)."""
    crudo = ((getattr(entrada, "ficha_extra", None) or {}).get("roles_vinculo") or {})
    return {int(k): v for k, v in crudo.items() if str(k).isdigit() and v in ROLES_VINCULO}


def rol_de(entrada, doc_id: int) -> str:
    return roles_vinculo(entrada).get(int(doc_id), "respuesta")


def forma_atencion(entrada) -> str:
    """«respuesta», «traslado», «consulta» o '' : cómo se está atendiendo (lo muestran la bandeja y la cabecera)."""
    if entrada.respuesta_documento_id and rol_de(entrada, entrada.respuesta_documento_id) == "respuesta":
        return "respuesta"
    roles = set(roles_vinculo(entrada).values())
    return "traslado" if "traslado" in roles else "consulta" if "consulta" in roles else ""

MAX_PDF = 40 * 1024 * 1024  # 40 MB por archivo (un oficio con anexos rara vez pasa de 10)
DIAS_POR_VENCER = 2


# --- texto comparable -------------------------------------------------------------------


# A QUÉ TEMA DEL CHAT VA un recibido (2026-11-09, Edison: «todo pasa por nuestra Mesa de Partes y allá se organiza y decide
# a cuál de los temas manda»; reforzado el 2026-11-11, el contrato común de los temas: «no podemos confundirnos»). La regla
# vive en punku/remitente.py (`decidir`): las respuestas aparte; «Internos» solo con dos pruebas del Congreso; «En físico»
# solo confirmado por una persona; «Región» por la SEDE de quien envía; lo demás, «Nacional». Quien registra puede
# cambiarlo (`ficha_extra.tema_chat`). Las claves son las de los temas de Rimay.
from punku.remitente import TEMAS_CHAT  # noqa: E402


def del_congreso(*textos: str) -> bool:
    """¿Lo envía el propio Congreso? Dos pruebas, como en el tema (2026-11-11): el remitente y su cargo deben nombrar a la
    vez una dependencia o un cargo parlamentario y al Congreso; «Presidente del Congreso Nacional del SUTEP» no lo es (puro)."""
    from punku import remitente

    return remitente.pruebas_congreso(*(list(textos) + ["", ""])[:2]).del_congreso


def decidir_tema(e, departamento_despacho: str = ""):
    """El tema con su motivo y si hay que revisarlo (`remitente.Tema`; puro)."""
    from punku import remitente

    return remitente.decidir(e, departamento_despacho)


def tema_chat(e, departamento_despacho: str = "") -> str:
    """La clave del tema del chat de un recibido (puro; ver `TEMAS_CHAT` y `remitente.decidir`)."""
    return decidir_tema(e, departamento_despacho).tema


def tema_chat_de(e) -> str:
    from punku.config import config

    return tema_chat(e, config.departamento_despacho)


def tipo_remitente_de(e) -> str:
    """El tipo de remitente guardado (lo leyó el prompt, lo dedujo la regla o lo puso una persona); '' sin dato (puro)."""
    from punku import remitente

    return remitente.tipo_valido((getattr(e, "ficha_extra", None) or {}).get("remitente_tipo"))


def normalizar(texto: str) -> str:
    """minúsculas, sin tildes ni signos, espacios simples."""
    t = unicodedata.normalize("NFKD", (texto or "").replace("º", "°")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


# La búsqueda de la lista sin tildes (2026-11-13, un día solo con el celular: «Ayacucho» no hallaba «AYACUCHO»
# acentuado ni «telefono» a «teléfono»). La base no tiene la extensión unaccent: la columna se compara con
# translate(lower(col), CON_TILDE, SIN_TILDE) y el término se normaliza aquí con la MISMA tabla.
CON_TILDE = "áéíóúüñàèìòù"
SIN_TILDE = "aeiouunaeiou"
_TILDES = str.maketrans(CON_TILDE, SIN_TILDE)
_BORDES = ",;:.«»“”‘’\"'()[]¿?¡!"


# Las palabras que no deciden nada (2026-12-03, Edison: «frente de defensa del agua» no hallaba nada): si se exigen
# TODAS, basta que el recibido diga «Frente de Defensa de la Vida y el Agua» para quedar fuera, porque no dice «del».
# Se descartan solo mientras quede otra cosa que buscar: «de» a secas sigue buscando «de».
VACIAS = frozenset(
    "a al ante bajo cada como con contra cual cuales cuando de del desde donde e el ella ellas ellos en entre era "
    "eran es esa esas ese eso esos esta estas este esto estos fue fueron ha han hasta la las le les lo los mas me mi "
    "mis ni no nos o os para pero por porque que quien quienes se segun ser si sin sobre son su sus te tras tu tus "
    "un una unas uno unos y ya yo".split()
)

# Lo entrecomillado se busca entero: «"frente de defensa"» es un solo término, con sus espacios.
_FRASE = re.compile(r'[«"\u201c]([^»"\u201d]{2,120})[»"\u201d]')


def termino_de_busqueda(bruto: str) -> str:
    """Un término como lo compara la base: minúsculas, sin tildes, espacios simples y sin signos en los bordes (pura)."""
    return re.sub(r"\s+", " ", (bruto or "").lower().translate(_TILDES)).strip(_BORDES + " ")


def palabras_de_busqueda(q: str, maximo: int = 10) -> list[str]:
    """Los términos de lo buscado, en minúsculas y sin tildes como los compara la base, sin los signos de sus bordes ni
    repetidos, hasta `maximo` (pura): «Oficio, AYACUCHO ayacucho» → ['oficio', 'ayacucho'].

    Lo entrecomillado viaja entero («frente de defensa» es un término con espacios) y las palabras que no deciden nada
    (`VACIAS`) se descartan mientras quede otra cosa que buscar."""
    salida: list[str] = []
    for m in _FRASE.finditer(q or ""):
        frase = termino_de_busqueda(m.group(1))
        if frase and frase not in salida:
            salida.append(frase)
    sueltas: list[str] = []
    for bruta in _FRASE.sub(" ", q or "").split():
        p = termino_de_busqueda(bruta)
        if p and p not in sueltas:
            sueltas.append(p)
    for p in ([x for x in sueltas if x not in VACIAS] or sueltas):
        if p not in salida:
            salida.append(p)
    return salida[:maximo]


def ignoradas_de_busqueda(q: str) -> list[str]:
    """Las palabras sueltas de lo buscado que `palabras_de_busqueda` descartó por no decidir nada (pura): se le dicen a
    quien busca, para que entienda por qué «del» no estrechó la lista."""
    quedan = set(palabras_de_busqueda(q, maximo=10 ** 6))
    sueltas = dict.fromkeys(termino_de_busqueda(b) for b in _FRASE.sub(" ", q or "").split())
    return [p for p in sueltas if p and p not in quedan]


_REGISTRO_BUSCADO = re.compile(r"^(?:(rec|mpv)-?)?(\d{4})-?(\d{1,5})$")


def registro_buscado(palabra: str) -> tuple[str, int, int] | None:
    """La palabra como número de registro (pura): «rec-2026-00012», «rec202600012» o «2026-12» → ('rec', 2026, 12);
    «mpv-2026-00003» → ('mpv', 2026, 3); lo demás, None."""
    m = _REGISTRO_BUSCADO.match(palabra or "")
    if not m or (m.group(1) is None and "-" not in palabra):
        return None
    return (m.group(1) or "rec", int(m.group(2)), int(m.group(3)))


def es_numero(texto) -> bool:
    """Solo cifras del 0 al 9 (2026-11-10): `str.isdigit()` acepta «²», que `int()` rechaza en inglés (pura)."""
    return isinstance(texto, str) and texto.isascii() and texto.isdigit()


_SI = ("si", "true", "1")
_NO = ("no", "false", "0", "")


def si_no(valor, nombre: str) -> bool:
    """Un filtro de sí o no como lo manda el bot (2026-11-10): verdadero, falso, 1, 0 o el texto «sí», «no», «true»,
    «false»; vacío o None es no. Lo demás, `ValueError` con el nombre del filtro: «no» nunca vale por sí (pura)."""
    if valor is None or isinstance(valor, bool):
        return bool(valor)
    if isinstance(valor, int) and valor in (0, 1):
        return bool(valor)
    texto = normalizar(valor) if isinstance(valor, str) else None
    if texto in _SI:
        return True
    if texto in _NO:
        return False
    raise ValueError(f"El filtro «{nombre}» va con sí o no: «{valor}» no lo es.")


def _espacios(texto: str) -> str:
    return re.sub(r"\s+", " ", texto or "").strip()


# --- 1. ficha automática (puras) --------------------------------------------------------

# «2437652-OFICIO-…pdf», «2437652_carta.pdf», «2437652 Oficio.pdf»: 6 a 8 cifras al principio.
_RE_STD_NOMBRE = re.compile(r"^\s*(\d{6,8})(?=[\s_\-.(]|$)")
# «Registro STD N° 2437652», «N° de registro: 2437652», «Expediente STD 2437652», «STD: 2437652».
_RE_STD_TEXTO = re.compile(
    r"(?:\bS\.?\s?T\.?\s?D\.?\b|\bregistro\b|\breg\.|\bexpediente\b|\bexp\.|\bhoja\s+de\s+tr[aá]mite\b|\bH\.?\s?T\.?\b)"
    r"[^\d\n]{0,25}?(\d{6,8})\b",
    re.I,
)
_RE_COPIA = re.compile(r"\s*\(\d{1,3}\)\s*$")


def nombre_limpio(nombre: str) -> str:
    """El nombre del archivo sin el sufijo de descarga repetida: «x (1).pdf» → «x.pdf»."""
    p = Path(nombre or "")
    return f"{_RE_COPIA.sub('', p.stem).strip()}{p.suffix}"


def tallo_de_nombre(nombre: str) -> str:
    """El nombre del archivo como texto: sin la extensión, el sufijo de descarga ni el n.º STD del principio, con los
    guiones y subrayados como espacios («2437652_Scan2026.pdf» → «Scan2026») (pura)."""
    tallo = _RE_STD_NOMBRE.sub("", Path(nombre_limpio(nombre or "")).stem).strip(" -_")
    return _espacios(re.sub(r"[_\-]+", " ", tallo))


# El nombre que pone una máquina (el escáner, la cámara, el celular, el navegador), ya normalizado: nunca dice nada del
# documento. Una palabra de estas (o ninguna) y lo demás cifras.
_RE_NOMBRE_GENERICO = re.compile(
    r"(scan|scanned|escaneo|escaneado|escanear|img|image|imagen|foto|photo|dsc|pxl|camscanner|cam scanner|whatsapp|doc|"
    r"documento|document|archivo|file|adjunto|attachment|nuevo|new|sin titulo|untitled|copia|captura|screenshot|pdf|"
    r"print|impresion)?[\s\d]*")


def nombre_generico(nombre: str) -> bool:
    """¿El nombre del archivo es de los que pone una máquina («Scan20261110123940», «IMG_2045», «documento-3», «WhatsApp
    Image 2026-11-10 at 12.30.11», «20261110_123940»)? (pura)."""
    tallo = normalizar(tallo_de_nombre(nombre))
    tallo = _espacios(re.sub(r"\b(at|de|del|from|image|imagen|pdf|video)\b", " ", tallo))
    return bool(tallo) and (bool(_RE_NOMBRE_GENERICO.fullmatch(tallo)) or not re.search(r"[a-z]{3}", tallo))


def asunto_es_nombre(asunto: str, nombre: str, origen: str = "") -> bool:
    """¿El «asunto» es en realidad el nombre del archivo? (2026-11-10, Edison: REC-2026-00110 salió con el asunto
    «Scan20261110123940»). El nombre de un archivo NUNCA es el asunto: lo que leyó la regla (`origen` documento o vacío)
    y coincide con el nombre no vale; lo que trajo el prompt (`pegado`) y coincide solo deja de valer si el nombre es de
    los que pone una máquina (un escáner, una cámara o el STD; quien nombró el archivo con su asunto no se contradice). Lo que
    puso una persona, manda
    (pura)."""
    a = normalizar(asunto or "")
    if not a or origen == "persona" or not nombre:
        return False
    if a not in {normalizar(tallo_de_nombre(nombre)), normalizar(Path(nombre_limpio(nombre)).stem)} - {""}:
        return False
    # El nombre con que el STD descarga («2469499-OFICIO-001102-2026-JEF-20261015.pdf») también lo pone una máquina
    # (2026-11-12: cinco recibidos tenían por asunto ese nombre sin el número de registro).
    return origen != "pegado" or nombre_generico(nombre) or bool(_RE_STD_NOMBRE.match(Path(nombre_limpio(nombre)).stem))


def extraer_std(nombre: str, texto: str = "") -> str:
    """Número de registro STD: primero el prefijo del nombre (así lo descarga el STD);
    si no, el que el texto rotula como registro, expediente o STD."""
    m = _RE_STD_NOMBRE.match(Path(nombre_limpio(nombre)).stem)
    if m:
        return m.group(1)
    m = _RE_STD_TEXTO.search(texto or "")
    return m.group(1) if m else ""


MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "setiembre": 9, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}
_RE_FECHA_LARGA = re.compile(
    r"\b(\d{1,2})\s*(?:de\s+)?(" + "|".join(MESES) + r")\s+(?:de[l]?\s+)?(\d{4})\b", re.I
)
_RE_FECHA_CORTA = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b")
_RE_FECHA_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def _fecha_valida(a: int, m: int, d: int) -> str:
    try:
        f = date(a, m, d)
    except ValueError:
        return ""
    return f.isoformat() if 2000 <= a <= 2100 else ""


def extraer_fecha(texto: str) -> str:
    """Fecha del documento (AAAA-MM-DD): la escrita «3 de octubre de 2026» (la del
    encabezado, «Lima, 3 de octubre de 2026») antes que la numérica «03/10/2026», que
    suele ser un sello de recepción. Solo se mira el principio del documento."""
    cabeza = unicodedata.normalize("NFC", (texto or "")[:4000])
    for m in _RE_FECHA_LARGA.finditer(cabeza):
        f = _fecha_valida(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1)))
        if f:
            return f
    for m in _RE_FECHA_CORTA.finditer(cabeza):
        f = _fecha_valida(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if f:
            return f
    for m in _RE_FECHA_ISO.finditer(cabeza):
        f = _fecha_valida(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if f:
            return f
    return ""


# Rótulos que cortan un campo de varias líneas (el asunto acaba donde empieza la referencia).
_RE_ROTULO = re.compile(
    r"^\s*(asunto|referencia|ref\b|ref\.|se[nñ]or|se[nñ]ora|se[nñ]ores|de\s*:|para\s*:|fecha\s*:|anexo|adj|"
    r"presente|me\s+dirijo|tengo\s+el\s+agrado|es\s+grato|por\s+medio|mediante\s+el\s+presente|de\s+mi\s+consideraci)",
    re.I,
)


def _campo_rotulado(texto: str, rotulo: str, maximo: int = 600) -> str:
    """El valor de un rótulo «ASUNTO : …» y sus líneas de continuación (hasta una línea
    en blanco, otro rótulo o tres líneas)."""
    lineas = (texto or "").splitlines()
    # El rótulo puede no abrir la línea: pdftotext pega «Presente.- ASUNTO: …» en una sola
    # («Presente.ASUNTO: Solicito…»); se admite tras un signo de cierre (auditoría 2026-10-10, RC-01).
    patron = re.compile(rf"^(?:\s*|.*?[.\-–:;]\s*)(?:{rotulo})\s*[:.\-–]?\s*(.*)$", re.I)
    for i, linea in enumerate(lineas):
        m = patron.match(linea)
        if not m:
            continue
        partes = [m.group(1).strip()]
        for sig in lineas[i + 1:i + 4]:
            if not sig.strip() or _RE_ROTULO.match(sig):
                break
            partes.append(sig.strip())
        valor = _espacios(" ".join(p for p in partes if p)).strip(" :.-–")
        if valor:
            return valor[:maximo]
    return ""


def extraer_asunto(texto: str) -> str:
    return _campo_rotulado(texto, r"asunto")


def extraer_referencia(texto: str) -> str:
    return _campo_rotulado(texto, r"referencia|ref\.?", maximo=400)


_CLASES_DOC = (
    ("oficio", r"oficio(?:\s+m[uú]ltiple|\s+circular)?"),
    ("carta", r"carta(?:\s+notarial|\s+m[uú]ltiple)?"),
    ("informe", r"informe(?:\s+t[eé]cnico|\s+legal)?"),
    ("solicitud", r"solicitud"),
    ("invitacion", r"invitaci[oó]n"),
    ("citacion", r"citaci[oó]n"),
    ("memorando", r"memorando(?:\s+m[uú]ltiple)?|memor[aá]ndum"),
    ("otro", r"resoluci[oó]n(?:\s+\w+)?|acuerdo\s+de\s+concejo|esquela"),
)
_RE_DOCUMENTO = re.compile(
    r"^\s*(" + "|".join(p for _, p in _CLASES_DOC) + r")\s*(?:N\s*[.°º]*\s*|Nro\.?\s*|n[uú]mero\s*)?[:\s]*"
    r"(\d[\w\-./° ]{0,70})",
    re.I,
)


def extraer_documento(texto: str) -> tuple[str, str]:
    """(«Oficio N° 0456-2026-UGEL-H/D», «oficio»): la primera línea del encabezado que
    nombra un tipo documental con su número. ('', '') si no hay."""
    for linea in (texto or "").splitlines()[:40]:
        m = _RE_DOCUMENTO.match(linea)
        if not m:
            continue
        tipo = _espacios(m.group(1))
        numero = _espacios(m.group(2)).rstrip(" .-")
        clase = next((c for c, p in _CLASES_DOC if re.fullmatch(p, tipo, re.I)), "otro")
        return f"{tipo[:1].upper()}{tipo[1:].lower()} N° {numero}"[:300], clase
    return "", ""


_RE_DOC_NOMBRE = re.compile(
    r"^(?P<tipo>oficio(?:\s+m[uú]ltiple)?|memorando(?:\s+m[uú]ltiple)?|memor[aá]ndum|carta|informe(?:\s+t[eé]cnico|\s+legal)?|solicitud|"
    r"invitaci[oó]n|citaci[oó]n|resoluci[oó]n)\s*(?:n[°º.]*\s*)?(?P<num>\d{1,7})\s+(?P<anio>(?:19|20)\d{2})"
    r"(?P<siglas>(?:\s+(?!(?:19|20)\d{6}\b)[a-z][a-z0-9]*)*)(?:\s+(?P<fecha>(?:19|20)\d{6}))?$", re.I)


def documento_de_nombre(nombre: str) -> tuple[str, str, str]:
    """El documento que dice el NOMBRE del archivo, para un escaneo sin texto (2026-11-03: «OFICIO 000382 2026 IN DM
    20261027» quedaba de asunto): → («Oficio N° 000382-2026-IN-DM», «oficio», «2026-10-27») o ('', '', '') si el nombre
    no tiene esa forma. Las barras del número no viajan en un nombre de archivo: van como guiones (pura)."""
    tallo = _espacios(re.sub(r"[_\-.]+", " ", Path(nombre_limpio(nombre)).stem))
    tallo = _RE_STD_NOMBRE.sub("", tallo).strip()
    m = _RE_DOC_NOMBRE.match(tallo)
    if not m:
        return "", "", ""
    tipo = _espacios(m.group("tipo"))
    clase = next((c for c, patron in _CLASES_DOC if re.fullmatch(patron, tipo, re.I)), "otro")
    siglas = "-".join(m.group("siglas").split()).upper()
    numero = f"{m.group('num')}-{m.group('anio')}" + (f"-{siglas}" if siglas else "")
    f = m.group("fecha") or ""
    fecha = f"{f[:4]}-{f[4:6]}-{f[6:]}" if f and 1 <= int(f[4:6]) <= 12 and 1 <= int(f[6:]) <= 31 else ""
    return f"{tipo[:1].upper()}{tipo[1:].lower()} N° {numero}", clase, fecha


def clase_de(texto: str, documento_clase: str = "") -> str:
    """oficio | memorando | carta | solicitud | invitacion | citacion | informe | otro."""
    n = normalizar((texto or "")[:3000])
    if re.search(r"\b(citacion|cita a (la )?sesion|convoca a (la )?sesion)\b", n):
        return "citacion"
    if re.search(r"\b(invitacion|invitarle|invitarlo|invitarla|invitamos|le invita|cordialmente invita)\b", n):
        return "invitacion"
    if documento_clase:
        return documento_clase
    if re.search(r"\bsolicito\b|\bsolicitud\b", n):
        return "solicitud"
    return "otro"


def categoria_de(texto: str, clase: str = "", responde_a_propio: bool = False, expediente: str = "", reunion: str = "") -> str:
    """comunicacion | respuesta | invitacion | seguimiento | pronunciamiento | anexo, solo por reglas (la
    ficha automática de un PDF). Lo que no se reconoce es «comunicacion», nunca una categoría forzada
    con menos señales: la IA del prompt 13 afina y, si duda, la persona confirma."""
    n = normalizar((texto or "")[:4000])
    if clase in ("invitacion", "citacion") or re.search(r"\b(invita|convoca|citacion|citar a)\w*", n):
        return "invitacion"
    if responde_a_propio or re.search(r"\b(en atencion a su oficio|en respuesta a su|en respuesta al oficio|dando respuesta a|absolviendo su|en relacion a su oficio|en relacion al oficio)\b", n):
        return "respuesta"
    if clase == "informe" or re.search(r"\b(se adjunta|adjunto|adjuntamos|anexo|anexos|informe tecnico|informe legal|remito el informe|remitimos el informe)\b", n) and re.search(r"\b(adjunt|anex|informe)\w*", n):
        return "anexo"
    if expediente or re.search(r"\b(expediente|en seguimiento|seguimiento al|estado del tramite|estado de la solicitud|continuando|en continuidad|reiteramos|reitero)\w*", n):
        return "seguimiento"
    if reunion or re.search(r"\b(pronunciamiento|posicion institucional|nos pronunciamos|manifestamos nuestr|rechazamos|respaldamos|expresamos nuestr|gremio|sindicato|federacion|colegio profesional|camara de comercio)\w*", n):
        return "pronunciamiento"
    return "comunicacion"


# --- respuestas a los pedidos de información de la entidad (2026-10-27) --------------------------------------------
# Edison: «el diputado quiere tener acceso a toda esa documentación… que el sistema identifique», y la misma noche,
# corrigiendo: «eso de que nos pidan información lo había entendido mal: eran las respuestas a los pedidos de
# información que nosotros hacíamos». El recibido lleva en `pedido` el TIPO de respuesta (vacío = no es respuesta a un
# pedido de información de la entidad): lo que decide si basta o hay que reiterar. Una sola regla (`pedido_de`) para el
# PDF, la mesa virtual y la pasada sobre lo ya registrado; el pegado de la IA (prompt 13) la afina y lo que pone una
# persona no lo pisa nadie.
PEDIDOS = ("atiende", "parcial", "deriva", "prorroga")
ETIQUETA_PEDIDO = {
    "atiende": "Atiende el pedido",
    "parcial": "Atiende en parte",
    "deriva": "Deriva o no la tiene",
    "prorroga": "Pide más plazo",
}

# Contesta un documento de la entidad (la referencia lo cita o el texto lo dice).
_RE_RESPONDE = re.compile(
    r"\b(en atencion a su oficio|en atencion al oficio|en atencion al documento|en atencion a lo solicitado"
    r"|en respuesta a su|en respuesta al oficio|en respuesta al documento|dando respuesta a|absolviendo su"
    r"|en relacion a su oficio|en relacion al oficio|con relacion al documento|atendiendo a lo solicitado"
    r"|atendiendo lo solicitado|atendiendo su pedido|atendiendo su requerimiento|de conformidad con lo solicitado"
    r"|en atencion al documento de la referencia|mediante el documento de la referencia)\b")
# Trae información (lo pedido, un informe) o nombra el control político.
_RE_INFORMACION = re.compile(
    r"\b(pedido de informacion|solicitud de informacion|requerimiento de informacion|informacion solicitada"
    r"|informacion requerida|lo solicitado|remit\w* (?:la )?informacion|alcanz\w* (?:la )?informacion|cumplo con informar"
    r"|informe solicitado|informe requerido|control politico|articulo 159|art 159|articulo 87|art 87"
    r"|ley 27806|acceso a la informacion)\b")
# El asunto de un oficio propio que pide información (para reconocer la respuesta por lo que contesta).
_RE_PIDE_INFORMACION = re.compile(
    r"\b(informacion|informe|informes|copia|copias|documentacion|relacion de|detalle de|estado situacional)\b")
_RE_PIDE = re.compile(r"\b(solicit\w*|pid\w*|pedido|requier\w*|requerimiento|reiter\w*)\b")
# El tipo de respuesta, por su señal, en este orden: quien pide más plazo no ha respondido; quien deriva o no tiene la
# información tampoco; la que deja algo pendiente es parcial; lo demás atiende.
_TIPOS = (
    ("prorroga", re.compile(
        r"\b(ampliacion de plazo|ampliacion del plazo|ampliar el plazo|prorroga|plazo adicional|mayor plazo"
        r"|plazo ampliatorio|dias adicionales|dias habiles adicionales)\b"),
     "pide más plazo para responder"),
    ("deriva", re.compile(
        r"\b(no es competente|no somos competentes|no es de (?:nuestra|su) competencia|no corresponde a esta"
        r"|derivad\w* a|hemos derivado|se ha derivado|trasladad\w* a|se ha trasladado|corre traslado|reencausad\w*"
        r"|no cuenta con (?:la )?informacion|no posee (?:la )?informacion|no obra en|no se cuenta con|no existe informacion"
        r"|no tiene (?:la )?informacion)\b"),
     "deriva el pedido o dice no tener la información"),
    ("parcial", re.compile(
        r"\b(parcialmente|en parte|informacion parcial|primera entrega|un avance|quedando pendiente|queda pendiente"
        r"|pendiente de remitir|se remitira (?:posteriormente|a la brevedad|oportunamente)|posteriormente se remitira"
        r"|complementaremos|se complementara|en cuanto se cuente)\b"),
     "atiende solo una parte de lo pedido"),
)


def es_pedido_de_informacion(asunto: str) -> bool:
    """¿El asunto de un oficio propio pide información? (pura; para reconocer la respuesta por el oficio que contesta)."""
    n = normalizar(asunto or "")
    return bool(_RE_PIDE.search(n) and _RE_PIDE_INFORMACION.search(n))


def pedido_de(texto: str, clase: str = "", categoria: str = "", responde_a_propio: bool = False, via: str = "",
              pedido_propio: bool = False) -> tuple[str, str]:
    """(tipo de respuesta, señal) si el recibido responde un pedido de información de la entidad; ('', '') si no, solo
    por reglas. La señal dice en pocas palabras por qué, para que la persona vea en qué se basó lo automático.

    Es respuesta a un pedido de información cuando contesta un documento de la entidad (`responde_a_propio`, la
    categoría «respuesta» o lo dice el texto) y trae información o nombra el control político, o cuando el oficio
    propio que contesta pedía información (`pedido_propio`, lo sabe quien llama). Una invitación nunca lo es. El tipo
    (`PEDIDOS`) sale de su señal; sin ninguna, atiende."""
    if categoria == "invitacion" or clase in ("invitacion", "citacion"):
        return "", ""
    n = normalizar((texto or "")[:6000])
    responde = responde_a_propio or pedido_propio or categoria == "respuesta" or bool(_RE_RESPONDE.search(n))
    if not responde or not (pedido_propio or _RE_INFORMACION.search(n)):
        return "", ""
    for tipo, patron, senal in _TIPOS:
        if patron.search(n):
            return tipo, senal
    return "atiende", ("contesta un pedido de información de la entidad" if pedido_propio
                       else "contesta un documento de la entidad con la información pedida")


CLAVE_AJUSTE_PEDIDOS = "pedidos_informacion"


async def pedidos_automaticos(sesion) -> bool:
    """¿Se clasifican solas las respuestas a pedidos de información? (el interruptor; encendido de fábrica)."""
    from punku.modelos import AjustePunku

    fila = await sesion.get(AjustePunku, CLAVE_AJUSTE_PEDIDOS)
    return bool((fila.valor if fila else {}).get("automatico", True))


def referencia_citada(texto: str) -> dict | None:
    """La cita de un documento PROPIO dentro de una referencia ajena: «Oficio N.° 0123-2026-XXX» →
    {serie: 'OF', numero: 123, anio: 2026}; «OF-0123» → sin año. None si no hay número reconocible.
    Pura; la consulta a la base la hace quien llama."""
    t = normalizar(texto or "")
    # `normalizar` ya quitó puntos, guiones y «N.°»: queda «oficio n 0123 2026 desp xy».
    m = re.search(r"\b(oficio multiple|oficio|memorando|memorandum|carta|informe|solicitud|acta|of|om|mem|car|inf|sol|act)\b\s*(?:n\s+)?0*(\d{1,5})(?:\s+(?:de\s+)?((?:19|20)\d{2}))?\b", t)
    if not m:
        return None
    serie = SERIES_PROPIAS.get(m.group(1))
    if not serie:
        return None
    anio = int(m.group(3)) if m.group(3) else None
    return {"serie": serie, "numero": int(m.group(2)), "anio": anio}


def numero_y_anio_citados(numero: str, anio: str = "") -> tuple[int | None, int | None]:
    """El número y el año de un documento propio tal como los leyó la IA (pura). El número es el PRIMER grupo de cifras:
    la IA a veces devuelve el código entero («0202-2026-2027-ABC-CD/CRP»), y juntar todas sus cifras daba
    20220262027, fuera del rango de la columna, y un 500 al registrar (2026-11-10). Si el año no vino aparte, se toma
    del primer grupo de cuatro cifras 19xx o 20xx que sigue al número. Un número de más de seis cifras no es nuestro."""
    grupos = re.findall(r"\d+", str(numero or ""))
    if not grupos or len(grupos[0].lstrip("0") or "0") > 6 or int(grupos[0]) == 0:
        return None, None
    a = "".join(ch for ch in str(anio or "") if ch.isdigit())[:4]
    if len(a) != 4:
        a = next((g for g in grupos[1:] if len(g) == 4 and g[:2] in ("19", "20")), "")
    return int(grupos[0]), (int(a) if len(a) == 4 else None)


# --- a qué documento propio responde y a qué destinatario (2026-10-28) -------------------------------------------------
# Edison: «al subir un documento por Mesa de Partes, el sistema debe identificar si responde a un oficio nuestro y
# vincularlo de inmediato; llevar quién ya respondió y quién falta, sobre todo en el oficio múltiple». Una vinculación
# segura se aplica sola (y se deshace); una dudosa se propone y la confirma una persona.

def cita_propia_segura(cita: dict | None, texto: str, siglas_propias: str) -> bool:
    """¿La cita de un documento propio es segura? Trae serie, número y AÑO, y el texto que la contiene nombra las siglas
    de la entidad (del .env): sin las siglas, «Oficio N.° 0123-2026» puede ser el oficio de la entidad (pura)."""
    if not cita or not cita.get("serie") or not cita.get("numero") or not cita.get("anio"):
        return False
    propias = normalizar(siglas_propias)
    return bool(propias) and propias in normalizar(texto or "")


# Palabras que no distinguen a un destinatario de otro aunque no se repitan en el documento.
_VACIAS_DESTINATARIO = {
    "senor", "senora", "senores", "señor", "señora", "doctor", "doctora", "ingeniero", "ingeniera", "licenciado",
    "licenciada", "abogado", "abogada", "magister", "presente", "atentamente", "para", "sobre", "como", "este", "esta",
    "del", "los", "las", "por", "con", "que", "sus", "una", "uno", "the", "and",
}


def palabras_destinatario(texto: str) -> set[str]:
    """Las palabras de 3 letras o más (hay lugares como Ica, Ilo o Sur), sin tildes, que sirven para reconocer a un
    destinatario (pura)."""
    return {w for w in normalizar(texto or "").split() if len(w) >= 3 and not w.isdigit() and w not in _VACIAS_DESTINATARIO}


def asignar_destinatario(lineas: list[str], texto_entrada: str) -> int | None:
    """El destinatario (índice de `lineas`) al que corresponde una respuesta, o None si no se reconoce (pura).

    Con un solo destinatario, ese. Con varios (el oficio múltiple), cada palabra pesa según cuántos destinatarios la
    comparten (1/n): «Alcalde» o «Municipalidad», que están en todos, no deciden; «Huanta», que está en uno, sí. Gana el
    que suma al menos una palabra propia y supera al segundo; en un empate, nadie (lo decide una persona)."""
    if not lineas:
        return None
    if len(lineas) == 1:
        return 0
    conjuntos = [palabras_destinatario(ln) for ln in lineas]
    df: dict[str, int] = {}
    for c in conjuntos:
        for w in c:
            df[w] = df.get(w, 0) + 1
    entrada = palabras_destinatario(texto_entrada)
    puntos = [sum(1 / df[w] for w in c & entrada if df[w] < len(lineas)) for c in conjuntos]
    orden = sorted(range(len(lineas)), key=lambda i: -puntos[i])
    mejor = orden[0]
    if puntos[mejor] < 1 or (len(orden) > 1 and puntos[orden[1]] >= puntos[mejor]):
        return None
    return mejor


def atencion_sugerida(texto: str, clase: str = "", responde_a_propio: bool = False) -> str:
    """Qué pide el documento, por reglas: una invitación o citación se AGENDA; quien
    pide opinión, OPINIÓN; quien pide gestionar ante otra entidad, INTERCEDER; la
    respuesta a un oficio propio es para CONOCIMIENTO; quien solicita algo, RESPONDER."""
    n = normalizar(texto or "")
    if clase in ("invitacion", "citacion"):
        return "agendar"
    if re.search(r"\b(opinion|pronunciamiento)\b", n) and re.search(r"\b(solicit|emit|requier|pid)\w*", n):
        return "emitir_opinion"
    if re.search(r"\b(interceda|interceder|intercesion|gestione ante|gestionar ante|su intervencion ante|interponga sus buenos oficios|buenos oficios)\b", n):
        return "interceder"
    if responde_a_propio:
        return "conocimiento"
    if re.search(r"\b(solicito|solicitamos|solicitarle|pedimos|requerimos|le pido|rogamos|exigimos|demandamos|se sirva)\b", n):
        return "responder"
    return "conocimiento"


def _dias_habiles(desde: date, dias: int) -> date:
    """`dias` hábiles después de `desde` (servicios/feriados.py: sábados, domingos, feriados y días no
    laborables del Perú)."""
    from punku import puertos

    return puertos.dias_habiles(desde, dias)   # «calendario.v1» (Punku P1a)


PLAZO_DIAS_HABILES = {"responder": 5, "emitir_opinion": 7, "interceder": 7, "agendar": 2}


def plazo_sugerido(atencion: str, recepcion: str) -> str:
    """Plazo de atención en días hábiles desde la recepción (vacío para lo que es de
    conocimiento). Es una propuesta: la secretaría lo corrige en la ficha."""
    dias = PLAZO_DIAS_HABILES.get(atencion)
    if not dias:
        return ""
    try:
        base = date.fromisoformat(recepcion)
    except ValueError:
        base = date.today()
    return _dias_habiles(base, dias).isoformat()


# Remitentes que no están en el directorio: la línea del membrete que nombra una organización.
_RE_ORGANIZACION = re.compile(
    r"\b(SINDICATO|FEDERACI[OÓ]N|CONFEDERACI[OÓ]N|ASOCIACI[OÓ]N|MUNICIPALIDAD|GOBIERNO\s+REGIONAL|UNIVERSIDAD|"
    r"COLEGIO|FRENTE|COMUNIDAD|DIRECCI[OÓ]N|UGEL|MINISTERIO|INSTITUTO|C[AÁ]MARA|CENTRAL|COMIT[EÉ]|RONDAS?|"
    r"COOPERATIVA|GREMIO|JUNTA|CONSEJO|ORGANIZACI[OÓ]N|PARROQUIA|RED\s+DE)\b",
    re.I,
)


@dataclass
class Remitente:
    texto: str = ""
    persona_id: int | None = None
    institucion_id: int | None = None
    cargo: str = ""
    motivo: str = ""
    # Instituciones que el membrete nombra sin forma segura de elegir (homónimos de entidades distintas): se elige a mano.
    candidatas: list[int] = field(default_factory=list)


def _con_bordes(t: str) -> str:
    return f" {t} "


_RE_SALUDO_DESTINO = re.compile(r"^\s*(se[ñn]or(a|es|as)?|se[ñn]or\s*\(a\)|a|para|destinatario)\s*[:.\-]?\s*$|^\s*(se[ñn]or(a|es|as)?|a|para)\s*[:]", re.IGNORECASE)
_RE_FIN_DESTINO = re.compile(r"^\s*(presente|asunto|referencia|ref\.|de\s*:|de mi (especial )?consideraci)", re.IGNORECASE)


def sin_destinatario(lineas: list[str]) -> list[str]:
    """Las líneas sin el bloque del DESTINATARIO («Señor: / <nombre del titular> / Diputado de la República / Presente.-»), que
    nombra a quien recibe y no a quien envía (2026-11-08, Edison: «¿cómo va a salir como remitente el diputado?») (pura)."""
    salida, dentro = [], 0
    for ln in lineas:
        if dentro:
            dentro -= 1
            if _RE_FIN_DESTINO.match(ln):
                dentro = 0
                salida.append(ln)
            continue
        if _RE_SALUDO_DESTINO.match(ln):
            dentro = 6   # el nombre, el cargo, la entidad y la dirección; corta antes en «Presente» o «Asunto»
            continue
        salida.append(ln)
    return salida


_PALABRAS_CARGO = frozenset("""presidente presidenta director directora jefe jefa gerente secretario secretaria ministro ministra
viceministro viceministra junta alcalde alcaldesa gobernador gobernadora coordinador coordinadora responsable especialista
procurador procuradora decano decana rector rectora sub subdirector subdirectora encargado encargada""".split())


def es_nombre_de_persona(texto: str) -> bool:
    """«Julio Ernesto Salas Becerra» sí; «Presidente de la Junta de Estudiantes» o «UGEL Huanta», no (pura)."""
    palabras = normalizar(texto).split()
    return len(palabras) >= 2 and not any(p in _PALABRAS_CARGO for p in palabras) and not any(c.isdigit() for c in texto)


def mismo_nombre(a: str, b: str) -> bool:
    """Dos nombres de persona son el mismo aunque cambie el orden o falten tildes («Cavero Cárdenas Jans Erik» = «Jans Erik
    Cavero Cárdenas»): casi todas las palabras del más corto están en el otro (pura). Es el criterio común de la
    plataforma (`tiqsi.nombres_de_persona.mismo_nombre`, 2026-11-12); con un Tiqsi anterior, el mismo escrito aquí."""
    try:
        from tiqsi.nombres_de_persona import mismo_nombre as comun
    except ImportError:
        comun = None
    if comun is not None:
        return comun(a, b)
    pa = {p for p in normalizar(a).split() if len(p) >= 3}
    pb = {p for p in normalizar(b).split() if len(p) >= 3}
    if not pa or not pb:
        return False
    corto, largo = (pa, pb) if len(pa) <= len(pb) else (pb, pa)
    return len(corto & largo) >= max(2, round(len(corto) * 0.75))


def cruzar_remitente(
    texto: str,
    instituciones: list[tuple[int, str, str]],
    personas: list[tuple[int, str, int | None, str]],
    propias: str = "",
) -> Remitente:
    """Remitente del documento cruzado con el directorio. Se mira el MEMBRETE (primeras
    líneas) y la FIRMA (últimas): una persona del directorio cuyo nombre completo
    aparece allí (gana la de nombre más largo) y una institución cuyo nombre (o siglas
    de 4 letras o más) aparece en el membrete. Sin coincidencia, la línea del membrete
    que nombra una organización, como texto libre.

    `instituciones`: (id, nombre, siglas); `personas`: (id, nombre, institucion_id, cargo). `propias`, las siglas de la
    entidad que usa el sistema: ella y su gente nunca son el remitente de lo que recibe (2026-11-08), ni lo es el
    destinatario del documento."""
    lineas = sin_destinatario([ln for ln in (texto or "").splitlines() if ln.strip()])
    n_propias = normalizar(propias)
    excluidas = {x[0] for x in instituciones if n_propias and normalizar(x[2] or "") and _con_bordes(normalizar(x[2] or "")) in _con_bordes(n_propias)}
    instituciones = [x for x in instituciones if x[0] not in excluidas]
    personas = [x for x in personas if x[2] not in excluidas]
    cabeza = "\n".join(lineas[:25])
    firma = "\n".join(lineas[-25:])
    zona = _con_bordes(normalizar(cabeza + "\n" + firma))
    zona_cabeza = _con_bordes(normalizar(cabeza))
    r = Remitente()

    mejor_p: tuple[int, int, str, int | None, str] | None = None
    for pid, nombre, inst_id, cargo in personas:
        n = normalizar(nombre)
        if len(n.split()) < 3:
            continue  # «Juan Pérez» aparece en cualquier parte: hacen falta nombre y dos apellidos
        if _con_bordes(n) in zona and (mejor_p is None or len(n) > mejor_p[0]):
            mejor_p = (len(n), pid, nombre, inst_id, cargo)
    iid_cabeza, r.candidatas = institucion_nombrada(zona_cabeza, instituciones, normalizar("\n".join(lineas[:6])))
    nombres = {x[0]: x[1] for x in instituciones}
    mejor_i = (0, iid_cabeza, nombres[iid_cabeza]) if iid_cabeza else None

    if mejor_p is not None:
        _, r.persona_id, r.texto, inst_id, r.cargo = mejor_p
        r.institucion_id = mejor_i[1] if mejor_i else inst_id
        if r.institucion_id:
            r.candidatas = []   # la persona del directorio dice de qué entidad es
        r.motivo = "persona del directorio en el membrete o la firma"
        return r
    if mejor_i is not None:
        r.institucion_id, r.texto = mejor_i[1], mejor_i[2]
        r.motivo = "institución del directorio en el membrete"
        return r
    if r.candidatas:
        r.motivo = "el membrete nombra unidades homónimas de entidades distintas: elija la institución"
    for linea in lineas[:12]:
        if _RE_ORGANIZACION.search(linea) and not _RE_DOCUMENTO.match(linea) and len(linea.strip()) <= 160:
            r.texto = _espacios(linea).strip(" «»\"'")
            r.motivo = ("el membrete nombra unidades homónimas de entidades distintas: elija la institución" if r.candidatas
                        else "membrete (no está en el directorio)")
            return r
    return r


# --- la institución nombrada, con su jerarquía (pura) ----------------------------------------------------------------
# La misma regla que la mesa de partes de Qillqa (`mesas_partes.nombrada`, 2026-11-10): «Dirección Ejecutiva» la llevan
# unidades de PRONABEC, del Tribunal Constitucional y de una Red de Salud; un membrete que dice solo «Dirección Ejecutiva»
# no es de ninguna en particular. Antes ganaba el nombre más largo y, con el mismo largo, la primera de la lista.


def _superiores(iid: int, padre: dict[int, int | None]) -> list[int]:
    """Las entidades superiores, de la inmediata a la raíz (corta en un ciclo)."""
    salida: list[int] = []
    actual = padre.get(iid)
    while actual and actual not in salida and actual != iid:
        salida.append(actual)
        actual = padre.get(actual)
    return salida


def institucion_nombrada(zona: str, instituciones, membrete: str = "") -> tuple[int | None, list[int]]:
    """(id, candidatas) de la institución que nombra `zona` (texto ya normalizado) respetando la jerarquía.

    `instituciones`: (id, nombre, siglas[, parent_id]). Se nombra una institución con su nombre completo (12 letras y dos
    palabras al menos) o, si ningún nombre aparece, con sus siglas (4 letras al menos, sin espacios). Un nombre o unas siglas
    que llevan varias instituciones: si son de una misma familia, vale la de más arriba; si son de entidades distintas, solo
    vale la que tiene nombrada en el texto, con OTRO nombre o siglas, a una superior suya (saltando las de nombre genérico o repetido, como «Despacho Ministerial»). Es FIRME lo nombrado
    que es raíz o tiene en el texto a una superior suya; una dependencia sin su entidad cede ante lo firme de otra familia.
    Una sola cadena: la más específica. Instituciones sin parentesco: vale la única cadena nombrada en el `membrete` (las
    primeras líneas, ya normalizadas: quien envía va arriba; la del cuerpo es de quien se habla); si no, no se adivina,
    (None, candidatas)."""
    zona = _con_bordes(zona.strip())
    if not zona.strip():
        return None, []
    padre = {x[0]: (x[3] if len(x) > 3 else None) for x in instituciones}

    def relacionadas(a: int, b: int) -> bool:
        return a == b or a in _superiores(b, padre) or b in _superiores(a, padre)

    def claves(siglas: bool) -> dict[str, list[int]]:
        por: dict[str, list[int]] = {}
        for x in instituciones:
            n, s = normalizar(x[1]), normalizar(x[2] or "")
            clave = (s if len(s) >= 4 and " " not in s else "") if siglas else (n if len(n) >= 12 and len(n.split()) >= 2 else "")
            if clave:
                por.setdefault(clave, []).append(x[0])
        return por

    por_nombre, por_siglas = claves(False), claves(True)
    vistas_n = [c for c in por_nombre if _con_bordes(c) in zona]
    # Las siglas valen cuando no aparece ningún nombre, o para nombrar a la entidad superior de un homónimo.
    vistas_s = [c for c in por_siglas if _con_bordes(c) in zona]
    vistas = vistas_n or vistas_s
    vistas = [c for c in vistas if not any(c != m and _con_bordes(c) in _con_bordes(m) for m in vistas)]
    por_clave = por_nombre if vistas_n else por_siglas
    claves_de: dict[int, set[str]] = {}
    for c in vistas:
        for iid in por_clave[c]:
            claves_de.setdefault(iid, set()).add(c)
    for c in vistas_s if vistas_n else ():
        for iid in por_siglas[c]:
            claves_de.setdefault(iid, set()).add("siglas:" + c)

    def aparte(iid: int, clave: str) -> bool:
        return bool(claves_de.get(iid, set()) - {clave})

    nombre_de = {x[0]: normalizar(x[1]) for x in instituciones}

    def generica(iid: int) -> bool:
        """Una superior de nombre que se repite o que no se busca («Despacho Ministerial», «Gerencia»): se salta."""
        return len(por_nombre.get(nombre_de.get(iid, ""), [])) != 1

    def nombrada_arriba(iid: int, clave: str) -> bool:
        """Alguna superior nombrada aparte, saltando solo las genéricas: una con nombre propio sin nombrar corta."""
        for a in _superiores(iid, padre):
            if aparte(a, clave):
                return True
            if not generica(a):
                return False
        return False

    validas: set[int] = set()
    for c in vistas:
        ids = por_clave[c]
        if len(ids) == 1:
            validas.add(ids[0])
        elif all(relacionadas(a, b) for a in ids for b in ids):
            validas.add(min(ids, key=lambda i: len(_superiores(i, padre))))
        else:
            # Vale la que tiene nombrada a alguna de sus superiores (la inmediata suele ser otro homónimo: «Secretaría
            # General · Despacho Ministerial · MEF»).
            validas.update(i for i in ids if nombrada_arriba(i, c))
    nombradas = [i for i in claves_de if any(not k.startswith("siglas:") for k in claves_de[i]) or not vistas_n]
    candidatas = sorted(nombradas, key=lambda i: (i not in validas, i))
    if not validas:
        return None, candidatas

    def firme(iid: int) -> bool:
        propias = claves_de.get(iid, set())
        return not padre.get(iid) or any(claves_de.get(a, set()) - propias for a in _superiores(iid, padre))

    firmes = {i for i in validas if firme(i)}
    quedan = (firmes | {i for i in validas - firmes if all(relacionadas(i, f) for f in firmes)}) if firmes else validas
    if any(not relacionadas(a, b) for a in quedan for b in quedan):
        arriba = _con_bordes(membrete.strip())
        en_membrete = {i for i in quedan if membrete.strip() and any(_con_bordes(k.removeprefix("siglas:")) in arriba for k in claves_de.get(i, ()))}
        if not en_membrete or any(not relacionadas(a, b) for a in en_membrete for b in en_membrete):
            return None, candidatas
        quedan = en_membrete
    return max(quedan, key=lambda i: len(_superiores(i, padre))), []


def ruta_institucion(iid: int, instituciones) -> str:
    """«Dirección Ejecutiva · Red de Salud San Francisco · DIRESA»: la unidad y sus superiores, para elegir un homónimo."""
    por_id = {x[0]: x for x in instituciones}
    padre = {x[0]: (x[3] if len(x) > 3 else None) for x in instituciones}
    partes = [por_id[iid][1]] if iid in por_id else []
    partes += [por_id[a][2] or por_id[a][1] for a in _superiores(iid, padre) if a in por_id]
    return " · ".join(partes)


def similitud(a: str, b: str) -> float:
    """Jaccard de palabras significativas (≥ 4 letras): 1 = mismo asunto."""
    pa = {p for p in normalizar(a).split() if len(p) >= 4}
    pb = {p for p in normalizar(b).split() if len(p) >= 4}
    if not pa or not pb:
        return 0.0
    return len(pa & pb) / len(pa | pb)


def campana_sugerida(asunto: str, previas: list[tuple[str, str]], umbral: float = 0.5) -> str:
    """Si el asunto se parece a una entrada que ya está en una campaña (cartas iguales
    de varios gremios), esa campaña. `previas`: (asunto, campaña)."""
    mejor, valor = "", umbral
    for otro, campana in previas:
        if not campana:
            continue
        s = similitud(asunto, otro)
        if s >= valor:
            mejor, valor = campana, s
    return mejor


@dataclass
class Ficha:
    std_numero: str = ""
    documento: str = ""
    clase: str = "otro"
    fecha_documento: str = ""
    fecha_recepcion: str = ""
    asunto: str = ""
    referencia: str = ""
    resumen: str = ""
    atencion: str = "conocimiento"
    categoria: str = "comunicacion"
    pedido: str = ""
    pedido_senal: str = ""
    plazo: str = ""
    remitente: str = ""
    remitente_cargo: str = ""
    remitente_persona_id: int | None = None
    remitente_institucion_id: int | None = None
    campana: str = ""
    # «Por revisar» (2026-11-10): sin asunto, la ficha no está completa.
    requiere_revision: bool = False
    sin_texto: bool = False
    avisos: list[str] = field(default_factory=list)

    def como_dict(self) -> dict:
        return dict(self.__dict__)


def resumen_breve(texto: str, asunto: str = "", maximo: int = 420) -> str:
    """Las primeras frases del CUERPO (después del saludo), para la ficha. Determinista:
    no resume, recorta. Sin cuerpo reconocible, vacío."""
    lineas = (texto or "").splitlines()
    inicio = None
    for i, linea in enumerate(lineas):
        if re.match(r"^\s*(tengo el agrado|es grato|me dirijo|nos dirigimos|por medio de|mediante el presente|"
                    r"reciba|con el debido respeto|de mi consideraci|de nuestra consideraci)", linea, re.I):
            inicio = i
            break
    if inicio is None:
        return ""
    cuerpo = _espacios(" ".join(lineas[inicio:inicio + 12]))
    if len(cuerpo) <= maximo:
        return cuerpo
    corte = cuerpo[:maximo].rsplit(" ", 1)[0]
    return corte + "…"


def construir_ficha(
    nombre: str,
    texto: str,
    *,
    hoy: str,
    instituciones: list[tuple[int, str, str]] = (),
    personas: list[tuple[int, str, int | None, str]] = (),
    siglas_propias: str = "",
    previas: list[tuple[str, str]] = (),
    pedidos: bool = True,
) -> Ficha:
    """La ficha completa de un PDF recibido, solo por reglas. `hoy` (AAAA-MM-DD) es la
    fecha de recepción por omisión; `siglas_propias` (las de la entidad, del .env) dice si
    la referencia cita un documento propio, y entonces es una respuesta. `pedidos`: el
    interruptor de la clasificación de las respuestas a pedidos de información (apagado, no se mira)."""
    f = Ficha(fecha_recepcion=hoy)
    f.sin_texto = len((texto or "").strip()) < 40
    f.std_numero = extraer_std(nombre, texto)
    f.documento, clase_doc = extraer_documento(texto)
    f.clase = clase_de(texto, clase_doc)
    f.fecha_documento = extraer_fecha(texto)
    f.asunto = normalizar_asunto(extraer_asunto(texto))
    f.referencia = extraer_referencia(texto)
    f.resumen = resumen_breve(texto, f.asunto)
    propias = normalizar(siglas_propias)
    responde = bool(propias and f.referencia and propias in normalizar(f.referencia))
    f.atencion = atencion_sugerida(texto, f.clase, responde)
    f.categoria = categoria_de(texto, f.clase, responde)
    f.plazo = plazo_sugerido(f.atencion, f.fecha_recepcion)
    if pedidos:
        f.pedido, f.pedido_senal = pedido_de(texto, f.clase, f.categoria, responde)
        if f.pedido:   # una respuesta es para conocimiento: lo que sigue (reiterar, ampliar) lo decide el despacho
            f.atencion, f.plazo = "conocimiento", ""
    r = cruzar_remitente(texto, list(instituciones), list(personas), siglas_propias)
    f.remitente, f.remitente_cargo = r.texto, r.cargo
    f.remitente_persona_id, f.remitente_institucion_id = r.persona_id, r.institucion_id
    if r.candidatas and not r.institucion_id:
        f.requiere_revision = True
        f.avisos.append("El membrete nombra una unidad que existe en varias entidades: elija la institución del remitente.")
    doc_nombre, clase_nombre, fecha_nombre = documento_de_nombre(nombre) if not f.documento else ("", "", "")
    if doc_nombre:
        # Un escaneo cuyo nombre es el del documento (2026-11-03): el tipo y el número van a su sitio, no al asunto.
        f.documento, f.clase = doc_nombre, (f.clase if f.clase not in ("", "otro") else clase_nombre)
        f.fecha_documento = f.fecha_documento or fecha_nombre
        f.avisos.append("El tipo y el número salen del nombre del archivo: el asunto y lo demás, del resultado del prompt.")
    # Sin rótulo «Asunto», el asunto queda POR COMPLETAR (2026-11-10, Edison: REC-2026-00110 salió con el asunto
    # «Scan20261110123940»): el nombre del archivo nunca es el asunto. Antes se tomaba el nombre sin el n.º STD.
    if asunto_es_nombre(f.asunto, nombre, "documento"):
        f.asunto = ""
    if not f.asunto:
        f.requiere_revision = True
        f.avisos.append("Sin asunto: complételo con el resultado del prompt o a mano (queda «por revisar»).")
    f.campana = campana_sugerida(f.asunto, list(previas))
    if f.sin_texto:
        f.avisos.append("El PDF no tiene texto (es un escaneo): complete la ficha a mano.")
    if not f.std_numero:
        f.avisos.append("No se encontró el número de registro STD.")
    if responde:
        f.avisos.append("La referencia cita un documento de la entidad: parece una respuesta.")
    return f


# --- 2. duplicados (pura) ---------------------------------------------------------------


def duplicado(sha256: str, std: str, existentes: list[tuple[int, str, str]]) -> dict | None:
    """¿Ya está registrada? `existentes`: (id, sha256, std_numero). Por huella es el MISMO
    archivo; por número STD es el mismo trámite (otra descarga u otro escaneo)."""
    for eid, sha, n in existentes:
        if sha256 and sha == sha256:
            return {"id": eid, "motivo": "mismo archivo (huella idéntica)"}
    if std:
        for eid, sha, n in existentes:
            if n and n == std:
                return {"id": eid, "motivo": f"mismo número de registro STD ({std})"}
    return None


def huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as fh:
        for trozo in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(trozo)
    return h.hexdigest()


# --- texto del PDF y carpetas -----------------------------------------------------------


def texto_pdf(ruta: Path, paginas: int = 4) -> str:
    """Texto de las primeras páginas (pdftotext, de poppler). Vacío si no hay capa de
    texto o la herramienta falta: la ficha se completa a mano."""
    try:
        salida = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", "-l", str(paginas), str(ruta), "-"],
            capture_output=True, timeout=40,
        )
        return salida.stdout.decode("utf-8", "replace") if salida.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def es_pdf(cabecera: bytes) -> bool:
    return cabecera[:5] == b"%PDF-"


def raiz_entradas() -> Path:
    """La carpeta de lo recibido hasta el 2026-10-31 (`recibidos/entradas/`): solo para leer lo que esperaba allí."""
    from punku.config import CARPETA_RECIBIDOS, raiz

    return raiz() / CARPETA_RECIBIDOS / "entradas"


def raiz_recibidos() -> Path:
    """`<archivo documental>/recibidos/`: la carpeta de cada recibido (punku/archivo.py) y las de trabajo, ocultas."""
    from punku.config import CARPETA_RECIBIDOS, raiz

    return raiz() / CARPETA_RECIBIDOS


def carpeta_por_confirmar() -> Path:
    """Donde esperan los PDF analizados hasta que se confirma su ficha (se limpian
    solos a las 24 h)."""
    c = raiz_recibidos() / ".por-confirmar"
    c.mkdir(parents=True, exist_ok=True)
    limite = time.time() - 24 * 3600
    for p in c.glob("*.*"):   # el PDF, su original («<huella>.orig.xlsx») y su texto fiel («<huella>.txt»)
        try:
            if p.stat().st_mtime < limite:
                p.unlink()
        except OSError:
            pass
    return c


_RE_TOKEN = re.compile(r"^[0-9a-f]{64}$")


def ruta_por_confirmar(token: str) -> Path | None:
    """El PDF a la espera (también donde esperaba antes del 2026-10-31, mientras quede alguno)."""
    if not _RE_TOKEN.match(token or ""):
        return None
    for c in (raiz_recibidos() / ".por-confirmar", raiz_entradas() / ".por-confirmar"):
        ruta = c / f"{token}.pdf"
        if ruta.is_file():
            return ruta
    return None


# Lo que separa, en `Entrada.texto`, el texto del principal del de cada anexo (2026-11-07): el separador de registros
# ASCII (\x1e), que no sale de pdftotext (el salto de página es \f).
SEPARADOR_ANEXO = "\n\n\x1e"


def extras_por_confirmar(token: str) -> tuple[Path | None, str, str]:
    """Lo que espera junto al PDF de lectura (2026-11-07, punku/formatos.py): el ORIGINAL que no era PDF, su formato y el
    texto fiel que se leyó de él (una hoja de cálculo, un CSV). (None, 'pdf', '') si llegó un PDF."""
    if not _RE_TOKEN.match(token or ""):
        return None, "pdf", ""
    c = raiz_recibidos() / ".por-confirmar"
    original = next((p for p in c.glob(f"{token}.orig.*") if p.is_file()), None)
    texto = c / f"{token}.txt"
    return (original, original.suffix.lstrip(".").lower() if original else "pdf",
            texto.read_text(encoding="utf-8") if texto.is_file() else "")


def ruta_de(archivo: str) -> Path | None:
    """Ruta absoluta del PDF de una entrada (guardada relativa a la raíz documental)."""
    from punku.archivo import absoluta

    return absoluta(archivo)


# --- un recibido con varios archivos (2026-10-31) ------------------------------------------------------------------
# Edison: «no siempre llega un solo archivo: llegan 3, 4, 5 o más, y esos archivos deben estar en un solo lugar, no
# repartidos como documentos individuales». El principal es `Entrada.archivo`; los demás, `EntradaArchivo` en orden.
# Todos viven en la carpeta del recibido y se llaman según la convención de punku/archivo.py.

def parecen_el_mismo_archivo(nombre: str, candidatos: list[str]) -> bool:
    """¿Alguno de `candidatos` nombra el mismo archivo que `nombre`? (pura). Casa por el nombre sin mayúsculas, tildes ni
    extensión, entero o contenido, como `fichas_de_anexos`: el prompt a veces llama al adjunto por su documento
    («Informe N° 0587-2025-EF») y no por su archivo, así que esto AVISA, nunca rechaza. Sin candidatos, cierto: no hay con
    qué dudar."""
    def tallo(n: str) -> str:
        return normalizar(Path(nombre_limpio(str(n or ""))).stem)

    t = tallo(nombre)
    tallos = [x for x in (tallo(c) for c in candidatos) if x]
    if not t or not tallos:
        return True
    return any(t == o or t in o or o in t for o in tallos)


def fichas_de_anexos(fichas: list[dict], nombres: list[str]) -> list[dict]:
    """La ficha de cada anexo según `fichas_anexos` del prompt (esquema v9, 2026-11-07), en el orden de `nombres` (los
    archivos que quedan como anexos), pura: casa por el nombre del archivo (sin mayúsculas, tildes ni extensión) y, lo
    que no casa, por orden. Un anexo sin ficha queda {}."""
    def tallo(n: str) -> str:
        return normalizar(Path(nombre_limpio(str(n or ""))).stem)

    libres = list(range(len(fichas)))
    salida: list[dict] = [{} for _ in nombres]
    for j, n in enumerate(nombres):
        t = tallo(n)
        k = next((i for i in libres if t and tallo(fichas[i].get("archivo", "")) == t), None)
        if k is None:
            k = next((i for i in libres if t and (t in tallo(fichas[i].get("archivo", "")) or tallo(fichas[i].get("archivo", "")) in t)
                      and tallo(fichas[i].get("archivo", ""))), None)
        if k is not None:
            libres.remove(k)
            salida[j] = {c: v for c, v in fichas[k].items() if c != "archivo" and v not in (None, "")}
    for j in range(len(nombres)):
        if not salida[j] and libres:
            k = libres.pop(0)
            salida[j] = {c: v for c, v in fichas[k].items() if c != "archivo" and v not in (None, "")}
    return salida


def descripciones_de_anexos(lineas: list[str], nombres: list[str]) -> list[str]:
    """La descripción de cada archivo anexo (`nombres`, en su orden) según la lista `anexos` del resultado del prompt
    («nombre: qué contiene», en el orden en que llegaron), pura. Casa primero por el nombre del archivo y, lo que no casa,
    por el orden; sin línea, vacío."""
    pares = []
    for ln in lineas or []:
        t = str(ln or "").strip()
        if not t:
            continue
        nombre, _, desc = t.partition(":")
        pares.append((normalizar(Path(nombre.strip()).stem), (desc or nombre).strip() if desc else t))
    salida = [""] * len(nombres)
    usadas = set()
    for i, n in enumerate(nombres):
        clave = normalizar(Path(n).stem)
        for j, (nom, desc) in enumerate(pares):
            if j not in usadas and nom and clave and (nom == clave or nom in clave or clave in nom):
                salida[i], _ = desc, usadas.add(j)
                break
    libres = [j for j in range(len(pares)) if j not in usadas]
    for i in range(len(nombres)):
        if not salida[i] and libres:
            salida[i] = pares[libres.pop(0)][1]
    return salida


VIA_TEXTO = {"std": "por el STD", "correo": "por correo", "mesa_partes": "por mesa de partes", "mano": "en mano",
             "otro": "por otra vía", "mesa_virtual": "por la mesa virtual"}


def historia(e, usuarios: dict[int, str]) -> list[dict]:
    """Lo que pasó con un recibido, de lo más antiguo a lo más reciente, con lo que guarda su fila (pura): se registró
    (por qué vía y quién), se le amplió el plazo, se respondió, se archivó. La sección «Recepción» la muestra al revés."""
    def cuando(v) -> str:
        return v.isoformat() if hasattr(v, "isoformat") else str(v or "")

    pasos = [{"fecha": cuando(e.creado_en), "texto": f"Registrado · llegó {VIA_TEXTO.get(e.via, e.via)}",
              "usuario": usuarios.get(e.creado_por, "") if e.creado_por else "", "nota": ""}]
    for a in e.ampliaciones or []:
        pasos.append({"fecha": str(a.get("en") or ""), "texto": f"Plazo ampliado {a.get('dias')} días hábiles",
                      "usuario": usuarios.get(a.get("usuario_id"), "") if a.get("usuario_id") else "",
                      "nota": f"Del {a.get('antes')} al {a.get('plazo')}."})
    if e.respondida_en:
        pasos.append({"fecha": cuando(e.respondida_en), "texto": "Respondido", "usuario": "", "nota": ""})
    if e.archivada_en and e.estado == "archivada":
        pasos.append({"fecha": cuando(e.archivada_en), "texto": "Archivado", "usuario": "", "nota": ""})
    return sorted(pasos, key=lambda x: x["fecha"])


def indice_principal(principal: str, nombres: list[str]) -> int | None:
    """¿Cuál de los archivos del envío (`nombres`, en su orden) es el principal que dice el resultado del prompt?
    → su posición, o None si no lo nombra o no casa con ninguno (pura). Casa por el nombre sin extensión, entero o
    contenido, como `descripciones_de_anexos`; si casan varios a medias, ninguno.

    El sufijo de la descarga repetida («x (1).pdf») no hace parecidos a dos archivos distintos (2026-12-03,
    REC-2026-00330/00331): primero casa el nombre tal cual, después el nombre sin ese sufijo, y solo entonces por
    contenido. Antes, «x (1).pdf» casaba a medias con «x.pdf» y un documento se llevaba el archivo de su vecino."""
    bruto = normalizar(Path(str(principal or "").strip()).stem)
    if not bruto:
        return None
    clave = normalizar(Path(nombre_limpio(str(principal or "").strip())).stem)
    tallos = [normalizar(Path(n or "").stem) for n in nombres]
    limpios = [normalizar(Path(nombre_limpio(n or "")).stem) for n in nombres]
    for i, t in enumerate(tallos):
        if t and t == bruto:
            return i
    for i, t in enumerate(limpios):
        if t and t == clave:
            return i
    parecidos = [i for i, t in enumerate(limpios) if t and t != clave and (clave in t or t in clave)]
    return parecidos[0] if len(parecidos) == 1 else None


def reparto_de_documentos(archivos_por_documento: list[list[str]], nombres: list[str]) -> list[list[int]]:
    """Varios documentos en un envío (esquema v8, 2026-11-03): los archivos de cada documento que dice el resultado del
    prompt (`archivos_por_documento`, el del primero en [0]) → sus posiciones en el envío (`nombres`), el suyo primero.
    Un archivo es de un solo documento (el primero que lo nombra); lo que no casa se queda fuera. Un documento que no
    nombra ningún archivo (la IA dejó `archivos: null`, 2026-11-09) toma el primero que nadie nombró, en el orden del envío,
    que es el orden en que el prompt pide listar los documentos (pura).

    Un nombre ya tomado NO lleva a otro archivo (2026-12-03, REC-2026-00330/00331): si dos documentos nombran el mismo
    archivo, el segundo viene DENTRO de ese PDF y se queda sin archivo propio; antes se llevaba al vecino que se le
    parecía por el sufijo «(1)» de la descarga repetida, y así un envío se partía en dos recibidos."""
    tomados: set[int] = set()
    salida: list[list[int]] = []
    for archivos in archivos_por_documento:
        mios: list[int] = []
        for nombre in archivos or []:
            i = indice_principal(str(nombre or ""), nombres)
            if i is not None and i not in tomados:
                tomados.add(i)
                mios.append(i)
        salida.append(mios)
    for k, archivos in enumerate(archivos_por_documento):
        if not [x for x in (archivos or []) if str(x or "").strip()]:
            libre = next((i for i in range(len(nombres)) if i not in tomados), None)
            if libre is not None:
                tomados.add(libre)
                salida[k] = [libre]
    return salida


# Lo que la ficha de un ARCHIVO del envío dice de él como documento (2026-11-07): las mismas claves que la ficha del
# recibido (api_entradas.CAMPOS_FICHA_ARCHIVO es este mismo).
CAMPOS_FICHA_ARCHIVO = ("documento", "clase", "tipo_documental", "categoria", "fecha_documento", "remitente", "remitente_cargo",
                        "remitente_institucion", "dirigido_a", "asunto", "referencia", "resumen", "accion_requerida", "plazo",
                        "observaciones")


def un_solo_tramite(nombres: list[str]) -> str:
    """El n.º de registro del STD que TODOS los archivos del envío llevan en el nombre, o «» si no lo comparten (pura).

    El STD descarga los archivos de un trámite con su número de prefijo (`2437652-OFICIO-…pdf`): el mismo prefijo dice que
    son del MISMO ENVÍO (punku/duplicados.py, grado `mismo_envio`)."""
    stds = {extraer_std(str(n or "")) for n in nombres if str(n or "").strip()}
    return stds.pop() if len(stds) == 1 and "" not in stds else ""


def ficha_de_documento(documento: dict, archivo: str = "") -> dict:
    """Un documento de la lista `documentos` como ficha de archivo (`fichas_anexos`): solo las claves de la ficha, cada una
    en una línea; `archivo` dice a cuál de los archivos del envío pertenece (pura)."""
    ficha: dict = {"archivo": archivo} if str(archivo or "").strip() else {}
    for k in CAMPOS_FICHA_ARCHIVO:
        v = documento.get(k)
        if isinstance(v, (list, tuple)):
            v = " · ".join(str(x).strip() for x in v if str(x or "").strip())
        v = " ".join(str(v).split()) if v not in (None, "", [], {}) else ""
        if v:
            ficha[k] = v
    return ficha


def documentos_a_anexos(val: dict, nombres: list[str], crudo: dict | None = None) -> list[str]:
    """Los `documentos` del bloque que NO son recibidos aparte, sino otros documentos del MISMO envío: salen de
    `documentos` y entran en `fichas_anexos`. → el aviso de cada uno (lista vacía si ninguno). MODIFICA `val` (y `crudo`,
    que viaja con él).

    2026-12-03, Edison: «la secretaria subió un solo conjunto y ahí se separó en dos, y en otro salieron más
    separaciones». REC-2026-00330/00331 (STD 2544426) y REC-2026-00310/00311 (STD 2540341): el mismo trámite del STD
    quedó en dos recibidos. Dos reglas, las dos de «los archivos que llegan juntos deben estar en un solo lugar, no
    repartidos como documentos individuales»:

    1. Todos los archivos del envío llevan el mismo n.º de trámite del STD → el trámite es UN recibido: ninguno de sus
       documentos se registra aparte, por más que el prompt los liste (el STD descarga el oficio, lo que remite y sus
       anexos con el mismo prefijo, y a veces con el mismo nombre y el sufijo «(1)»).
    2. Un documento sin archivo propio (el prompt lo pone dentro del archivo de otro) tampoco es un recibido aparte: está
       dentro de ese PDF, y la separación automática (punku/separar.py) lo saca como anexo al registrar.

    Lo que SÍ se sigue registrando aparte: varios documentos que llegan en archivos propios de trámites distintos (el caso
    del esquema v8, 2026-11-03: «ese señor ha enviado oficios, memorandos, informes»)."""
    docs = [d for d in (val.get("documentos") or []) if isinstance(d, dict)]
    limpios = [str(n) for n in nombres if str(n or "").strip()]
    if not docs or not limpios:
        return []
    tramite = un_solo_tramite(limpios)
    reparto = reparto_de_documentos([[str(x) for x in (val.get("archivos") or [])],
                                     *[[str(x) for x in (d.get("archivos") or [])] for d in docs]], limpios)
    fichas = [f for f in (val.get("fichas_anexos") or []) if isinstance(f, dict)]
    mantener: list[int] = []
    avisos: list[str] = []
    for k, d in enumerate(docs):
        propios = reparto[k + 1] if k + 1 < len(reparto) else []
        if tramite:
            motivo = f"los archivos del envío son todos del trámite {tramite} del STD"
        elif not propios:
            motivo = "el resultado lo pone dentro del archivo de otro documento"
        else:
            mantener.append(k)
            continue
        nombre = str(d.get("documento") or d.get("asunto") or f"el documento {k + 2}").strip()
        avisos.append(f"«{nombre}» no se registra aparte: {motivo}; queda como otro documento de este mismo recibido.")
        ficha = ficha_de_documento(d, limpios[propios[0]] if propios else "")
        if ficha.get("archivo"):
            fichas.append(ficha)
    if len(mantener) == len(docs):
        return []
    val["documentos"] = [docs[k] for k in mantener]
    if fichas:
        val["fichas_anexos"] = fichas
    if isinstance(crudo, dict):
        brutos = [d for d in (crudo.get("documentos") or []) if isinstance(d, dict)]
        if len(brutos) == len(docs):
            crudo["documentos"] = [brutos[k] for k in mantener]
    return avisos


def texto_de_documento(item: dict, version: int = 8) -> str:
    """Un documento de la lista `documentos` como un bloque `documento-recibido` propio, para leerlo con los mismos cruces
    (directorio, duplicado, documento propio, agenda). Sin asunto, el número del documento hace de asunto (pura)."""
    import json

    datos = {k: v for k, v in (item or {}).items() if k not in ("documentos", "tipo", "version")}
    if not str(datos.get("asunto") or "").strip():
        datos["asunto"] = str(datos.get("documento") or "Documento sin asunto")
    # Una clave por línea con su valor en JSON, que también es YAML (Punku no depende de una librería de YAML).
    return "\n".join([f"tipo: documento-recibido", f"version: {version}",
                       *(f"{k}: {json.dumps(v, ensure_ascii=False, default=str)}" for k, v in datos.items())]) + "\n"


# --- 3. conciliación con los documentos propios -----------------------------------------


def clave_numero(texto: str) -> str:
    """«Oficio N° 0456-2026-UGEL-H» → «OFICIO0456-2026-UGEL-H» (como servicios/grafo.py)."""
    t = unicodedata.normalize("NFKC", (texto or "").replace("º", "°")).upper()
    t = re.sub(r"N\s*\.?\s*[°º]\s*", "", t)
    return re.sub(r"\s+", "", t)


def cita_entrada(referencia: str, std: str, documento: str = "") -> bool:
    """¿La referencia de un oficio propio cita esta entrada? Por su número STD (como
    número completo, no dentro de otro) o por el número de su documento de origen."""
    if not referencia:
        return False
    if std and re.search(rf"(?<!\d){re.escape(std)}(?!\d)", referencia):
        return True
    clave = clave_numero(documento)
    return bool(clave and re.search(r"\d", clave) and len(clave) >= 8 and clave in clave_numero(referencia))


def recepcion_no_futura(fecha: str, hoy: str) -> str:
    """La fecha de recepción (AAAA-MM-DD) sin pasar de `hoy` (la de la entidad, `hoy_lima`): lo que dice haber llegado
    después de hoy llegó hoy. Lo que no es fecha, tal cual (lo rechaza quien valida). Pura."""
    try:
        return hoy if date.fromisoformat(fecha) > date.fromisoformat(hoy) else fecha
    except (TypeError, ValueError):
        return fecha


def hoy_lima() -> str:
    from zoneinfo import ZoneInfo

    from punku.config import config

    try:
        return datetime.now(ZoneInfo(config.zona_horaria)).date().isoformat()
    except Exception:  # zona desconocida: la del servidor
        return date.today().isoformat()


def texto_cita(e) -> str:
    """Cómo se cita la entrada en la Referencia de un oficio: «Oficio N° … (Reg. STD N° …)»."""
    base = e.documento or (f"Documento de {e.remitente}" if e.remitente else "Documento recibido")
    return f"{base} (Reg. STD N° {e.std_numero})" if e.std_numero else base


def es_ampliacion(entrada, doc_id) -> bool:
    """¿El documento propio es el oficio que pidió más plazo para esta entrada? Ese oficio la cita en su Referencia pero
    no la responde: la conciliación no lo toma por respuesta (2026-10-22)."""
    return any(a.get("documento_id") == doc_id for a in (entrada.ampliaciones or []))


def plazo_ampliado(plazo: str, dias: int, config: dict) -> str:
    """El plazo tras pedir `dias` hábiles más, contados desde el día hábil siguiente al plazo que tenía (pura)."""
    from punku import mesa_virtual as mv

    return mv.sumar_habiles(date.fromisoformat(plazo), dias, config).isoformat()


def relacion_respuesta(entrada, doc_id: int, contexto: str, usuario_id: int | None) -> dict:
    """La relación `doc:N` → `entrada:M` (responde) que acompaña a `vincular`: la registra Qillqa, que es dueña del grafo
    (por «relaciones.v1» cuando la pide la Mesa de Partes, en su propia transacción cuando concilia un documento)."""
    return {"origen": f"doc:{int(doc_id)}", "destino": f"entrada:{entrada.id}", "tipo": "responde", "contexto": contexto,
            "fuente": "auto", "texto": texto_cita(entrada), "usuario_id": usuario_id}


async def vincular(sesion: AsyncSession, entrada, doc: dict, usuario_id: int | None, contexto: str) -> bool:
    """El efecto en la entrada de que el documento propio `doc` ({id, estado}) la responda: pasa a «en atención» y, si
    el oficio ya está firmado o enviado, a «respondida» (con su evento y su aviso, por la bandeja). Devuelve si cambió
    algo de la entrada. No hace commit ni registra la relación (`relacion_respuesta`)."""
    from punku import eventos as punku_eventos

    cambio = False
    rol = rol_de(entrada, doc["id"])
    if rol == "respuesta" and entrada.respuesta_documento_id is None:
        entrada.respuesta_documento_id = doc["id"]
        cambio = True
    if entrada.estado == "nueva":
        entrada.estado = "en_atencion"
        cambio = True
    # Una consulta no cierra el recibido (falta responder); un traslado firmado o enviado lo deja atendido.
    if rol != "consulta" and doc["estado"] in ESTADOS_DOC_RESPONDE and entrada.estado == "en_atencion":
        entrada.estado = "respondida"
        entrada.respondida_en = datetime.now(timezone.utc)
        cambio = True
        punku_eventos.emitir(sesion, "entrada.respondida", f"entrada:{entrada.id}",
                             {"asunto": entrada.asunto or entrada.documento or "", "responsable_id": entrada.responsable_id,
                              "documento": f"doc:{doc['id']}"}, usuario_id=usuario_id)
        punku_eventos.avisar(
            sesion, entrada.responsable_id or entrada.creado_por,
            (f"Recibido atendido por traslado: «{(entrada.asunto or entrada.documento)[:120]}» (el oficio de traslado pasó a {doc['estado'].lower()})."
             if rol == "traslado" else
             f"Recibido respondido: «{(entrada.asunto or entrada.documento)[:120]}» (el oficio de respuesta pasó a {doc['estado'].lower()})."),
            tipo="entrada", destino=f"entrada:{entrada.id}", evitar=usuario_id,
        )
    return cambio


def anunciar_archivada(sesion, entrada, estado_antes: str, usuario_id: int | None) -> bool:
    """«entrada.archivada» (2026-11-09, el tema «Atendidos · Para conocimiento» del chat): lo que se archiva y era SOLO
    para conocimiento se cuenta, una vez por recibido (clave `entrada:N:archivada`: archivarlo otra vez tras reabrirlo
    no lo repite). Lo que pedía una acción y se archiva (repetido, sin trámite) no se cuenta. `estado_antes`: el estado
    antes del cambio (archivar lo ya archivado no es un hecho nuevo). → si lo emitió. Sin commit."""
    from punku import eventos as punku_eventos

    if entrada.estado != "archivada" or estado_antes == "archivada" or (entrada.atencion or "") != "conocimiento":
        return False
    punku_eventos.emitir(sesion, "entrada.archivada", f"entrada:{entrada.id}",
                         {"asunto": entrada.asunto or entrada.documento or "", "remitente": entrada.remitente or ""},
                         clave=f"entrada:{entrada.id}:archivada", usuario_id=usuario_id)
    return True


async def conciliar_documento(sesion: AsyncSession, doc: dict, usuario_id: int | None = None) -> dict:
    """Tras guardar o cambiar de estado un documento propio (`doc` = {id, estado, referencia}): lo vincula con las
    entradas que su Referencia cita y, si ya está firmado o enviado, da por respondidas las entradas que responde.
    → {tocadas, citadas (ids), relaciones (las de `relacion_respuesta`, para que Qillqa las registre y retire las
    automáticas por referencia que ya no cita)}. No hace commit."""
    from punku.modelos import Entrada

    referencia = str(doc.get("referencia") or "")
    citadas: list = []
    if referencia.strip():
        candidatas = (await sesion.execute(
            select(Entrada).where(Entrada.estado != "archivada", or_(Entrada.std_numero != "", Entrada.documento != ""))
        )).scalars().all()
        citadas = [e for e in candidatas if cita_entrada(referencia, e.std_numero, e.documento) and not es_ampliacion(e, doc["id"])]
    tocadas, relaciones = 0, []
    ids_citadas = {e.id for e in citadas}
    for e in citadas:
        relaciones.append(relacion_respuesta(e, doc["id"], "referencia", usuario_id))
        if await vincular(sesion, e, doc, usuario_id, "referencia"):
            tocadas += 1
    # Las que responde por «Responder» o por un vínculo manual: su estado sigue al oficio.
    if doc["estado"] in ESTADOS_DOC_RESPONDE:
        otras = (await sesion.execute(
            select(Entrada).where(or_(Entrada.respuesta_documento_id == doc["id"],
                                      Entrada.ficha_extra["roles_vinculo"][str(doc["id"])].astext == "traslado"), Entrada.estado == "en_atencion")
        )).scalars().all()
        for e in otras:
            if e.id not in ids_citadas:
                relaciones.append(relacion_respuesta(e, doc["id"], "responder", usuario_id))
                if await vincular(sesion, e, doc, usuario_id, "responder"):
                    tocadas += 1
    return {"tocadas": tocadas, "citadas": ids_citadas, "relaciones": relaciones}


async def conciliar_todo(sesion: AsyncSession) -> tuple[int, list[dict]]:
    """Pasada completa (al abrir la bandeja de recibidos): cubre lo que se guardó antes de que existiera la bandeja o
    por un camino que no concilia. Los documentos, por «documentos.v1». → (entradas que cambiaron, relaciones que
    registrar después del commit)."""
    from punku.modelos import Entrada
    from punku import puertos

    abiertas = (await sesion.execute(
        select(Entrada).where(Entrada.estado.in_(ESTADOS_ABIERTOS))
    )).scalars().all()
    if not abiertas:
        return 0, []
    docs = await puertos.referencias_de_documentos()
    por_id = {d["id"]: d for d in docs}
    tocadas, relaciones = 0, []
    for e in abiertas:
        for d in docs:
            ref = d["referencia"]
            if ref and cita_entrada(ref, e.std_numero, e.documento) and not es_ampliacion(e, d["id"]):
                relaciones.append(relacion_respuesta(e, d["id"], "referencia", None))
                if await vincular(sesion, e, d, None, "referencia"):
                    tocadas += 1
        d = por_id.get(e.respuesta_documento_id) if e.respuesta_documento_id else None
        # Cualquier estado ABIERTO, no solo «en atención» (2026-12-07): un recibido con su respuesta ya firmada seguía
        # contando como «nos toca» solo porque nadie había pulsado «En atención» antes. `vincular` sube el estado igual.
        if d is not None and d["estado"] in ESTADOS_DOC_RESPONDE and e.estado in ESTADOS_ABIERTOS:
            relaciones.append(relacion_respuesta(e, d["id"], "responder", None))
            if await vincular(sesion, e, d, None, "responder"):
                tocadas += 1
    return tocadas, relaciones


MINIMO_PARA_EL_RESUMEN = 5
"""Desde cuántos vencidos de una pasada el chat manda UN resumen en vez de un aviso por documento (2026-12-03, Edison:
«eso aplicaría solo cuando son 5 vencimientos a más acumulados; si son menos de 5 sería bueno que mande por separado con
sus documentos adjuntos»). Aquí no se publica nada: la pasada lo dice en `aparte` de cada «entrada.vencida» («si» cuando
son pocos) y Qillqa tiene una regla para cada caso."""


async def avisar_vencidas(sesion: AsyncSession, hoy: str | None = None) -> int:
    """Un aviso por entrada cuyo plazo venció sin respuesta, a su responsable (o a quien la registró), y para el chat, según
    cuántas vencieron en esta pasada (2026-12-03, Edison): MENOS de `MINIMO_PARA_EL_RESUMEN`, cada una por separado con su
    ficha y sus archivos (`aparte` = «si» en «entrada.vencida»); de ahí en adelante, UN resumen («entrada.vencidas»,
    2026-11-23: 15 a 25 mensajes de golpe tapaban lo importante). Solo lo que de verdad vence
    (`atencion.vence_sin_respuesta`): no lo que es para conocimiento, ni lo que no pide nada al despacho, ni la invitación
    que ya está en la agenda; lo que una persona marcó «Requiere atención: No» no entra a la consulta. Devuelve cuántos
    avisos creó. No hace commit."""
    from punku.modelos import Entrada
    from punku import atencion as at
    from punku import eventos as punku_eventos

    from punku import plazos

    hoy = hoy or hoy_lima()
    filas = (await sesion.execute(
        select(Entrada).where(Entrada.estado.in_(ESTADOS_ABIERTOS), Entrada.requiere_atencion.is_(True),
                              Entrada.aviso_vencida_en.is_(None),
                              Entrada.atencion.notin_([x for x in at.ATENCION_SIN_RESPUESTA if x]))
        .order_by(Entrada.plazo, Entrada.id)
    )).scalars().all()
    vencidas: list[tuple] = []
    for e in filas:
        # Solo lo que venció de verdad (2026-11-25): ni el evento que pasó, ni lo demorado (un plazo que puso la regla).
        if plazos.situacion(e, hoy) != "vencida" or (e.atencion == "agendar" and await _en_la_agenda(e.id)):
            continue
        limite = plazos.limite(e)[0]
        punku_eventos.avisar(
            sesion, e.responsable_id or e.creado_por,
            f"Sin respuesta: venció el plazo ({limite}) de «{(e.asunto or e.documento or 'documento recibido')[:120]}».",
            tipo="entrada", destino=f"entrada:{e.id}",
        )
        e.aviso_vencida_en = datetime.now(timezone.utc)
        vencidas.append((e, limite))
    # Cuántas vencieron decide CÓMO se cuentan (2026-12-03): pocas, cada una en su aviso; muchas, un resumen. Los hechos se
    # emiten igual en los dos casos (la campana y la bandeja no cambian): lo que cambia es `aparte`, que elige la regla.
    aparte = "si" if 0 < len(vencidas) < MINIMO_PARA_EL_RESUMEN else "no"
    for e, limite in vencidas:
        punku_eventos.emitir(sesion, "entrada.vencida", f"entrada:{e.id}",
                             {"asunto": e.asunto or e.documento or "", "responsable_id": e.responsable_id, "plazo": limite,
                              "tema_chat": tema_chat_de(e), "aparte": aparte},
                             clave=f"entrada:{e.id}:vencida:{limite}")
    if vencidas and aparte == "no":
        datos = resumen_de_vencidas([e for e, _ in vencidas], hoy)
        punku_eventos.emitir(sesion, "entrada.vencidas", "", datos,
                             clave=f"entradas:vencidas:{hoy}:{','.join(str(e.id) for e, _ in vencidas)}"[:160])
    return len(vencidas)


MAX_EN_EL_RESUMEN = 30


def resumen_de_vencidas(filas, hoy: str) -> dict:
    """Lo que cuenta «entrada.vencidas» (pura): {fecha, n, recibidos: [{id, documento, remitente, asunto, plazo,
    responsable_id}] (hasta `MAX_EN_EL_RESUMEN`; `n` dice cuántos son), ruta} de las entradas que vencieron.
    El asunto ENTERO, como en «entrada.registrada» (2026-12-03, Edison, lo que pide el diputado: «esas notificaciones
    completas»): quien escribe el aviso decide cuánto cabe, aquí no se recorta."""
    from punku import plazos

    return {"fecha": hoy, "n": len(filas), "ruta": "/recibidos?vencidas=1",
            "recibidos": [{"id": e.id, "documento": e.documento or "", "remitente": e.remitente or "",
                           "asunto": e.asunto or e.documento or "", "plazo": plazos.limite(e)[0],
                           "responsable_id": e.responsable_id} for e in filas[:MAX_EN_EL_RESUMEN]]}


async def _en_la_agenda(entrada_id: int) -> bool:
    """¿El recibido tiene una actividad CONFIRMADA en la agenda (`plazos.en_la_agenda`)? Lo propuesto (lo que el detector leyó
    del documento) todavía espera que alguien decida (2026-11-25). Sin los módulos o si falla, no."""
    from punku import plazos

    return bool((await plazos.en_la_agenda(entrada_id) or {}).get("confirmado"))


# --- 4. el resumen del grupo (puras) ------------------------------------------------------
# El equipo resume cada documento con el prompt de recepción (repo `prompts`,
# skills/documentos-administrativos/references/recepcion-comunicado-y-agenda.md): un mensaje de
# formato fijo, COMUNICADO («📌 NUEVO DOCUMENTO RECIBIDO») o AGENDA («🗓️ AGENDA — NUEVA
# ACTIVIDAD»). Pegado en la ficha, llena sus campos; si es AGENDA, propone además el
# evento. Se lee por los RÓTULOS («Remitente:», «Fecha:»…), no por los emojis, que cambian
# según el teclado (🏛 / 🏛️).

_RE_ADORNO = re.compile(r"^[^\w«\"“”(¡¿\-]+")
_ROTULOS_RESUMEN = (
    "fecha del documento", "registro std", "dirigido a", "remitente", "convoca", "recibido", "participa",
    "asunto", "contenido", "detalle", "informaci[oó]n solicitada", "norma o dispositivo",
    "acci[oó]n requerida", "acci[oó]n previa", "plazo", "prioridad", "confirmaci[oó]n",
    "fecha", "hora", "lugar", "modalidad", "documento",
)
_RE_ROTULO_RESUMEN = re.compile(r"^(" + "|".join(_ROTULOS_RESUMEN) + r")\s*:\s*(.*)$", re.I)
_LISTAS_RESUMEN = ("contenido", "detalle", "informacion solicitada")
_RE_FECHA_DMA = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_RE_HORA = re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(?:h\b|hrs?\b|horas\b)?\s*(a\.?\s*m\.?|p\.?\s*m\.?)?", re.I)


def _valor(v: str) -> str:
    """El valor de un campo sin comillas; «NO INDICA» es vacío."""
    v = _espacios(v or "").strip(" \"'«»“”")
    return "" if normalizar(v).startswith("no indica") else v


def _fecha_dma(v: str) -> str:
    m = _RE_FECHA_DMA.search(v or "")
    return _fecha_valida(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else ""


def _hora(v: str) -> str:
    """«15:00 h» → «15:00»; «6:30 p. m.» → «18:30». Vacío si no consta."""
    v = _valor(v)
    m = _RE_HORA.search(v) if v else None
    if not m:
        return ""
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    sufijo = (m.group(3) or "").replace(" ", "").replace(".", "").lower()
    if sufijo == "pm" and h < 12:
        h += 12
    elif sufijo == "am" and h == 12:
        h = 0
    return f"{h:02d}:{mi:02d}" if h < 24 and mi < 60 else ""


def _registro_std(v: str) -> str:
    """«N.° 0002420835» → «2420835»; un número que no es del STD (una proposición, un
    código raro) queda vacío."""
    m = re.match(r"^(?:N\s*[.°º]*\s*)?0*(\d{4,})\b", _valor(v), re.I)
    return m.group(1)[:20] if m else ""


def _via_de(v: str) -> str:
    n = normalizar(v)
    if "correo" in n:
        return "correo"
    if "mesa de partes" in n:
        return "mesa_partes"
    if "std" in n or "tramite" in n:
        return "std"
    return "otro" if n else ""


def _atencion_de_accion(accion: str) -> str:
    """La acción requerida del resumen («Gestionar ante el MEF…») como tipo de atención."""
    n = normalizar(accion)
    if not n or n.startswith("ninguna"):
        return "conocimiento"
    if re.search(r"\b(agend\w*|reunion|audiencia|cita|asistir|asistencia|coordinar fecha|participar)\b", n):
        return "agendar"
    if re.search(r"\b(interced\w*|gestionar|articular|intermedia\w*|buenos oficios)\b", n):
        return "interceder"
    if re.search(r"\b(opinion|pronunci\w*|posicion)\b", n):
        return "emitir_opinion"
    return "responder"


def _tipo_evento(titulo: str, convoca: str) -> str:
    n = normalizar(f"{titulo} {convoca}")
    if "pleno" in n:
        return "pleno"
    if "comision" in n and "sesion" in n:
        return "comision"
    return "externa"


def leer_resumen(texto: str) -> dict:
    """El mensaje del prompt de recepción → {tipo, ficha, evento, avisos}. `ficha` trae
    solo los campos que el mensaje dice (lo demás queda como estaba); `evento`, en una
    AGENDA con fecha, los datos para la Agenda; `tipo`: 'comunicado' | 'agenda' | ''."""
    tipo = ""
    campos: dict[str, str] = {}
    listas: dict[str, list[str]] = {}
    actual = ""
    documento_suelto = titulo = ""
    for bruta in (texto or "").splitlines():
        linea = _RE_ADORNO.sub("", bruta.strip()).strip()
        if not linea:
            continue
        n = normalizar(linea)
        if n.startswith("enrutamiento") or "no copiar al grupo" in n or n.startswith("———"):
            continue
        if n.startswith("nuevo documento recibido"):
            tipo, actual = "comunicado", ""
            continue
        if n.startswith("agenda") and "nueva actividad" in n:
            tipo, actual = "agenda", ""
            continue
        m = _RE_ROTULO_RESUMEN.match(linea)
        if m:
            actual = normalizar(m.group(1))
            campos[actual] = m.group(2).strip()
            if actual in _LISTAS_RESUMEN and campos[actual]:
                listas.setdefault(actual, []).append(campos[actual])
            continue
        if actual in _LISTAS_RESUMEN:
            listas.setdefault(actual, []).append(linea.lstrip("-• ").strip())
        elif actual == "asunto":
            campos["asunto"] = f"{campos['asunto']} {linea}".strip()
        elif not actual and bruta.lstrip().startswith("📄") and not documento_suelto:
            documento_suelto = linea
        elif not actual and bruta.lstrip().startswith("📌") and not titulo:
            titulo = linea
    if not tipo and campos:
        tipo = "agenda" if {"convoca", "hora", "lugar"} & set(campos) else "comunicado"
    avisos: list[str] = []
    if not campos:
        return {"tipo": "", "ficha": {}, "evento": None,
                "avisos": ["No se reconoció el formato del resumen del grupo (📄 Remitente, 📅 Fecha, 📝 Asunto…)."]}

    documento = _valor(campos.get("documento", "") or documento_suelto)
    remitente = _valor(campos.get("remitente", "") or campos.get("convoca", ""))
    cargo = ""
    for sep in (" — ", " – ", " - "):
        if sep in remitente:
            remitente, cargo = (x.strip() for x in remitente.split(sep, 1))
            break
    asunto = _valor(campos.get("asunto", ""))
    lineas = [x for c in ("contenido", "detalle") for x in listas.get(c, []) if _valor(x)]
    if listas.get("informacion solicitada"):
        lineas.append("Información solicitada: " + "; ".join(_valor(x) for x in listas["informacion solicitada"] if _valor(x)))
    if _valor(campos.get("norma o dispositivo", "")):
        lineas.append("Norma: " + _valor(campos["norma o dispositivo"]))
    accion = _valor(campos.get("accion requerida", ""))
    previa = _valor(campos.get("accion previa", ""))
    if accion and not normalizar(accion).startswith("ninguna"):
        lineas.append("Acción requerida: " + accion)
    if previa and not normalizar(previa).startswith("ninguna"):
        lineas.append("Acción previa: " + previa)

    ficha: dict = {}
    if documento:
        ficha["documento"] = documento[:300]
    if remitente:
        ficha["remitente"], ficha["remitente_cargo"] = remitente[:300], cargo[:300]
    if asunto:
        ficha["asunto"] = asunto
    if lineas:
        ficha["resumen"] = "\n".join(f"- {x}" for x in lineas)
    for clave, campo in (("fecha_documento", "fecha del documento"), ("fecha_recepcion", "recibido")):
        f = _fecha_dma(campos.get(campo, ""))
        if f:
            ficha[clave] = f
    if _via_de(campos.get("recibido", "")):
        ficha["via"] = _via_de(campos["recibido"])
    if _registro_std(campos.get("registro std", "")):
        ficha["std_numero"] = _registro_std(campos["registro std"])

    evento = None
    if tipo == "agenda":
        ficha["clase"] = "citacion" if "citaci" in normalizar(f"{documento} {asunto}") else "invitacion"
        ficha["atencion"] = "agendar"
        confirmacion = _fecha_dma(campos.get("confirmacion", ""))
        if confirmacion:
            ficha["plazo"] = confirmacion
        fecha = _fecha_dma(campos.get("fecha", ""))
        if not fecha:
            avisos.append("La actividad no tiene fecha: no se propone el evento de la Agenda.")
        else:
            hora = _hora(campos.get("hora", ""))
            nombre = _valor(titulo) or asunto or documento or "Actividad"
            modalidad = normalizar(_valor(campos.get("modalidad", "")))
            descripcion = [f"Convoca: {_valor(campos.get('convoca', ''))}"] if _valor(campos.get("convoca", "")) else []
            descripcion += [f"- {x}" for x in listas.get("detalle", []) if _valor(x)]
            if previa and not normalizar(previa).startswith("ninguna"):
                descripcion.append(f"Acción previa: {previa}")
            evento = {
                "titulo": nombre[:300],
                "tipo": _tipo_evento(nombre, _valor(campos.get("convoca", ""))),
                "inicio": f"{fecha}T{hora or '00:00'}:00",
                "todo_el_dia": not hora,
                "lugar": _valor(campos.get("lugar", ""))[:300],
                "modalidad": "virtual" if modalidad.startswith("virtual") else "mixta" if modalidad.startswith("mixta") else "presencial",
                "descripcion": "\n".join(descripcion),
            }
            if not hora:
                avisos.append("La hora no consta: el evento queda como de todo el día.")
    else:
        if accion or "accion requerida" in campos:
            ficha["atencion"] = _atencion_de_accion(accion)
        plazo = _fecha_dma(campos.get("plazo", ""))
        if plazo:
            ficha["plazo"] = plazo
        doc_clase = extraer_documento(documento)[1] if documento else ""
        if documento or asunto:
            ficha["clase"] = clase_de(f"{documento}\n{asunto}", doc_clase)
    return {"tipo": tipo, "ficha": ficha, "evento": evento, "avisos": avisos}


# --- 5. Word e imágenes a PDF, y partes de un mismo documento ----------------------------

IMAGENES = (".jpg", ".jpeg", ".png", ".webp")
OFIMATICA = (".docx", ".doc", ".odt", ".rtf")
ADMITIDOS = (".pdf", *OFIMATICA, *IMAGENES)


class ErrorConversion(Exception):
    """Un archivo que no se pudo pasar a PDF o unir; el mensaje es para la persona."""


def convertir_a_pdf(ruta: Path, carpeta: Path) -> Path:
    """El PDF de `ruta` (el mismo si ya lo es): las imágenes con Pillow, Word y similares
    con LibreOffice sin pantalla. El resultado queda en `carpeta`."""
    sufijo = ruta.suffix.lower()
    if sufijo == ".pdf":
        return ruta
    destino = carpeta / f"{ruta.stem}.pdf"
    if sufijo in IMAGENES:
        from PIL import Image, ImageOps

        try:
            with Image.open(ruta) as img:
                ImageOps.exif_transpose(img).convert("RGB").save(destino, "PDF", resolution=150)
        except OSError as e:
            raise ErrorConversion("La imagen está dañada o no se puede leer.") from e
        return destino
    if sufijo not in OFIMATICA:
        raise ErrorConversion("Solo PDF, Word o imágenes (JPG, PNG).")
    try:
        # Perfil propio: si alguien tiene LibreOffice abierto, el perfil compartido estaría bloqueado.
        subprocess.run(
            ["soffice", f"-env:UserInstallation={(Path(carpeta).resolve() / 'perfil-libreoffice').as_uri()}", "--headless",
             "--convert-to", "pdf", "--outdir", str(carpeta), str(ruta)],
            capture_output=True, timeout=180, check=True,
        )
    except FileNotFoundError as e:
        raise ErrorConversion("Falta LibreOffice en el servidor: convierta el Word a PDF y súbalo.") from e
    except (subprocess.SubprocessError, OSError) as e:
        raise ErrorConversion("No se pudo convertir el Word a PDF.") from e
    if not destino.is_file():
        raise ErrorConversion("No se pudo convertir el Word a PDF.")
    return destino


def unir_pdfs(rutas: list[Path], destino: Path) -> Path:
    """Las partes de un mismo envío (citación, agenda, proyectos…) en un solo PDF, en el
    orden dado. `pdfunite` es de poppler, como `pdftotext`."""
    try:
        subprocess.run(["pdfunite", *map(str, rutas), str(destino)], capture_output=True, timeout=300, check=True)
    except FileNotFoundError as e:
        raise ErrorConversion("Falta «pdfunite» (poppler-utils) en el servidor.") from e
    except (subprocess.SubprocessError, OSError) as e:
        raise ErrorConversion("No se pudieron unir los PDF (alguno está dañado o protegido).") from e
    return destino


# --- 6. el proyecto de ley que trae un recibido (prompt 25) ---------------------------------------------------------------
# Edison (2026-11-03): «nos llegan varias proposiciones de proyectos de ley al correo, al STD o por WhatsApp; identificar los
# datos y compartir a Telegram, y que la mesa de partes ya tenga esa capacidad». La ficha la lee «pegado.v1» con el esquema
# `proyecto-ley-recibido` de Qillqa; aquí se guarda en el recibido (`Entrada.proyecto_ley`) y se cuenta por la bandeja.

FORMATO_PROYECTO_LEY = "proyecto-ley-recibido"
# Lo que viaja en el evento además de la ficha: lo que el recibido ya sabe y la ficha no trajo.
_DEL_RECIBIDO = {"fecha_recepcion": "fecha_recepcion", "via": "via", "documento": "documento"}


def datos_proyecto_ley(e, ficha: dict) -> dict:
    """Los datos del evento `entrada.proyecto_ley` (puro): la ficha del pegado, completada con la fecha, la vía y el
    documento del recibido cuando la ficha no los trae, y el n.º STD y el responsable del recibido."""
    d = {k: v for k, v in (ficha or {}).items() if k != "observaciones"}
    for clave, columna in _DEL_RECIBIDO.items():
        if not d.get(clave) and getattr(e, columna, ""):
            d[clave] = getattr(e, columna)
    d["std_numero"] = getattr(e, "std_numero", "") or ""
    d["responsable_id"] = getattr(e, "responsable_id", None)
    return d


def mensaje_sin_cerca(texto: str) -> str:
    """El mensaje del grupo que la IA escribió fuera del bloque, sin la cerca ```text … ``` con que suele venir (puro)."""
    t = (texto or "").strip()
    t = re.sub(r"^```[\w-]*[ \t]*\n", "", t)
    return re.sub(r"\n?```\s*$", "", t).strip()


def guardar_proyecto_ley(sesion, e, ficha: dict, mensaje: str, usuario_id: int | None, compartir: bool = True) -> dict:
    """Guarda la ficha del proyecto de ley en el recibido y, si `compartir`, la cuenta por la bandeja (sin commit: es de
    quien llama). Cada vez que se comparte lleva su propia clave: corregir y volver a compartir publica de nuevo; guardar
    sin compartir no publica nada. → lo guardado."""
    from punku import eventos

    antes = dict(getattr(e, "proyecto_ley", None) or {})
    veces = int(antes.get("compartido") or 0) + (1 if compartir else 0)
    e.proyecto_ley = {"ficha": dict(ficha or {}), "mensaje": mensaje_sin_cerca(mensaje)[:4000], "usuario_id": usuario_id,
                      "guardado_en": datetime.now(timezone.utc).isoformat(), "compartido": veces}
    if compartir:
        eventos.emitir(sesion, "entrada.proyecto_ley", f"entrada:{e.id}", datos_proyecto_ley(e, ficha),
                       clave=f"entrada:{e.id}:proyecto_ley:{veces}", usuario_id=usuario_id)
    eventos.bitacora(sesion, usuario_id, "proyecto_ley",
                     f"Recibido {e.id}: ficha del proyecto de ley «{str((ficha or {}).get('titulo') or '')[:200]}»"
                     + (" (compartida)" if compartir else ""))
    return e.proyecto_ley


# --- 7. la respuesta a una invitación a la que no se asistirá (2026-11-07) -----------------------------------------------
# El audio del equipo: «hay oficios de invitación a los que el doctor no va a poder asistir, pero se tiene que responder con
# otro oficio». Las fórmulas son las de la casa (docs/redaccion-administrativa.md §11 de Qillqa); sin rayas (§4).


def parrafos_inasistencia(e) -> list[str]:
    """Los párrafos del borrador que agradece una invitación y excusa la inasistencia (puro sobre la ficha)."""
    que = (getattr(e, "asunto", "") or "").strip().rstrip(".")
    documento = (getattr(e, "documento", "") or "").strip()
    cita = f"mediante el {documento}" if documento else "mediante el documento de la referencia"
    actividad = f", relativa a «{que}»" if que else ""
    return [
        f"Es grato dirigirme a usted para saludarlo cordialmente y, a la vez, agradecer la invitación cursada {cita}{actividad}.",
        "Al respecto, lamento comunicarle que, por compromisos asumidos con anterioridad en el ejercicio de la función "
        "parlamentaria, no me será posible asistir. Reitero la disposición de este despacho para seguir colaborando con su "
        "institución en los asuntos de interés de la población.",
    ]
