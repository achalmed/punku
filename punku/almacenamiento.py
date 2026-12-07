"""EL PESO DE LO RECIBIDO (2026-11-30, Edison: «que la mesa de partes me indique sutilmente el tamaño de todos los
archivos que entraron a Qillqa; necesitamos revisar para comprimir»).

SOLO LEE. Pesa con `stat()`: no abre el contenido de ningún documento, no comprime, no mueve y no borra nada. Lo que
sugiere comprimir es una sugerencia: la decisión y la compresión son de una persona.

**El peso de disco manda sobre el de la base.** `entradas.bytes` y `entrada_archivos.bytes` guardan el tamaño con que
llegó el archivo, y el OCR reescribe el PDF (lo hace CRECER), así que la base se queda atrás. Lo que se muestra sale
del disco; la base solo presta las páginas, para saber cuánto pesa cada una.

Qué cuenta y qué no:

| qué | cómo cuenta |
|---|---|
| el principal, los anexos, lo que presentó el remitente, la respuesta, las versiones | suma al total, por su carpeta de envío |
| el original intacto (la `.original/` del envío): el PDF de antes del OCR y el archivo que NO llegó en PDF (`archivo.ruta_original`, `formatos.py`) | suma al total y se informa aparte: es una copia completa del archivo, y es lo primero que conviene mudar o comprimir |
| lo eliminado (la `.papelera/` de recibidos) | suma al total y se informa aparte: se borra solo a los 30 días (`punku/papelera.py`) |
| un ENLACE DURO (la norma que ya estaba en la biblioteca Calibre, 2026-11-18) | NO suma: no ocupa espacio propio, son los mismos bytes del libro |

Lo que un archivo con varios nombres ocupa se cuenta una sola vez (por su inodo). El límite: un archivo con dos
nombres DENTRO de `recibidos/` tampoco sumaría, porque desde aquí no se puede saber si el otro nombre está fuera (en
la biblioteca, que es el caso real) o dentro; la convención de `punku/archivo.py` no crea pares dentro de `recibidos/`.

El recuento sale de un solo recorrido de `recibidos/` y de la convención de carpetas (`punku/archivo.py`:
`recibidos/AAAA/MM/<número>/`), no de una consulta por recibido: el año, el mes y el número del envío están en la
ruta, y la sigla del nombre (`ADJ-`, `SUB-`, `RESP-`, `VER-`) dice qué es cada archivo. Lo que está en `recibidos/` y
ninguna ficha nombra lo informa aparte el contrato (`contrato.archivos_sin_ficha`, «Datos y almacenamiento»).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath

from punku import archivo as arch
from punku.config import CARPETA_RECIBIDOS

# Un PDF de texto pesa decenas de KB por página; un escaneo a color sin comprimir, megas. Por encima de esto se
# comprime bien sin perder lo que el documento dice (solo para SUGERIR: nada se comprime solo).
PESADO_POR_PAGINA = 400 * 1024
# Una imagen suelta (la mesa virtual acepta JPG y PNG) que pasa de esto se comprime sin volverse ilegible.
IMAGEN_PESADA = 1024 * 1024
IMAGENES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp"}
# La sigla con que empieza el nombre dice qué es (`punku/archivo.py` PREFIJO); sin sigla conocida, es el principal.
ROL_POR_SIGLA = {v: k for k, v in arch.PREFIJO.items()}


def peso(n: int) -> str:
    """«1.2 MB», «840 KB», «0 KB»: el mismo texto que el cargo de la mesa virtual y que la web (pura).

    El 0 se dice como 0: un archivo que la ficha nombra y no está en disco no debe parecer que pesa 1 KB."""
    if n <= 0:
        return "0 KB"
    return f"{n / (1024 * 1024):.1f} MB" if n >= 1024 * 1024 else f"{max(1, round(n / 1024))} KB"


@dataclass
class Trozo:
    """Un archivo de `recibidos/` tal como está en disco: su ruta relativa a la raíz documental, lo que ocupa, cuántos
    nombres comparten sus bytes (`st_nlink`), y lo que la ruta dice de él."""

    ruta: str
    bytes: int
    enlaces: int = 1
    paginas: int | None = None
    # (dispositivo, inodo): dos nombres del mismo inodo son los mismos bytes y se cuentan una vez.
    inodo: tuple[int, int] | None = None

    @property
    def enlazado(self) -> bool:
        """Sus bytes son los de otro archivo (un enlace duro a la biblioteca): no ocupa espacio propio."""
        return self.enlaces > 1

    @property
    def rol(self) -> str:
        return rol_de(self.ruta)

    @property
    def ubicacion(self) -> tuple[str, str, str]:
        return ubicacion_de(self.ruta)


def rol_de(ruta: str) -> str:
    """Qué es un archivo según dónde está y cómo se llama: papelera, original, anexo, subsanación, respuesta, versión o
    principal (pura)."""
    p = PurePosixPath(str(ruta).replace("\\", "/"))
    partes = set(p.parts)
    if arch.PAPELERA in partes:
        return "papelera"
    if arch.ORIGINALES in partes:
        return "original"
    sigla = p.name.split("-", 1)[0].upper() if "-" in p.name else ""
    return ROL_POR_SIGLA.get(sigla, "principal")


def ubicacion_de(ruta: str) -> tuple[str, str, str]:
    """(año, mes, envío) de la ruta de un recibido, según la convención `recibidos/AAAA/MM/<número>/` (pura).

    Lo que está en la papelera o fuera de la convención devuelve lo que se pueda leer y '' en lo demás."""
    p = PurePosixPath(str(ruta).replace("\\", "/"))
    partes = list(p.parts)
    if not partes or partes[0] != CARPETA_RECIBIDOS:
        return ("", "", "")
    resto = partes[1:]
    if resto and resto[0] == arch.PAPELERA:
        return ("", "", "")
    anio = resto[0] if len(resto) > 1 and resto[0].isdigit() and len(resto[0]) == 4 else ""
    mes = resto[1] if anio and len(resto) > 2 and resto[1].isdigit() else ""
    # El envío es la carpeta del número; si el archivo cuelga de `.original/`, su carpeta padre.
    envio = ""
    for parte in resto:
        if arch.es_expediente(parte):
            envio = parte
            break
    return (anio, mes, envio)


@dataclass
class Grupo:
    """Lo que ocupa un conjunto (un año, un envío, un rol): cuántos archivos y cuántos bytes."""

    archivos: int = 0
    bytes: int = 0

    def sumar(self, t: Trozo) -> None:
        self.archivos += 1
        self.bytes += t.bytes

    def como_dict(self, **extra) -> dict:
        return {"archivos": self.archivos, "bytes": self.bytes, "peso": peso(self.bytes), **extra}


def motivos_de(t: Trozo) -> list[str]:
    """Por qué este archivo se podría comprimir (pura). Vacío = nada que sugerir."""
    motivos = []
    rol = t.rol
    if rol == "original":
        motivos.append("original")
    if rol == "papelera":
        motivos.append("papelera")
    extension = PurePosixPath(t.ruta).suffix.lower()
    if extension in IMAGENES and t.bytes >= IMAGEN_PESADA:
        motivos.append("imagen")
    elif t.paginas and t.bytes / t.paginas >= PESADO_POR_PAGINA:
        motivos.append("escaneo")
    return motivos


MOTIVOS = {
    # Son DOS cosas (2026-11-30, el recorrido en el verde): el PDF de antes del OCR y el archivo que no llegó en PDF.
    # Ambos son la constancia de lo que llegó, así que se comprimen sin pérdida o se mudan: nunca se vuelven a codificar.
    "original": "Originales intactos: la copia de lo que llegó, antes del OCR o antes de convertirlo a PDF. Se comprimen sin pérdida o se guardan en otro disco; no se vuelven a codificar, porque son la constancia de lo que llegó.",
    "papelera": "Eliminados que siguen en la papelera: se borran solos a los 30 días.",
    "escaneo": f"Escaneos pesados: más de {peso(PESADO_POR_PAGINA)} por página. Se comprimen sin perder lo que el documento dice.",
    "imagen": f"Imágenes de más de {peso(IMAGEN_PESADA)}.",
}


def agregar(trozos: list[Trozo], limite: int = 25) -> dict:
    """El resumen de lo que ocupa lo recibido, a partir de lo que hay en disco (pura).

    `bytes` es lo que ocupa `recibidos/` de verdad: no incluye lo enlazado (sus bytes son de la biblioteca) y sí
    incluye los originales y la papelera, que se informan aparte para poder decidir."""
    total, enlazado = Grupo(), Grupo()
    por_rol: dict[str, Grupo] = {}
    por_anio: dict[str, Grupo] = {}
    por_envio: dict[str, Grupo] = {}
    envio_de: dict[str, tuple[str, str]] = {}
    por_motivo: dict[str, Grupo] = {}
    ejemplos: dict[str, list[dict]] = {}
    # Un archivo con varios nombres se cuenta UNA vez (su inodo): dos nombres no ocupan el doble.
    vistos: set[tuple[int, int]] = set()
    for t in trozos:
        if t.inodo is not None:
            if t.inodo in vistos:
                continue
            vistos.add(t.inodo)
        if t.enlazado:
            enlazado.sumar(t)
            continue
        total.sumar(t)
        anio, mes, envio = t.ubicacion
        por_rol.setdefault(t.rol, Grupo()).sumar(t)
        if anio:
            por_anio.setdefault(anio, Grupo()).sumar(t)
        if envio:
            por_envio.setdefault(envio, Grupo()).sumar(t)
            envio_de[envio] = (anio, mes)
        for motivo in motivos_de(t):
            por_motivo.setdefault(motivo, Grupo()).sumar(t)
            guardados = ejemplos.setdefault(motivo, [])
            if len(guardados) < limite:
                guardados.append({"ruta": t.ruta, "bytes": t.bytes, "peso": peso(t.bytes)})
    pesados = sorted(por_envio.items(), key=lambda kv: -kv[1].bytes)[:limite]
    return {
        "bytes": total.bytes, "peso": peso(total.bytes), "archivos": total.archivos,
        # Lo que no ocupa: los mismos bytes del libro de la biblioteca (2026-11-18).
        "enlazado": enlazado.como_dict(),
        "por_rol": {rol: g.como_dict() for rol, g in sorted(por_rol.items(), key=lambda kv: -kv[1].bytes)},
        "por_anio": [g.como_dict(anio=anio) for anio, g in sorted(por_anio.items(), reverse=True)],
        "envios": [g.como_dict(envio=envio, anio=envio_de[envio][0], mes=envio_de[envio][1]) for envio, g in pesados],
        "envios_total": len(por_envio),
        "para_comprimir": [
            {"motivo": motivo, "texto": MOTIVOS[motivo], **por_motivo[motivo].como_dict(), "ejemplos": ejemplos.get(motivo, [])}
            for motivo in sorted(por_motivo, key=lambda m: -por_motivo[m].bytes)
        ],
    }


# --- lo que lee el disco y la base ---------------------------------------------------------------------------------


def _en_disco(base, raiz) -> list[Trozo]:
    """Un recorrido de `recibidos/`: cada archivo con lo que ocupa y cuántos nombres comparten sus bytes."""
    salida: list[Trozo] = []
    for actual, _dirs, archivos in os.walk(base):
        for nombre in archivos:
            ruta = os.path.join(actual, nombre)
            if os.path.islink(ruta):
                continue
            try:
                st = os.stat(ruta)
            except OSError:
                continue
            salida.append(Trozo(ruta=os.path.relpath(ruta, raiz), bytes=st.st_size, enlaces=st.st_nlink,
                                inodo=(st.st_dev, st.st_ino)))
    return salida


async def _paginas_por_ruta(sesion) -> dict[str, int]:
    """Cuántas páginas tiene cada archivo que la base conoce, para saber cuánto pesa cada página."""
    from sqlalchemy import select

    from punku.modelos import Entrada, EntradaArchivo

    paginas: dict[str, int] = {}
    for modelo in (Entrada, EntradaArchivo):
        filas = await sesion.execute(select(modelo.archivo, modelo.paginas)
                                     .where(modelo.archivo != "", modelo.paginas.is_not(None)))
        for ruta, n in filas:
            if ruta and n:
                paginas[str(ruta)] = int(n)
    return paginas


async def de_envio(sesion, e) -> dict:
    """Lo que ocupa UN recibido, pieza por pieza, con el peso de disco (`archivo.piezas_de` dice cuáles son sus piezas).

    `bytes` no cuenta lo enlazado. `desfase` es lo que la base dice de menos (o de más) que el disco: tras el OCR, el
    principal se pone al día y un anexo podría no estar."""
    import asyncio

    piezas = await arch.piezas_de(sesion, e)

    def pesar() -> list[Trozo]:
        salida = []
        for pz in piezas:
            ruta = arch.absoluta(pz.archivo)
            if ruta is None:
                salida.append(Trozo(ruta=pz.archivo, bytes=0))
                continue
            st = ruta.stat()
            salida.append(Trozo(ruta=pz.archivo, bytes=st.st_size, enlaces=st.st_nlink))
        return salida

    trozos = await asyncio.to_thread(pesar)
    ocupan = [t for t in trozos if not t.enlazado]
    en_base = (e.bytes or 0) + sum(a.bytes or 0 for a in await _anexos(sesion, e))
    return {
        "bytes": sum(t.bytes for t in ocupan), "peso": peso(sum(t.bytes for t in ocupan)),
        "archivos": len(ocupan), "enlazados": sum(1 for t in trozos if t.enlazado),
        "por_rol": {rol: {"archivos": n, "bytes": b, "peso": peso(b)} for rol, n, b in _por_rol(piezas, trozos)},
        "desfase": sum(t.bytes for t in ocupan) - en_base,
    }


async def _anexos(sesion, e) -> list:
    from sqlalchemy import select

    from punku.modelos import EntradaArchivo

    return list((await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id))).scalars())


def _por_rol(piezas: list, trozos: list[Trozo]) -> list[tuple[str, int, int]]:
    """El peso por rol de las piezas de un recibido, con el rol que ya les puso `archivo.piezas_de` (pura)."""
    cuenta: dict[str, list[int]] = {}
    por_ruta = {t.ruta: t for t in trozos}
    for pz in piezas:
        t = por_ruta.get(pz.archivo)
        if t is None or t.enlazado:
            continue
        acumulado = cuenta.setdefault(pz.rol, [0, 0])
        acumulado[0] += 1
        acumulado[1] += t.bytes
    return [(rol, n, b) for rol, (n, b) in sorted(cuenta.items(), key=lambda kv: -kv[1][1])]


async def resumen(sesion, limite: int = 25) -> dict:
    """Lo que ocupa todo lo recibido: el total, el desglose, los envíos más pesados y qué conviene comprimir.

    Un solo recorrido de `recibidos/` y una consulta por las páginas. Solo lee."""
    import asyncio

    raiz = arch.raiz()
    base = raiz / CARPETA_RECIBIDOS
    if not base.is_dir():
        return {"raiz": str(raiz), "medido_en": datetime.now().astimezone().isoformat(), **agregar([], limite)}
    trozos = await asyncio.to_thread(_en_disco, base, raiz)
    paginas = await _paginas_por_ruta(sesion)
    for t in trozos:
        t.paginas = paginas.get(t.ruta)
    return {"raiz": str(raiz), "medido_en": datetime.now().astimezone().isoformat(), **agregar(trozos, limite)}
