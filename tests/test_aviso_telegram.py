"""QUITAR DEL GRUPO DE TELEGRAM LA COPIA DE UN AVISO, DESDE LA FICHA (2026-12-07).

El 2026-12-07, al querer borrar UN aviso del bot desde Telegram Desktop, se marcó «Delete all from Qillqa» y la casilla de
moderación borró TODOS los mensajes del bot. Desde entonces se gobierna desde la ficha: `punku/aviso.py`
(`gobierno_telegram`, `quitar_de_telegram`) y el endpoint `POST /api/entradas/{id}/aviso/quitar`. Sin base de datos: el
anfitrión y la sesión son de mentira.
"""
from __future__ import annotations

import asyncio
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

import tiqsi.modulo  # noqa: E402

from punku import api_entradas  # noqa: E402
from punku import aviso  # noqa: E402

AVISOS = [{"id": 901, "tema": "Recibidos · Nacional", "creado_en": "2026-12-07T09:00:00", "resumen": "NUEVO DOCUMENTO RECIBIDO"}]


class Redaccion:
    """El anfitrión que sabe quitar la copia: lo que le piden queda anotado en `pedidos`."""
    def __init__(self, puede=True, quitado=True, motivo=""):
        self.estado, self.resultado, self.pedidos = {"puede": puede, "motivo": motivo}, {"quitado": quitado, "motivo": motivo}, []

    def telegram_gobernable(self):
        return self.estado

    async def avisos_de_recibido(self, entidad):
        self.pedidos.append(("avisos", entidad))
        return AVISOS

    async def quitar_de_telegram(self, mensaje_id):
        self.pedidos.append(("quitar", mensaje_id))
        return self.resultado


class Vieja:
    """El anfitrión de antes del 2026-12-07: publica avisos, pero no sabe quitar su copia."""
    async def avisos_de_recibido(self, entidad):
        return AVISOS


def _anfitrion(monkeypatch, redaccion):
    monkeypatch.setattr(tiqsi.modulo, "opcional", lambda nombre: redaccion if nombre == "redaccion.v1" else None)


def test_la_ficha_sabe_si_puede_quitar_la_copia(monkeypatch):
    _anfitrion(monkeypatch, Redaccion())
    assert asyncio.run(aviso.gobierno_telegram()) == {"puede": True, "motivo": ""}
    # El chat apagado o de antes: la acción se ofrece APAGADA con su motivo, nunca un error.
    _anfitrion(monkeypatch, Redaccion(puede=False, motivo="El puente con Telegram está apagado."))
    assert asyncio.run(aviso.gobierno_telegram()) == {"puede": False, "motivo": "El puente con Telegram está apagado."}
    for sin in (None, Vieja()):
        _anfitrion(monkeypatch, sin)
        r = asyncio.run(aviso.gobierno_telegram())
        assert r["puede"] is False and "no se puede tocar" in r["motivo"]


def test_solo_se_quita_un_aviso_de_ESE_recibido(monkeypatch):
    """Sin la comprobación, cualquier id sacaría del grupo la copia de un aviso ajeno (otro recibido, la Agenda…)."""
    redaccion = Redaccion()
    _anfitrion(monkeypatch, redaccion)
    assert asyncio.run(aviso.quitar_de_telegram(7, 901)) == {"quitado": True, "motivo": ""}
    assert redaccion.pedidos == [("avisos", "entrada:7"), ("quitar", 901)]
    redaccion.pedidos.clear()
    with pytest.raises(ValueError):
        asyncio.run(aviso.quitar_de_telegram(7, 555))
    assert ("quitar", 555) not in redaccion.pedidos      # al chat no se le pidió nada


def test_lo_que_el_chat_no_pudo_se_dice_sin_error(monkeypatch):
    _anfitrion(monkeypatch, Redaccion(quitado=False, motivo="La copia ya no está en el grupo."))
    assert asyncio.run(aviso.quitar_de_telegram(7, 901)) == {"quitado": False, "motivo": "La copia ya no está en el grupo."}
    _anfitrion(monkeypatch, Vieja())
    r = asyncio.run(aviso.quitar_de_telegram(7, 901))
    assert r["quitado"] is False and "no se puede tocar" in r["motivo"]


class Sesion:
    """Una sesión de mentira: trae el recibido, guarda lo que se le añade y cuenta los commits."""
    def __init__(self, entrada):
        self.entrada, self.anadido, self.commits = entrada, [], 0

    async def get(self, _modelo, eid):
        return self.entrada if eid == self.entrada.id else None

    def add(self, fila):
        self.anadido.append(fila)

    async def commit(self):
        self.commits += 1


def _entrada():
    return SimpleNamespace(id=7, ficha_extra={"naturaleza": "pedido"}, estado="abierta")


def test_el_endpoint_quita_la_copia_y_no_toca_el_recibido(monkeypatch):
    """Lo único que cambia es el grupo: el recibido queda igual y en la bitácora consta quién quitó la copia."""
    redaccion = Redaccion()
    _anfitrion(monkeypatch, redaccion)
    sesion, usuario = Sesion(_entrada()), SimpleNamespace(id=3, rol="asesor")
    antes = dict(sesion.entrada.ficha_extra)
    r = asyncio.run(api_entradas.quitar_aviso_de_telegram(7, api_entradas.QuitarDeTelegram(mensaje_id=901), usuario, sesion))
    assert r == {"quitado": True, "motivo": ""}
    assert sesion.entrada.ficha_extra == antes and sesion.entrada.estado == "abierta"
    assert len(sesion.anadido) == 1 and "se quitó de Telegram" in sesion.anadido[0].datos["detalle"]
    assert sesion.anadido[0].datos["usuario_id"] == 3 and sesion.commits == 1


def test_el_endpoint_rechaza_un_aviso_ajeno_y_al_invitado(monkeypatch):
    from fastapi import HTTPException

    _anfitrion(monkeypatch, Redaccion())
    sesion = Sesion(_entrada())
    with pytest.raises(HTTPException) as ajeno:
        asyncio.run(api_entradas.quitar_aviso_de_telegram(7, api_entradas.QuitarDeTelegram(mensaje_id=555),
                                                          SimpleNamespace(id=3, rol="asesor"), sesion))
    assert ajeno.value.status_code == 422 and "no es de este documento" in ajeno.value.detail
    with pytest.raises(HTTPException) as invitado:
        asyncio.run(api_entradas.quitar_aviso_de_telegram(7, api_entradas.QuitarDeTelegram(mensaje_id=901),
                                                          SimpleNamespace(id=9, rol="invitado"), sesion))
    assert invitado.value.status_code == 403
    assert sesion.anadido == [] and sesion.commits == 0


def test_lo_que_el_chat_no_pudo_no_va_a_la_bitacora(monkeypatch):
    _anfitrion(monkeypatch, Redaccion(quitado=False, motivo="El puente con Telegram está apagado."))
    sesion = Sesion(_entrada())
    r = asyncio.run(api_entradas.quitar_aviso_de_telegram(7, api_entradas.QuitarDeTelegram(mensaje_id=901),
                                                          SimpleNamespace(id=3, rol="asesor"), sesion))
    assert r["quitado"] is False and sesion.anadido == [] and sesion.commits == 0
