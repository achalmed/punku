"""¿El aviso de cada recibido sigue en el grupo de Telegram? (2026-12-07; `puertos.copias_telegram`).

El 2026-12-07 una secretaria marcó en Telegram Desktop la casilla que borra TODOS los mensajes del bot y nadie supo de
qué recibidos se había ido el aviso. La bandeja lo pide al chat una sola vez por página; aquí se comprueba eso (UNA
lectura con todas las entidades) y, sobre todo, que «no se sabe» (`None`) nunca se confunda con «ninguno salió» (`{}`):
de eso depende que la fila no pinte un hueco raro cuando el chat está apagado.
"""
import asyncio

from punku import puertos


def correr(co):
    """Las pruebas de Punku no traen plugin de asyncio: cada lectura se corre a mano."""
    return asyncio.run(co)


class _Chat:
    """«conversaciones.v1» de mentira: anota cada lectura para contarlas."""

    def __init__(self, filas):
        self.filas, self.pedidos = filas, []

    async def copias_telegram(self, entidades):
        self.pedidos.append(list(entidades))
        return self.filas


class _ChatViejo:
    """El chat está, pero su versión todavía no ofrece la operación (lo que hace `_Superficie` de Rimay)."""

    def __getattr__(self, nombre):
        raise AttributeError(f"«{nombre}» no es parte de «conversaciones.v1»")


class _ChatRoto:
    async def copias_telegram(self, entidades):
        raise RuntimeError("la base del chat no responde")


def _poner(monkeypatch, chat):
    monkeypatch.setattr(puertos, "opcional", lambda nombre: chat if nombre == "conversaciones.v1" else None)


def copia(**cambios):
    fila = {"entidad": "entrada:12", "mensaje_id": 4001, "canal_id": 3, "tema": "Mesa de Partes",
            "copia_id": 880, "enviado_en": "2026-12-05T10:00:00-05:00", "quitado_en": None}
    fila.update(cambios)
    return fila


def test_sin_el_chat_no_se_sabe_y_la_fila_no_pinta_nada(monkeypatch):
    monkeypatch.setattr(puertos, "opcional", lambda nombre: None)
    assert correr(puertos.copias_telegram(["entrada:12"])) is None


def test_un_chat_sin_esa_operacion_tampoco_sabe(monkeypatch):
    _poner(monkeypatch, _ChatViejo())
    assert correr(puertos.copias_telegram(["entrada:12"])) is None


def test_si_el_chat_falla_la_bandeja_se_abre_igual(monkeypatch):
    _poner(monkeypatch, _ChatRoto())
    assert correr(puertos.copias_telegram(["entrada:12"])) is None


def test_una_sola_lectura_para_toda_la_pagina(monkeypatch):
    chat = _Chat([copia(), copia(entidad="entrada:14", tema="Agenda", mensaje_id=4002, copia_id=881)])
    _poner(monkeypatch, chat)
    salida = correr(puertos.copias_telegram([f"entrada:{i}" for i in (12, 13, 14)]))
    assert chat.pedidos == [["entrada:12", "entrada:13", "entrada:14"]]   # nunca una por fila
    assert [len(salida[c]) for c in ("entrada:12", "entrada:13", "entrada:14")] == [1, 0, 1]
    # El que no tiene copias viaja con su lista VACÍA: la fila dirá «sin copia», que no es lo mismo que «no se sabe».
    assert salida["entrada:13"] == []


def test_lo_que_no_se_pidio_no_entra(monkeypatch):
    chat = _Chat([copia(), copia(entidad="doc:95"), copia(entidad="")])
    _poner(monkeypatch, chat)
    salida = correr(puertos.copias_telegram(["entrada:12"]))
    assert list(salida) == ["entrada:12"]
    assert len(salida["entrada:12"]) == 1


def test_una_pagina_vacia_no_molesta_al_chat(monkeypatch):
    chat = _Chat([])
    _poner(monkeypatch, chat)
    assert correr(puertos.copias_telegram([])) == {}
    assert correr(puertos.copias_telegram(None)) == {}
    assert chat.pedidos == []


def test_la_copia_quitada_llega_con_su_fecha(monkeypatch):
    _poner(monkeypatch, _Chat([copia(quitado_en="2026-12-07T09:30:00-05:00")]))
    salida = correr(puertos.copias_telegram(["entrada:12"]))
    assert salida["entrada:12"][0]["quitado_en"] == "2026-12-07T09:30:00-05:00"
    assert salida["entrada:12"][0]["tema"] == "Mesa de Partes"
