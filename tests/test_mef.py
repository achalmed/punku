"""La consulta de inversiones del MEF (punku/mef.py): la traducción a la ficha y qué cambia (puras, sin red)."""
from punku import mef

MUESTRA = {"CODIGO_UNICO": 2483904, "NOMBRE_INVERSION": "MEJORAMIENTO DEL SERVICIO DE AGUA", "ESTADO": "ACTIVO", "SITUACION": "VIABLE",
           "ENTIDAD": "MINISTERIO DE VIVIENDA", "DES_UNIDAD_UEI": "UEI DEL PROGRAMA", "DES_UNIDAD_UF": "UF DEL MINISTERIO",
           "COSTO_ACTUALIZADO": 5769342.46, "MTO_VIABLE": 5446942.46, "PIM_ANO_VIGENTE": 1200000, "DEV_ANO_VIGENTE": 300000,
           "DEV_ACUMULADO": 394081.63, "ET_REGISTRADO": "SI", "FEC_APROB_ET": "/Date(1586827163000)/", "PORC_AVANCE_FIS": 35.5,
           "TIENE_F8": "SI", "CIERRE_REGISTRADO": "NO", "DES_VERIF": "0"}


def test_traducir():
    r = mef.traducir(MUESTRA, "2026-11-07")
    c = r["campos"]
    assert c["situacion_invierte"] == "ACTIVO · VIABLE"
    assert c["monto_inversion"] == "S/ 5,769,342.46" and c["pim"] == "S/ 1,200,000.00"
    assert c["devengado"] == "S/ 300,000.00 en el año · S/ 394,081.63 acumulado"
    assert c["estado_expediente"] == "Expediente técnico registrado (aprobado el 2020-04-14)"
    assert c["fase"] == "Ejecución" and c["avance_fisico"] == "35.5 %"
    assert r["enlace"].endswith("codigo=2483904&tipo=2")
    # La fuente en APA 7, con el día de la consulta y la URL entera (2026-11-16).
    assert r["fuente"] == ("Ministerio de Economía y Finanzas. (s. f.). Sistema de Seguimiento de Inversiones (SSI): CUI 2483904. "
                           "Recuperado el 7 de noviembre de 2026, de https://ofi5.mef.gob.pe/ssi/Ssi/Index?codigo=2483904&tipo=2")


def test_lo_del_mef_se_pone_al_dia_y_lo_del_equipo_no_se_pisa():
    actuales = {"nombre_proyecto": "Agua potable de Las Pampas (como lo llama el alcalde)", "pim": "S/ 0.00", "problemas": "x"}
    cambios = mef.cambios_mef(actuales, mef.traducir(MUESTRA, "2026-11-07")["campos"])
    assert "nombre_proyecto" not in cambios and "problemas" not in cambios
    assert cambios["pim"] == ("S/ 0.00", "S/ 1,200,000.00") and "unidad_ejecutora" in cambios


def test_la_ejecucion_por_anios_da_el_pim_y_el_devengado_del_anio_vigente():
    ejec = [{"NUM_ANIO": "2025", "MTO_PIA": 0, "MTO_PIM": 500000, "MTO_DEVEN": 500000, "MTO_CERT": 500000, "MTO_COMPROM": 500000, "MTO_GIRADO": 500000},
            {"NUM_ANIO": "2026", "MTO_PIA": 178859166, "MTO_PIM": 3924708, "MTO_DEVEN": 3458626.68, "MTO_CERT": 3920708, "MTO_COMPROM": 3920708, "MTO_GIRADO": 0}]
    d = {**MUESTRA, "FEC_INI_EJ": "01/01/26", "FEC_FIN_EJ": "02/05/27", "MODAL_EJEC": "ADMINISTRACIÓN DIRECTA", "BENEFICIARIO": 147624}
    d.pop("PIM_ANO_VIGENTE"); d.pop("DEV_ANO_VIGENTE")
    c = mef.traducir(d, "2026-11-07", ejec)["campos"]
    assert c["pim"] == "S/ 3,924,708.00 (2026)" and c["pia"] == "S/ 178,859,166.00 (2026)"
    assert c["devengado"] == "S/ 3,458,626.68 en 2026 · S/ 394,081.63 acumulado"
    assert c["avance_financiero"] == "88.1 % del PIM 2026" and c["plazo_ejecucion"] == "01/01/26 – 02/05/27"
    assert c["modalidad_ejecucion"] == "Administración directa" and c["beneficiarios"] == "147 624"
    # Sin ejecución por años ni PIM en la ficha, el PIM no se inventa.
    assert "pim" not in mef.traducir(d, "2026-11-07")["campos"]
    assert mef.anio_vigente([]) == {}


def test_fase():
    assert mef.fase_de({"CIERRE_REGISTRADO": "SI"}).startswith("Funcionamiento")
    assert mef.fase_de({"SITUACION": "VIABLE"}) == "Formulación y evaluación (viable)"
    assert mef.fase_de({}) == ""


def test_los_datos_separados_y_con_su_tipo():
    """2026-11-10 (fase 1 del plan de filtros): cada dato del MEF por separado; el cero y la falta de dato, distintos."""
    from punku import mef

    d = {"CODIGO_UNICO": "2502788", "ESTADO": "ACTIVO", "SITUACION": "VIABLE", "NIVEL": "GN", "SECTOR": "EDUCACION",
         "FUNCION": "EDUCACIÓN", "DES_PROGRAMA": "EDUCACIÓN BÁSICA", "MARCO": "INVIERTE", "IND_REG_PMI": "SI",
         "ES_CARTERA_PRIORIZADA": 0, "CIERRE_REGISTRADO": "NO", "TIENE_F12B": "SI", "TIENE_F8": "SI", "ET_REGISTRADO": "SI",
         "FEC_VIABLE": "/Date(1606004070000)/", "AVAN_FISICO": "7.55", "PORC_AVANCE_FIS": 0, "MTO_VIABLE": 39901815.71,
         "COSTO_ACTUALIZADO": 69216324.89, "FEC_INI_EJ": "01/08/23", "FEC_FIN_EJ": "31/12/37", "DEV_ACUMULADO": 7164121}
    ej = [{"NUM_ANIO": "2026", "MTO_PIA": 0, "MTO_PIM": 3659753, "MTO_DEVEN": 1829876.5, "MTO_GIRADO": 0}]
    c = mef.traducir(d, "2026-11-10", ej)["campos"]
    assert (c["estado_inversion"], c["situacion_viabilidad"], c["fase_ciclo"]) == ("Activo", "Viable", "Ejecución")
    assert c["nivel_gobierno"] == "Gobierno nacional" and c["marco"] == "Invierte.pe" and c["programa"] == "Educación básica"
    assert (c["expediente_tecnico"], c["programacion_multianual"], c["cartera_priorizada"], c["cierre_registrado"], c["formato_12b"]) == \
        ("Sí", "Sí", "No", "No", "Sí")
    assert "paralizada" not in c                                                    # el MEF no lo dijo: sin dato, no «No»
    assert (c["anio_fiscal"], c["pim_anio"], c["pia_anio"], c["devengado_anio"]) == ("2026", "S/ 3,659,753.00", "S/ 0.00", "S/ 1,829,876.50")
    assert c["avance_financiero_pct"] == "50.00" and c["avance_fisico_pct"] == "7.55"
    assert (c["fecha_inicio"], c["fecha_fin"], c["fecha_viabilidad"]) == ("2023-08-01", "2037-12-31", "2020-11-22")
    # Sin la ejecución por años, ni montos del año ni avance financiero (no son cero).
    sin = mef.traducir({**d, "AVAN_FISICO": "-1"}, "2026-11-10", [])["campos"]
    assert "pim_anio" not in sin and "avance_financiero_pct" not in sin and "avance_fisico_pct" not in sin


def test_el_catalogo_de_filtros_sale_de_lo_que_trae_la_consulta():
    """2026-11-11, Edison: «el catálogo maestro de filtros… las opciones deben proceder de los registros reales»: lo que la
    consulta trae lleno, con sus tildes y siglas; un 0 que el MEF usa como «no hay» no es un dato; lo que calcula Qillqa,
    aparte."""
    from punku import mef

    d = {"TIPO_FORMATO": "PROYECTO DE INVERSION", "FEC_REGISTRO": "/Date(1604386002000)/", "SECTOR": "EDUCACION", "FUNCION": "EDUCACIÓN",
         "DES_PROGRAMA": "EDUCACIÓN BÁSICA", "DES_SUB_PROGRAMA": "EDUCACIÓN SECUNDARIA", "NOMBRE_OPMI": "OPMI DEL GOBIERNO REGIONAL AYACUCHO",
         "DES_UNIDAD_UF": "REGION AYACUCHO-SEDE CENTRAL", "COSTO_ACTUALIZADO": 69216324.89, "MTO_VIABLE": 39901815.71, "BENEFICIARIO": 2159,
         "TIENE_F8": "SI", "FECHA_ULT_ACT_F12B": "/Date(1790449188000)/", "DES_CONVOCATORIA": "SI", "MTO_PMI_1": 0, "POR_VARIAC_VIAB": 0}
    anio = {"anio": 2026, "pia": 3000000, "pim": 3659753, "certificado": 3610235.7, "comprometido": 3610235.7, "devengado": 3273265.68}
    s = mef.separados(d, anio)
    assert (s["tipo_inversion"], s["sector"], s["opmi"], s["uf"]) == ("Proyecto de inversión", "Educación", "OPMI del Gobierno Regional Ayacucho",
                                                                       "Región Ayacucho-Sede Central")
    assert (s["fecha_registro"], s["fecha_ultimo_12b"], s["beneficiarios_num"], s["formato_08"], s["convocatoria_seace"]) == (
        "2020-11-03", "2026-09-26", "2159", "Sí", "Sí")
    assert (s["costo_sobre_viable"], s["variacion_costo_pct"], s["saldo_por_devengar"], s["pim_sin_devengado"]) == ("Sí", "73.47", "S/ 386,487.32", "No")
    assert "emergencia" not in s and "pmi_1" not in s
    # Sin PIM no hay «PIM sin devengado» que decir; con PIM y nada devengado, sí.
    assert "pim_sin_devengado" not in mef.separados(d, {**anio, "pim": 0})
    assert mef.separados(d, {**anio, "devengado": 0})["pim_sin_devengado"] == "Sí"
    assert mef.con_tildes("EDUCACION Y Region") == "EDUCACIÓN Y Región"


def test_la_modalidad_va_cada_una_aparte():
    from punku import mef

    assert mef.modalidades({"MODAL_EJEC": "ADMINISTRACIÓN INDIRECTA - POR CONTRATA,ADMINISTRACIÓN DIRECTA"}) == \
        "Administración directa; Administración indirecta - por contrata"
    assert mef.modalidades({"MODAL_EJEC": None}) == ""
