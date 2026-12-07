"""tests/test_respuestas_de_copias.py — una persona con copia también puede responder (2026-11-08, Edison: «incluso nos
puede responder una persona de la con copia»): api_entradas.py::indice_destinatario. Pruebas puras; nombres INVENTADOS."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from types import SimpleNamespace  # noqa: E402

from punku.api_entradas import indice_destinatario  # noqa: E402

LINEAS = ["María Ejemplo Uno — Alcaldesa de la Municipalidad Provincial de Villa Norte"]
COPIAS = ["Ana Ejemplo Dos — Directora Regional de Educación de Pampa", "Juan Ejemplo Tres — Oficial Mayor"]


def _entrada(remitente="", cargo="", texto="", fijado=""):
    return SimpleNamespace(remitente=remitente, remitente_cargo=cargo, texto=texto, documento="",
                           responde_a_destinatario=fijado)


def test_sin_copias_todo_sigue_igual():
    assert indice_destinatario(LINEAS, _entrada("Quien sea"), None) == 0
    assert indice_destinatario(LINEAS, _entrada("Quien sea"), None, []) == 0


def test_la_respuesta_firmada_por_la_copia_es_de_la_copia():
    i = indice_destinatario(LINEAS, _entrada("Ana Ejemplo Dos", "Directora Regional de Educación"), None, COPIAS)
    assert i == 1  # la primera copia va después del único destinatario


def test_la_del_destinatario_sigue_siendo_suya():
    e = _entrada("María Ejemplo Uno", "Alcaldesa", texto="MUNICIPALIDAD PROVINCIAL DE VILLA NORTE")
    assert indice_destinatario(LINEAS, e, None, COPIAS) == 0
    # Una respuesta sin firmante reconocible: la regla de siempre (el único destinatario), no una copia.
    assert indice_destinatario(LINEAS, _entrada("", texto="Oficio N° 1-2026"), None, COPIAS) == 0


def test_una_persona_puede_fijarla_en_una_copia():
    assert indice_destinatario(LINEAS, _entrada("Otro", fijado=COPIAS[1]), None, COPIAS) == 2
