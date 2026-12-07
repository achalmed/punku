"""EL ARCHIVO DE DESCARGAS, A LA PAPELERA TRAS REGISTRAR (2026-11-14, Edison; Qillqa docs/plataforma/propuesta-registro-recibidos.md §5).

El navegador no puede borrar ni mover archivos de la computadora. En la laptop donde corre Qillqa, el servidor sí: busca en
`DESCARGAS_DIR` (de core/env.sh; la carpeta de descargas del escritorio) el archivo cuya huella SHA-256 es la del que se
registró y lo manda a la papelera con `gio trash`. NUNCA lo borra: se recupera de la papelera.

Lo que se mira: solo esa carpeta (sin subcarpetas), solo archivos regulares (no sigue enlaces), primero los que se llaman
como el archivo subido (y sus copias «(1)»), después los del mismo tamaño; nada de más de `MAX_BYTES`. Se apaga con
`DESCARGAS_A_PAPELERA=false` en el .env (y, por navegador, con el interruptor de la ventana de registro).
"""
from __future__ import annotations

import hashlib
import logging
import re
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger("qillqa.entradas")

MAX_BYTES = 200 * 1024 * 1024
_RE_COPIA = re.compile(r"\s*\(\d+\)$")


def carpeta() -> Path | None:
    """La carpeta de descargas configurada, si existe y la función está encendida; None si no."""
    from punku.config import config

    if not config.descargas_a_papelera or not config.descargas_dir:
        return None
    c = Path(config.descargas_dir).expanduser()
    return c if c.is_dir() else None


def disponible() -> bool:
    return carpeta() is not None and shutil.which("gio") is not None


def _sha(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as fh:
        for trozo in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(trozo)
    return h.hexdigest()


def _base(nombre: str) -> str:
    """«Oficio 213 (1).pdf» → «oficio 213»: el nombre sin la copia del navegador ni la extensión, en minúsculas (pura)."""
    p = Path(nombre or "")
    return _RE_COPIA.sub("", p.stem).strip().lower()


def buscar(sha: str, nombre: str = "", tamano: int | None = None, en: Path | None = None) -> Path | None:
    """El archivo de la carpeta cuya huella es `sha`, o None. Hashea primero los del mismo nombre y luego los del mismo
    tamaño: nunca toda la carpeta a ciegas."""
    c = en if en is not None else carpeta()
    if c is None or not re.fullmatch(r"[0-9a-f]{64}", sha or ""):
        return None
    base = _base(nombre)
    candidatos: list[Path] = []
    for p in c.iterdir():
        try:
            if p.is_symlink() or not p.is_file():
                continue
            t = p.stat().st_size
        except OSError:
            continue
        if t > MAX_BYTES:
            continue
        if base and _base(p.name) == base:
            candidatos.insert(0, p)
        elif tamano is not None and t == tamano:
            candidatos.append(p)
    for p in candidatos:
        try:
            if _sha(p) == sha:
                return p
        except OSError:
            continue
    return None


def a_la_papelera(ruta: Path) -> bool:
    """`gio trash` (la papelera del escritorio, recuperable); False si no se pudo. Nunca borra."""
    try:
        r = subprocess.run(["gio", "trash", "--", str(ruta)], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        log.warning("No se pudo mandar a la papelera %s", ruta, exc_info=True)
        return False
    if r.returncode != 0:
        log.warning("gio trash %s: %s", ruta, r.stderr.strip())
    return r.returncode == 0


def limpiar(archivos: list[dict]) -> list[dict]:
    """Para cada {sha, nombre, tamano} registrado: lo busca en Descargas y lo manda a la papelera. → [{nombre, resultado}]
    con resultado «papelera», «no_esta» o «error»; [] si la función está apagada."""
    c = carpeta()
    if c is None or shutil.which("gio") is None:
        return []
    salida = []
    for a in archivos:
        hallado = buscar(str(a.get("sha") or ""), str(a.get("nombre") or ""), a.get("tamano"), c)
        if hallado is None:
            salida.append({"nombre": str(a.get("nombre") or ""), "resultado": "no_esta"})
            continue
        salida.append({"nombre": hallado.name, "resultado": "papelera" if a_la_papelera(hallado) else "error"})
    return salida


def tamano_en_espera(token: str) -> int | None:
    """El tamaño del archivo tal como llegó (el original si no era PDF), mientras espera; None si ya no está."""
    from punku import entradas as svc

    original = svc.extras_por_confirmar(token)[0]
    ruta = original or svc.ruta_por_confirmar(token)
    try:
        return ruta.stat().st_size if ruta is not None else None
    except OSError:
        return None
