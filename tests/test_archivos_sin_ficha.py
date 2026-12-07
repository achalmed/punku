"""Lo de recibidos/ que ninguna fila nombra (2026-11-23): qué columnas cuentan como rutas."""
from punku import contrato


def test_las_columnas_con_rutas_cubren_las_de_siempre():
    cols = {(m.__tablename__, c) for m, c in contrato.columnas_con_rutas()}
    for esperado in (("entradas", "archivo"), ("entradas", "original"), ("entrada_archivos", "archivo"),
                     ("entrada_versiones", "archivo"), ("mesa_archivos", "archivo")):
        assert esperado in cols


def test_el_contrato_lo_ofrece():
    assert "archivos_sin_ficha" in dir(contrato.RECIBIDOS_V1)
