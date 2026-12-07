"""Los datos de la ficha de sus CUI en la fila de un recibido y en el panel de la Mesa de Partes (2026-11-14)."""
from punku import consolidados
from punku.api_analitica import CON_FICHA, SIN_FICHA, datos_de_los_cui

FICHAS = {
    "2312187": {"departamento": "Ayacucho", "provincia": "Huamanga", "distrito": "Ayacucho", "entidad": "Gobierno Regional de Ayacucho",
                "sector": "Gobiernos Regionales", "nivel_gobierno": "Gobierno regional", "funcion": "Transporte", "estado_inversion": "Activo"},
    "2345678": {"departamento": "Ayacucho", "provincia": "Huanta", "distrito": "Huanta", "entidad": "Municipalidad Provincial de Huanta",
                "sector": "Gobiernos Locales", "nivel_gobierno": "Gobierno local", "funcion": "Salud", "estado_inversion": ""},
}


def test_un_oficio_con_proyectos_de_dos_provincias_esta_en_las_dos():
    d = datos_de_los_cui(["2312187", "2345678", "2999999"], FICHAS)
    assert d["cui_departamento"] == ["Ayacucho"]
    assert d["cui_provincia"] == ["Huamanga", "Huanta"]
    assert d["cui_sector"] == ["Gobiernos Locales", "Gobiernos Regionales"]
    assert d["cui_estado_mef"] == ["Activo"]          # un dato vacío no es un valor
    assert d["cui_ficha"] == sorted([CON_FICHA, SIN_FICHA])
    assert d["cui_sin_ficha"] == ["2999999"]


def test_sin_cui_no_hay_datos_del_proyecto():
    d = datos_de_los_cui([], FICHAS)
    assert d["cui_provincia"] == [] and d["cui_ficha"] == [] and d["cui_sin_ficha"] == []


def test_el_panel_de_la_mesa_filtra_por_la_ficha_del_cui():
    filas = [{"_id": 1, "cui": ["2312187"], **datos_de_los_cui(["2312187"], FICHAS)},
             {"_id": 2, "cui": ["2345678"], **datos_de_los_cui(["2345678"], FICHAS)},
             {"_id": 3, "cui": [], **datos_de_los_cui([], FICHAS)}]
    facetas = {f["clave"]: f for f in consolidados.facetas_de_la_mesa(filas, {})}
    assert facetas["cui_provincia"]["grupo"] == "Inversión (CUI)"
    assert facetas["cui_provincia"]["padre"] == "cui_departamento"
    from tiqsi import facetas as fc

    sel = {"cui_sector": {"valores": ["Gobiernos Locales"]}}
    assert {f["_id"] for f in fc.filtrar(filas, list(facetas.values()), sel)} == {2}
