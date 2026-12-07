"""¿El archivo que llega es una norma publicada? (2026-11-18; puro).

Edison registró un envío de EsSalud con cuatro archivos: el oficio que los remite, una matriz de aportes, la Resolución
Ministerial 179-2026-TR y la Ley 32568 de El Peruano. Una norma así suele estar ya en la biblioteca Calibre: si está, la Mesa
de Partes la enlaza en vez de guardar otra copia (punku/archivo.py, `enlazar_a`; la búsqueda, por «biblioteca.v1»). Aquí
solo se decide si el archivo ES una norma y cuál, por su nombre y su texto:

- el ENCABEZADO de la norma («LEY Nº 32568», «RESOLUCIÓN MINISTERIAL N° 179-2026-TR») solo en su línea, entre las primeras
  líneas del documento; o en cualquier parte de las primeras páginas si el texto es de El Peruano («NORMAS LEGALES»,
  «Diario Oficial El Peruano»), donde una página trae varias normas y el nombre del archivo dice cuál se buscaba;
- el NOMBRE del archivo que empieza con la norma («LEY 32568 -EL PERUANO.PDF»), confirmado por el texto; sin texto (un
  escaneo), basta el nombre.

Un oficio que CITA una ley no es una norma: la cita va dentro de una frase, no sola en su línea al comienzo. Lo que no es
norma no se busca. La clave sigue la grafía de la ingesta de la biblioteca (`norma_id` de core/py-common/biblioteca.py):
«ley_32568», «resolucion_ministerial_179-2026-tr».
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# (clave del tipo, cómo se escribe, la expresión sin tildes). Las de rango de ley primero; «ley» al final, para que
# «Decreto Ley» o «Resolución Legislativa» no se lean como «Ley».
TIPOS = (
    ("decreto_supremo", "Decreto Supremo", r"decreto\s+supremo"),
    ("decreto_legislativo", "Decreto Legislativo", r"decreto\s+legislativo"),
    ("decreto_de_urgencia", "Decreto de Urgencia", r"decreto\s+de\s+urgencia"),
    ("decreto_ley", "Decreto Ley", r"decreto\s+ley"),
    ("resolucion_ministerial", "Resolución Ministerial", r"resolucion\s+ministerial"),
    ("resolucion_suprema", "Resolución Suprema", r"resolucion\s+suprema"),
    ("resolucion_legislativa", "Resolución Legislativa", r"resolucion\s+legislativa"),
    ("resolucion_de_superintendencia", "Resolución de Superintendencia", r"resolucion\s+de\s+superintendencia"),
    ("resolucion_viceministerial", "Resolución Viceministerial", r"resolucion\s+viceministerial"),
    ("resolucion_directoral", "Resolución Directoral", r"resolucion\s+directoral"),
    ("resolucion_jefatural", "Resolución Jefatural", r"resolucion\s+jefatural"),
    ("resolucion_de_presidencia_ejecutiva", "Resolución de Presidencia Ejecutiva", r"resolucion\s+de\s+presidencia\s+ejecutiva"),
    ("ordenanza_regional", "Ordenanza Regional", r"ordenanza\s+regional"),
    ("ordenanza_municipal", "Ordenanza Municipal", r"ordenanza\s+municipal"),
    ("ordenanza", "Ordenanza", r"ordenanza"),
    ("ley", "Ley", r"ley"),
)
_TIPO = "|".join(f"(?P<{clave}>{expr})" for clave, _, expr in TIPOS)
# «N°», «Nº», «N.°», «Nro.», «No.» (lo que queda de «Nº» sin tildes) o nada.
_N = r"(?:n(?:ro|um)?\s*[.°ºo]{0,3}\s*)?"
# Una ley: cuatro o cinco cifras; lo demás: «179-2026-TR», «012-2021-VIVIENDA», «005-2026-GR.JUNIN/CR».
_NUMERO = r"(?P<numero>\d{1,5}(?:-\d{4})?(?:-[a-z][a-z0-9.]*(?:[-/][a-z0-9.]+){0,3})?)"
_RE = re.compile(rf"(?<![a-z])(?:{_TIPO})\s+{_N}{_NUMERO}(?![0-9])", re.I)
_PERUANO = re.compile(r"normas\s+legales|diario\s+oficial\s+el\s+peruano|\bel\s+peruano\b", re.I)
# El encabezado, entre las primeras líneas con texto; y solo en su línea (lo que sigue al número, poco).
LINEAS_DE_CABEZA = 15
SOBRA_EN_LA_LINEA = 12


@dataclass(frozen=True)
class Norma:
    clave: str      # «ley_32568» (la grafía de la ingesta)
    titulo: str     # «Ley N.° 32568»
    senal: str      # por qué se reconoció

    def como_dict(self) -> dict:
        return {"clave": self.clave, "titulo": self.titulo, "senal": self.senal}


def _plano(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def _de(m: re.Match) -> tuple[str, str]:
    """(clave, título) de lo hallado."""
    tipo = next(k for k, _, _ in TIPOS if m.group(k))
    numero = m.group("numero").rstrip(".-/").lower()
    if tipo == "ley":
        # Una ley es su número («32568-EL PERUANO» es el nombre de un archivo, no la ley «32568-el»).
        numero = re.match(r"\d*", numero).group(0)
        if not 4 <= len(numero) <= 5:
            return "", ""
    escrito = next(e for k, e, _ in TIPOS if k == tipo)
    return f"{tipo}_{numero}", f"{escrito} N.° {numero.upper()}"


def del_nombre(nombre: str) -> tuple[str, str]:
    """(clave, título) de la norma con que EMPIEZA el nombre del archivo («LEY 32568 -EL PERUANO.PDF»); ("", "") si no."""
    base = re.sub(r"\.[a-z0-9]{2,5}$", "", _plano(nombre)).replace("_", " ")
    m = _RE.match(base.strip())
    return _de(m) if m else ("", "")


def _encabezados(texto: str, solo_cabeza: bool) -> list[tuple[str, str, str]]:
    """[(clave, título, línea)] de los encabezados de norma que están solos en su línea; con `solo_cabeza`, entre las
    primeras líneas con texto."""
    salida = []
    lineas = [x.strip() for x in _plano(texto).splitlines() if x.strip()]
    for linea in lineas[:LINEAS_DE_CABEZA] if solo_cabeza else lineas:
        m = _RE.match(linea)
        if not m or len(linea) - m.end() > SOBRA_EN_LA_LINEA:
            continue
        clave, titulo = _de(m)
        if clave:
            salida.append((clave, titulo, linea))
    return salida


def detectar(nombre: str, texto: str) -> Norma | None:
    """La norma que ES el archivo (`nombre`, el texto de sus primeras páginas), o None si no es una norma."""
    clave_n, titulo_n = del_nombre(nombre)
    plano = _plano(texto)
    if not plano.strip():
        return Norma(clave_n, titulo_n, "el nombre del archivo (sin texto que leer)") if clave_n else None
    peruano = bool(_PERUANO.search(plano[:3000]))
    hallados = _encabezados(texto, solo_cabeza=not peruano)
    fuente = "el encabezado de El Peruano" if peruano else "el encabezado del documento"
    if clave_n and any(c == clave_n for c, _, _ in hallados):
        return Norma(clave_n, titulo_n, f"el nombre del archivo y {fuente}")
    if clave_n and peruano:
        # El Peruano y el nombre lo dicen, aunque la página no traiga el encabezado entero (un recorte).
        return Norma(clave_n, titulo_n, "el nombre del archivo y El Peruano")
    if hallados:
        clave, titulo, _ = hallados[0]
        return Norma(clave, titulo, fuente)
    return None
