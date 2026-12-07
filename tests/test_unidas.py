"""tests/test_unidas.py — el Directorio unió fichas repetidas («directorio.unidas», 2026-11-12): el remitente de un
recibido pasa a la persona que quedó; las instituciones van por `institucion_unida`. Sin base."""
import asyncio
from types import SimpleNamespace

from sqlalchemy.dialects import postgresql

from punku import manifiesto, unidas


def _sql(s) -> str:
    return str(s.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def test_leer_limpia_y_descarta_lo_que_no_sirve():
    assert unidas.leer({"clase": "persona", "viejos": [5, 3], "nuevo": 3}) == {"clase": "persona", "viejos": [5], "nuevo": 3}
    assert unidas.leer({"clase": "persona", "viejos": [3], "nuevo": 3}) is None
    assert unidas.leer({"clase": "inst", "viejos": [1], "nuevo": 2}) is None


def test_el_remitente_pasa_a_la_persona_que_queda():
    sql = _sql(unidas.sentencia_remitente({"clase": "persona", "viejos": [5, 7], "nuevo": 3}))
    assert sql.startswith("UPDATE entradas SET remitente_persona_id=3")
    assert sql.endswith("WHERE entradas.remitente_persona_id IN (5, 7)")


class _Sesion:
    def __init__(self, anotado):
        self.anotado = anotado

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def execute(self, s):
        self.anotado.append(_sql(s))

    async def commit(self):
        self.anotado.append("COMMIT")


def test_personas_por_su_sentencia_e_instituciones_por_institucion_unida(monkeypatch):
    import punku.contrato as contrato
    import punku.db as db

    anotado: list = []
    monkeypatch.setattr(db, "SesionPunku", lambda: _Sesion(anotado))

    async def unida(desde, hacia, simular=True):
        anotado.append(("institucion_unida", list(desde), hacia, simular))
        return {"entradas": [], "casos": []}

    monkeypatch.setattr(contrato, "institucion_unida", unida)
    asyncio.run(unidas.al_unidas(SimpleNamespace(datos={"clase": "persona", "viejos": [9], "nuevo": 4})))
    assert "remitente_persona_id IN (9)" in anotado[0] and anotado[1] == "COMMIT"
    anotado.clear()
    asyncio.run(unidas.al_unidas(SimpleNamespace(datos={"clase": "institucion", "viejos": [8], "nuevo": 2})))
    assert anotado == [("institucion_unida", [8], 2, False)]


def test_el_manifiesto_lo_oye():
    assert unidas.al_unidas in manifiesto.MANIFIESTO.eventos["directorio.unidas"]
