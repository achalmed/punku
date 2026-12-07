"""tests/test_numero_pl.py — el número de un proyecto de ley de la Mesa de Partes es el canónico de Tiqsi (2026-11-12):
así cruza en el expediente con Proyectos de ley e Inteligencia Legislativa."""
import pytest

tiqsi = pytest.importorskip("tiqsi.consolidados")
if not hasattr(tiqsi, "numero_pl"):
    pytest.skip("Tiqsi sin numero_pl (rama wip/2026-11-12-pl-congreso sin fusionar)", allow_module_level=True)
numero_pl = tiqsi.numero_pl

from punku.identificadores import normalizar  # noqa: E402


def test_la_mesa_de_partes_y_tiqsi_dan_el_mismo_numero():
    for escrito in ("1234/2025-CR", "01234/2025-CR", "1234-2025", "Proyecto de Ley N° 1234 / 2025"):
        assert normalizar("pl", escrito) == numero_pl(escrito) == "1234-2025", escrito


def test_sin_anio_quedan_las_cifras_como_siempre():
    assert normalizar("pl", "PL 1234") == "1234"

