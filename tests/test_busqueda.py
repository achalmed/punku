"""tests/test_busqueda.py — la búsqueda de la lista de recibidos (2026-11-13): palabra por palabra, en cualquier orden,
sin tildes ni mayúsculas, sobre lo propio, el número de registro o de expediente y lo vinculado del directorio.

Pruebas puras (sin base de datos): la condición se compila a SQL de PostgreSQL y se mira su forma.
Uso: .venv/bin/python -m pytest -q tests/test_busqueda.py
"""
import os
import re

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from sqlalchemy.dialects import postgresql  # noqa: E402

from punku import entradas as e  # noqa: E402
from punku.api_entradas import _patron, condicion_de_palabra, puntaje_de_busqueda  # noqa: E402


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


def test_la_condicion_compara_por_PALABRA_y_escapa_lo_que_no_es_letra():
    """2026-12-09, Edison: «mina» salía en «denominación» y «lámina». Ahora cada forma es `\\m<forma>`: PRINCIPIO de
    palabra, con todo lo que no sea letra o número escapado, para que un «%» o un «.» no sea un comodín."""
    assert _patron("mina") == r"\mmina"
    assert _patron("50%_x") == r"\m50\%\_x"
    assert _patron("1117-2026-dp") == r"\m1117\-2026\-dp"
    assert _patron("frente de defensa") == r"\mfrente\ de\ defensa"
    sql = _sql(condicion_de_palabra("mina"))
    assert " ~ " in sql and "LIKE" not in sql, "ya no se compara por fragmento"


def test_lo_que_el_patron_de_palabra_halla_y_lo_que_ya_no():
    """La misma regla que aplica PostgreSQL con `\\m`, aquí con el motor de Python, sobre casos de verdad."""
    def halla(forma: str, texto: str) -> bool:
        return re.search(_patron(forma).replace("\\m", r"\b(?=\w)"), texto) is not None

    assert halla("mina", "proyecto en la mina de Apurímac") and halla("minera", "actividad minera informal")
    assert not halla("mina", "minería informal"), "eso lo trae la equivalencia del YAML, no el patrón"
    assert not halla("mina", "determinación del caso") and not halla("mina", "lámina 3") \
        and not halla("mina", "terminal terrestre")
    assert halla("agua", "agua potable") and halla("agua", "aguas residuales")
    assert not halla("agua", "paraguas del local")
    assert halla("manri", "manrique puelles"), "un apellido a medias sigue hallando"
    assert halla("ayac", "oficio 1117-2026-dp-od-ayac"), "después de un guion empieza palabra"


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
    # Sin formas equivalentes hay tres escalones: la palabra entera (4), la que solo empieza igual (2) y el resto (1).
    assert sql.count("CASE WHEN") == 2 and "THEN 4" in sql and "THEN 2" in sql and "THEN 1" in sql and "ELSE 0" in sql
    assert "THEN 3" not in sql and "lower(entradas.asunto)" in sql.split("THEN 4")[0]


def test_la_palabra_entera_vale_mas_que_la_que_solo_empieza_igual():
    """Lo enseñó la base real (2026-12-09): buscando «mina», «MINAN» salía por delante de la pequeña minería. La
    minería entera vale 3; lo que solo empieza como «mina», 2."""
    grupo = ["mina", "minera", "minero", "mineria"]
    sql = _sql(puntaje_de_busqueda([(grupo, condicion_de_palabra(grupo))]))

    def en(forma, entera=False):
        return _patron(forma, entera).replace("\\", "\\\\")

    assert en("mina", True) in sql.split("THEN 4")[0]
    assert en("mineria", True) in sql.split("THEN 4")[1].split("THEN 3")[0]
    assert en("mina") in sql.split("THEN 3")[1].split("THEN 2")[0], "el prefijo, el último de los fuertes"


# --- las formas equivalentes de cada término (2026-12-09, punku/busqueda.py) ------------------------------------------

from punku import busqueda as b  # noqa: E402


def test_la_raiz_solo_cuando_queda_algo_con_que_buscar():
    assert b.raiz("invitaciones") == "invit", "«invit» halla invitación, invitamos e invitado"
    assert b.raiz("interculturales") == "intercultural"
    assert b.raiz("dialogos") == "dialogo"
    assert b.raiz("solicitamos") == "solicit"
    assert b.raiz("andes") == "andes", "«and» estaría dentro de media lista"
    assert b.raiz("agua") == "agua"
    assert b.raiz("00451") == "00451", "un número no tiene raíz"
    assert b.raiz("frente de defensa") == "frente de defensa", "una frase entrecomillada se busca entera"


def test_la_sigla_halla_el_nombre_entero_y_al_reves():
    assert b.grupos_de_busqueda("MINEDU") == [["minedu", "ministerio de educacion"]]
    assert b.grupos_de_busqueda("Ministerio de Educación") == [["ministerio de educacion", "minedu"]]
    assert b.grupos_de_busqueda("ugel huanta") == [["ugel", "unidad de gestion educativa local"], ["huanta"]]


def test_el_nombre_de_una_sigla_es_UNA_exigencia_no_varias():
    """«gobierno regional de ayacucho» pide el gobierno regional, no «gobierno» por un lado y «regional» por otro."""
    assert b.grupos_de_busqueda("gobierno regional de ayacucho") == [["gobierno regional", "gore"], ["ayacucho"]]


def test_la_mineria_y_la_mina_son_la_misma_busqueda():
    """2026-12-09, Edison: «con agua, o mina o minería muestra documentos que nada tienen que ver»."""
    assert b.grupos_de_busqueda("mina") == [["mina", "minera", "minero", "mineria"]]
    assert "mina" in b.variantes("mineria")


def test_los_sinonimos_del_yaml_y_la_raiz_entran_en_el_grupo():
    assert b.variantes("municipio")[:3] == ["municipio", "municipalidad", "muni"]
    assert b.variantes("invitaciones") == ["invitaciones", "invit"]
    assert b.variantes("huanta") == ["huanta"]
    assert len(b.variantes("solicitud")) <= b.MAXIMO_VARIANTES


def test_la_tabla_de_siglas_esta_normalizada_como_la_base():
    siglas, equivalencias = b.tabla()
    assert "minedu" in siglas and siglas["minedu"] == "ministerio de educacion"
    for sigla, nombre in siglas.items():
        assert sigla == e.termino_de_busqueda(sigla) and nombre == e.termino_de_busqueda(nombre)
        assert sigla.isalnum(), f"«{sigla}» no es una sigla"
    for grupo in equivalencias:
        assert len(grupo) > 1 and all(x == e.termino_de_busqueda(x) for x in grupo)


def test_la_condicion_acepta_un_grupo_de_formas():
    sql = _sql(condicion_de_palabra(["minedu", "ministerio de educacion"]))
    assert "minedu" in sql and "ministerio" in sql
    assert _sql(condicion_de_palabra("minedu")).count("minedu") < sql.count("m")


def test_la_ficha_se_busca_antes_que_el_texto_del_documento():
    """El primer intento no mira el texto del PDF (2026-12-09): un oficio que en su página 6 dice «agua» no es un
    documento sobre el agua."""
    ficha = _sql(condicion_de_palabra("agua", con_texto=False))
    todo = _sql(condicion_de_palabra("agua"))
    assert "lower(entradas.texto)" not in ficha and "lower(entradas.texto)" in todo
    assert "lower(entrada_archivos.texto)" not in ficha and "lower(entrada_archivos.texto)" in todo
    for col in ("asunto", "remitente", "resumen", "nombre_original", "distrito"):
        assert f"lower(entradas.{col})" in ficha, f"la ficha incluye {col}"
    assert "lower(entrada_archivos.nombre)" in ficha and "lower(mesa_tramites.expediente)" in ficha


def test_el_puntaje_prefiere_la_palabra_tal_como_se_escribio():
    """Lo que dice «MINEDU» sale antes que lo que dice «Ministerio de Educación» (4 contra 3)."""
    sql = _sql(puntaje_de_busqueda([(["minedu", "ministerio de educacion"], condicion_de_palabra(["minedu"]))]))
    assert "THEN 4" in sql and "THEN 3" in sql and "THEN 2" in sql and "THEN 1" in sql
    # `literal_binds` duplica las barras al imprimir el literal; a la base viaja el patrón tal cual.
    def impreso(patron: str) -> str:
        return patron.replace("\\", "\\\\")

    assert impreso(_patron("minedu", entera=True)) in sql.split("THEN 4")[0]
    assert impreso(_patron("ministerio de educacion", entera=True)) in sql.split("THEN 4")[1].split("THEN 3")[0]


def test_el_parecido_solo_con_letras_suficientes():
    from punku.api_entradas import condicion_de_parecido, puntaje_de_parecido

    assert condicion_de_parecido([["pl"], ["451"]]) is None, "con tres letras o menos, todo se parece a todo"
    sql = _sql(condicion_de_parecido([["manrrique"]]))
    assert "word_similarity('manrrique'" in sql and ">= 0.55" in sql
    assert "entradas.texto" not in sql, "el parecido se mide en lo que identifica al recibido, no en todo el PDF"
    assert "word_similarity" in _sql(puntaje_de_parecido([["manrrique"]]))


def test_lo_que_se_le_dice_a_quien_busca_lleva_sus_tildes_y_no_la_raiz():
    """La nota de la lista es para leerla: «Ministerio de Educación», no «ministerio de educacion» ni «puell»."""
    assert b.etiqueta("ministerio de educacion") == "Ministerio de Educación"
    assert b.etiqueta("minedu") == "MINEDU"
    assert b.etiqueta("huanta") == "huanta", "lo que no está en el YAML se dice tal cual"
    assert b.es_raiz("puell", "puelles") and b.es_raiz("fernand", "fernandes")
    assert not b.es_raiz("ministerio de educacion", "minedu") and not b.es_raiz("puelles", "puelles")


def test_ninguna_sigla_es_una_palabra_corriente():
    """«ANA» es la Autoridad Nacional del Agua y también media bandeja de remitentes; «UNI» está dentro de
    «universidad», «unidad» y «comunidad». Una sigla así ensucia toda la lista."""
    siglas = b.tabla()[0]
    for prohibida in ("ana", "uni", "cc", "ie"):
        assert prohibida not in siglas


# --- las fichas de caso, con el mismo criterio que la bandeja (2026-12-09) -------------------------------------------

from punku.api_casos import condiciones_de_busqueda  # noqa: E402


def test_la_ficha_de_caso_exige_cada_palabra_por_separado():
    """Antes era un solo `ilike` con todo lo escrito dentro de un «%…%»: «mina apurimac» no hallaba nada si las dos
    palabras no estaban pegadas, y «mina» salía en «determinación»."""
    cs = condiciones_de_busqueda("mina apurimac")
    assert len(cs) == 2, "una condición por palabra, y se exigen todas"
    sql = _sql(cs[0])
    assert "LIKE" not in sql and " ~ " in sql
    assert _patron("mina").replace("\\", "\\\\") in sql
    assert _patron("minera").replace("\\", "\\\\") in sql, "las formas equivalentes del siglas.yml también"
    for col in ("titulo", "clave", "entidad", "resumen", "provincia", "distrito"):
        assert f"lower(casos.{col})" in sql


def test_la_ficha_de_caso_entiende_las_siglas():
    sql = _sql(condiciones_de_busqueda("minedu")[0])
    assert _patron("ministerio de educacion").replace("\\", "\\\\") in sql
