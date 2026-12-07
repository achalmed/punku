"""tests/test_laboratorio_cui.py — el laboratorio de una inversión (punku/laboratorio_cui.py) y el detalle del MEF
(punku/mef_detalle.py): indicadores con su fuente, alertas con su motivo, la línea de tiempo en orden, los grupos con
cuántos CUI y el detalle normalizado (tildes, fechas ISO, montos como número; lo que no respondió no dice «No»)."""
from punku import laboratorio_cui as lab
from punku import mef_detalle as det

DATOS = {"anio_fiscal": "2026", "costo_actualizado": "S/ 69,216,324.89", "monto_viable": "S/ 39,901,815.71", "variacion_costo_pct": "73.47",
         "pim_anio": "S/ 3,659,753.00", "devengado_anio": "S/ 3,273,265.68", "avance_financiero_pct": "89.44", "devengado_acumulado": "S/ 7,164,121.00",
         "avance_fisico_pct": "7.55", "saldo_por_devengar": "S/ 386,487.32", "pim_sin_devengado": "No", "fase_ciclo": "Ejecución",
         "formato_12b": "Sí", "fecha_ultimo_12b": "2026-06-01", "fecha_registro": "2020-11-03", "fecha_viabilidad": "2020-11-22",
         "situacion_viabilidad": "Viable", "fecha_fin": "2037-12-31", "funcion": "Educación", "nivel_gobierno": "Gobierno nacional",
         "mef_detalle": {"alertas": [], "contratos": [{"objeto": "Obra", "nomenclatura": "LP-SM-4-2025", "fecha_convocatoria": "2025-05-15",
                                                       "fecha_contrato": "2025-09-05", "contratista": "Consorcio Carmen Alto", "monto_contratado": 5397819.64}],
                         "obras": [{"fecha_inicio": "2025-09-24", "modalidad": "Contrata", "enlace": "https://infobras/550035"}]}}


def test_indicadores_con_su_fuente_y_sin_ceros_inventados():
    ind = {i["clave"]: i for i in lab.indicadores(DATOS)}
    assert ind["costo_actualizado"]["detalle"] == "+73.5 % frente al viable" and ind["pim_anio"]["etiqueta"] == "PIM 2026"
    assert round(ind["avance_financiero_acumulado"]["valor"], 2) == 10.35 and "Qillqa" in ind["avance_financiero_acumulado"]["fuente"]
    assert "monto_contratado" not in ind
    assert lab.indicadores({}) == []


def test_alertas_con_su_motivo():
    textos = {a["texto"]: a for a in lab.alertas(DATOS, "2026-11-11")}
    assert "El costo subió 73.5 % frente al viable" in textos
    assert textos["El costo subió 73.5 % frente al viable"]["nivel"] == "media" and "umbral 20 %" in textos["El costo subió 73.5 % frente al viable"]["motivo"]
    assert "El seguimiento 12-B no se actualiza hace 163 días" in textos
    # Físico 7.55 % y financiero acumulado 10.35 %: la diferencia no pasa el umbral.
    assert not any("muy por detrás" in t for t in textos)
    vencido = lab.alertas({**DATOS, "fecha_fin": "2026-01-31", "pim_sin_devengado": "Sí"}, "2026-11-11")
    assert {a["texto"] for a in vencido if a["nivel"] == "alta"} == {"Plazo de ejecución vencido", "PIM sin devengado en 2026"}


def test_la_linea_de_tiempo_en_orden_con_contratos_obras_y_documentos():
    linea = lab.linea_de_tiempo(DATOS, [{"fecha": "2026-03-01", "titulo": "Oficio del gobierno regional", "detalle": "pide financiamiento"}])
    assert [h["fecha"] for h in linea] == sorted(h["fecha"] for h in linea)
    assert linea[0]["que"] == "Registro en el Banco de Inversiones"
    assert {h["tipo"] for h in linea} == {"mef", "contrato", "obra", "seguimiento", "documento"}
    firma = next(h for h in linea if h["que"].startswith("Contrato firmado"))
    assert firma["detalle"] == "Consorcio Carmen Alto · S/ 5,397,819.64"


def test_los_grupos_a_los_que_pertenece():
    otros = [{"provincia": "Huamanga", "distrito": "Ayacucho", "datos": {"funcion": "Educación"}},
             {"provincia": "Lucanas", "distrito": "Puquio", "datos": {"funcion": "Transporte", "nivel_gobierno": "Gobierno nacional"}}]
    g = {x["campo"]: x["cuantos"] for x in lab.grupos({"provincia": "Huamanga", "distrito": "Carmen Alto"}, DATOS, otros)}
    assert g == {"provincia": 2, "funcion": 2, "nivel_gobierno": 2}


def test_el_detalle_del_mef_normalizado():
    crudos = {
        "mensual": [{"NUM_ANIO": "2026", "COD_MES": 10, "MTO_DEVEN": 49025.0}, {"NUM_ANIO": "2026", "COD_MES": 9, "MTO_DEVEN": 12335.0}],
        "fuentes": [{"NUM_ANIO": "2024", "DES_FUENTE_FINANC": "FONDO DE COMPENSACION REGIONAL - FONCOR", "DES_UEP": "REGION AYACUCHO-SEDE CENTRAL",
                     "MTO_PIM": 304460, "MTO_DEVEN": 304459.61}],
        "contratos": [{"OBJETO_CONTRATAC": "OBRA", "NOMENCLATURA": "LP-SM-4-2025-GRA-SEDECENTRAL-1", "NOM_CONTRATISTA": "CONSORCIO CARMEN ALTO",
                       "FEC_CONVOCATORIA": "15/05/2025", "MTO_CONTRATADO": 5397819.64, "URL_CONTRATO": "https://seace/c.pdf"}],
        "obras": [{"NOBR_CODIGO": 550035, "COBR_NOMOBRA": "MEJORAMIENTO", "DSOB_FECHINI": "/Date(1758690000000)/", "NCNS_MONTOSOLES": 5397819.64}],
        "brechas": [{"DES_BRECHA": "PORCENTAJE DE LOCALES", "DES_UM": "LOCAL EDUCATIVO", "VAL_CIERRE_BRECHA_F9": 1, "IND_CIE_BRE": "En Programación"}],
        "control": [], "sin_respuesta": ["paralizaciones"],
    }
    d = det.normalizar(crudos, [{"NUM_ANIO": "2026", "MTO_PIM": 3659753, "MTO_DEVEN": 3273265.68}], "2026-11-11")
    assert [m["mes"] for m in d["mensual"]] == [9, 10]
    assert d["fuentes"][0]["fuente"] == "Fondo de compensación regional - FONCOR"
    assert (d["contratos"][0]["objeto"], d["contratos"][0]["contratista"], d["contratos"][0]["fecha_convocatoria"]) == ("Obra", "Consorcio Carmen Alto", "2025-05-15")
    assert d["obras"][0]["codigo_infobras"] == "550035" and d["obras"][0]["fecha_inicio"] == "2025-09-24" and "ObraId=550035" in d["obras"][0]["enlace"]
    assert d["anual"] == [{"anio": 2026, "pia": 0.0, "pim": 3659753.0, "certificado": 0.0, "comprometido": 0.0, "devengado": 3273265.68, "girado": 0.0}]
    f = det.para_filtros(d)
    assert {k: f[k] for k in ("contratos_seace", "monto_contratado", "contratistas", "obra_infobras", "informes_control")} == {
        "contratos_seace": "Sí", "monto_contratado": "S/ 5,397,819.64", "contratistas": "Consorcio Carmen Alto", "obra_infobras": "Sí",
        "informes_control": "No"}
    # Las secciones del SSI que faltaban (2026-11-12): el objeto de la contratación, la fuente y la brecha.
    assert f["objeto_contratacion"] == "Obra" and f["brecha_etapa"] == "En Programación"
    assert f["fuente_financiamiento"] == "Fondo de compensación regional - FONCOR"
    # Lo que no respondió no dice «No».
    assert "obra_infobras" not in det.para_filtros({**d, "sin_respuesta": ["obras"]})


def test_el_tablero_de_varios_cui_cuadra_con_la_ficha():
    """Etapa 2 (2026-11-11): las mismas reglas que la ficha; un CUI sin el dato no suma 0 (se dice cuántos lo tienen)."""
    otro = {"anio_fiscal": "2026", "pim_anio": "S/ 1,000,000.00", "devengado_anio": "S/ 0.00", "pim_sin_devengado": "Sí", "funcion": "Transporte",
            "costo_actualizado": "S/ 2,000,000.00", "mef_detalle": {"anual": [{"anio": 2026, "pim": 1000000.0, "devengado": 0.0}]}}
    sin_datos = {"funcion": "Educación"}
    DATOS["mef_detalle"]["anual"] = [{"anio": 2025, "pim": 3233970.0, "devengado": 3233966.95}, {"anio": 2026, "pim": 3659753.0, "devengado": 3273265.68}]
    fichas = [{"id": 1, "clave": "2502788", "titulo": "I. E. Abraham Valdelomar", "provincia": "Huamanga", "datos": DATOS},
              {"id": 2, "clave": "2333003", "titulo": "Puente", "provincia": "Lucanas", "datos": otro},
              {"id": 3, "clave": "2160012", "titulo": "Sin datos", "provincia": "Huamanga", "datos": sin_datos}]
    t = lab.tablero(fichas, "2026-11-11")
    assert t["total"] == 3 and t["totales"]["pim_anio"] == {"suma": 4659753.0, "con_dato": 2}
    assert t["totales"]["avance_financiero_pct"]["valor"] == round(3273265.68 / 4659753.0 * 100, 2)
    alertas = {a["clave"]: a for a in t["alertas"]}
    assert alertas["pim_sin_devengado"]["ids"] == [2] and alertas["sobrecosto"]["ids"] == [1]
    assert t["alertas"][0]["nivel"] == "alta"
    funcion = next(d for d in t["dimensiones"] if d["campo"] == "funcion")
    assert [(g["valor"], g["cuantos"]) for g in funcion["items"]] == [("Educación", 2), ("Transporte", 1)]
    provincia = next(d for d in t["dimensiones"] if d["campo"] == "provincia")
    assert provincia["items"][0]["ids"] == [1, 3]
    assert t["anual"] == [{"anio": 2025, "pim": 3233970.0, "devengado": 3233966.95, "cuantos": 1}, {"anio": 2026, "pim": 4659753.0, "devengado": 3273265.68, "cuantos": 2}]
    assert [r["cui"] for r in t["ranking"]] == ["2333003", "2502788"]


def test_el_tablero_no_mezcla_anios_fiscales():
    """El PIM de un CUI cuyo último año fiscal es 2017 no se suma con el de 2026."""
    viejo = {"anio_fiscal": "2017", "pim_anio": "S/ 5,000,000.00", "devengado_anio": "S/ 1,000,000.00",
             "mef_detalle": {"anual": [{"anio": 2017, "pim": 5000000.0, "devengado": 1000000.0}]}}
    nuevo = {"anio_fiscal": "2026", "pim_anio": "S/ 2,000,000.00", "devengado_anio": "S/ 500,000.00"}
    t = lab.tablero([{"id": 1, "clave": "1", "titulo": "Viejo", "datos": viejo}, {"id": 2, "clave": "2", "titulo": "Nuevo", "datos": nuevo}], "2026-11-11")
    assert t["anios"] == ["2026"] and t["totales"]["pim_anio"] == {"suma": 2000000.0, "con_dato": 1}
    assert t["totales"]["avance_financiero_pct"]["valor"] == 25.0 and [r["cui"] for r in t["ranking"]] == ["2"]


def test_las_fuentes_del_laboratorio_van_en_apa():
    """2026-11-16 (qillqa/docs/decisiones.md §Toda fuente, en APA 7): la consulta del MEF del CUI y lo que calcula Qillqa."""
    del_mef, de_qillqa = lab.fuentes("2483904", "2026-11-12")
    assert del_mef.startswith("Ministerio de Economía y Finanzas. (s. f.). Sistema de Seguimiento de Inversiones (SSI): CUI 2483904. "
                              "Recuperado el 12 de noviembre de 2026, de https://ofi5.mef.gob.pe/")
    assert de_qillqa == f"Elaboración propia (regla de Qillqa) con datos de {del_mef}"
    ind = {i["clave"]: i for i in lab.indicadores({"costo_actualizado": "100", "devengado_acumulado": "10"}, del_mef, de_qillqa)}
    assert ind["costo_actualizado"]["fuente"] == del_mef and ind["avance_financiero_acumulado"]["fuente"] == de_qillqa
