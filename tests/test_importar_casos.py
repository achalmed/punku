"""tests/test_importar_casos.py — la relación de proyectos (CUI) a las fichas (punku/importar_casos.py), puro: leer la tabla
como la trajo Edison, planificar sin duplicar, respetar lo que ya hay y anotar las discrepancias con el MEF."""
from punku import importar_casos as imp

TABLA_MD = """| N.º | Distrito | Proyecto de inversión | CUI | Monto |
|---|---|---|---|---:|
| 01 | San Juan Bautista | Mejoramiento del servicio de educación secundaria de la I. E. Faustino Sánchez Carrión | 2628243 | S/ 27,165,634.16 |
| 07 | Tambo | Mejoramiento del servicio educativo de primaria y secundaria de la I. E. San Martín de Porras | 2519492 | S/ 31,335,705.20 |
| 10 | Tambillo | Renovación del puente San Juan de la Frontera | 2726509 | S/ 1,672,186.72 |
"""
TABLA_CSV = "N.º;Distrito;Proyecto;CUI;Monto;Condición\n01;San Juan Bautista;I. E. Faustino;2628243;27165634.16;\n07;Tambo;I. E. San Martín;2519492;31335705,20;Desactivado\n99;Tambo;Mal CUI;123;1;\n"


def test_leer_tabla_markdown_y_csv():
    filas = imp.leer_tabla(TABLA_MD)
    assert [f["cui"] for f in filas] == ["2628243", "2519492", "2726509"]
    assert filas[0]["distrito"] == "San Juan Bautista" and filas[0]["monto"] == "S/ 27,165,634.16" and filas[0]["n"] == "01"
    assert filas[2]["proyecto"].startswith("Renovación del puente")
    filas = imp.leer_tabla(TABLA_CSV)
    assert [f["cui"] for f in filas] == ["2628243", "2519492", "123"]
    assert filas[1]["monto"] == "S/ 31,335,705.20" and filas[1]["condicion"] == "Desactivado" and filas[0]["condicion"] is None


def test_leer_tabla_exige_la_columna_cui():
    import pytest

    with pytest.raises(ValueError):
        imp.leer_tabla("a;b\n1;2\n")
    assert imp.leer_tabla("") == []


def test_plan_crea_reutiliza_y_no_pisa_lo_que_hay():
    filas = imp.leer_tabla(TABLA_CSV)
    existente = {"id": 7, "titulo": "Mejoramiento del servicio educativo del nivel primaria y secundaria…", "distrito": "", "provincia": "", "departamento": "",
                 "entidad": "", "datos": {"monto_inversion": "S/ 31,000,000.00", "nombre_proyecto": "MEJORAMIENTO…", "situacion_invierte": "ACTIVO · VIABLE"}}
    lugares = {"tambo": {"departamento": "Ayacucho", "provincia": "La Mar", "distrito": "Tambo"}}
    p = imp.plan(filas, {"2519492": existente}, "2027", "relación de la entidad, 2026-11-08", lugares)
    assert [x["accion"] for x in p] == ["crear", "actualizar", "invalido"]
    nuevo = p[0]
    assert nuevo["titulo"] == "I. E. Faustino" and nuevo["campos"]["distrito"] == "San Juan Bautista" and nuevo["campos"]["provincia"] is None
    assert nuevo["datos"] == {"monto_despacho": "S/ 27,165,634.16", "presupuesto_propuesto": "2027", "nombre_proyecto": "I. E. Faustino"}
    act = p[1]
    assert act["caso_id"] == 7 and act["campos"] == {"distrito": "Tambo", "provincia": "La Mar", "departamento": "Ayacucho"}
    # El monto del MEF no se toca; el de la relación va a su campo; la condición queda en lo propuesto y en observaciones.
    assert act["datos"]["monto_despacho"] == "S/ 31,335,705.20" and "monto_inversion" not in act["datos"]
    assert act["datos"]["presupuesto_propuesto"] == "2027 (figura como desactivado en la relación de la entidad, 2026-11-08)"
    assert act["datos"]["observaciones"] == "Según la relación de la entidad, 2026-11-08: Desactivado."
    assert "nombre_proyecto" not in act["datos"]
    assert {c[0] for c in act["cambios"]} == {"distrito", "provincia", "departamento", "datos.monto_despacho", "datos.presupuesto_propuesto", "datos.observaciones"}
    # Una segunda pasada no cambia nada.
    despues = {**existente, **act["campos"], "datos": {**existente["datos"], **act["datos"]}}
    p2 = imp.plan(filas[:2], {"2519492": despues, "2628243": {"id": 8, "titulo": "x", "distrito": "San Juan Bautista", "datos": nuevo["datos"]}}, "2027",
                  "relación de la entidad, 2026-11-08", lugares)
    assert [x["accion"] for x in p2] == ["sin_cambios", "sin_cambios"]


def test_discrepancias_con_el_mef():
    fila = {"proyecto": "Mejoramiento del servicio educativo de primaria y secundaria de la I. E. San Martín de Porras", "cui": "2519492",
            "monto": "S/ 31,335,705.20", "condicion": "Desactivado"}
    mef = {"campos": {"nombre_proyecto": "MEJORAMIENTO DEL SERVICIO EDUCATIVO DEL NIVEL PRIMARIA Y SECUNDARIA DE LA I.E. SAN MARTIN DE PORRAS, TAMBO",
                      "situacion_invierte": "ACTIVO · VIABLE", "monto_inversion": "S/ 31,335,705.20"}}
    d = imp.discrepancias(fila, mef)
    assert d == ["La relación lo da por desactivado; el MEF dice «ACTIVO · VIABLE»."]
    mef2 = {"campos": {"nombre_proyecto": "CREACION DEL PARQUE PRINCIPAL EN PICHIWILLCA", "situacion_invierte": "DESACTIVADO · VIABLE", "monto_inversion": "S/ 40,000,000.00"}}
    d2 = imp.discrepancias({**fila, "condicion": None}, mef2)
    assert len(d2) == 3 and d2[0].startswith("El MEF llama al proyecto") and "no lo señala" in d2[1] and "difiere" in d2[2]
    assert imp.discrepancias(fila, {"campos": {}}) == []


def test_monto_texto():
    assert imp.monto_texto("27165634.16") == "S/ 27,165,634.16" and imp.monto_texto("1.672.186,72") == "S/ 1,672,186.72" and imp.monto_texto("") is None


def test_resolucion_manda_el_mef():
    fila = {"proyecto": "I. E. San Martín", "cui": "2519492", "monto": "S/ 31,335,705.20", "condicion": "Desactivado", "presupuesto": "2027"}
    mef = {"campos": {"nombre_proyecto": "MEJORAMIENTO DEL SERVICIO EDUCATIVO SAN MARTIN DE PORRAS, TAMBO", "situacion_invierte": "ACTIVO · VIABLE",
                      "monto_inversion": "S/ 31,335,705.20"}}
    r = imp.resolucion(fila, mef, "2026-11-08", "decisión de Edison, 2026-11-08: manda el MEF")
    assert r["situacion"] == "ACTIVO · VIABLE" and r["situacion_fuente"] == (
        "Ministerio de Economía y Finanzas. (s. f.). Sistema de Seguimiento de Inversiones (SSI): CUI 2519492. Recuperado el 8 de "
        "noviembre de 2026, de https://ofi5.mef.gob.pe/ssi/Ssi/Index?codigo=2519492&tipo=2 (decisión de Edison, 2026-11-08: manda el MEF)")
    assert r["datos"] == {"nombre_proyecto": "MEJORAMIENTO DEL SERVICIO EDUCATIVO SAN MARTIN DE PORRAS, TAMBO", "presupuesto_propuesto": "2027"}
    assert len(r["resueltas"]) == 2 and r["resueltas"][-1] == "Resuelto el 2026-11-08 (manda el MEF): La relación lo da por desactivado; el MEF dice «ACTIVO · VIABLE»."
    r2 = imp.resolucion({**fila, "condicion": None}, {"campos": {**mef["campos"], "situacion_invierte": "DESACTIVADO TEMPORAL · VIABLE"}}, "2026-11-08", "d")
    assert r2["datos"]["presupuesto_propuesto"] == "2027 (desactivado temporal · viable según el MEF, 2026-11-08)"
