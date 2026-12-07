"""PARENTESCO entre archivos recibidos: qué es un duplicado y qué no (2026-11-07, Edison: «una entidad responde con cinco
documentos y Qillqa marca dos como duplicados, aunque son distintos»).

La causa era tratar el número de registro del STD como si fuera el documento: el STD descarga TODOS los archivos de un
envío con el mismo prefijo (`2437652_Oficio.pdf`, `2437652_Informe-tecnico.pdf`…), así que el segundo, el tercero y los
demás quedaban «repetidos». El número del STD dice que los archivos son del MISMO TRÁMITE, no que sean el mismo archivo.

Aquí se distingue, de más a menos grave (`GRADOS`):

| grado | qué es | qué hace la Mesa de Partes |
|---|---|---|
| `identico` | los mismos bytes (SHA-256) | no lo vuelve a registrar: abre el que ya está |
| `mismo_contenido` | el mismo texto con otros bytes (otra descarga, otra impresión a PDF) | avisa y deja la casilla sin marcar; la persona decide |
| `version` | el mismo documento (mismo número y remitente) con el texto cambiado, o el texto casi igual | avisa: «¿otra versión?»; se registra si la persona quiere |
| `mismo_envio` | comparte el registro del STD o llegó en el mismo lote con el mismo número de trámite | informa: es parte del mismo envío (anexo o documento hermano) |
| `relacionado` | comparte un CUI, un expediente o un proyecto de ley, con contenido distinto | informa: se relacionan, no se repiten |

Solo `identico` bloquea. Nada se elimina ni se descarta solo: lo demás se avisa para que una persona lo revise. Todo es
PURO (lo prueba tests/test_duplicados.py); la API (api_entradas.py) da los datos de lo ya registrado.

METADATOS PRIMERO (2026-11-09, Edison: «comparar cada PDF sería muy tedioso… de forma predeterminada debe identificar
duplicados con los metadatos»). La huella del archivo y la del texto (dos claves, se comparan al instante), el número del
documento, el remitente, la fecha, las páginas, el STD y los códigos (CUI, proyecto de ley, expediente) deciden quién es
CANDIDATO (`candidato`). El parecido del texto (tejas) solo se mide con los candidatos, para confirmar «otra versión»; con
todos, solo cuando la persona lo pide («Buscar parecidos por texto», `por_texto=True`).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field

GRADOS = ("identico", "mismo_contenido", "version", "mismo_envio", "relacionado")
ETIQUETA = {
    "identico": "Es el mismo archivo",
    "mismo_contenido": "Mismo contenido con otro archivo",
    "version": "Puede ser otra versión",
    "mismo_envio": "Del mismo envío",
    "relacionado": "Relacionado",
}
# Bajo este largo, un texto no basta para afirmar que dos archivos dicen lo mismo (un escaneo sin OCR, una portada).
TEXTO_MINIMO = 400
# Desde cuánta semejanza (Jaccard de tejas de 5 palabras) dos textos son «casi el mismo».
CASI_IGUAL = 0.85
# Desde cuánta, con el mismo número documental, es otra versión del mismo documento.
VERSION = 0.45


def _plano(texto: str) -> str:
    t = unicodedata.normalize("NFKD", (texto or "").replace("º", "°")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def huella_texto(texto: str) -> str:
    """La huella del CONTENIDO: el SHA-256 del texto sin tildes, signos, mayúsculas ni espacios de más. Vacía si el texto
    es muy corto para decir algo (un escaneo sin capa de texto)."""
    p = _plano(texto)
    return hashlib.sha256(p.encode()).hexdigest() if len(p) >= TEXTO_MINIMO else ""


def tejas(texto: str, n: int = 5, limite: int = 60_000) -> frozenset[int]:
    """Las tejas (shingles) de n palabras del texto, como enteros: lo que se compara para medir la semejanza."""
    palabras = _plano((texto or "")[:limite]).split()
    if len(palabras) < n:
        return frozenset()
    return frozenset(hash(" ".join(palabras[i:i + n])) for i in range(len(palabras) - n + 1))


def semejanza(a: frozenset[int], b: frozenset[int]) -> float:
    """Jaccard de dos conjuntos de tejas (0 si alguno está vacío)."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def cota(a: frozenset[int], b: frozenset[int]) -> float:
    """El tope de `semejanza(a, b)` sin cruzar los conjuntos: la intersección no pasa del menor ni la unión baja del mayor."""
    if not a or not b:
        return 0.0
    return min(len(a), len(b)) / max(len(a), len(b))


_RE_NUMERO = re.compile(r"\d+")


def numero_documental(documento: str) -> str:
    """«Oficio N.º 0456-2026-MPVA/ALC» → «oficio 456 2026 mpva alc»: el número comparable de un documento (sin ceros a la
    izquierda ni signos). Vacío si no trae cifras (no identifica nada)."""
    p = _plano(documento)
    if not _RE_NUMERO.search(p):
        return ""
    p = re.sub(r"\b(n|no|nro|numero)\b", " ", p)
    return re.sub(r"\s+", " ", _RE_NUMERO.sub(lambda m: str(int(m.group())), p)).strip()


@dataclass
class Huella:
    """Lo que se compara de un archivo: su id (si ya está registrado), su nombre y lo que se leyó de él."""
    nombre: str = ""
    id: int | None = None
    sha256: str = ""
    texto: str = ""
    std: str = ""
    documento: str = ""
    remitente: str = ""
    identificadores: frozenset[str] = frozenset()   # «cui:2345678», «pl:1234-2025», «expediente:…»
    lote: str = ""                                    # el lote en que llegó (mismo lote = mismo envío)
    fecha: str = ""                                   # la fecha del documento (AAAA-MM-DD)
    paginas: int = 0
    anexo: bool = False                               # un anexo de un recibido (su texto no se guarda aparte)
    asunto: str = ""                                  # el asunto (la regla de pertenencia, 2026-11-14)
    codigo: str = ""                                  # su número de registro («REC-2026-00204»), si ya está registrado
    huella_texto: str = ""
    _tejas: frozenset[int] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not self.huella_texto and self.texto:
            self.huella_texto = huella_texto(self.texto)

    @property
    def tejas(self) -> frozenset[int]:
        if self._tejas is None:
            self._tejas = tejas(self.texto)
        return self._tejas


def candidato(nuevo: Huella, otro: Huella) -> bool:
    """¿Los metadatos dicen que `otro` puede ser el mismo documento o uno de su trámite? Solo con estos se mide el texto.
    El remitente solo no basta (manda muchos documentos): con la fecha o con las páginas, sí."""
    if nuevo.std and nuevo.std == otro.std:
        return True
    if nuevo.identificadores & otro.identificadores:
        return True
    num = numero_documental(nuevo.documento)
    if num and num == numero_documental(otro.documento):
        return True
    misma_fecha = bool(nuevo.fecha) and nuevo.fecha == otro.fecha
    mismas_paginas = nuevo.paginas > 0 and nuevo.paginas == otro.paginas
    rem = _plano(nuevo.remitente)
    if rem and rem == _plano(otro.remitente) and (misma_fecha or mismas_paginas):
        return True
    return misma_fecha and mismas_paginas


def parentesco(nuevo: Huella, otro: Huella, por_texto: bool = False) -> dict | None:
    """Qué relación tiene `nuevo` con `otro`, la más grave que se pueda afirmar, con su motivo (o None si ninguna). El
    texto se mide solo si `otro` es candidato por sus metadatos, o con todos si `por_texto`."""
    if nuevo.sha256 and nuevo.sha256 == otro.sha256:
        return _p("identico", otro, "los mismos bytes (huella SHA-256 idéntica)", 1.0)
    if nuevo.huella_texto and nuevo.huella_texto == otro.huella_texto:
        return _p("mismo_contenido", otro, "el mismo texto, en otro archivo (otra descarga o copia)", 1.0)
    num_n, num_o = numero_documental(nuevo.documento), numero_documental(otro.documento)
    mismo_numero = bool(num_n) and num_n == num_o and (not nuevo.remitente or not otro.remitente
                                                       or _plano(nuevo.remitente) == _plano(otro.remitente))
    hay_texto = bool(nuevo.texto and otro.texto) and (por_texto or candidato(nuevo, otro))
    a, b = (nuevo.tejas, otro.tejas) if hay_texto else (frozenset(), frozenset())
    # El cruce de tejas es lo caro: se calcula solo si su cota alcanza el umbral que decide el grado (2026-11-09: comparar
    # con cada recibido congelaba la API al leer un PDF). Cuando no alcanza, el grado es el mismo; la semejanza exacta se
    # calcula después solo si el parentesco se informa.
    s = semejanza(a, b) if cota(a, b) >= (VERSION if mismo_numero else CASI_IGUAL) else None
    if s is not None and s >= CASI_IGUAL:
        return _p("version", otro, f"el texto coincide en un {round(s * 100)} %", s)
    if mismo_numero and ((s is not None and s >= VERSION) or not hay_texto):
        s = s or 0.0
        return _p("version", otro, f"el mismo número de documento ({otro.documento})"
                  + (f" y un texto parecido en un {round(s * 100)} %" if s else ""), max(s, 0.5))
    exacta = lambda: s if s is not None else semejanza(a, b)  # noqa: E731
    if nuevo.std and nuevo.std == otro.std:
        return _p("mismo_envio", otro, f"el mismo registro del STD ({nuevo.std}): otro archivo del mismo trámite", exacta())
    if nuevo.lote and nuevo.lote == otro.lote and mismo_numero:
        return _p("mismo_envio", otro, "llegó en el mismo envío con el mismo número", exacta())
    comunes = sorted(nuevo.identificadores & otro.identificadores)
    if comunes:
        return _p("relacionado", otro, "comparten " + ", ".join(_legible(c) for c in comunes[:3]), exacta())
    return None


def _legible(clave: str) -> str:
    tipo, _, valor = clave.partition(":")
    return f"{ {'cui': 'el CUI', 'pl': 'el proyecto de ley', 'expediente': 'el expediente'}.get(tipo, tipo)} {valor}"


def _p(grado: str, otro: Huella, motivo: str, s: float) -> dict:
    return {"grado": grado, "etiqueta": ETIQUETA[grado], "id": otro.id, "nombre": otro.nombre, "motivo": motivo,
            "semejanza": round(s, 3), "bloquea": grado == "identico", "confirmar": grado in ("mismo_contenido", "version")}


def parientes(nuevo: Huella, otros: list[Huella], limite: int = 5, por_texto: bool = False) -> list[dict]:
    """Los parentescos de `nuevo` con `otros`, del más grave al más leve (y, a igual grado, el más parecido primero)."""
    hallados = [p for o in otros if o is not nuevo and (p := parentesco(nuevo, o, por_texto))]
    hallados.sort(key=lambda p: (GRADOS.index(p["grado"]), -p["semejanza"]))
    return hallados[:limite]


# EL ANEXO OLVIDADO (2026-11-14, Edison: «si se sube un archivo que en realidad es un anexo de un recibido ya registrado, el
# prompt y el sistema deben detectarlo y ofrecer “Agregar a REC-…” en vez de crear un registro nuevo»). De más a menos
# seguro; solo PROPONE: la persona decide en la ventana de registro.
CITA_MINIMA = 3   # palabras del número citado («informe 7 2026»): con menos, «oficio 1» casaría con cualquier texto


def pertenece_a(nuevo: Huella, otros: list[Huella], anexo_de: str = "") -> dict | None:
    """El recibido YA REGISTRADO al que `nuevo` parece pertenecer como anexo, o None: {id, codigo, nombre, motivo, seguro}.

    1. `anexo_de` (lo que dice el prompt: «Anexo 2 del Oficio N.° 045-2026-…») es el número de un registrado (seguro);
    2. el mismo registro del STD (otro archivo del mismo trámite; seguro);
    3. un archivo SIN número propio cuyo texto cita el número de un registrado;
    4. un archivo sin número propio con el mismo remitente y el mismo asunto que un registrado.
    Solo se miran los principales registrados (con id); lo idéntico es un duplicado, no un anexo (pura)."""
    registrados = [o for o in otros if o.id is not None and not o.anexo and not (nuevo.sha256 and o.sha256 == nuevo.sha256)]
    sale = lambda o, motivo, seguro: {"id": o.id, "codigo": o.codigo, "nombre": o.nombre, "motivo": motivo, "seguro": seguro}  # noqa: E731
    num_anexo = numero_documental(anexo_de)
    if num_anexo:
        for o in registrados:
            num = numero_documental(o.documento)
            # «Anexo 2 del Oficio N.° 045-2026-…» contiene el número del registrado («oficio 45 2026 …»).
            if num and (num == num_anexo or (len(num.split()) >= CITA_MINIMA and f" {num} " in f" {num_anexo} ")):
                return sale(o, f"el archivo dice que es anexo de {o.documento}", True)
    if nuevo.std:
        for o in registrados:
            if o.std == nuevo.std:
                return sale(o, f"el mismo registro del STD ({nuevo.std})", True)
    if numero_documental(nuevo.documento):
        return None   # tiene número propio: es un documento en sí, no un anexo suelto
    citado = f" {numero_documental(nuevo.texto)} " if nuevo.texto else ""
    if citado.strip():
        for o in registrados:
            num = numero_documental(o.documento)
            if len(num.split()) >= CITA_MINIMA and f" {num} " in citado:
                return sale(o, f"su texto cita {o.documento}", False)
    rem, asu = _plano(nuevo.remitente), _plano(nuevo.asunto)
    if rem and len(asu) >= 15:
        for o in registrados:
            if _plano(o.remitente) == rem and _plano(o.asunto) == asu:
                return sale(o, "el mismo remitente y el mismo asunto", False)
    return None


def duplicado_de(lista: list[dict]) -> dict | None:
    """De los parentescos, el que impide registrar (solo el archivo idéntico), con la forma de siempre {id, motivo}."""
    for p in lista:
        if p["bloquea"]:
            return {"id": p["id"], "motivo": f"mismo archivo (huella idéntica){': ' + p['nombre'] if p['id'] is None and p['nombre'] else ''}"}
    return None
