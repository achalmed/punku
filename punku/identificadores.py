"""IDENTIFICADORES de lo recibido (2026-11-07): los códigos por los que un documento se encuentra con otros y con su caso.

Edison: «si el documento contiene solamente un CUI, el sistema debe utilizarlo como identificador para localizar el
proyecto». Un identificador es un par (tipo, valor normalizado) que se guarda junto al recibido (tabla
`entrada_identificadores`) con el texto tal como apareció, de dónde salió (`documento` = estas reglas sobre el texto,
`pegado` = el resultado del prompt, `persona`) y el archivo del envío que lo trae. Los tipos son abiertos: `TIPOS`
nombra los que estas reglas reconocen y la etiqueta de cada uno; el prompt de recepción puede traer otros
(`otro:<nombre>`), y se guardan igual.

Las reglas son conservadoras: piden la palabra que rotula el código («CUI», «Código Único de Inversión»,
«Proyecto de Ley N.º», «Expediente», «Pedido de información N.º») y nunca toman un número suelto. PURO (lo prueba
tests/test_identificadores.py).
"""
from __future__ import annotations

import re
import unicodedata

TIPOS = {
    "cui": "CUI (inversión pública)",
    "snip": "Código SNIP",
    "pl": "Proyecto de ley",
    "expediente": "Expediente",
    "std": "Registro del STD",
    "pedido": "Pedido de información",
    "oficio": "Oficio",
    "informe": "Informe",
    "resolucion": "Resolución",
    "norma": "Norma citada",
    "ruc": "RUC",
    "hoja_ruta": "Hoja de ruta o trámite",
}
ORIGENES = ("documento", "pegado", "persona")


def _plano(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()


# El rótulo de un CUI: la sigla (también «CUl» del OCR), el nombre completo o abreviado, con la sigla entre paréntesis.
_ROTULO_CUI = (r"(?:\bC\.?\s?U\.?\s?[Il1]\.?(?![A-Za-zÁÉÍÓÚáéíóú])"
               r"|C[oó]d(?:igo|\.)?\s+(?:[UÚ]nico\s+)?de\s+(?:la\s+)?Inversi[oó]n(?:es)?(?:\s*\(\s*C\.?U\.?I\.?\s*\))?)")
# «N°», «N.º», «Nro.», «número» y lo que el OCR lee de «N°»: «N*», «N?», «N'», «Nª».
_N = r"(?:N\s*[°ºª.*?'o]{0,3}\s*|Nro\.?\s*|Num\.?\s*|n[uú]mero\s*)?"
_RE = {
    # «CUI N° 2345678», «Código Único de Inversiones: 2483904», «C.U.I. 2-345-678»: siete dígitos (el de hoy).
    # 2026-11-14: también «Código Único de Inversión (CUI) N° …», «Cód. Único de Inversiones», «código de inversión» y el
    # «CUl» con ele que lee el OCR; la lista que sigue al rótulo («CUI N° 2312187, 2345678 y 2456789») la toma `_lista_cui`.
    "cui": re.compile(_ROTULO_CUI + r"\s*[:\-]?\s*" + _N + r"[:\-]?\s*(\d[\d\s.\-]{5,10}\d)", re.I),
    # «Código SNIP 123456»: el del sistema anterior (seis dígitos, a veces cinco).
    "snip": re.compile(r"\bSNIP\b\s*[:\-]?\s*" + _N + r"[:\-]?\s*(\d{5,6})\b", re.I),
    # «Proyecto de Ley N.º 1234/2025-CR», «PL 12345/2021-CR», «Proyecto de Ley 123/2026-CD».
    "pl": re.compile(r"(?:\bProyectos?\s+de\s+Ley\b|\bP\.?\s?L\.?)\s*" + _N + r"\s*(\d{1,5})\s*/\s*(\d{4})(?:\s*[-–]\s*([A-Z]{1,4}))?", re.I),
    # «Expediente N° 2026-0012345», «Exp. N.º 00123-2026-GRA».
    "expediente": re.compile(r"\b(?:Expediente|Exp\.)\s*(?:Administrativo\s+|T[eé]cnico\s+)?" + _N +
                             r"[:\-]?\s*([A-Z0-9][A-Z0-9\-/.]{3,30}\d)", re.I),
    # «Pedido de información N.º 045-2026-…»
    "pedido": re.compile(r"\bPedido\s+de\s+Informaci[oó]n\s*" + _N + r"[:\-]?\s*([0-9][A-Z0-9\-/.]{1,40}[A-Z0-9])", re.I),
    # «Resolución Ministerial N.º 123-2026-MINEDU», «Resolución de Alcaldía N° 045-2026-MPH».
    "resolucion": re.compile(r"\bResoluci[oó]n\s+(?:[A-Z][a-záéíóú]+\s+){0,3}" + _N + r"\s*(\d{1,5}-\d{4}[A-Z0-9\-/.]{0,30}[A-Z0-9])", re.I),
    # «Ley N.º 32185», «Decreto Legislativo N.º 1252», «Decreto Supremo N.º 004-2019-JUS».
    "norma": re.compile(r"\b((?:Ley|Decreto\s+(?:Legislativo|Supremo|de\s+Urgencia))\s+" + _N + r"\s*\d{3,5}(?:-\d{4}-[A-Z]{2,8})?)", re.I),
    # «RUC 20123456789».
    "ruc": re.compile(r"\bR\.?\s?U\.?\s?C\.?\s*[:\-]?\s*" + _N + r"\s*(\d{11})\b", re.I),
    # «Hoja de Ruta N° 12345-2026», «H.R. N.º 0012».
    "hoja_ruta": re.compile(r"(?:\bHoja\s+de\s+(?:Ruta|Tr[aá]mite)\b|\bH\.\s?R\.)\s*" + _N + r"[:\-]?\s*(\d[\d\-/]{2,20}\d)", re.I),
}


def normalizar(tipo: str, valor: str) -> str:
    """El valor comparable de un identificador: sin espacios ni signos sobrantes; los CUI y los SNIP, solo sus cifras;
    un proyecto de ley, «número-año» sin ceros a la izquierda."""
    v = _plano(str(valor or "")).strip().upper()
    if tipo in ("cui", "snip", "ruc", "std"):
        return re.sub(r"\D", "", v)
    if tipo == "pl":
        # La forma canónica es la de Tiqsi (2026-11-12): la misma con que el expediente cruza la Mesa de Partes con
        # Proyectos de ley e Inteligencia Legislativa. Sin año, solo las cifras (como siempre).
        try:
            from tiqsi.consolidados import numero_pl
        except ImportError:   # un Tiqsi anterior al 2026-11-12: la regla de siempre
            m = re.search(r"(\d{1,5})\s*[/\-]\s*(\d{4})", v)
            return f"{int(m.group(1))}-{m.group(2)}" if m else re.sub(r"\D", "", v)
        return numero_pl(v) or re.sub(r"\D", "", v)
    if tipo == "norma":
        v = re.sub(r"\bN\s*[°ºO.]{0,2}\s*", " ", v)
        return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9\- ]", " ", v)).strip()
    if tipo in ("pedido", "oficio", "informe", "hoja_ruta"):
        # El número de un documento empieza en su primera cifra: «Oficio Múltiple N° 0011-2026-2027-XXXX-CD/CRP» y
        # «0011-2026-2027-XXXX-CD/CRP» son el mismo pedido (2026-11-07: la clave del caso del pedido).
        m = re.search(r"\d", v)
        if m:
            v = v[m.start():]
    return re.sub(r"\s+", "", re.sub(r"[^A-Z0-9\-/]", "", v)).strip("-/")


def valido(tipo: str, valor: str) -> bool:
    """¿El valor normalizado tiene la forma de su tipo? (el CUI, siete dígitos; el SNIP, cinco o seis; el RUC, once)."""
    if not valor:
        return False
    if tipo == "cui":
        return len(valor) == 7
    if tipo == "snip":
        return len(valor) in (5, 6)
    if tipo == "ruc":
        return len(valor) == 11 and valor[:2] in ("10", "15", "17", "20")
    return len(valor) >= 2


def extraer(texto: str, limite: int = 120_000) -> list[dict]:
    """Los identificadores rotulados en el texto, sin repetir: [{tipo, valor, texto}] en el orden en que aparecen."""
    salida: list[dict] = []
    vistos: set[tuple[str, str]] = set()
    t = (texto or "")[:limite]
    for tipo, rx in _RE.items():
        for m in rx.finditer(t):
            if tipo == "cui":
                # El rótulo puede llevar una LISTA («CUI N° 2312187, 2345678 y 2456789»): cada código, con el rótulo.
                for valor, pos, fin in _cuis_tras_rotulo(t, m.start(1)):
                    if ("cui", valor) not in vistos:
                        vistos.add(("cui", valor))
                        salida.append({"tipo": "cui", "valor": valor, "texto": _contexto(t, m.start(), fin), "_pos": pos})
                continue
            if tipo == "pl":
                crudo = f"{m.group(1)}/{m.group(2)}" + (f"-{m.group(3).upper()}" if m.group(3) else "")
            else:
                crudo = m.group(1)
            valor = normalizar(tipo, crudo)
            if not valido(tipo, valor) or (tipo, valor) in vistos:
                continue
            vistos.add((tipo, valor))
            salida.append({"tipo": tipo, "valor": valor, "texto": re.sub(r"\s+", " ", m.group(0)).strip()[:200], "_pos": m.start()})
    # Los CUI de un CUADRO (2026-11-14, el consolidado que llega como anexo): una columna rotulada «CUI» y debajo los códigos
    # sin rótulo propio. Solo siete cifras que empiezan en 2 (los CUI del Invierte.pe), solas en su celda.
    for valor, pos, linea in _cuis_de_cuadro(t):
        if ("cui", valor) not in vistos:
            vistos.add(("cui", valor))
            salida.append({"tipo": "cui", "valor": valor, "texto": f"cuadro con columna CUI: {linea}"[:200], "_pos": pos})
    salida.sort(key=lambda d: d.pop("_pos"))
    return salida


def _contexto(t: str, inicio: int, fin: int) -> str:
    return re.sub(r"\s+", " ", t[inicio:min(fin, inicio + 200)]).strip()


# Un código tras el rótulo y los que lo siguen separados por coma, punto y coma, barra, «y», «e» o un nuevo «N°».
_CODIGO = re.compile(r"\d(?:[\d.\-]|\s(?=\d{3}\b))*\d")
_SEPARADOR = re.compile(r"\s*(?:[,;/]|\by\b|\be\b|\bN\s*[°ºª.*?'o]{0,3})?\s*" + r"(?:N\s*[°ºª.*?'o]{1,3}\s*)?", re.I)


def _cuis_tras_rotulo(t: str, inicio: int, maximo: int = 40) -> list[tuple[str, int, int]]:
    """Los CUI que siguen a un rótulo desde `inicio` (el primer dígito): [(valor, inicio, fin)]. Un código que no tiene siete
    cifras corta la lista (lo que sigue ya no es un CUI)."""
    salida: list[tuple[str, int, int]] = []
    i = inicio
    while len(salida) < maximo:
        m = _CODIGO.match(t, i)
        if not m:
            break
        crudo = m.group(0)
        valor = normalizar("cui", crudo)
        if not valido("cui", valor):
            # «2312187 2345678» separados por un espacio: dos códigos de siete cifras.
            partes = [normalizar("cui", x) for x in crudo.split()]
            if len(partes) > 1 and all(valido("cui", x) for x in partes):
                salida += [(x, m.start(), m.end()) for x in partes]
            else:
                break
        else:
            salida.append((valor, m.start(), m.end()))
        sep = _SEPARADOR.match(t, m.end())
        if not sep or sep.end() == m.end() or not (sep.end() < len(t) and t[sep.end()].isdigit()):
            break
        i = sep.end()
    return salida


_CABECERA_CUI = re.compile(r"(?:^|[\s|;,])(?:C\.?\s?U\.?\s?I\.?|C[oó]digo\s+[UÚ]nico)(?:[\s|;,]|$)", re.I)
_CUI_EN_CELDA = re.compile(r"(?<![\d.,/\-])2\d{6}(?![\d]|[.,/\-]\d)")


def _cuis_de_cuadro(t: str, alcance: int = 400) -> list[tuple[str, int, str]]:
    """Los CUI de las filas que siguen a una cabecera con la columna «CUI» (hasta `alcance` renglones): [(valor, posición,
    renglón)]. Una cabecera es un renglón con «CUI» que no trae a la vez un código (el rótulo con su número lo lee la regla)."""
    salida: list[tuple[str, int, str]] = []
    pos, hasta = 0, -1
    for n, linea in enumerate(t.splitlines(keepends=True)):
        if _CABECERA_CUI.search(linea) and not _CUI_EN_CELDA.search(linea):
            hasta = n + alcance
        elif n <= hasta:
            for m in _CUI_EN_CELDA.finditer(linea):
                salida.append((m.group(0), pos + m.start(), re.sub(r"\s+", " ", linea).strip()[:160]))
        pos += len(linea)
    return salida


def del_pegado(lista) -> list[dict]:
    """Los identificadores que trae el resultado del prompt (`identificadores: [{tipo, valor}]`), normalizados; un tipo
    que estas reglas no conocen se guarda como viene (en minúsculas, sin espacios)."""
    salida, vistos = [], set()
    for x in lista or []:
        if not isinstance(x, dict):
            continue
        tipo = re.sub(r"[^a-z0-9_:]", "", _plano(str(x.get("tipo") or "")).lower().replace(" ", "_"))[:40]
        crudo = str(x.get("valor") or "").strip()
        if not tipo or not crudo or crudo.lower() == "null":
            continue
        valor = normalizar(tipo, crudo)
        if tipo in TIPOS and not valido(tipo, valor):
            continue
        if (tipo, valor) in vistos:
            continue
        vistos.add((tipo, valor))
        salida.append({"tipo": tipo, "valor": valor, "texto": str(x.get("texto") or crudo)[:200]})
    return salida


def claves(lista: list[dict]) -> frozenset[str]:
    """«cui:2345678»… para comparar recibidos (duplicados.Huella.identificadores). Solo los que identifican un asunto:
    una norma citada o un RUC los comparten documentos que no tienen nada que ver."""
    return frozenset(f"{d['tipo']}:{d['valor']}" for d in lista if d.get("tipo") in ("cui", "snip", "pl", "expediente", "pedido", "hoja_ruta"))


def etiqueta(tipo: str) -> str:
    return TIPOS.get(tipo, tipo.replace("_", " ").capitalize())
