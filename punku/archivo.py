"""EL ARCHIVO DE LO RECIBIDO (2026-10-31, Edison: «los archivos que llegan y los que se suben deben renombrarse con una
convención fija como la de Gestión documental y quedar bien ordenados en el disco»).

La convención, la misma gramática de Gestión documental (`SERIE-NÚMERO-PERIODO_Asunto-breve.pdf` y sus derivados con
prefijo), con el número de lo recibido:

    recibidos/2026/11/REC-2026-00012/                   la carpeta del envío: un recibido, todos sus archivos
        REC202600012_OF-411-GRA.pdf                    el documento principal, por su tipo y número
        ADJ-REC202600012_01_INF-108-GRA.pdf            sus anexos, en su orden, por su tipo y número
        ADJ-REC202600012_02_Planos.pdf                 un anexo sin número, por su descripción
        VER-REC202600012_foliado.pdf                   una versión hecha con Raphi
        .original/REC202600012_OF-411-GRA.pdf          el original intacto, si se le hizo OCR
    recibidos/2026/11/MPV-2026-00001/                   lo que llegó por la mesa virtual, con su expediente
        MPV202600001_SOL-12.pdf · MPV202600001_Remitente_Asunto.pdf (sin número)
        ADJ-MPV202600001_01_Planos.pdf · SUB-MPV202600001_01_Subsanacion.pdf · RESP-MPV202600001_Oficio.pdf

Tipo y número, cortos (2026-11-09, Edison: «por tipo y número, sin abusar de las rayas: en el celular se ve menos»): la sigla
de Gestión documental (OF, OM, MEM, INF; RA, RD, IT… para lo que allá no existe), el número sin ceros a la izquierda, el
año solo si no es el del registro y la entidad por su primera sigla («Oficio N° 000411-2026-GRA/GR» → «OF-411-GRA»);
todo nombre cabe en 60 caracteres (`VISIBLE`), lo que Telegram y un teléfono muestran entero, y el número del registro va
junto, sin rayas (REC202600039; la carpeta sigue siendo REC-2026-00039).

El número: `MPV-AAAA-NNNNN` es el expediente de la mesa virtual (el del cargo); lo demás recibe `REC-AAAA-NNNNN`, su
número de registro, correlativo por año (`siguiente_registro`). El nombre sigue a la ficha: cambiar el remitente, el
asunto, el orden o la descripción de un anexo renombra en la misma carpeta (`ordenar`); la carpeta lleva solo el número,
que no cambia. Las rutas se guardan RELATIVAS a la raíz documental y cada fila que nombra un archivo se pone al día con él.

Por año y MES (2026-11-21, Edison: «verlos ordenados por año, mes y número»): el año es el del número; el mes, el de la
fecha de recepción de la ficha (`mes_de`; sin ella, el del registro). Si la recepción es de otro año que el número (un
oficio de diciembre registrado en enero), va al primer o al último mes del año del número, para que el año de la carpeta y
el del número nunca difieran. Cambiar la fecha de recepción muda la carpeta con `ordenar`, como un nombre.

El OCR (`ocr_en_sitio`) le pone la capa de texto al MISMO PDF (ocrmypdf, solo a lo que no tiene texto); el original queda
intacto en `.original/`, porque lo recibido es la constancia de lo que llegó (y la mesa virtual sigue entregando, con su
huella, lo que presentó el remitente).

Una norma que ya está en la biblioteca Calibre se guarda como ENLACE DURO a su PDF (`enlazar_a`, 2026-11-18): el mismo
archivo con dos nombres, cero espacio. Nada escribe dentro de un archivo enlazado: el OCR lo salta (`enlazado`) y lo que
pone un PDF nuevo en el lugar de otro lo hace con `reemplazar` (un nombre nuevo y un rename; nunca copiar ENCIMA, que
entre discos escribiría en el libro de Calibre). Mover, renombrar y la papelera solo cambian nombres: el enlace sigue.
Al revés también vale: si en Calibre se «incrustan los metadatos en el archivo», Calibre puede reescribir ese PDF en su
sitio y el recibido enlazado cambiaría con él; la huella guardada (`sha256` del anexo) lo delata.

Migrar lo que ya está: `python -m punku.archivo migrar` simula; con `--aplicar` respalda `recibidos/` y las rutas en
`$RESPALDOS_DIR/punku/<fecha>/`, aplica, verifica y deja `UNDO.sh` allí. `python -m punku.archivo ocr [--aplicar]`, lo
mismo para la capa de texto de lo ya registrado.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from tiqsi.nombres import LIMITE, sanear, unico_en

log = logging.getLogger("qillqa.entradas")

SERIE_REGISTRO = "REC"
SERIE_MESA = "MPV"
PREFIJO = {"anexo": "ADJ", "subsanacion": "SUB", "respuesta": "RESP", "version": "VER"}
ORIGINALES = ".original"
PAPELERA = ".papelera"
_RE_EXPEDIENTE = re.compile(r"^(?P<serie>[A-Z]{2,5})-(?P<anio>\d{4})-(?P<numero>\d{5})$")


# --- nombres (puros) ---------------------------------------------------------------------------------------------


def texto_registro(anio: int, numero: int) -> str:
    """«REC-2026-00012»: el número de registro de lo que no llegó por la mesa virtual (pura)."""
    return f"{SERIE_REGISTRO}-{anio}-{numero:05d}"


def anio_de(expediente: str) -> str:
    """El año de un expediente («MPV-2026-00001» → «2026»); sin él, «sin-numero» (pura)."""
    m = _RE_EXPEDIENTE.match(expediente or "")
    return m["anio"] if m else "sin-numero"


def es_expediente(nombre: str) -> bool:
    """¿Este nombre es un número de envío («REC-2026-00012», «MPV-2026-00001»)? Así se reconoce la carpeta de un
    recibido dentro de `recibidos/AAAA/MM/` (pura; 2026-11-30, lo usa `punku/almacenamiento.py`)."""
    return bool(_RE_EXPEDIENTE.match(nombre or ""))


def _como_fecha(valor):
    """Una fecha de un `date`, un `datetime` (en la hora local de la entidad) o un texto «AAAA-MM-DD…»; None si no es (pura
    salvo la zona horaria)."""
    from datetime import date, datetime

    if isinstance(valor, datetime):
        if valor.tzinfo is not None:
            from zoneinfo import ZoneInfo

            from punku.config import config

            try:
                valor = valor.astimezone(ZoneInfo(config.zona_horaria))
            except Exception:  # noqa: BLE001 — una zona mal escrita no detiene el archivo
                pass
        return valor.date()
    if isinstance(valor, date):
        return valor
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(valor or ""))
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def mes_de(expediente: str, *fechas) -> str:
    """El mes de la carpeta («11»): el de la primera fecha válida del año del número; si ninguna es de ese año, el primero
    o el último mes según quede antes o después. "" sin número o sin fechas (pura)."""
    anio = anio_de(expediente)
    validas = [f for f in (_como_fecha(x) for x in fechas) if f is not None]
    if not anio.isdigit() or not validas:
        return ""
    for f in validas:
        if f.year == int(anio):
            return f"{f.month:02d}"
    return "01" if validas[0].year < int(anio) else "12"


def carpeta_de(expediente: str, *fechas) -> str:
    """La carpeta del envío, relativa a la raíz documental: «recibidos/2026/11/REC-2026-00012» con la fecha de recepción
    (y, de respaldo, la del registro); sin fecha, «recibidos/2026/REC-2026-00012», la de antes del 2026-11-21 (pura)."""
    from punku.config import CARPETA_RECIBIDOS

    mes = mes_de(expediente, *fechas)
    return f"{CARPETA_RECIBIDOS}/{anio_de(expediente)}/{mes}/{expediente}" if mes else f"{CARPETA_RECIBIDOS}/{anio_de(expediente)}/{expediente}"


def fechas_de(e) -> tuple:
    """Las fechas que deciden el mes de la carpeta de un recibido: la de recepción y la del registro (pura)."""
    return (getattr(e, "fecha_recepcion", "") or "", getattr(e, "creado_en", None))


def _ext(ext: str) -> str:
    ext = (ext or ".pdf").lower()
    return ext if ext.startswith(".") else f".{ext}"


# Lo que se ve en el teléfono (2026-11-09, Edison: «no abuses de las rayas; en el celular, con muchas rayas se ve menos
# información»): Telegram corta el nombre de un archivo hacia los 60 caracteres y una pantalla angosta muestra menos aún.
VISIBLE = 60

# El tipo de un documento ajeno, en su sigla. Las de los tipos que también emite el despacho (oficio, oficio múltiple,
# memorando, carta, informe, solicitud, acta) son LAS DE GESTIÓN DOCUMENTAL, de un solo lugar: `entradas.SERIES_PROPIAS`,
# el espejo de las series de qillqasqa/tipos.py (2026-11-09, Edison: «la sigla de los documentos que ya preparamos para
# Gestión documental, esos debemos usar»). Aquí, solo los tipos que el despacho no emite, con la sigla de uso común en el
# Estado. Lo más largo gana: «oficio multiple» antes que «oficio».
OTRAS_SIGLAS = (
    ("oficio circular", "OC"), ("memorandum multiple", "MM"), ("memorando multiple", "MM"), ("carta notarial", "CN"),
    ("informe tecnico", "IT"), ("informe legal", "IL"), ("informe externo", "IE"), ("mocion", "MOC"),
    ("resolucion de alcaldia", "RA"), ("resolucion ejecutiva regional", "RER"), ("resolucion gerencial regional", "RGR"),
    ("resolucion gerencial", "RG"), ("resolucion directoral", "RD"), ("resolucion ministerial", "RM"),
    ("resolucion jefatural", "RJ"), ("resolucion", "RES"), ("acuerdo de concejo", "AC"), ("acuerdo regional", "AR"),
    ("decreto supremo", "DS"), ("decreto de urgencia", "DU"), ("decreto legislativo", "DL"), ("decreto de alcaldia", "DA"),
    ("ordenanza", "ORD"), ("proyecto de ley", "PL"), ("ley", "LEY"), ("invitacion", "INV"), ("citacion", "CIT"),
    ("comunicado", "COM"), ("expediente tecnico", "ET"), ("contrato", "CONT"), ("convenio", "CONV"),
    ("constancia", "CONST"), ("certificado", "CERT"), ("hoja de ruta", "HR"), ("hoja de envio", "HE"), ("nota", "NOTA"),
)


def siglas_de_tipo() -> list[tuple[str, str]]:
    """[(tipo sin tildes, sigla)], lo más largo primero: las series de Gestión documental y las OTRAS_SIGLAS (pura)."""
    from punku.entradas import SERIES_PROPIAS

    propias = [(_plano(t), s) for t, s in SERIES_PROPIAS.items()]
    return sorted({*propias, *OTRAS_SIGLAS}, key=lambda x: -len(x[0]))


def _plano(texto: str) -> str:
    return " ".join(f.lower() for f in _fichas(texto))
_MARCAS_DE_NUMERO = {"n", "no", "nro", "num", "numero"}
_VACIAS = {"de", "del", "la", "el", "los", "las", "en", "y", "a", "al", "con", "por", "para"}


def _fichas(texto: str) -> list[str]:
    """Las palabras y números de un texto, sin tildes ni signos («Oficio N° 011-CGGP.1969/ID» → Oficio, N, 011…)."""
    plano = unicodedata.normalize("NFKD", (texto or "").replace("º", " ").replace("°", " ")).encode("ascii", "ignore").decode()
    return re.findall(r"[A-Za-z0-9]+", plano)


def _sin_ceros(numero: str) -> str:
    """«000411» → «411»; «D000193» → «D193»; «0» queda «0» (pura)."""
    m = re.fullmatch(r"([A-Za-z]*)0*(\d+)([A-Za-z]*)", numero)
    return f"{m[1].upper()}{m[2]}{m[3].upper()}" if m else numero.upper()


def identidad(documento: str, anio: str = "") -> str:
    """El tipo y el número de un documento, cortos y con pocas rayas (pura), para nombrar su archivo como en Gestión
    documental (SIGLA-NÚMERO): «Oficio N° 000411-2026-GRA/GR» → «OF-411-GRA»; «Resolución de Alcaldía N° 589-2018» →
    «RA-589-2018». El año va solo si no es el del registro (`anio`); la entidad, por su primera sigla. Sin número, ''."""
    fichas = _fichas(documento)
    i = next((k for k, f in enumerate(fichas) if any(c.isdigit() for c in f)), None)
    if i is None:
        return ""
    cabeza = [f.lower() for f in fichas[:i]]
    while cabeza and cabeza[-1] in _MARCAS_DE_NUMERO:
        cabeza.pop()
    tipo = " ".join(cabeza)
    sigla = next((s for t, s in siglas_de_tipo() if tipo == t or tipo.startswith(t + " ")), "")
    if not sigla and cabeza:
        sigla = "".join(p[0] for p in cabeza if p not in _VACIAS)[:5].upper()
    # Sin número («Oficio N° -2026-SERVIR», «Carta S/N-2026»), lo primero con cifras es el año: «SN», como en Gestión
    # documental, y el año sigue en el resto.
    # («Memorando N° 2086-2026-EF»: 2086 es el número, porque detrás viene el año).
    es_año = lambda f: bool(re.fullmatch(r"(19|20)\d\d", f))  # noqa: E731
    sin_numero = es_año(fichas[i]) and not any(es_año(f) for f in fichas[i + 1:])
    partes = [sigla, "SN" if sin_numero else _sin_ceros(fichas[i])]
    resto = fichas[i:] if sin_numero else fichas[i + 1:]
    año = next((f for f in resto if re.fullmatch(r"20\d\d", f)), "")
    if año and año != str(anio):
        partes.append(año)
    entidad = next((f for f in resto if f.isalpha() and len(f) >= 2 and f.lower() not in _VACIAS), "")
    if entidad:
        partes.append(entidad.upper()[:12])
    return "-".join(p for p in partes if p)


def junto(expediente: str) -> str:
    """«REC-2026-00039» → «REC202600039»: el número en el NOMBRE del archivo, sin sus dos rayas (2026-11-09, Edison: «sacamos
    dos rayas y que estén juntos; así reducimos el espacio»). La carpeta y la ficha lo siguen mostrando con rayas (pura)."""
    return (expediente or "").replace("-", "")


def _componer(cabeza: str, descripcion: str, ext: str, separador: str = "_") -> str:
    """«CABEZA_Descripcion.ext» en lo VISIBLE: lo que se recorta es siempre la descripción, nunca el número."""
    disponible = VISIBLE - len(cabeza) - len(ext) - 1
    cuerpo = sanear(descripcion, disponible) if disponible > 4 else ""
    return f"{cabeza}{separador + cuerpo if cuerpo else ''}{ext}"


def nombre_principal(expediente: str, remitente: str, asunto: str, ext: str = ".pdf", documento: str = "") -> str:
    """«REC202600012_OF-411-GRA.pdf»: el número del registro y el tipo y número del documento (2026-11-09); si el
    documento no dice su número, quién y qué, en lo VISIBLE: «REC202600012_SUTE-Huanta_Delegacion-de-facultades.pdf»
    (pura)."""
    ext = _ext(ext)
    tipo_y_numero = identidad(documento, anio_de(expediente))
    expediente = junto(expediente)
    if tipo_y_numero:
        return _componer(expediente, tipo_y_numero, ext)
    disponible = VISIBLE - len(expediente) - len(ext) - 1
    quien = sanear(remitente or "", 24)
    que = sanear(asunto or "", disponible - len(quien) - 1) if disponible - len(quien) - 1 > 8 else ""
    cuerpo = "_".join(x for x in (quien, que) if x)[:disponible].strip("-_")
    return f"{expediente}{'_' + cuerpo if cuerpo else ''}{ext}"


def nombre_derivado(rol: str, expediente: str, que: str, numero: int = 0, ext: str = ".pdf") -> str:
    """«ADJ-REC202600012_01_OF-411-GRA.pdf»: el prefijo dice qué es, el número del recibido lo ata a él y, en los
    anexos y las subsanaciones, el orden (dos cifras) los mantiene en fila; lo que sigue es el tipo y número del documento
    o, sin ellos, su descripción (pura)."""
    cabeza = f"{PREFIJO[rol]}-{junto(expediente)}"
    if rol == "version":
        return _componer(cabeza, sanear(que, 24) or "version", _ext(ext))
    if numero:
        cabeza = f"{cabeza}_{numero:02d}"
    return _componer(cabeza, que or "", _ext(ext))


def que_de_version(llegado: str) -> str:
    """Lo que se le hizo a una versión, que es el último trozo del nombre con que vuelve de Raphi («…_foliado.pdf» →
    «foliado»); sin él, «version» (pura)."""
    tallo = Path(llegado or "").stem
    return sanear(tallo.rsplit("_", 1)[-1] if "_" in tallo else "", 24) or "version"


# --- el plan de un recibido (puro) --------------------------------------------------------------------------------


@dataclass
class Pieza:
    """Un archivo de un recibido: dónde está (relativo a la raíz), qué es y qué filas lo nombran [(tabla, id, columna)]."""

    archivo: str
    rol: str                      # principal | anexo | subsanacion | respuesta | version | original
    numero: int = 0               # el orden, para anexos y subsanaciones
    que: str = ""                 # la descripción, o el nombre con que llegó
    gemelo: str = ""              # para un original: la ruta del archivo visible del que es copia
    documento: str = ""           # el tipo y número que dice la ficha («Oficio N° 000411-2026-GRA/GR»), si lo dice
    refs: list[tuple[str, int, str]] = field(default_factory=list)


def plan(expediente: str, remitente: str, asunto: str, piezas: list[Pieza], documento: str = "", fechas: tuple = ()) -> dict[str, str]:
    """{ruta actual: ruta según la convención} de cada pieza (pura). Dos destinos iguales se distinguen con «-2», «-3»;
    un original va a `.original/` con el nombre que tendrá su gemelo. `fechas` (`fechas_de`) dan el mes de la carpeta."""
    carpeta = carpeta_de(expediente, *fechas)
    destinos: dict[str, str] = {}
    usados: set[str] = set()

    def libre(ruta: str) -> str:
        if ruta not in usados:
            return ruta
        p = Path(ruta)
        for i in range(2, 100):
            otro = str(p.with_name(f"{p.stem}-{i}{p.suffix}"))
            if otro not in usados:
                return otro
        return ruta

    for pz in [p for p in piezas if p.rol != "original"]:
        if pz.archivo in destinos:
            continue
        ext = Path(pz.archivo).suffix or ".pdf"
        if pz.rol == "principal":
            nombre = nombre_principal(expediente, remitente, asunto, ext, documento)
        else:
            que = identidad(pz.documento, anio_de(expediente)) or pz.que or Path(pz.archivo).stem
            nombre = nombre_derivado(pz.rol, expediente, que, pz.numero, ext)
        destinos[pz.archivo] = libre(f"{carpeta}/{nombre}")
        usados.add(destinos[pz.archivo])
    for pz in [p for p in piezas if p.rol == "original"]:
        if pz.archivo in destinos:
            continue
        visible = destinos.get(pz.gemelo) or f"{carpeta}/{Path(pz.archivo).name}"
        # El original conserva SU extensión (un .docx, un .xlsx junto a su PDF de lectura; 2026-11-07).
        destinos[pz.archivo] = libre(f"{carpeta}/{ORIGINALES}/{Path(visible).stem}{Path(pz.archivo).suffix or '.pdf'}")
        usados.add(destinos[pz.archivo])
    return destinos


# --- mudanzas en disco ---------------------------------------------------------------------------------------------


def raiz() -> Path:
    from punku.config import raiz as raiz_documentos

    return raiz_documentos()


def absoluta(archivo: str) -> Path | None:
    """La ruta absoluta de un archivo guardado, sin salir de la raíz; None si no está."""
    if not archivo:
        return None
    r = raiz().resolve()
    ruta = (r / archivo).resolve()
    if r not in ruta.parents:
        return None
    return ruta if ruta.is_file() else None


def ruta_original(archivo: str, formato: str) -> str:
    """Dónde va el original de un archivo que no llegó en PDF (2026-11-07, punku/formatos.py): en la `.original/` de su
    carpeta, con el nombre de su copia de lectura y su propia extensión (pura)."""
    p = Path(archivo)
    return str(p.parent / ORIGINALES / f"{p.stem}.{(formato or 'pdf').lstrip('.')}")


def original_de(archivo: str) -> str:
    """Dónde está (o estaría) el original intacto de un archivo al que se le hizo OCR (pura)."""
    p = Path(archivo)
    return str(p.parent / ORIGINALES / p.name)


def mudar(destinos: dict[str, str]) -> dict[str, str]:
    """Aplica el plan en dos pasos (primero a un nombre de paso, luego al final), para que ningún archivo pise a otro que
    también se muda; lo que ya está en su sitio no se toca. → {ruta de antes: ruta final}. Las carpetas que quedan vacías
    se quitan (solo dentro de `recibidos/`)."""
    from punku.config import CARPETA_RECIBIDOS

    base = raiz()
    finales: dict[str, str] = {}
    de_paso: list[tuple[str, Path, str]] = []
    for antes, despues in destinos.items():
        ruta = absoluta(antes)
        if ruta is None or antes == despues:
            finales[antes] = antes
            continue
        destino = base / despues
        destino.parent.mkdir(parents=True, exist_ok=True)
        paso = destino.parent / f".~mudanza-{uuid.uuid4().hex[:10]}{destino.suffix}"
        shutil.move(str(ruta), str(paso))
        de_paso.append((antes, paso, despues))
    for antes, paso, despues in de_paso:
        destino = base / despues
        final = destino.parent / unico_en(destino.parent, destino.name)
        shutil.move(str(paso), str(final))
        finales[antes] = str(final.relative_to(base))
    tope = (base / CARPETA_RECIBIDOS).resolve()
    for antes, _, _ in de_paso:
        c = (base / antes).parent.resolve()
        while c != tope and tope in c.parents:
            try:
                c.rmdir()
            except OSError:
                break
            c = c.parent
    return finales


def mover_a(origen: Path, destino_rel: str) -> str:
    """Mueve un archivo que llega (de la espera, de la recepción) a su ruta de la convención, sin pisar otro → la ruta
    relativa final."""
    base = raiz()
    destino = base / destino_rel
    destino.parent.mkdir(parents=True, exist_ok=True)
    final = destino.parent / unico_en(destino.parent, destino.name)
    shutil.move(str(origen), str(final))
    return str(final.relative_to(base))


def reemplazar(nuevo: Path, ruta: Path) -> None:
    """Pone `nuevo` en el lugar de `ruta` sin escribir en los bytes de `ruta` (2026-11-18): primero a un nombre de paso en
    su misma carpeta (un archivo NUEVO) y luego un rename atómico sobre `ruta`. `shutil.move` encima de un archivo que existe,
    si cruza de disco, copia DENTRO de él: con un enlace duro a la biblioteca, escribiría en el libro de Calibre."""
    paso = ruta.parent / f".~reemplazo-{uuid.uuid4().hex[:10]}{ruta.suffix}"
    shutil.move(str(nuevo), str(paso))
    os.replace(paso, ruta)


# --- la norma enlazada a la biblioteca (2026-11-18) ------------------------------------------------------------


def enlazado(ruta: Path | None) -> bool:
    """¿El archivo comparte sus bytes con otro nombre (un enlace duro, como la norma enlazada a la biblioteca)? Lo enlazado
    no se reescribe."""
    try:
        return ruta is not None and ruta.stat().st_nlink > 1
    except OSError:
        return False


def _carpeta_recibidos() -> Path:
    """La carpeta de lo recibido o, si aún no existe, la primera que sí existe hacia la raíz."""
    from punku.config import CARPETA_RECIBIDOS

    c = raiz() / CARPETA_RECIBIDOS
    while not c.exists() and c != c.parent:
        c = c.parent
    return c


def por_que_no_enlazar(fuente: Path | str | None) -> str:
    """"" si el PDF de la biblioteca (`fuente`) se puede enlazar en `recibidos/`; si no, el motivo, para decirlo."""
    try:
        fuente = Path(fuente) if fuente else None
        if fuente is None or not fuente.is_file():
            return "El archivo de la biblioteca no está en esta computadora."
        if fuente.stat().st_dev != _carpeta_recibidos().stat().st_dev:
            return ("La biblioteca y los recibidos están en discos distintos y un enlace no cruza de un disco a otro: "
                    "se guarda la copia recibida.")
    except OSError as e:
        return f"No se pudo mirar el archivo de la biblioteca ({e.__class__.__name__})."
    return ""


def enlazar_a(fuente: Path, destino_rel: str) -> str:
    """Un enlace duro al PDF de la biblioteca (`fuente`) en su ruta de la convención, sin pisar otro → la ruta relativa
    final. Cero espacio, los mismos bytes; la biblioteca no se toca (solo se le suma un nombre). Lanza OSError si no se
    puede (otro disco, permisos): quien llama guarda entonces la copia recibida."""
    base = raiz()
    destino = base / destino_rel
    destino.parent.mkdir(parents=True, exist_ok=True)
    final = destino.parent / unico_en(destino.parent, destino.name)
    os.link(fuente, final)
    return str(final.relative_to(base))


# --- OCR en el mismo documento ---------------------------------------------------------------------------------


def hay_ocr() -> bool:
    return shutil.which("ocrmypdf") is not None


def texto_ilegible(texto: str) -> bool:
    """¿La capa de texto es basura? (2026-11-07; puro). Tres respuestas de una UGEL llegaron con una capa de texto cuya
    fuente no mapea a letras: pdftotext devuelve «¡¢ £¤¥¦£§¨¦©§» y la regla no leía ni el asunto. Se mide cuánto de lo que
    no es espacio son letras, cifras y signos corrientes: si no llegan a seis de cada diez, el texto no sirve y hace
    falta OCR aunque «haya texto»."""
    cuerpo = "".join(ch for ch in (texto or "") if not ch.isspace())
    if len(cuerpo) < 40:
        return False
    corrientes = sum(1 for ch in cuerpo if ch.isalnum() and ord(ch) < 0x250 or ch in ".,;:()-/°º%$«»\"'¿?¡!&+=[]#")
    if corrientes / len(cuerpo) < 0.6:
        return True
    # Una fuente que mapea letras a OTRAS letras («>?@ABCDEC?F?GBHAIJG») pasa la prueba anterior: se mira si aparecen las
    # palabras más comunes del castellano. En un texto real son una de cada cuatro; en el ruido, ninguna.
    palabras = [w for w in re.findall(r"[a-záéíóúñ]+", (texto or "").lower()) if len(w) >= 2]
    if len(palabras) < 25:
        return False
    return sum(1 for w in palabras if w in _COMUNES) / len(palabras) < 0.02


_COMUNES = frozenset("de la el que y en del los las por con para se su al un una lo es no como más sobre este esta "
                     "del al mediante dirigirme usted saludarlo documento referencia asunto informe oficio".split())


def necesita_ocr(ruta: Path) -> bool:
    """¿Es un PDF sin capa de texto útil? Un escaneo (menos de 40 caracteres en dos páginas) o una capa de texto ilegible
    (`texto_ilegible`). El mismo umbral de la ficha automática."""
    from punku.entradas import texto_pdf

    if ruta.suffix.lower() != ".pdf":
        return False
    t = texto_pdf(ruta, 2)
    return len(t.strip()) < 40 or texto_ilegible(t)


def _modo_ocr(ruta: Path) -> str:
    """`--skip-text` respeta las páginas que ya tienen texto (un escaneo con una carátula digital); `--force-ocr` vuelve a
    leer todo cuando la capa que hay es ilegible."""
    from punku.entradas import texto_pdf

    return "--force-ocr" if texto_ilegible(texto_pdf(ruta, 2)) else "--skip-text"


def ocr_en_sitio(archivo: str, idioma: str = "spa") -> bool:
    """Le pone la capa de texto al MISMO PDF (`archivo`, relativo): el resultado ocupa su lugar y el original intacto pasa
    a `.original/`. Solo si es un escaneo y ocrmypdf está; si algo falla o se pierden páginas, nada cambia. → si se hizo.
    Lo enlazado (la norma de la biblioteca, 2026-11-18) no se toca: su texto es el de la biblioteca."""
    from tiqsi.pdf import contar_paginas

    ruta = absoluta(archivo)
    if ruta is None or enlazado(ruta) or not hay_ocr() or not necesita_ocr(ruta):
        return False
    from punku.entradas import carpeta_por_confirmar

    # El trabajo, en la carpeta de espera (el mismo disco): la del recibido no ve archivos de paso.
    with tempfile.TemporaryDirectory(prefix=".ocr-", dir=carpeta_por_confirmar()) as tmp:
        salida = Path(tmp) / "ocr.pdf"
        try:
            r = subprocess.run(["ocrmypdf", "-l", idioma, _modo_ocr(ruta), "--output-type", "pdf", "--optimize", "0",
                                "--quiet", str(ruta), str(salida)], capture_output=True, timeout=1800)
        except (OSError, subprocess.SubprocessError) as e:
            log.warning("OCR de %s: %s", archivo, e)
            return False
        if r.returncode != 0 or not salida.is_file() or contar_paginas(salida) != contar_paginas(ruta):
            log.warning("OCR de %s sin resultado (código %s)", archivo, r.returncode)
            return False
        original = raiz() / original_de(archivo)
        original.parent.mkdir(parents=True, exist_ok=True)
        if not original.exists():
            shutil.copy2(ruta, original)
        reemplazar(salida, ruta)
    return True


# --- con la base: el recibido en su sitio ------------------------------------------------------------------------


def _sin_numero(anio: int | None = None):
    """Lo registrado antes de la convención que aún no tiene número (lo que tiene trámite de la mesa virtual lleva su
    expediente; lo que dice «mesa virtual» sin trámite, como lo demás, su número de registro)."""
    from sqlalchemy import exists, func, select

    from punku.modelos import Entrada, MesaTramite

    cond = [Entrada.registro_numero.is_(None), ~exists(select(MesaTramite.id).where(MesaTramite.entrada_id == Entrada.id))]
    if anio is not None:
        cond.append(func.extract("year", Entrada.creado_en) == anio)
    return cond


async def siguiente_registro(sesion, anio: int) -> int:
    """El siguiente número de registro del año. Los primeros quedan RESERVADOS para lo de ese año que aún no tiene
    número (lo registrado antes de la convención): la migración se los da en el orden en que llegó, aunque se aplique
    después de registrar algo nuevo. Un candado de la transacción lo serializa: dos subidas a la vez no sacan el mismo
    número (se suelta con el commit)."""
    from sqlalchemy import func, select, text

    from punku.modelos import Entrada

    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext('punku-registro'))"))
    ultimo = (await sesion.execute(select(func.max(Entrada.registro_numero)).where(Entrada.registro_anio == anio))).scalar()
    reservados = (await sesion.execute(select(func.count()).select_from(Entrada).where(*_sin_numero(anio)))).scalar()
    return max(ultimo or 0, reservados or 0) + 1


async def expediente_de(sesion, e) -> str:
    """El número con que se archiva un recibido: el expediente de la mesa virtual o su registro REC; '' sin ninguno."""
    from sqlalchemy import select

    from punku.modelos import MesaTramite

    if e.via == "mesa_virtual":
        exp = (await sesion.execute(select(MesaTramite.expediente).where(MesaTramite.entrada_id == e.id))).scalar()
        if exp:
            return exp
    return texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else ""


async def piezas_de(sesion, e) -> list[Pieza]:
    """Todos los archivos de un recibido, con las filas que los nombran (el principal, los anexos, las versiones, lo de
    la mesa virtual y los originales del OCR)."""
    from sqlalchemy import select

    from punku.modelos import EntradaArchivo, EntradaVersion, MesaArchivo, MesaTramite

    piezas: list[Pieza] = []
    por_ruta: dict[str, Pieza] = {}

    def sumar(archivo: str, rol: str, ref: tuple[str, int, str], **kw) -> None:
        if not archivo:
            return
        if archivo in por_ruta:
            por_ruta[archivo].refs.append(ref)
            return
        pz = Pieza(archivo=archivo, rol=rol, refs=[ref], **kw)
        por_ruta[archivo] = pz
        piezas.append(pz)

    sumar(e.archivo, "principal", ("entradas", e.id, "archivo"))
    # El original que no llegó en PDF (2026-11-07) viaja con su copia de lectura.
    if getattr(e, "original", ""):
        sumar(e.original, "original", ("entradas", e.id, "original"), gemelo=e.archivo)
    desfase = 0
    tramite = (await sesion.execute(select(MesaTramite).where(MesaTramite.entrada_id == e.id))).scalar() if e.via == "mesa_virtual" else None
    if tramite is not None:
        mesa = (await sesion.execute(select(MesaArchivo).where(MesaArchivo.tramite_id == tramite.id)
                                     .order_by(MesaArchivo.creado_en, MesaArchivo.id))).scalars().all()
        cuenta = {"anexo": 0, "subsanacion": 0}
        for a in mesa:
            ref = ("mesa_archivos", a.id, "archivo")
            if a.clase == "principal":
                # El principal de la mesa es el mismo archivo del recibido o, tras el OCR, su original.
                if a.archivo != e.archivo:
                    sumar(a.archivo, "original", ref, gemelo=e.archivo)
                else:
                    sumar(a.archivo, "principal", ref)
            elif a.clase in cuenta:
                cuenta[a.clase] += 1
                sumar(a.archivo, a.clase, ref, numero=cuenta[a.clase], que=Path(a.nombre or a.archivo).stem)
            else:
                sumar(a.archivo, "respuesta", ref, que=Path(a.nombre or a.archivo).stem)
        desfase = cuenta["anexo"]
    for a in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id)
                                   .order_by(EntradaArchivo.orden, EntradaArchivo.id))).scalars():
        # El nombre del anexo es el del documento que es (2026-11-08, Edison: «el tipo y el número identificados son el
        # nombre del documento»): el mismo en disco, en la pastilla del visor y en la lista; sin número, su descripción.
        from punku.texto import nombre_documento

        sumar(a.archivo, "anexo", ("entrada_archivos", a.id, "archivo"), numero=desfase + a.orden,
              que=nombre_documento((a.ficha or {}).get("documento", "")) or a.descripcion or Path(a.nombre or a.archivo).stem,
              documento=(a.ficha or {}).get("documento", ""))
        if getattr(a, "original", ""):
            sumar(a.original, "original", ("entrada_archivos", a.id, "original"), gemelo=a.archivo)
    for v in (await sesion.execute(select(EntradaVersion).where(EntradaVersion.entrada_id == e.id)
                                   .order_by(EntradaVersion.id))).scalars():
        sumar(v.archivo, "version", ("entrada_versiones", v.id, "archivo"), que=que_de_version(v.nombre or v.archivo))
    # Los originales del OCR que ninguna fila nombra viajan con su gemelo.
    for pz in list(piezas):
        if pz.rol in ("principal", "anexo"):
            o = original_de(pz.archivo)
            if o not in por_ruta and absoluta(o) is not None:
                sumar(o, "original", ("", 0, ""), gemelo=pz.archivo)
    return piezas


async def aplicar_rutas(sesion, finales: dict[str, str], piezas: list[Pieza]) -> int:
    """Pone al día cada fila que nombraba un archivo mudado. → cuántas filas cambiaron."""
    from punku.modelos import Entrada, EntradaArchivo, EntradaVersion, MesaArchivo

    clases = {"entradas": Entrada, "entrada_archivos": EntradaArchivo, "entrada_versiones": EntradaVersion,
              "mesa_archivos": MesaArchivo}
    n = 0
    for pz in piezas:
        nueva = finales.get(pz.archivo, pz.archivo)
        if nueva == pz.archivo:
            continue
        for tabla, fid, columna in pz.refs:
            if not tabla:
                continue
            fila = await sesion.get(clases[tabla], fid)
            if fila is not None and getattr(fila, columna) == pz.archivo:
                setattr(fila, columna, nueva)
                n += 1
    return n


async def ordenar(sesion, e) -> dict[str, str]:
    """Deja los archivos del recibido donde y como dice la convención (idempotente; sin commit). → lo que se movió."""
    import asyncio

    exp = await expediente_de(sesion, e)
    if not exp or not e.archivo:
        return {}
    piezas = await piezas_de(sesion, e)
    destinos = plan(exp, e.remitente or "", e.asunto or e.documento or "", piezas, e.documento or "", fechas_de(e))
    pendientes = {a: d for a, d in destinos.items() if a != d}
    if not pendientes:
        return {}
    finales = await asyncio.to_thread(mudar, pendientes)
    await aplicar_rutas(sesion, finales, piezas)
    return {a: d for a, d in finales.items() if a != d}


async def ordenar_y_guardar(sesion, e) -> None:
    """`ordenar` con su commit, después del commit de quien registró: si algo falla, lo recibido sigue registrado con su
    nombre de paso (la migración lo pone en orden después) y solo se anota."""
    try:
        if await ordenar(sesion, e):
            await sesion.commit()
    except Exception:  # noqa: BLE001
        await sesion.rollback()
        log.exception("No se pudo ordenar los archivos del recibido %s", e.id)


# --- migrar lo que ya está (simular, respaldar, aplicar, verificar, UNDO) ----------------------------------------


def _respaldos() -> Path:
    import os

    dir_ = os.environ.get("RESPALDOS_DIR", "")
    if not dir_:
        raise SystemExit("Falta RESPALDOS_DIR (core/env.sh): el respaldo y el UNDO van allí, nunca dentro de un repo.")
    return Path(dir_) / "punku"


async def _todas(sesion):
    from sqlalchemy import select

    from punku.modelos import Entrada

    return (await sesion.execute(select(Entrada).order_by(Entrada.creado_en, Entrada.id))).scalars().all()


def numeros_libres(ocupados: set[int], cuantos: int) -> list[int]:
    """Los `cuantos` números más bajos que no están en `ocupados` (pura)."""
    salida, n = [], 0
    while len(salida) < cuantos:
        n += 1
        if n not in ocupados:
            salida.append(n)
    return salida


async def numerar_existentes(sesion, aplicar: bool) -> list[tuple[int, str]]:
    """El número de registro de lo que aún no lo tiene (lo que no llegó por la mesa virtual), en el orden en que se
    registró, por el año de su registro: los números más bajos libres, que `siguiente_registro` les tuvo reservados.
    → [(id, número)]."""
    from datetime import timezone

    from sqlalchemy import select

    from punku.modelos import Entrada

    from sqlalchemy import text

    await sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext('punku-registro'))"))
    from punku.modelos import MesaTramite

    con_tramite = set((await sesion.execute(select(MesaTramite.entrada_id).where(MesaTramite.entrada_id.is_not(None)))).scalars())
    pendientes: dict[int, list] = {}
    for e in await _todas(sesion):
        if e.id in con_tramite or e.registro_numero or e.creado_en is None:
            continue
        pendientes.setdefault(e.creado_en.astimezone(timezone.utc).year, []).append(e)
    salida = []
    for anio, filas in sorted(pendientes.items()):
        ocupados = set((await sesion.execute(select(Entrada.registro_numero).where(
            Entrada.registro_anio == anio, Entrada.registro_numero.is_not(None)))).scalars())
        for e, n in zip(filas, numeros_libres(ocupados, len(filas))):
            salida.append((e.id, texto_registro(anio, n)))
            if aplicar:
                e.registro_anio, e.registro_numero = anio, n
    return salida


def restos(referidas: set[str]) -> dict[str, str]:
    """Lo que queda en la carpeta de antes (`recibidos/entradas/`) sin una fila que lo nombre → a dónde va: lo que esperaba
    confirmación, a la espera de ahora; lo retirado, a `recibidos/.retirados/`; lo demás (versiones o copias sin dueño),
    a `recibidos/.sin-registro/` con su ruta de antes. Nada se borra."""
    from punku.config import CARPETA_RECIBIDOS

    base = raiz()
    vieja = base / CARPETA_RECIBIDOS / "entradas"
    if not vieja.is_dir():
        return {}
    salida = {}
    for ruta in sorted(x for x in vieja.rglob("*") if x.is_file()):
        rel = str(ruta.relative_to(base))
        if rel in referidas:
            continue
        dentro = ruta.relative_to(vieja)
        if dentro.parts[0] == ".por-confirmar":
            destino = f"{CARPETA_RECIBIDOS}/.por-confirmar/{ruta.name}"
        elif dentro.parts[0] == "_retirados":
            destino = f"{CARPETA_RECIBIDOS}/.retirados/{ruta.name}"
        elif dentro.parts[0] == "mesa-virtual" and len(dentro.parts) > 1 and dentro.parts[1] == ".recepcion":
            continue   # de paso: se limpia sola
        else:
            destino = f"{CARPETA_RECIBIDOS}/.sin-registro/{dentro}"
        salida[rel] = destino
    return salida


async def migrar(aplicar: bool = False) -> dict:
    """Simula (o aplica) la convención sobre todo lo registrado. Al aplicar: respaldo de `recibidos/` y de las rutas,
    numeración, mudanza, verificación y UNDO."""
    import json
    from datetime import datetime

    from punku.config import CARPETA_RECIBIDOS
    from punku.db import SesionPunku

    async with SesionPunku() as sesion:
        numeros = await numerar_existentes(sesion, aplicar=False)
        provisional = dict(numeros)
        movidas: list[dict] = []
        for e in await _todas(sesion):
            exp = await expediente_de(sesion, e) or provisional.get(e.id, "")
            if not exp or not e.archivo:
                continue
            piezas = await piezas_de(sesion, e)
            for antes, despues in plan(exp, e.remitente or "", e.asunto or e.documento or "", piezas, e.documento or "",
                                       fechas_de(e)).items():
                if antes != despues:
                    movidas.append({"entrada": e.id, "antes": antes, "despues": despues, "existe": absoluta(antes) is not None})
        referidas = {f["archivo"] for f in await _rutas_actuales(sesion) if f["archivo"]} | {m["antes"] for m in movidas}
        sobrantes = restos(referidas)
        resultado = {"numeros": numeros, "mudanzas": movidas, "restos": sobrantes, "aplicado": False}
        if not aplicar:
            return resultado
        # Respaldo verificado antes de tocar nada: la carpeta entera y las rutas de cada fila.
        base = raiz()
        respaldo = _respaldos() / f"{datetime.now():%Y%m%d-%H%M%S}-convencion-recibidos"
        respaldo.mkdir(parents=True, exist_ok=False)
        origen = base / CARPETA_RECIBIDOS
        if origen.exists():
            shutil.copytree(origen, respaldo / CARPETA_RECIBIDOS, symlinks=True)
            antes_n = sum(1 for p in origen.rglob("*") if p.is_file())
            copia_n = sum(1 for p in (respaldo / CARPETA_RECIBIDOS).rglob("*") if p.is_file())
            if antes_n != copia_n:
                raise SystemExit(f"El respaldo no está completo ({copia_n} de {antes_n} archivos): no se aplicó nada.")
        filas = await _rutas_actuales(sesion)
        (respaldo / "rutas.json").write_text(json.dumps({"raiz": str(base), "filas": filas}, ensure_ascii=False, indent=1))
        # Aplicar: números, luego cada recibido a su sitio.
        await numerar_existentes(sesion, aplicar=True)
        await sesion.flush()
        hechas = {}
        for e in await _todas(sesion):
            hechas.update(await ordenar(sesion, e))
        await sesion.commit()
        # Lo que quedó sin dueño en la carpeta de antes, a su sitio (con la base ya al día).
        referidas = {f["archivo"] for f in await _rutas_actuales(sesion) if f["archivo"]}
        hechas.update(mudar(restos(referidas)))
        # Verificar: cada ruta guardada existe.
        faltan = [f for f in await _rutas_actuales(sesion) if f["archivo"] and absoluta(f["archivo"]) is None]
        (respaldo / "UNDO.sh").write_text(_undo(respaldo), encoding="utf-8")
        (respaldo / "UNDO.sh").chmod(0o700)
        resultado.update(aplicado=True, respaldo=str(respaldo), movidas=len(hechas), faltan=faltan)
        return resultado


async def _rutas_actuales(sesion) -> list[dict]:
    from sqlalchemy import select

    from punku.modelos import Entrada, EntradaArchivo, EntradaVersion, MesaArchivo

    filas = []
    for clase, tabla, extra in ((Entrada, "entradas", ("registro_anio", "registro_numero")),
                                (EntradaArchivo, "entrada_archivos", ()), (EntradaVersion, "entrada_versiones", ()),
                                (MesaArchivo, "mesa_archivos", ())):
        for f in (await sesion.execute(select(clase))).scalars():
            filas.append({"tabla": tabla, "id": f.id, "archivo": f.archivo or "", **{k: getattr(f, k) for k in extra}})
    return filas


def _undo(respaldo: Path) -> str:
    """El UNDO.sh: el mismo Python con que se migró (el del entorno de Qillqa, donde está Punku)."""
    import sys

    return (
        "#!/usr/bin/env bash\n"
        "# UNDO de la convención de lo recibido: devuelve `recibidos/` y las rutas de la base a como estaban.\n"
        "# Necesita el entorno de la API (PUNKU_DATABASE_URL y MDD_DOCUMENTOS): en qillqa,\n"
        "#   source entorno.sh && qillqa_cargar_env\n"
        "set -euo pipefail\n"
        ': "${PUNKU_DATABASE_URL:?cargue el entorno de la API}" "${MDD_DOCUMENTOS:?cargue el entorno de la API}"\n'
        f'"{sys.executable}" -m punku.archivo deshacer "{respaldo}" "$@"\n'
    )


async def deshacer(respaldo: Path, aplicar: bool = False) -> dict:
    """Devuelve la carpeta `recibidos/` del respaldo y las rutas (y los números) que tenía cada fila. Simula sin
    `aplicar`; antes de aplicar aparta lo de ahora junto al respaldo (nada se borra)."""
    import json

    from punku.config import CARPETA_RECIBIDOS
    from punku.db import SesionPunku
    from punku.modelos import Entrada, EntradaArchivo, EntradaVersion, MesaArchivo

    datos = json.loads((respaldo / "rutas.json").read_text())
    base = raiz()
    if str(base) != datos["raiz"]:
        raise SystemExit(f"La raíz documental es otra ({base}; el respaldo es de {datos['raiz']}).")
    clases = {"entradas": Entrada, "entrada_archivos": EntradaArchivo, "entrada_versiones": EntradaVersion, "mesa_archivos": MesaArchivo}
    cambios = 0
    async with SesionPunku() as sesion:
        for f in datos["filas"]:
            fila = await sesion.get(clases[f["tabla"]], f["id"])
            if fila is None:
                continue
            for k in ("archivo", "registro_anio", "registro_numero"):
                if k in f and getattr(fila, k) != f[k]:
                    cambios += 1
                    if aplicar:
                        setattr(fila, k, f[k])
        if not aplicar:
            return {"aplicado": False, "cambios": cambios}
        actual = base / CARPETA_RECIBIDOS
        if actual.exists():
            shutil.move(str(actual), str(respaldo / f"{CARPETA_RECIBIDOS}-antes-del-undo"))
        shutil.copytree(respaldo / CARPETA_RECIBIDOS, actual, symlinks=True)
        await sesion.commit()
    return {"aplicado": True, "cambios": cambios}


async def ocr_pendiente(aplicar: bool = False, ids: list[int] | None = None) -> list[dict]:
    """La capa de texto de lo ya registrado que no la tiene (el principal y sus anexos). Simula sin `aplicar`."""
    import asyncio

    from punku.db import SesionPunku

    salida = []
    async with SesionPunku() as sesion:
        for e in await _todas(sesion):
            if ids is not None and e.id not in ids:
                continue
            hechos = await ocr_de_entrada(sesion, e, aplicar)
            if hechos:
                salida.append({"entrada": e.id, "archivos": hechos})
        if aplicar:
            await sesion.commit()
    return salida


async def ocr_de_entrada(sesion, e, aplicar: bool = True) -> list[str]:
    """OCR del principal y de los anexos del equipo que son escaneos (lo de la mesa virtual que presentó el remitente
    sigue intacto: el principal se lee por su gemelo y el remitente descarga su original). Pone al día el texto del
    recibido (búsqueda) y, de la ficha, solo lo que estaba vacío. Sin commit. → los archivos hechos (o por hacer)."""
    import asyncio

    from sqlalchemy import select

    from punku import entradas as svc
    from punku.modelos import EntradaArchivo, MesaArchivo, MesaTramite

    anexos = list((await sesion.execute(
        select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id).order_by(EntradaArchivo.orden))).scalars())
    archivos = [e.archivo] + [a.archivo for a in anexos]
    candidatos = []
    for a in archivos:
        ruta = absoluta(a)
        if ruta is not None and not enlazado(ruta) and await asyncio.to_thread(necesita_ocr, ruta):
            candidatos.append(a)
    if not aplicar or not candidatos or not hay_ocr():
        return candidatos
    hechos = []
    for a in candidatos:
        if await asyncio.to_thread(ocr_en_sitio, a):
            hechos.append(a)
    if not hechos:
        return []
    # El OCR hace CRECER el PDF: el tamaño guardado se pone al día, y el del anexo también (2026-11-30, el peso de lo
    # recibido: hasta hoy solo el principal lo hacía y los anexos quedaban con el tamaño de antes del OCR).
    for a in anexos:
        if a.archivo in hechos:
            ruta = absoluta(a.archivo)
            a.bytes = ruta.stat().st_size if ruta else a.bytes
    if e.archivo in hechos:
        ruta = absoluta(e.archivo)
        e.bytes = ruta.stat().st_size if ruta else e.bytes
        # La mesa virtual entrega al remitente lo que presentó: su fila apunta al original.
        if e.via == "mesa_virtual":
            t = (await sesion.execute(select(MesaTramite).where(MesaTramite.entrada_id == e.id))).scalar()
            if t is not None:
                for m in (await sesion.execute(select(MesaArchivo).where(MesaArchivo.tramite_id == t.id,
                                                                         MesaArchivo.archivo == e.archivo))).scalars():
                    m.archivo = original_de(e.archivo)
    textos = []
    for a in archivos:
        ruta = absoluta(a)
        textos.append(await asyncio.to_thread(svc.texto_pdf, ruta, 30) if ruta else "")
    # El principal primero y cada anexo tras su separador (2026-11-07: el principal se sabe dónde acaba).
    e.texto = (textos[0] if textos else "") + "".join(f"{svc.SEPARADOR_ANEXO}{t}" for t in textos[1:] if t)
    e.texto = e.texto[:200_000]
    await laboratorio_tras_ocr(sesion, e, textos, archivos)
    # Lo que la ficha no tenía y ahora se lee del texto (nunca pisa lo escrito ni lo pegado).
    principal = textos[0] if textos else ""
    if principal.strip():
        leidos = {"asunto": svc.extraer_asunto(principal), "referencia": svc.extraer_referencia(principal),
                  "fecha_documento": svc.extraer_fecha(principal), "documento": svc.extraer_documento(principal)[0]}
        origen = dict(e.origen_campos or {})
        for campo, valor in leidos.items():
            if valor and not getattr(e, campo):
                setattr(e, campo, valor[:300] if campo == "documento" else valor)
                origen[campo] = "documento"
        if not e.resumen:
            e.resumen = svc.resumen_breve(principal, e.asunto)
        e.origen_campos = origen
    return hechos


async def laboratorio_tras_ocr(sesion, e, textos: list[str], archivos: list[str]) -> None:
    """Tras el OCR, lo que el texto nuevo deja saber (2026-11-07): los códigos del principal y de cada anexo (un CUI de un
    escaneo solo se lee después del OCR), la huella del contenido, el tipo documental que falte y los vínculos por regla
    con los casos que existen. Sin commit; un fallo se anota y no detiene el OCR."""
    from sqlalchemy import select

    from punku import duplicados as dupl
    from punku import identificadores as idents
    from punku import tipologia
    from punku.modelos import EntradaArchivo

    try:
        from punku.api_casos import vincular_por_regla
        from punku.api_entradas import guardar_identificadores

        principal = textos[0] if textos else ""
        if principal.strip():
            if not e.texto_huella:
                e.texto_huella = dupl.huella_texto(principal)
            # Un «otro» que puso la regla sin texto (un escaneo) se vuelve a proponer; lo de una persona o el prompt, no.
            if not e.tipo_documental or (e.tipo_documental == "otro" and (e.origen_campos or {}).get("tipo_documental") not in ("persona", "pegado")):
                tipo = tipologia.proponer(principal, e.asunto or "", e.clase or "", e.documento or "")[0]
                if tipo:
                    e.tipo_documental = tipo
                    e.origen_campos = {**(e.origen_campos or {}), "tipo_documental": "documento"}
            await guardar_identificadores(sesion, e.id, idents.extraer(principal))
        por_ruta = {a.archivo: a for a in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id))).scalars()}
        for ruta, texto in zip(archivos[1:], textos[1:]):
            a = por_ruta.get(ruta)
            if a is None or not texto.strip():
                continue
            a.texto = texto[:200_000]
            if not a.texto_huella:
                a.texto_huella = dupl.huella_texto(texto)
            await guardar_identificadores(sesion, e.id, idents.extraer(texto), archivo_id=a.id)
        await sesion.flush()
        await vincular_por_regla(sesion, e.id)
    except Exception:  # noqa: BLE001
        log.exception("No se pudo poner al día el laboratorio del recibido %s tras el OCR", e.id)


# --- la tarea de fondo: tras registrar, el OCR sin hacer esperar a nadie --------------------------------------------

_TAREAS: set = set()


def revisar_ficha(e) -> dict | None:
    """Compara la ficha del recibido `e` con el texto de su documento principal y, si no corresponde (otro documento) o el
    remitente no es quien firma, lo deja en `ficha_extra.revision_ficha` y «Por revisar»; si ya corresponde, quita la
    revisión vieja. No cambia ningún dato de la ficha. Sin commit. → la revisión, o None (2026-11-17)."""
    from punku import registro as reg
    from punku.config import config

    texto = (e.texto or "").split("\n\n\x1e", 1)[0]   # solo el principal (los anexos van detrás para el buscador)
    rev = reg.revision_de_ficha({"remitente": e.remitente, "asunto": e.asunto, "documento": e.documento},
                                e.origen_campos, e.ficha_extra, texto, config.siglas)
    extra = dict(e.ficha_extra or {})
    if rev is None:
        if "revision_ficha" in extra:
            extra.pop("revision_ficha")
            e.ficha_extra = extra
        return None
    if extra.get("revision_ficha") == rev:
        return rev
    extra["revision_ficha"] = rev
    e.ficha_extra = extra   # un dict nuevo: JSONB no ve los cambios dentro del mismo
    e.requiere_revision = True
    log.info("Recibido %s: %s", e.id, rev["mensaje"])
    return rev


async def revisar_registrados(aplicar: bool = False, ids: list[int] | None = None) -> list[dict]:
    """`revisar_ficha` sobre lo ya registrado (2026-11-17). Simula sin `aplicar`: no escribe nada."""
    from punku.db import SesionPunku

    salida = []
    async with SesionPunku() as sesion:
        for e in await _todas(sesion):
            if ids is not None and e.id not in ids:
                continue
            antes = (e.ficha_extra or {}).get("revision_ficha")
            rev = revisar_ficha(e)
            if rev and rev != antes:
                salida.append({"entrada": e.id, "registro": e.registro_numero, **rev})
        if aplicar:
            await sesion.commit()
        else:
            await sesion.rollback()
    return salida


def ocr_despues(eid: int) -> None:
    """Programa, tras el commit del recibido `eid`, el OCR y después la SEPARACIÓN de lo que trae varios documentos en un
    PDF (2026-11-08, punku/separar.py: necesita la capa de texto). Con su propia sesión; un fallo solo se anota."""
    import asyncio

    async def correr() -> None:
        from punku.db import SesionPunku
        from punku.modelos import Entrada

        try:
            async with SesionPunku() as sesion:
                e = await sesion.get(Entrada, eid)
                if e is not None and hay_ocr() and await ocr_de_entrada(sesion, e):
                    await sesion.commit()
        except Exception:  # noqa: BLE001 — el OCR nunca hace fallar lo registrado
            log.exception("OCR del recibido %s", eid)
        try:
            from punku.api_entradas import separar_automatico

            async with SesionPunku() as sesion:
                e = await sesion.get(Entrada, eid)
                if e is not None and await separar_automatico(sesion, e) is not None:
                    await sesion.commit()
        except Exception:  # noqa: BLE001 — separar tampoco hace fallar lo registrado
            log.exception("Separación del recibido %s", eid)
        # Con el texto (del PDF o del OCR), la ficha guardada contra el documento (2026-11-17, `registro.revision_de_ficha`).
        try:
            async with SesionPunku() as sesion:
                e = await sesion.get(Entrada, eid)
                if e is not None and revisar_ficha(e):
                    await sesion.commit()
        except Exception:  # noqa: BLE001 — la revisión tampoco hace fallar lo registrado
            log.exception("Revisión de la ficha del recibido %s", eid)

    try:
        tarea = asyncio.get_running_loop().create_task(correr())
    except RuntimeError:
        return
    _TAREAS.add(tarea)
    tarea.add_done_callback(_TAREAS.discard)


def _principal(argv: list[str]) -> int:
    import argparse
    import asyncio

    p = argparse.ArgumentParser(prog="python -m punku.archivo", description="El archivo de lo recibido: convención y OCR.")
    sub = p.add_subparsers(dest="orden", required=True)
    m = sub.add_parser("migrar", help="numera y ordena lo ya registrado (simula sin --aplicar)")
    m.add_argument("--aplicar", action="store_true")
    d = sub.add_parser("deshacer", help="devuelve lo de un respaldo de la migración (simula sin --aplicar)")
    d.add_argument("respaldo")
    d.add_argument("--aplicar", action="store_true")
    o = sub.add_parser("ocr", help="la capa de texto de lo registrado que no la tiene (simula sin --aplicar)")
    o.add_argument("--aplicar", action="store_true")
    rv = sub.add_parser("revisar", help="la ficha de lo registrado contra su PDF: otro documento o un remitente que no firma "
                                        "(simula sin --aplicar; no cambia datos, marca «Por revisar»)")
    rv.add_argument("--aplicar", action="store_true")
    rv.add_argument("--ids", type=lambda t: [int(x) for x in t.split(",") if x.strip()], default=None)
    a = p.parse_args(argv)
    if a.orden == "migrar":
        r = asyncio.run(migrar(a.aplicar))
        for eid, n in r["numeros"]:
            print(f"  n.º {eid:<5} → {n}")
        for x in r["mudanzas"]:
            print(f"  n.º {x['entrada']:<5} {x['antes']}\n{'':10}→ {x['despues']}{'' if x['existe'] else '   (no está en disco)'}")
        for antes, despues in r["restos"].items():
            print(f"  sin fila  {antes}\n{'':10}→ {despues}")
        if r["aplicado"]:
            print(f"Aplicado: {r['movidas']} archivos movidos. Respaldo y UNDO.sh en {r['respaldo']}.")
            if r["faltan"]:
                print(f"[aviso] {len(r['faltan'])} rutas guardadas no están en disco: {r['faltan'][:5]}")
                return 1
        else:
            print(f"Simulación: {len(r['numeros'])} números, {len(r['mudanzas'])} mudanzas y {len(r['restos'])} restos sin fila "
                  "(--aplicar para hacerlo).")
        return 0
    if a.orden == "deshacer":
        r = asyncio.run(deshacer(Path(a.respaldo), a.aplicar))
        print(("Deshecho" if r["aplicado"] else "Simulación") + f": {r['cambios']} valores vuelven a como estaban.")
        return 0
    if a.orden == "revisar":
        r = asyncio.run(revisar_registrados(a.aplicar, a.ids))
        for x in r:
            print(f"  id {x['entrada']:<5} n.º {x['registro']:<5} {x['motivo']:<9} {x['mensaje']}")
        print(("Marcado" if a.aplicar else "Simulación") + f": {len(r)} recibidos por revisar"
              + ("" if a.aplicar else " (--aplicar para marcarlos)") + ".")
        return 0
    r = asyncio.run(ocr_pendiente(a.aplicar))
    for x in r:
        print(f"  n.º {x['entrada']:<5} {', '.join(x['archivos'])}")
    print(("Hecho" if a.aplicar else "Simulación") + f": {sum(len(x['archivos']) for x in r)} archivos con OCR.")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(_principal(sys.argv[1:]))
