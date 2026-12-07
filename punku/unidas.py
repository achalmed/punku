"""punku/unidas.py — el Directorio unió fichas repetidas («directorio.unidas», 2026-11-12; qillqa
backend/app/servicios/unidas.py): lo de la Mesa de Partes que apunta a una ficha unida pasa a la que quedó.

- Personas: el remitente de cada recibido (`entradas.remitente_persona_id`). El remitente escrito no cambia.
- Instituciones: los recibidos y los casos, con `contrato.institucion_unida` (la que el Directorio también llama en el
  acto para mostrar lo que movió; esta entrega es la durable: si aquella falló, el repartidor la reintenta).

Idempotente: una segunda entrega no cambia nada.
"""
from __future__ import annotations

from sqlalchemy import update


def leer(datos) -> dict | None:
    """{clase, viejos, nuevo} de «directorio.unidas», o None si no trae qué hacer."""
    d = datos or {}
    try:
        nuevo = int(d.get("nuevo") or 0)
        viejos = [int(v) for v in d.get("viejos") or () if v and int(v) != nuevo]
    except (TypeError, ValueError):
        return None
    if d.get("clase") not in ("persona", "institucion") or not nuevo or not viejos:
        return None
    return {"clase": d["clase"], "viejos": viejos, "nuevo": nuevo}


def sentencia_remitente(d: dict):
    from punku.modelos import Entrada

    return update(Entrada).where(Entrada.remitente_persona_id.in_(d["viejos"])).values(remitente_persona_id=d["nuevo"])


async def al_unidas(evento) -> None:
    d = leer(evento.datos)
    if d is None:
        return
    if d["clase"] == "institucion":
        from punku.contrato import institucion_unida

        await institucion_unida(d["viejos"], d["nuevo"], simular=False)
        return
    from punku.db import SesionPunku

    async with SesionPunku() as sesion:
        await sesion.execute(sentencia_remitente(d))
        await sesion.commit()
