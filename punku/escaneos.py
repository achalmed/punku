"""LOS ESCANEOS POR REVISAR (2026-12-21; docs/plataforma/propuesta-app-android.md §2.5 de Qillqa): lo que la app del teléfono
escanea en papel espera aquí a que su dueño lo registre.

El PDF llega sin sesión de la web (un token que solo sabe dejar escaneos) y quizá horas después, cuando volvió la señal:
por eso no va a `.por-confirmar/`, que se limpia a las 24 h y no dice de quién es cada archivo. Al abrirlo, el PDF entra al
análisis de siempre (`api_entradas._analizar_lote`) como si se hubiera subido en ese momento: ficha, duplicados, OCR al
registrar. Nada de eso se repite aquí.
"""
from __future__ import annotations

import asyncio
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.pdf import contar_paginas

from punku import entradas as svc
from punku.config import CARPETA_RECIBIDOS, raiz
from punku.modelos import Entrada, EntradaArchivo, EscaneoPorRevisar

CARPETA = ".escaneos"
DIAS = 30          # lo que espera un escaneo que nadie registra
MAX_ESPERANDO = 50   # por cuenta: un token del teléfono no puede llenar el disco


class Lleno(Exception):
    """La cuenta ya tiene demasiados escaneos esperando."""


class NoEsPdf(Exception):
    """Lo que llegó no es un PDF."""


def ruta_de(e: EscaneoPorRevisar) -> Path:
    return raiz() / e.archivo


def ficha(e: EscaneoPorRevisar) -> dict:
    return {"id": e.id, "nombre": e.nombre, "bytes": e.bytes, "paginas": e.paginas,
            "creado_en": e.creado_en.isoformat() if e.creado_en else None}


async def _ya_registrado(sesion: AsyncSession, sha: str) -> bool:
    if (await sesion.execute(select(Entrada.id).where(Entrada.sha256 == sha).limit(1))).first():
        return True
    return bool((await sesion.execute(select(EntradaArchivo.id).where(EntradaArchivo.sha256 == sha).limit(1))).first())


async def _quitar(sesion: AsyncSession, filas: list[EscaneoPorRevisar]) -> None:
    """Las filas fuera y, tras el commit, sus archivos: si algo falla en medio queda un archivo suelto, no una ficha rota."""
    if not filas:
        return
    rutas = [ruta_de(f) for f in filas]
    await sesion.execute(delete(EscaneoPorRevisar).where(EscaneoPorRevisar.id.in_([f.id for f in filas])))
    await sesion.commit()
    for r in rutas:
        r.unlink(missing_ok=True)


async def quitar_viejos(sesion: AsyncSession) -> None:
    limite = datetime.now(timezone.utc) - timedelta(days=DIAS)
    await _quitar(sesion, list((await sesion.execute(
        select(EscaneoPorRevisar).where(EscaneoPorRevisar.creado_en < limite))).scalars()))


async def recibir(sesion: AsyncSession, usuario_id: int, ruta: Path, nombre: str) -> dict:
    """Guarda el PDF de `ruta` para `usuario_id`: {id, estado}. `estado` es «nuevo», «repetido» (el mismo envío otra vez) o
    «registrado» (ya es un recibido: el teléfono puede olvidarlo; `id` es 0)."""
    with ruta.open("rb") as fh:
        if not svc.es_pdf(fh.read(8)):
            raise NoEsPdf
    await quitar_viejos(sesion)
    sha = await asyncio.to_thread(svc.huella, ruta)
    suyo = select(EscaneoPorRevisar).where(EscaneoPorRevisar.usuario_id == usuario_id, EscaneoPorRevisar.sha256 == sha)
    if (previo := (await sesion.execute(suyo)).scalar_one_or_none()) is not None:
        return {"id": previo.id, "estado": "repetido"}
    if await _ya_registrado(sesion, sha):
        return {"id": 0, "estado": "registrado"}
    esperando = (await sesion.execute(select(func.count()).select_from(EscaneoPorRevisar)
                                      .where(EscaneoPorRevisar.usuario_id == usuario_id))).scalar() or 0
    if esperando >= MAX_ESPERANDO:
        raise Lleno
    relativa = f"{CARPETA_RECIBIDOS}/{CARPETA}/{usuario_id}-{sha}.pdf"
    destino = raiz() / relativa
    destino.parent.mkdir(parents=True, exist_ok=True)
    await asyncio.to_thread(shutil.copyfile, ruta, destino)
    paginas = await asyncio.to_thread(contar_paginas, destino)
    # Dos envíos del mismo escaneo a la vez (la app reintenta mientras el primero termina): gana uno, los dos lo nombran.
    nuevo = (await sesion.execute(
        insert(EscaneoPorRevisar).values(usuario_id=usuario_id, sha256=sha, nombre=f"{Path(nombre).stem[:290]}.pdf", archivo=relativa,
                                         bytes=destino.stat().st_size, paginas=paginas)
        .on_conflict_do_nothing(constraint="escaneos_por_revisar_unico").returning(EscaneoPorRevisar.id))).scalar()
    await sesion.commit()
    if nuevo is None:
        return {"id": (await sesion.execute(suyo)).scalar_one().id, "estado": "repetido"}
    return {"id": nuevo, "estado": "nuevo"}


async def de(sesion: AsyncSession, usuario_id: int) -> list[EscaneoPorRevisar]:
    """Los que esperan a `usuario_id`, el más nuevo primero."""
    await quitar_viejos(sesion)
    return list((await sesion.execute(select(EscaneoPorRevisar).where(EscaneoPorRevisar.usuario_id == usuario_id)
                                      .order_by(EscaneoPorRevisar.id.desc()))).scalars())


async def uno(sesion: AsyncSession, usuario_id: int, escaneo_id: int) -> EscaneoPorRevisar | None:
    """El escaneo si es de `usuario_id`; el de otra persona, como si no existiera."""
    e = await sesion.get(EscaneoPorRevisar, escaneo_id)
    return e if e is not None and e.usuario_id == usuario_id else None


async def descartar(sesion: AsyncSession, e: EscaneoPorRevisar) -> None:
    await _quitar(sesion, [e])


async def registrados(sesion: AsyncSession, huellas: list[str]) -> None:
    """Lo que acaba de registrarse deja de esperar, sea de quien sea: el documento ya está en la Mesa de Partes."""
    if huellas:
        await _quitar(sesion, list((await sesion.execute(
            select(EscaneoPorRevisar).where(EscaneoPorRevisar.sha256.in_(huellas)))).scalars()))
