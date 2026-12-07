"""API de las ETIQUETAS de lo recibido (2026-11-10; punku/etiquetas.py). Se incluye ANTES que el router de recibidos: su
ruta fija (`/etiquetas`) no debe caer en `/{eid}`.

    GET    /api/entradas/etiquetas              el catálogo (activas; ?todas=1 también las retiradas)
    POST   /api/entradas/etiquetas              una etiqueta nueva {nombre, grupo, color}
    PUT    /api/entradas/etiquetas/{id}         la cambia · DELETE la retira (deja de mostrarse; los recibidos la conservan)
    PUT    /api/entradas/{eid}/etiquetas        las de un recibido {etiquetas: [ids], apagadas: [claves auto]}
    POST   /api/entradas/etiquetas/por-regla    las que la regla pone al registrar, a lo YA recibido sin etiquetas
                                                (simula; ?aplicar=1 las pone)

Toda cuenta del equipo las pone y amplía el catálogo; la de invitado solo las ve.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario, usuario_actual

from punku import etiquetas as svc
from punku import eventos as punku_eventos
from punku.db import obtener_sesion_punku
from punku.modelos import Entrada, EtiquetaRecibido

router = APIRouter(prefix="/api/entradas", tags=["mesa de partes"])


def _equipo(u: Usuario) -> None:
    if u.rol == "invitado":
        raise HTTPException(403, "La cuenta de invitado solo puede consultar.")


class NuevaEtiqueta(BaseModel):
    nombre: str = Field(min_length=1, max_length=40)
    grupo: str = Field("", max_length=40)
    color: str = Field("#5F6368", max_length=9)
    activa: bool = True


@router.get("/etiquetas")
async def catalogo(todas: bool = False, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    return {"etiquetas": await svc.catalogo(sesion, todas)}


@router.post("/etiquetas", status_code=201)
async def crear(datos: NuevaEtiqueta, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    nombre = " ".join(datos.nombre.split())
    if (await sesion.execute(select(EtiquetaRecibido).where(func.lower(EtiquetaRecibido.nombre) == nombre.lower()))).scalar():
        raise HTTPException(409, f"Ya hay una etiqueta «{nombre}».")
    orden = (await sesion.execute(select(func.coalesce(func.max(EtiquetaRecibido.orden), 0)))).scalar_one() + 1
    e = EtiquetaRecibido(nombre=nombre, grupo=" ".join(datos.grupo.split()), color=svc.color_valido(datos.color), orden=orden, activa=True)
    sesion.add(e)
    punku_eventos.bitacora(sesion, usuario.id, "etiquetas", f"Etiqueta nueva de recibidos: {nombre}")
    await sesion.commit()
    return svc.ficha(e)


@router.put("/etiquetas/{tid}")
async def cambiar(tid: int, datos: NuevaEtiqueta, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    e = await sesion.get(EtiquetaRecibido, tid)
    if e is None:
        raise HTTPException(404, "La etiqueta no existe.")
    e.nombre, e.grupo, e.color, e.activa = " ".join(datos.nombre.split()), " ".join(datos.grupo.split()), svc.color_valido(datos.color), datos.activa
    await sesion.commit()
    return svc.ficha(e)


@router.delete("/etiquetas/{tid}")
async def retirar(tid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    _equipo(usuario)
    e = await sesion.get(EtiquetaRecibido, tid)
    if e is None:
        raise HTTPException(404, "La etiqueta no existe.")
    e.activa = False
    punku_eventos.bitacora(sesion, usuario.id, "etiquetas", f"Etiqueta retirada de recibidos: {e.nombre}")
    await sesion.commit()
    return {"ok": True}


class EtiquetasDe(BaseModel):
    etiquetas: list[int] = Field(default_factory=list, max_length=40)
    apagadas: list[str] | None = Field(None, max_length=40)


@router.put("/{eid}/etiquetas")
async def poner(eid: int, datos: EtiquetasDe, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Las etiquetas de un recibido: los ids del catálogo (las retiradas que ya tenía se conservan) y, si viaja, las
    automáticas apagadas."""
    _equipo(usuario)
    e = await sesion.get(Entrada, eid)
    if e is None:
        raise HTTPException(404, "El recibido no existe.")
    todas = await svc.catalogo(sesion, todas=True)
    activas = [t["id"] for t in todas if t["activa"]]
    retiradas = [i for i in (e.etiquetas or []) if i in {t["id"] for t in todas if not t["activa"]}]
    e.etiquetas = svc.limpiar(datos.etiquetas, activas) + retiradas
    if datos.apagadas is not None:
        e.etiquetas_apagadas = sorted({a for a in datos.apagadas if a.startswith("auto:")})[:40]
    nombres = {t["id"]: t["nombre"] for t in todas}
    punku_eventos.bitacora(sesion, usuario.id, "etiquetas", f"Recibido {e.id}: {', '.join(nombres[i] for i in e.etiquetas if i in nombres) or 'sin etiquetas'}")
    # Poner a mano la etiqueta de una agenda lo hace entrar a ella (2026-11-18, punku/api_agendas.py).
    from punku import api_agendas

    await api_agendas.al_registrar(sesion, e, usuario.id)
    await sesion.commit()
    return {"ok": True, "etiquetas": e.etiquetas, "apagadas": e.etiquetas_apagadas,
            "etiquetas_auto": (await svc.automaticas_de(sesion, [e])).get(e.id, [])}


@router.post("/etiquetas/por-regla")
async def por_regla(aplicar: bool = False, usuario: Usuario = Depends(usuario_actual),
                    sesion: AsyncSession = Depends(obtener_sesion_punku)) -> dict:
    """Las preparadas que la regla pone sola al registrar (2026-11-10, `etiquetas.poner_por_regla`), para lo YA recibido
    que aún no tiene ninguna etiqueta (lo que una persona etiquetó, o le quitó, no se toca). Sin `aplicar`, la lista de lo
    que pondría; con `aplicar`, las pone y lo anota en la bitácora."""
    _equipo(usuario)
    filas = (await sesion.execute(select(Entrada).where(func.jsonb_array_length(Entrada.etiquetas) == 0,
                                                        Entrada.unida_a.is_(None)).order_by(Entrada.id))).scalars().all()
    items = []
    for e in filas:
        puestas = await svc.poner_por_regla(sesion, e, simular=not aplicar)
        if puestas:
            registro = f"REC-{e.registro_anio}-{e.registro_numero:05d}" if e.registro_numero else f"recibido {e.id}"
            items.append({"id": e.id, "registro": registro, "asunto": (e.asunto or e.documento or "")[:120], "etiquetas": puestas})
    if aplicar and items:
        punku_eventos.bitacora(sesion, usuario.id, "etiquetas", f"Etiquetas por regla a lo ya recibido: {len(items)} recibido(s)")
        await sesion.commit()
    return {"total": len(items), "items": items, "aplicado": bool(aplicar)}
