"""«Pedir ampliación» de un recibido (2026-10-22): el plazo corrido en días hábiles y el oficio que no cuenta como respuesta."""
from types import SimpleNamespace

from punku import entradas as svc
from punku import mesa_virtual as mv
from punku import puertos


def test_plazo_ampliado_en_habiles(monkeypatch):
    monkeypatch.setattr(puertos, "feriados_entre", lambda desde, hasta: [{"fecha": "2026-11-02", "tipo": "no_laborable"}])
    cfg = dict(mv.CONFIG_POR_OMISION)
    # Viernes 23 de octubre de 2026 + 7 hábiles, sin el lunes 2 de noviembre (no laborable): miércoles 4.
    assert svc.plazo_ampliado("2026-10-23", 7, cfg) == "2026-11-04"
    assert svc.plazo_ampliado("2026-10-23", 1, cfg) == "2026-10-26"


def test_el_oficio_de_ampliacion_no_es_respuesta():
    e = SimpleNamespace(ampliaciones=[{"documento_id": 40, "dias": 7}])
    assert svc.es_ampliacion(e, 40)
    assert not svc.es_ampliacion(e, 41)
    assert not svc.es_ampliacion(SimpleNamespace(ampliaciones=None), 40)
