"""punku/texto.py — texto que no grita (2026-11-08; Edison: «nada de pura mayúscula en ninguna parte de la Mesa de Partes»).

`sin_gritos` baja a mayúscula inicial un texto escrito todo en mayúsculas (un asunto, el nombre de un proyecto del MEF, una
entidad) conservando las siglas cortas, los códigos y los números; un texto normal no se toca. Puro, sin dependencias:
lo usan la ficha del recibido (`entradas.normalizar_asunto`), las fichas de caso y la consulta del MEF.
"""
from __future__ import annotations

import re

# Palabras que, en un texto gritado, van en minúscula (en modo «oracion» todo lo largo va en minúscula; en «titulo», cada
# palabra con mayúscula inicial salvo estas).
CONECTORES = frozenset("de del la las los el y e o u a en con por para sobre al ante entre sin so tras hacia desde que su sus se un una unos unas lo como".split())
# Siglas que se conservan en mayúsculas aunque sean cortas (una palabra corta en mayúsculas NO es sigla si tiene vocal y no está
# aquí: PAGO, MAR, SAN, JUAN, ROSA bajan). Las de más de cuatro letras (MINEDU, DIRESA) bajan salvo que estén aquí.
SIGLAS = frozenset("""CTS UE UEI UF OPMI FONCOR FONIPREL FONCODES SEACE INFOBRAS OXI RDR ROOC UGEL GRA PCM MEF CUI PIM PIA PIP IOARR DREA DRE IE EESPP ISTP ISPP IESTP IESP IST PNP SIS ONP RUC DNI MTC GORE OCI CGR JNE
ONPE RENIEC MIDIS MINEDU MINSA MININTER MINJUSDH MINJUS MINAM MIMP MIDAGRI MTPE MVCS MRE PGE PPES SC DM VMGI VMGP DRELM AGI AGAIE AGP SEO DEO
ANIN JEF SG CD CRP ABC USD PEN EPS IPRESS DIRESA DIRIS UGELH UGELHTA UGELSUC OEFA SUNAT SUNEDU SERVIR INEI INDECI COER PRONIED PEIP PRONIS FONCODES
MEF-SSI SSI SNIP SIAF SEACE OSCE PERU PNUD ONU OIT OEA CIDH TC JNJ RD RM DS DL DU OM OL AI""".split())
MINUSCULAS_CORTAS = frozenset("el la de en al un es su mi se no si lo ya ni le me te".split())


def _es_codigo(palabra: str) -> bool:
    nucleo = re.sub(r"[^\w]", "", palabra)
    return (any(ch.isdigit() for ch in palabra) or "°" in palabra or "º" in palabra or ("/" in palabra and len(nucleo) <= 12)
            or "." in palabra.strip(".,;:()"))


def grita(texto: str) -> bool:
    """Más de la mitad de las letras en mayúscula (y al menos ocho letras), sin contar los códigos y números («ABC-CD/CRP»
    en una referencia escrita en minúsculas no la hace gritar)."""
    letras = [c for p in (texto or "").split() if not _es_codigo(p) for c in p if c.isalpha()]
    return len(letras) >= 5 and sum(c.isupper() for c in letras) > len(letras) * 0.55


def sin_gritos(texto: str, modo: str = "oracion") -> str:
    """`oracion`: «Mejoramiento del servicio educativo de la I.E. Luis Carranza» (mayúscula inicial; lo demás en minúscula salvo
    siglas cortas y códigos). `titulo`: «Municipalidad Provincial de la Mar» (cada palabra con mayúscula inicial salvo los
    conectores). Un texto que no grita vuelve igual (solo con los espacios juntos)."""
    t = re.sub(r"\s+", " ", (texto or "").strip())
    if not grita(t):
        return t
    salida: list[str] = []
    for palabra in t.split(" "):
        nucleo = re.sub(r"[^\w]", "", palabra)
        if _es_codigo(palabra):
            salida.append(palabra)                       # 0014-2026, N°, I.E., S/, DREA-UGELSUC
        elif nucleo.lower() in CONECTORES:
            salida.append(palabra.lower())
        elif nucleo.upper() in SIGLAS or (nucleo.isupper() and not any(ch in "AEIOUÁÉÍÓÚ" for ch in nucleo) and len(nucleo) <= 5):
            salida.append(palabra)                       # siglas: CTS, UGEL, UE, GRA, PCM, MEF, CUI (y lo sin vocales: PNP, CGR)
        elif modo == "titulo" and nucleo.lower() not in MINUSCULAS_CORTAS:
            salida.append(re.sub(r"(^|[-/(])(\w)", lambda m: m.group(1) + m.group(2).upper(), palabra.lower()))
        else:
            salida.append(palabra.lower())
    if modo != "titulo":
        salida = _nombres_propios(salida)
    r = " ".join(salida)
    # Mayúscula inicial de la frase y tras un punto, también en modo oración.
    r = re.sub(r"(^|[.!?]\s+)([a-záéíóúñ])", lambda m: m.group(1) + m.group(2).upper(), r)
    return r[:1].upper() + r[1:]


# Lo que anuncia un NOMBRE PROPIO detrás (en modo oración, lo que sigue va con mayúscula inicial hasta un conector o un
# signo): un lugar, una institución educativa, una sigla institucional.
_ANUNCIAN = frozenset("distrito provincia departamento region región localidad comunidad caserio caserío ciudad sector barrio anexo cp".split())
_ANUNCIAN_SIGLA = frozenset("UGEL DRE DREA IE EESPP ISTP ISPP IESTP IESP IST GORE PNP DIRESA IPRESS".split())


def _nombres_propios(palabras: list[str]) -> list[str]:
    salida = list(palabras)
    i = 0
    while i < len(salida):
        p = salida[i]
        nucleo = re.sub(r"[^\w]", "", p)
        anuncia = nucleo.lower() in _ANUNCIAN or nucleo.upper() in _ANUNCIAN_SIGLA or p.upper().rstrip(".,;:") in ("I.E", "I.E.P", "C.P")
        if nucleo.lower() == "centro" and i + 1 < len(salida) and re.sub(r"[^\w]", "", salida[i + 1]).lower() == "poblado":
            anuncia, i = True, i + 1
        if not anuncia:
            i += 1
            continue
        j = i + 1
        # Salta «de», «del», «de la», los números y códigos («N° 38001 MX-P»); después, mayúscula inicial hasta un conector o signo.
        while j < len(salida) and (re.sub(r"[^\w]", "", salida[j]).lower() in ("de", "del", "la", "las", "los", "el") or _es_codigo(salida[j])):
            j += 1
        while j < len(salida):
            q = salida[j]
            n2 = re.sub(r"[^\w]", "", q)
            if not n2 or n2.lower() in CONECTORES or _es_codigo(q):
                break
            salida[j] = q[:1].upper() + q[1:]
            if re.search(r"[,;:.)]$", q):
                j += 1
                break
            j += 1
        i = max(j, i + 1)
    return salida


# --- el nombre de un documento ------------------------------------------------------------------------------------
# Edison (2026-11-08): «el prompt ya identifica el número de documento y el tipo, y eso es el nombre del documento»; la
# pastilla del visor, la lista de archivos y el nombre en disco dicen lo mismo. El tipo va con mayúscula inicial y sus
# tildes (solo si son palabras de tipo conocidas: «OF. RE (MIN)» es una abreviatura y se respeta); el número, tal cual.

_PALABRAS_TIPO = {
    "oficio": "Oficio", "multiple": "Múltiple", "circular": "Circular", "informe": "Informe", "tecnico": "Técnico",
    "externo": "Externo", "legal": "Legal", "memorando": "Memorando", "memorandum": "Memorándum", "carta": "Carta",
    "resolucion": "Resolución", "directoral": "Directoral", "ejecutiva": "Ejecutiva", "regional": "Regional",
    "gerencial": "Gerencial", "ministerial": "Ministerial", "jefatural": "Jefatural", "suprema": "Suprema",
    "acta": "Acta", "solicitud": "Solicitud", "hoja": "Hoja", "de": "de", "envio": "Envío", "proveido": "Proveído",
    "expediente": "Expediente", "nota": "Nota", "decreto": "Decreto", "ley": "Ley", "ordenanza": "Ordenanza",
    "acuerdo": "Acuerdo", "concejo": "Concejo", "municipal": "Municipal", "requerimiento": "Requerimiento",
    "constancia": "Constancia", "certificado": "Certificado", "citacion": "Citación", "invitacion": "Invitación",
    "comunicado": "Comunicado", "esquela": "Esquela", "notificacion": "Notificación", "cedula": "Cédula",
}
_NUMERO = re.compile(r"\b(N\s*[°º.ºo]|Nro\.?|Nº|N°)", re.IGNORECASE)


def _sin_tilde(p: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", p) if unicodedata.category(c) != "Mn")


def nombre_documento(texto: str) -> str:
    """«INFORME EXTERNO N° D000193-2025-JUS/PGE-PPES» → «Informe Externo N° D000193-2025-JUS/PGE-PPES»;
    «OFICIO MULTIPLE N° D000732» → «Oficio Múltiple N° D000732»; «OF. RE (MIN) N° 3-0-A/251» queda igual (pura)."""
    texto = re.sub(r"\s+", " ", (texto or "").strip())
    m = _NUMERO.search(texto)
    cabeza, cola = (texto[:m.start()], texto[m.start():]) if m else (texto, "")
    palabras = cabeza.split()
    if not palabras or not all(_sin_tilde(p).lower() in _PALABRAS_TIPO for p in palabras):
        return texto
    tipo = " ".join(_PALABRAS_TIPO[_sin_tilde(p).lower()] for p in palabras)
    return f"{tipo[:1].upper()}{tipo[1:]} {cola}".strip()
