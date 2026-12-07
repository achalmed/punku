"""SEPARAR UN PDF QUE TRAE VARIOS DOCUMENTOS (2026-11-08).

Edison: «una entidad envía varios documentos en un solo PDF, el original y los adjuntos: que se separen de forma
automática al subir». Un documento empieza en la página cuyo tercio superior trae su ENCABEZADO de tipo y número
(«OFICIO N° 001748-2026-GRA/GR-GG», «INFORME N.° 01508-…»), escrito como encabezado: en mayúsculas o con la línea de
lugar y fecha encima, y sin prosa detrás del número (así no corta «Resolución Directoral N° 0001-2025-EF/50.01, que
modifica…», que es una cita del cuerpo). Las páginas siguientes son de ese documento hasta el próximo encabezado.

Un documento DEL DESPACHO que viene dentro (nuestro oficio, que la entidad adjunta como referencia; sus siglas son las de
`siglas_propias`, del entorno) no se suma como anexo: ya está vinculado al recibido. Sus páginas son las que repiten su
membrete; lo que sigue sin encabezado (cuadros, resoluciones, fotos) es de la entidad y va como un anexo aparte.

`proponer` es pura (recibe el texto de cada página); `aplicar` corta el PDF con PyMuPDF. El PDF tal como llegó se
conserva como versión «Recibido completo».
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

from punku.texto import nombre_documento

_TIPO = (r"(OFICIO(?:\s+(?:M[UÚ]LTIPLE|CIRCULAR))?|INFORME(?:\s+(?:T[EÉ]CNICO|LEGAL|EXTERNO))?|MEMOR[AÁ]NDUM"
         r"|MEMORANDO(?:\s+M[UÚ]LTIPLE)?|CARTA(?:\s+M[UÚ]LTIPLE)?|RESOLUCI[OÓ]N(?:\s+[A-ZÁÉÍÓÚa-záéíóú]+){0,2}"
         r"|HOJA\s+DE\s+ENV[IÍ]O|PROVE[IÍ]DO|ACTA|NOTA|DECRETO|CONSTANCIA|SOLICITUD)")
# El OCR escribe el «N°» de muchas maneras: «N*», «N?», «Nº», «N.°», «Ne».
_CABECERA = re.compile(r"^\s*" + _TIPO + r"\s*(?:N\s*[°º.o*?ªe]*\s*|Nro\.?\s*)\s*([A-Z]?\s?\d[\w\-/.() ]*)$", re.IGNORECASE)
_FECHA = re.compile(r"\d{1,2}\s+de\s+[a-záéíóú]+\s+(?:del?\s+)?\d{4}", re.IGNORECASE)


@dataclass
class Pagina:
    numero: int            # desde 1
    lineas: list[str]      # las del tercio superior, en orden
    membrete: str          # el texto de la franja de arriba, normalizado (lo que se repite en cada hoja de un documento)


@dataclass
class Segmento:
    desde: int             # páginas, desde 1, ambas incluidas
    hasta: int
    encabezado: str        # «Oficio N° 001748-2026-GRA/GR-GG», o «» si no tiene (anexos de la entidad)
    propio: bool = False   # un documento de la entidad que vino dentro: no se suma

    def como_dict(self) -> dict:
        return asdict(self)


def _plano(t: str) -> str:
    import unicodedata

    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def cabecera(lineas: list[str]) -> str:
    """El encabezado de tipo y número de una página, o «» (pura)."""
    for i, ln in enumerate(lineas):
        m = _CABECERA.match(ln)
        if not m:
            continue
        tipo, codigo = m.group(1), m.group(2).strip()
        cola = re.sub(r"^\S+", "", codigo).strip()
        prosa = [p for p in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{3,}", cola) if not p.isupper()]
        if prosa and not cola.startswith(("-", "(", "/")):
            continue   # «…-EF/50.01, que modifica la Directiva…»: una cita, no un encabezado
        con_fecha = any(_FECHA.search(x) for x in lineas[max(0, i - 3):i])
        if not (tipo.isupper() or con_fecha):
            continue
        codigo = re.sub(r"^([A-Z]?\d{1,3})\s(\d)", r"\1\2", codigo)          # «0 049-2026-…» (un espacio del OCR)
        numero = codigo.split()[0] if codigo else ""
        if numero.endswith(("-", "/")) and i + 1 < len(lineas):              # el código sigue en la línea de abajo
            numero += lineas[i + 1].split()[0] if lineas[i + 1].split() else ""
        texto = f"{tipo} N° {numero}"
        return nombre_documento(re.sub(r"\s+", " ", texto).strip())
    return ""


def _parecidos(a: str, b: str) -> bool:
    pa, pb = set(a.split()), set(b.split())
    if not pa or not pb:
        return False
    return len(pa & pb) / max(1, min(len(pa), len(pb))) >= 0.6


def proponer(paginas: list[Pagina], siglas_propias: str = "") -> list[Segmento]:
    """Los documentos que trae el PDF, en orden (pura). Con uno solo, la lista tiene un elemento: no hay que separar."""
    if not paginas:
        return []
    propias = _plano(siglas_propias)
    inicios: list[tuple[int, str]] = []
    for p in paginas:
        c = cabecera(p.lineas)
        if c and (not inicios or p.numero != inicios[-1][0]):
            inicios.append((p.numero, c))
    if not inicios or inicios[0][0] != 1:
        inicios.insert(0, (1, ""))
    total = paginas[-1].numero
    segmentos: list[Segmento] = []
    for k, (desde, enc) in enumerate(inicios):
        hasta = inicios[k + 1][0] - 1 if k + 1 < len(inicios) else total
        propio = bool(propias and enc and f" {propias} " in f" {_plano(enc)} ")
        if propio and hasta > desde:
            # El documento propio llega hasta donde se repite su membrete; lo demás es de la entidad.
            membrete = paginas[desde - 1].membrete
            fin = desde
            while fin < hasta and _parecidos(paginas[fin].membrete, membrete):
                fin += 1
            segmentos.append(Segmento(desde, fin, enc, True))
            if fin < hasta:
                segmentos.append(Segmento(fin + 1, hasta, "", False))
            continue
        segmentos.append(Segmento(desde, hasta, enc, propio))
    return segmentos


def leer(ruta: Path) -> list[Pagina]:
    """El texto del tercio superior y la franja del membrete de cada página (requiere la capa de texto: tras el OCR)."""
    import pymupdf

    salida = []
    with pymupdf.open(ruta) as doc:
        for i, p in enumerate(doc):
            alto = p.rect.height
            arriba, franja = [], []
            for b in sorted(p.get_text("blocks"), key=lambda b: (b[1], b[0])):
                if b[1] < alto * 0.45:
                    arriba += [ln.strip() for ln in b[4].splitlines() if ln.strip()]
                if b[1] < alto * 0.12:
                    franja.append(b[4])
            salida.append(Pagina(i + 1, arriba, _plano(" ".join(franja))))
    return salida


def cortar(ruta: Path, segmentos: list[Segmento], carpeta: Path) -> list[Path]:
    """Un PDF por segmento, en `carpeta` (los propios también: quien llama decide qué hacer con ellos)."""
    import pymupdf

    salida = []
    with pymupdf.open(ruta) as doc:
        for k, s in enumerate(segmentos, start=1):
            parte = pymupdf.open()
            parte.insert_pdf(doc, from_page=s.desde - 1, to_page=s.hasta - 1)
            destino = carpeta / f".separar-{ruta.stem[:40]}-{k:02d}.pdf"
            parte.save(destino, garbage=1, deflate=True)
            parte.close()
            salida.append(destino)
    return salida


def separables(segmentos: list[Segmento]) -> bool:
    """Hay algo que separar: más de un documento (los propios cuentan, porque se quitan)."""
    return len(segmentos) > 1
