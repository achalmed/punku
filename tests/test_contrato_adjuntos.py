"""«recibidos.v1».adjuntos (2026-11-09): los archivos de un recibido para su aviso en Telegram."""
import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace as N

from punku import contrato


def test_adjuntos_el_original_primero_y_sin_repetir(tmp_path, monkeypatch):
    for n in ("p.pdf", "a1.pdf", "a1.xlsx", "a2.pdf"):
        (tmp_path / n).write_bytes(b"x")
    entrada = N(id=3, archivo="p.pdf", original="")
    anexos = [N(original="a1.xlsx", archivo="a1.pdf", nombre="Cuadro.pdf"), N(original="", archivo="a2.pdf", nombre="Informe técnico.pdf"),
              N(original="", archivo="falta.pdf", nombre="x.pdf")]

    class Sesion:
        async def get(self, _m, _id):
            return entrada

        async def execute(self, _q):
            return N(scalars=lambda: N(all=lambda: anexos))

    @asynccontextmanager
    async def sesion():
        yield Sesion()

    monkeypatch.setattr(contrato, "SesionPunku", sesion)
    monkeypatch.setattr(contrato.svc, "ruta_de", lambda rel: tmp_path / rel)
    r = asyncio.run(contrato.adjuntos(3))
    # Con el nombre del archivo (la convención), nunca con el que llegó («Oficio …/GR.pdf» salía «GR.pdf», 2026-11-09).
    assert [x["nombre"] for x in r] == ["p.pdf", "a1.xlsx", "a2.pdf"]
