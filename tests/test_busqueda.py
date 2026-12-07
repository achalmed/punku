"""tests/test_busqueda.py — la búsqueda de la lista de recibidos (2026-11-13): palabra por palabra, en cualquier orden,
sin tildes ni mayúsculas, sobre lo propio, el número de registro o de expediente y lo vinculado del directorio.

Pruebas puras (sin base de datos): la condición se compila a SQL de PostgreSQL y se mira su forma.
Uso: .venv/bin/python -m pytest -q tests/test_busqueda.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from sqlalchemy.dialects import postgresql  # noqa: E402

from punku import entradas as e  # noqa: E402
from punku.api_entradas import condicion_de_palabra, puntaje_de_busqueda  # noqa: E402


def _sql(expr) -> str:
    return str(expr.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def test_palabras_sin_tildes_ni_mayusculas_ni_repetidas():
    assert e.palabras_de_busqueda("Oficio, AYACUCHO ayacucho") == ["oficio", "ayacucho"]
    assert e.palabras_de_busqueda("«Teléfono» Ñuñoa útil") == ["telefono", "nunoa", "util"]
    assert e.palabras_de_busqueda("   ") == []
    assert e.palabras_de_busqueda("b c d f g h j k l m n") == ["b", "c", "d", "f", "g", "h", "j", "k", "l", "m"]


def test_las_palabras_que_no_deciden_nada_no_se_exigen():
    """2026-12-03: «frente de defensa del agua» no hallaba al «Frente de Defensa de la Vida y el Agua» por «del»."""
    assert e.palabras_de_busqueda("frente de defensa del agua") == ["frente", "defensa", "agua"]
    assert e.ignoradas_de_busqueda("frente de defensa del agua") == ["de", "del"]
    assert e.palabras_de_busqueda("de") == ["de"], "si no queda nada más, se busca la palabra vacía"
    assert e.ignoradas_de_busqueda("de") == []
    assert e.palabras_de_busqueda("EL AGUA") == ["agua"]


def test_lo_entrecomillado_es_un_solo_termino():
    assert e.palabras_de_busqueda('"frente de defensa" agua') == ["frente de defensa", "agua"]
    assert e.palabras_de_busqueda("«Frente  de Defensa»") == ["frente de defensa"]
    assert e.palabras_de_busqueda('"a"') == ["a"], "lo entrecomillado vale aunque no decida nada"


def test_la_tabla_de_python_es_la_de_la_base():
    assert len(e.CON_TILDE) == len(e.SIN_TILDE)
    assert e.palabras_de_busqueda(e.CON_TILDE.upper()) == [e.SIN_TILDE]


def test_registro_buscado():
    assert e.registro_buscado("rec-2026-00012") == ("rec", 2026, 12)
    assert e.registro_buscado("rec202600012") == ("rec", 2026, 12)
    assert e.registro_buscado("2026-12") == ("rec", 2026, 12)
    assert e.registro_buscado("mpv-2026-00003") == ("mpv", 2026, 3)
    assert e.registro_buscado("202600012") is None
    assert e.registro_buscado("agua") is None


def test_la_condicion_compara_sin_tildes_en_cada_campo():
    sql = _sql(condicion_de_palabra("ayacucho"))
    assert sql.count("translate(lower(") >= 10
    for col in ("asunto", "remitente", "remitente_cargo", "documento", "std_numero", "referencia", "texto", "expediente"):
        assert f"lower(entradas.{col})" in sql or f"lower(mesa_tramites.{col})" in sql
    assert "ilike" not in sql.lower()


def test_la_condicion_escapa_los_comodines():
    sql = _sql(condicion_de_palabra("50%_x"))
    assert "50/%%/_x" in sql and "ESCAPE '/'" in sql   # literal_binds duplica el %


def test_la_condicion_suma_el_registro_y_lo_vinculado():
    sql = _sql(condicion_de_palabra("rec-2026-00012", {7, 3}, {5}))
    assert "entradas.registro_anio = 2026" in sql and "entradas.registro_numero = 12" in sql
    assert "entradas.remitente_institucion_id IN (3, 7)" in sql
    assert "entradas.remitente_persona_id IN (5)" in sql
    mpv = _sql(condicion_de_palabra("mpv-2026-00003"))
    assert "mesa_tramites.anio = 2026" in mpv and "mesa_tramites.correlativo = 3" in mpv


def test_la_condicion_busca_en_los_anexos_y_en_el_resto_de_la_ficha():
    """2026-12-03: el nombre del remitente real suele estar en el membrete, en la firma o en un anexo."""
    sql = _sql(condicion_de_palabra("agua"))
    for col in ("nombre_original", "nota", "pedido_senal", "tipo_documental", "departamento", "provincia", "distrito"):
        assert f"lower(entradas.{col})" in sql
    for col in ("nombre", "descripcion", "texto"):
        assert f"lower(entrada_archivos.{col})" in sql


def test_el_puntaje_pesa_mas_lo_que_identifica_al_recibido():
    pares = [(p, condicion_de_palabra(p)) for p in ("frente", "agua")]
    sql = _sql(puntaje_de_busqueda(pares))
    assert sql.count("CASE WHEN") == 2 and "THEN 3" in sql and "THEN 1" in sql and "ELSE 0" in sql
    assert "lower(entradas.asunto)" in sql.split("THEN 3")[0]
