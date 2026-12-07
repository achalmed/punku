"""tests/test_nombres_comunes.py — la Mesa de Partes compara nombres de persona con el criterio común de la plataforma
(`tiqsi.nombres_de_persona`, 2026-11-12, auditoría de integraciones de Qillqa, pendiente 10): da lo mismo que antes."""
import pytest

comun = pytest.importorskip("tiqsi.nombres_de_persona")

from punku.entradas import mismo_nombre, normalizar  # noqa: E402


def _de_siempre(a: str, b: str) -> bool:
    pa = {p for p in normalizar(a).split() if len(p) >= 3}
    pb = {p for p in normalizar(b).split() if len(p) >= 3}
    if not pa or not pb:
        return False
    corto, largo = (pa, pb) if len(pa) <= len(pb) else (pb, pa)
    return len(corto & largo) >= max(2, round(len(corto) * 0.75))


PARES = [("Cavero Cárdenas Jans Erik", "Jans Erik Cavero Cárdenas"), ("Jans Cavero", "Jans Erik Cavero Cárdenas"),
         ("Ana Quispe", "Luis Quispe"), ("", "Ana Quispe"), ("Ana", "Ana Quispe"), ("ÑAHUI Ángel", "angel nahui"),
         ("Dr. Luis A. Huamán", "Luis Alberto Huamán Rojas"), ("O'Neill María-José", "María José O Neill")]


@pytest.mark.parametrize("a,b", PARES)
def test_da_lo_mismo_que_antes(a, b):
    assert mismo_nombre(a, b) == _de_siempre(a, b) == comun.mismo_nombre(a, b)
