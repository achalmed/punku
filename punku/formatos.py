"""RECEPCIÓN DE CUALQUIER FORMATO (2026-11-07, Edison: «las entidades responden en PDF, Word, Excel, CSV, presentaciones,
texto, fotos y escaneos; no quiero que el sistema pierda información por convertir todo a PDF»).

Cada archivo que llega se reconoce por su FIRMA DE BYTES (no solo por la extensión, que cualquiera cambia), se conserva
INTACTO como original y, si no es PDF, se hace de él una COPIA DE LECTURA en PDF (para el visor, el OCR, el foliado y la
unión de partes) y se lee su texto de la forma más fiel que permita el formato: las hojas de cálculo celda por celda,
con su tabla; el CSV y el texto, tal cual; el resto, por el PDF. Lo que no se puede leer se dice; nada se descarta.

| familia | extensiones | copia de lectura | texto |
|---|---|---|---|
| pdf | .pdf | el mismo | pdftotext (y OCR en el fondo si es un escaneo) |
| texto | .docx .doc .odt .rtf | LibreOffice | del PDF |
| hoja | .xlsx .xlsm .xls .ods .csv | LibreOffice | openpyxl o csv: cada hoja como tabla |
| presentacion | .pptx .ppt .odp | LibreOffice | del PDF |
| plano | .txt .md | LibreOffice | el archivo |
| imagen | .jpg .jpeg .png .webp .tif .tiff .bmp .gif | Pillow (un TIFF de varias páginas, todas) | OCR en el fondo |

Lo prueba tests/test_formatos.py (la detección y la lectura de tablas son puras; la conversión, si hay LibreOffice).
"""
from __future__ import annotations

import csv
import io
import re
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path

FAMILIAS = {
    "pdf": (".pdf",),
    "texto": (".docx", ".doc", ".odt", ".rtf"),
    "hoja": (".xlsx", ".xlsm", ".xls", ".ods", ".csv"),
    "presentacion": (".pptx", ".ppt", ".odp"),
    "plano": (".txt", ".md"),
    "imagen": (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".gif"),
}
EXTENSIONES = tuple(e for es in FAMILIAS.values() for e in es)
# Para el `accept` del navegador y los mensajes.
DESCRIPCION = "PDF, Word, Excel, CSV, PowerPoint, OpenDocument, texto o imágenes"
MAX_BYTES = 60 * 1024 * 1024
# Lo que se lee de una hoja de cálculo para el buscador, los cruces y el prompt (las primeras filas de cada hoja).
FILAS_POR_HOJA = 400


class ErrorFormato(Exception):
    """Un archivo que no se reconoce o no se pudo preparar; el mensaje es para la persona."""


MEDIA_TYPES = {
    ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword", ".odt": "application/vnd.oasis.opendocument.text", ".rtf": "application/rtf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsm": "application/vnd.ms-excel.sheet.macroEnabled.12",
    ".xls": "application/vnd.ms-excel", ".ods": "application/vnd.oasis.opendocument.spreadsheet", ".csv": "text/csv",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation", ".ppt": "application/vnd.ms-powerpoint",
    ".odp": "application/vnd.oasis.opendocument.presentation", ".txt": "text/plain", ".md": "text/markdown",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".tif": "image/tiff",
    ".tiff": "image/tiff", ".bmp": "image/bmp", ".gif": "image/gif",
}


def media_type(ext: str) -> str:
    """El tipo MIME con que se entrega un original (para que el navegador lo abra con su programa)."""
    return MEDIA_TYPES.get((ext or "").lower(), "application/octet-stream")


def familia_de(ext: str) -> str:
    ext = (ext or "").lower()
    return next((f for f, es in FAMILIAS.items() if ext in es), "")


def detectar(cabecera: bytes, nombre: str) -> str:
    """La extensión VERDADERA del archivo ('.pdf', '.docx'…) por su firma de bytes y su nombre; '' si no es un formato
    admitido o si la firma contradice la extensión (un ejecutable renombrado a .pdf no pasa)."""
    ext = Path(nombre or "").suffix.lower()
    c = cabecera or b""
    if c.startswith(b"%PDF"):
        return ".pdf"
    if c.startswith(b"\x89PNG"):
        return ".png"
    if c.startswith(b"\xff\xd8\xff"):
        return ".jpg" if ext not in (".jpg", ".jpeg") else ext
    if c[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if c[:4] in (b"II*\x00", b"MM\x00*"):
        return ".tif" if ext not in (".tif", ".tiff") else ext
    if c.startswith(b"BM") and ext == ".bmp":
        return ".bmp"
    if c[:4] == b"RIFF" and c[8:12] == b"WEBP":
        return ".webp"
    if c.startswith(b"PK\x03\x04"):   # OOXML y OpenDocument son ZIP: manda la extensión, si es de esa familia
        return ext if ext in (".docx", ".xlsx", ".xlsm", ".pptx", ".odt", ".ods", ".odp") else ""
    if c.startswith(b"\xd0\xcf\x11\xe0"):   # OLE: Word, Excel y PowerPoint de antes
        return ext if ext in (".doc", ".xls", ".ppt") else ""
    if c.startswith(b"{\\rtf"):
        return ".rtf"
    if ext in (".csv", ".txt", ".md") and b"\x00" not in c[:4096]:
        return ext
    return ""


def es_zip_sano(ruta: Path) -> bool:
    """Un OOXML u OpenDocument debe ser un ZIP legible y sin rutas que salgan de él."""
    try:
        with zipfile.ZipFile(ruta) as z:
            return all(not (n.startswith("/") or ".." in Path(n).parts) for n in z.namelist())
    except (zipfile.BadZipFile, OSError):
        return False


# --- texto fiel de lo que no es PDF (puras sobre bytes o archivos) ----------------------------------------------------


def _celda(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).replace("\n", " ").replace("\t", " ").strip()


def tabla_a_texto(nombre: str, filas: list[list]) -> str:
    """Una tabla como texto que se lee y se busca: «## Hoja» y una línea por fila, celdas separadas por « | »; sin las
    filas vacías."""
    lineas = [f"## {nombre}"]
    for fila in filas:
        celdas = [_celda(v) for v in fila]
        while celdas and not celdas[-1]:
            celdas.pop()
        if any(celdas):
            lineas.append(" | ".join(celdas))
    return "\n".join(lineas) if len(lineas) > 1 else ""


def texto_csv(datos: bytes) -> str:
    for cod in ("utf-8-sig", "latin-1"):
        try:
            t = datos.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialecto = csv.Sniffer().sniff(t[:4096], delimiters=",;\t|")
    except csv.Error:
        dialecto = csv.excel
    filas = list(csv.reader(io.StringIO(t), dialecto))[:FILAS_POR_HOJA * 5]
    return tabla_a_texto("CSV", filas)


def texto_xlsx(ruta: Path) -> str:
    from openpyxl import load_workbook

    libro = load_workbook(ruta, read_only=True, data_only=True)
    try:
        partes = []
        for hoja in libro.worksheets:
            filas = []
            for i, fila in enumerate(hoja.iter_rows(values_only=True)):
                if i >= FILAS_POR_HOJA:
                    filas.append([f"… (la hoja sigue: {hoja.max_row} filas)"])
                    break
                filas.append(list(fila))
            t = tabla_a_texto(hoja.title, filas)
            if t:
                partes.append(t)
        return "\n\n".join(partes)
    finally:
        libro.close()


def texto_plano(datos: bytes) -> str:
    for cod in ("utf-8-sig", "latin-1"):
        try:
            return datos.decode(cod)
        except UnicodeDecodeError:
            continue
    return ""


# --- la copia de lectura en PDF ------------------------------------------------------------------------------------


# --- hojas infladas (2026-11-09) ---------------------------------------------------------------------------------------
# Edison: «sigue demorando registrar documentos en Mesa de Partes». Un Excel de 27 MB con 500 filas de datos traía 16 380
# columnas con formato y vacías: 175 MB de XML. LibreOffice tardaba 23 s en pasarlo a PDF y openpyxl 25 s en leerlo. Sin
# las celdas VACÍAS de más a la derecha (las que se cierran solas, sin valor ni fórmula) el PDF y el texto son los mismos
# y todo tarda unos 5 s. Solo se aligera una COPIA; el original queda intacto.
HOJA_INFLADA = 5 * 1024 * 1024          # desde cuánto XML de una hoja vale la pena aligerarla
HOJA_MAXIMA = 800 * 1024 * 1024         # más que esto no se carga en memoria: se convierte tal cual
# Una celda con algo dentro (valor, fórmula, texto en línea); vacía es la que se cierra sola o sin nada: `<c …/>`, `<c …></c>`.
_CELDA_LLENA = re.compile(rb'<c r="([A-Z]{1,3})\d+"[^>/]*>(?!</c>)')


def aligerar_hoja(xml: bytes) -> bytes:
    """El XML de una hoja sin las celdas vacías que están más allá de la última columna con contenido, contadas por el
    largo de su letra (si lo usado llega a la «Z», se quitan las vacías desde la «AA»), y sin `spans` (es opcional). Pura."""
    largo = max((len(m.group(1)) for m in _CELDA_LLENA.finditer(xml)), default=1)
    if largo >= 3:
        return xml
    xml = re.compile(rb'<c r="[A-Z]{%d,3}\d+"[^>]*?(?:/>|></c>)' % (largo + 1)).sub(b"", xml)
    return re.sub(rb' spans="[^"]*"', b"", xml)


def aligerar_xlsx(ruta: Path, destino: Path) -> Path:
    """Una copia de la hoja de cálculo sin las celdas vacías de más (`aligerar_hoja`) si alguna hoja está inflada; si no
    lo está o no se puede, la misma `ruta`."""
    try:
        with zipfile.ZipFile(ruta) as zi:
            hojas = [i for i in zi.infolist() if i.filename.startswith("xl/worksheets/") and i.filename.endswith(".xml")]
            if not any(i.file_size > HOJA_INFLADA for i in hojas) or any(i.file_size > HOJA_MAXIMA for i in hojas):
                return ruta
            with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zo:
                for i in zi.infolist():
                    datos = zi.read(i)
                    if i in hojas and i.file_size > HOJA_INFLADA:
                        datos = aligerar_hoja(datos)
                    zo.writestr(i, datos, compress_type=zipfile.ZIP_DEFLATED)
        return destino
    except (zipfile.BadZipFile, OSError, RuntimeError):
        destino.unlink(missing_ok=True)
        return ruta


def _soffice(ruta: Path, carpeta: Path, filtro: str = "pdf") -> Path:
    destino = carpeta / f"{ruta.stem}.{filtro.split(':')[0]}"
    try:
        # Perfil propio: si alguien tiene LibreOffice abierto, el perfil compartido estaría bloqueado.
        # La ruta del perfil, ABSOLUTA y como URI: una relativa deja a LibreOffice colgado sin error (2026-11-07).
        perfil = (Path(carpeta).resolve() / "perfil-libreoffice").as_uri()
        subprocess.run(["soffice", f"-env:UserInstallation={perfil}", "--headless",
                        "--convert-to", filtro, "--outdir", str(Path(carpeta).resolve()), str(ruta.resolve())],
                       capture_output=True, timeout=240, check=True)
    except FileNotFoundError as e:
        raise ErrorFormato("Falta LibreOffice en el servidor para leer ese archivo.") from e
    except (subprocess.SubprocessError, OSError) as e:
        raise ErrorFormato("No se pudo leer el archivo con LibreOffice (¿dañado o protegido con clave?).") from e
    if not destino.is_file():
        raise ErrorFormato("No se pudo hacer la copia de lectura en PDF.")
    return destino


def _imagen_a_pdf(ruta: Path, destino: Path) -> Path:
    from PIL import Image, ImageOps, ImageSequence

    try:
        with Image.open(ruta) as img:
            paginas = [ImageOps.exif_transpose(p.copy()).convert("RGB") for p in ImageSequence.Iterator(img)][:300]
    except OSError as e:
        raise ErrorFormato("La imagen está dañada o no se puede leer.") from e
    if not paginas:
        raise ErrorFormato("La imagen no tiene contenido.")
    paginas[0].save(destino, "PDF", resolution=150, save_all=len(paginas) > 1, append_images=paginas[1:])
    return destino


@dataclass
class Preparado:
    """Lo que la Mesa de Partes guarda de un archivo que llega."""
    pdf: Path                  # la copia de lectura (el mismo archivo si ya era PDF)
    original: Path | None      # el archivo tal como llegó, si no era PDF
    formato: str               # la extensión verdadera, sin punto: «pdf», «xlsx»…
    familia: str
    texto: str = ""            # el texto fiel cuando el formato lo da mejor que el PDF (hojas, CSV, texto)


def reconocer(ruta: Path, nombre: str) -> tuple[str, str]:
    """(extensión verdadera, familia) de lo que llegó, sin leerlo: el tamaño, la cabecera y, si es un ZIP de Office, que
    abra. Es instantáneo; ErrorFormato si no se recibe (2026-11-09: se dice al subir, no al hacer la copia de lectura)."""
    if ruta.stat().st_size > MAX_BYTES:
        raise ErrorFormato(f"Pesa más de {MAX_BYTES // (1024 * 1024)} MB.")
    with ruta.open("rb") as fh:
        cabecera = fh.read(8192)
    ext = detectar(cabecera, nombre)
    if not ext:
        raise ErrorFormato(f"No es un formato admitido o su contenido no corresponde a su extensión ({DESCRIPCION}).")
    if ext in (".docx", ".xlsx", ".xlsm", ".pptx", ".odt", ".ods", ".odp") and not es_zip_sano(ruta):
        raise ErrorFormato("El archivo está dañado (no se puede abrir).")
    return ext, familia_de(ext)


def copia_de_lectura(trabajo: Path, ext: str, carpeta: Path) -> tuple[Path, str]:
    """(la copia de lectura en PDF, el texto fiel) de un archivo ya reconocido que no es PDF; lo lento (LibreOffice). El
    original no se toca: una hoja inflada se lee de una copia aligerada (`aligerar_xlsx`)."""
    familia = familia_de(ext)
    if familia == "imagen":
        return _imagen_a_pdf(trabajo, carpeta / f"{trabajo.stem}.pdf"), ""
    texto = ""
    if ext in (".xlsx", ".xlsm"):
        ligera = aligerar_xlsx(trabajo, carpeta / f"{trabajo.stem}-ligera{ext}")
        pdf = _soffice(ligera, carpeta)
        try:
            texto = texto_xlsx(ligera)
        except Exception:  # noqa: BLE001 — una hoja que openpyxl no lee se lee por su PDF
            texto = ""
        return pdf, texto
    pdf = _soffice(trabajo, carpeta)
    if ext == ".csv":
        texto = texto_csv(trabajo.read_bytes())
    elif familia == "plano":
        texto = texto_plano(trabajo.read_bytes())
    return pdf, texto


def con_su_extension(ruta: Path, ext: str) -> Path:
    """LibreOffice decide el filtro por la extensión: el archivo de trabajo lleva la verdadera."""
    return ruta if ruta.suffix.lower() == ext else ruta.rename(ruta.with_suffix(ext))


def preparar(ruta: Path, nombre: str, carpeta: Path) -> Preparado:
    """Reconoce el archivo, conserva el original y hace su copia de lectura en `carpeta`. ErrorFormato si no se puede."""
    ext, familia = reconocer(ruta, nombre)
    if familia == "pdf":
        return Preparado(pdf=ruta, original=None, formato="pdf", familia="pdf")
    trabajo = con_su_extension(ruta, ext)
    pdf, texto = copia_de_lectura(trabajo, ext, carpeta)
    return Preparado(pdf=pdf, original=trabajo, formato=ext.lstrip("."), familia=familia, texto=texto)
