"""EL PDF PARA VER, SIN ÓRDENES AL ABRIRSE (2026-11-08).

Edison: «cuando hago clic se abre para imprimir». Algunos PDF de los sistemas de trámite del Estado traen una acción al
abrirse (`/OpenAction` con `this.print(...)`) que el visor del navegador ejecuta. El original no se toca (está firmado):
para VER se sirve una copia en memoria sin esas acciones (`/OpenAction` de JavaScript, `/AA` del catálogo y el árbol
`/JavaScript` de `/Names`); la descarga sigue entregando el original.
"""

from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger(__name__)
_CACHE: dict[tuple[str, int, int], bytes | None] = {}


def _es_js(doc, clave: tuple[str, str]) -> bool:
    tipo, valor = clave
    if tipo == "xref":
        valor = doc.xref_object(int(valor.split()[0]))
    return "/JavaScript" in valor or "/JS" in valor


def sin_acciones(ruta: Path) -> bytes | None:
    """La copia del PDF sin acciones al abrirse, o None si no tiene ninguna (o no se pudo leer: se sirve el original)."""
    try:
        st = ruta.stat()
    except OSError:
        return None
    clave = (str(ruta), int(st.st_mtime_ns), st.st_size)
    if clave in _CACHE:
        return _CACHE[clave]
    copia: bytes | None = None
    try:
        import pymupdf

        with pymupdf.open(ruta) as doc:
            cat = doc.pdf_catalog()
            cambio = False
            oa = doc.xref_get_key(cat, "OpenAction")
            if oa[0] != "null" and _es_js(doc, oa):
                doc.xref_set_key(cat, "OpenAction", "null")
                cambio = True
            if doc.xref_get_key(cat, "AA")[0] != "null":
                doc.xref_set_key(cat, "AA", "null")
                cambio = True
            nombres = doc.xref_get_key(cat, "Names")
            if nombres[0] == "xref" and "/JavaScript" in doc.xref_object(int(nombres[1].split()[0])):
                doc.xref_set_key(int(nombres[1].split()[0]), "JavaScript", "null")
                cambio = True
            elif nombres[0] == "dict" and "/JavaScript" in nombres[1]:
                doc.xref_set_key(cat, "Names/JavaScript", "null")
                cambio = True
            if cambio:
                copia = doc.tobytes(garbage=1)   # sin los objetos que quedaron sueltos (la acción misma)
    except Exception:  # noqa: BLE001
        log.warning("No se pudo revisar las acciones de %s", ruta, exc_info=True)
        copia = None
    if len(_CACHE) > 64:
        _CACHE.clear()
    _CACHE[clave] = copia
    return copia
