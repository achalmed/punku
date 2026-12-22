"""API de los ESCANEOS POR REVISAR (2026-12-21; punku/escaneos.py). Se incluye ANTES que el router de recibidos: sus rutas
fijas no deben caer en `/{eid}`.

    POST   /api/entradas/escaneos/subir           deja un PDF por revisar (la app del teléfono; la ÚNICA ruta de su token)
    GET    /api/entradas/escaneos                 los míos
    POST   /api/entradas/escaneos/{id}/analizar   lo lee como cualquier archivo subido (la respuesta de `/analizar`)
    DELETE /api/entradas/escaneos/{id}            lo descarta

Cada quien ve solo los suyos (el de otra persona responde 404); la cuenta de invitado no escanea ni registra.
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario, usuario_actual

from punku import escaneos as svc
from punku.api_entradas import _analizar_lote, _carpeta_de_trabajo, _puede_escribir, _recibir
from punku.db import obtener_sesion_punku

log = logging.getLogger("qillqa.entradas")
router = APIRouter(prefix="/api/entradas/escaneos", tags=["mesa de partes"])


async def _mio(sesion: AsyncSession, usuario: Usuario, escaneo_id: int):
    _puede_escribir(usuario)
    e = await svc.uno(sesion, usuario.id, escaneo_id)
    if e is None:
        raise HTTPException(404, "Ese escaneo ya no espera: se registró, se descartó o es de otra cuenta.")
    return e


@router.post("/subir", status_code=201)
async def subir(
    archivo: UploadFile = File(...),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_punku),
) -> dict:
    """Deja un PDF por revisar: {id, estado}. Repetir el mismo envío devuelve el mismo escaneo."""
    _puede_escribir(usuario)
    nombre = Path(archivo.filename or "Escaneo.pdf").name
    if not nombre.lower().endswith(".pdf"):
        raise HTTPException(422, "Solo se reciben escaneos en PDF.")
    tmp = _carpeta_de_trabajo()
    try:
        ruta, motivo = await _recibir(archivo, tmp)
        if ruta is None:
            raise HTTPException(413, motivo)
        return await svc.recibir(sesion, usuario.id, ruta, nombre)
    except svc.NoEsPdf:
        raise HTTPException(422, "El archivo no es un PDF válido.") from None
    except svc.Lleno:
        raise HTTPException(409, f"Ya hay {svc.MAX_ESPERANDO} escaneos por revisar: registre o descarte alguno.") from None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@router.get("")
async def listar(usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> list[dict]:
    if usuario.rol == "invitado":
        return []
    return [svc.ficha(e) for e in await svc.de(sesion, usuario.id)]


@router.post("/{escaneo_id}/analizar")
async def analizar(escaneo_id: int, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_punku)) -> list[dict]:
    """La ficha del escaneo, por el mismo camino de un archivo subido. El escaneo sigue por revisar hasta registrarlo."""
    e = await _mio(sesion, usuario, escaneo_id)
    ruta = svc.ruta_de(e)
    if not ruta.is_file():
        raise HTTPException(404, "El PDF de ese escaneo ya no está: vuelva a escanearlo.")
    with ruta.open("rb") as fh:
        return await _analizar_lote(sesion, [UploadFile(fh, filename=e.nombre)])


@router.delete("/{escaneo_id}")
async def descartar(escaneo_id: int, usuario: Usuario = Depends(usuario_actual),
                    sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    await svc.descartar(sesion, await _mio(sesion, usuario, escaneo_id))
    return {"id": escaneo_id}
