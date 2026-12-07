"""tests/test_oficios_cui.py — los modelos de oficio de un CUI (punku/oficios_cui.py y modelos_oficio.yml): el catálogo se
lee entero, el monto va en letras, un párrafo sin su dato no se escribe, el lugar lleva su artículo, los sugeridos salen de
la situación del CUI y el reiterativo solo se ofrece con un oficio previo."""
from punku import oficios_cui as o

HOY = "2026-11-08"


def _ficha(**datos):
    base = {"nombre_proyecto": "Mejoramiento del servicio educativo de la I. E. N° 1", "situacion_invierte": "Activo · viable",
            "fase": "Ejecución", "estado_expediente": "Expediente técnico registrado", "monto_despacho": "S/ 14,000,000.00",
            "presupuesto_propuesto": "2027", "consulta_mef": "2026-11-07 · ACTIVO"}
    base.update(datos)
    return {"clave": "2502788", "titulo": "Proyecto 2502788", "entidad": "Gobierno Regional de Ayacucho", "departamento": "Ayacucho",
            "provincia": "Huamanga", "distrito": "Carmen Alto", "datos": {k: v for k, v in base.items() if v is not None}, "documentos": []}


def test_el_catalogo_completo():
    cat = o.catalogo()
    assert list(cat["modelos"]) == ["credito_suplementario", "presupuesto", "financiamiento", "informacion", "seguimiento",
                                    "reactivacion", "control", "reiterativo"]
    for clave, m in cat["modelos"].items():
        assert m["nombre"] and m["descripcion"] and m["asunto"] and m["parrafos"], clave
        assert m["destino"] in ("entidad", *cat["destinos"]), clave
        assert m["parrafos"][-1] == "{cierre}", clave
        assert "—" not in str(m) and "–" not in str(m), clave   # sin rayas (redacción de la casa)


def test_el_monto_en_letras():
    assert o.monto_en_letras(14_000_000) == "CATORCE MILLONES Y 00/100 SOLES"     # como en el oficio de los articulados
    assert o.monto_en_letras(27_165_634.16) == "VEINTISIETE MILLONES CIENTO SESENTA Y CINCO MIL SEISCIENTOS TREINTA Y CUATRO Y 16/100 SOLES"
    assert o.monto_en_letras(1_000_000) == "UN MILLÓN Y 00/100 SOLES"
    assert o.monto_en_letras(21_001.5) == "VEINTIÚN MIL UNO Y 50/100 SOLES"
    assert o.numero_en_letras(100) == "cien" and o.numero_en_letras(101) == "ciento uno"


def test_el_lugar_con_su_articulo():
    assert o.lugares({"distrito": "Tambo", "provincia": "La Mar", "departamento": "Ayacucho"}) == (
        "en el distrito de Tambo, provincia de La Mar, departamento de Ayacucho", "del distrito de Tambo, provincia de La Mar, departamento de Ayacucho")
    assert o.lugares({"provincia": "Huamanga"}) == ("en la provincia de Huamanga", "de la provincia de Huamanga")
    assert o.lugares({}) == ("", "")


def test_un_parrafo_sin_su_dato_no_se_escribe():
    assert o.llenar("CUI N° {cui}", {"cui": "1"}) == "CUI N° 1"
    assert o.llenar("PIM {pim}", {"pim": ""}) is None
    m = {x["clave"]: x for x in o.modelos_para(_ficha(), HOY)}["credito_suplementario"]
    assert not any("PIM" in p for p in m["parrafos"])        # la ficha no trae ejecución: no se inventa
    assert any("hasta por la suma de S/ 14,000,000.00 (CATORCE MILLONES Y 00/100 SOLES)" in p for p in m["parrafos"])
    assert any("la población del distrito de Carmen Alto" in p for p in m["parrafos"])
    sin_monto = {x["clave"]: x for x in o.modelos_para(_ficha(monto_despacho=None), HOY)}["credito_suplementario"]
    assert not any("hasta por la suma" in p for p in sin_monto["parrafos"])


def test_los_destinatarios():
    ms = {x["clave"]: x for x in o.modelos_para(_ficha(), HOY)}
    assert ms["informacion"]["entidad"] == "Gobierno Regional de Ayacucho" and ms["informacion"]["cargo"] == "Gobernador regional"
    assert ms["presupuesto"]["entidad"] == "Ministerio de Economía y Finanzas" and ms["presupuesto"]["nombre"] == "Priorización en el Presupuesto 2027"
    assert ms["reactivacion"]["con_copia"] == "Contraloría General de la República"
    assert ms["control"]["entidad"] == "Contraloría General de la República"
    assert all(m["destinatario"] == "" for m in ms.values())   # el nombre lo pone la persona (Directorio)
    assert o.cargo_de("Municipalidad Distrital de Tambillo") == "Alcalde" and o.cargo_de("Ministerio de Educacion") == "Ministro"


def test_los_sugeridos_por_la_situacion():
    primero = lambda ficha: [(m["clave"], m["motivo"]) for m in o.modelos_para(ficha, HOY) if m["sugerido"]]  # noqa: E731
    assert primero(_ficha()) == [("credito_suplementario", "viable, con expediente técnico, y propuesto para el Presupuesto 2027"),
                                 ("presupuesto", "propuesto para el Presupuesto 2027")]
    assert primero(_ficha(situacion_invierte="Activo · viable · PARALIZADA"))[0] == ("reactivacion", "la obra está paralizada")
    sin_et = primero(_ficha(estado_expediente="Sin expediente técnico registrado", pim="S/ 87,702.00 (2026)", avance_financiero="0.0 % del PIM 2026"))
    assert sin_et == [("presupuesto", "propuesto para el Presupuesto 2027"), ("seguimiento", "PIM 2026 con 0,0 % devengado (puede revertir)"),
                      ("informacion", "sin expediente técnico registrado")]
    # Los no sugeridos siguen, en el orden del catálogo; el reiterativo no aparece sin oficio previo.
    claves = [m["clave"] for m in o.modelos_para(_ficha(), HOY)]
    assert claves == ["credito_suplementario", "presupuesto", "financiamiento", "informacion", "seguimiento", "reactivacion", "control"]


def test_el_reiterativo_con_el_oficio_previo():
    ficha = {**_ficha(), "documentos": [{"ref": "doc:9", "numero": "Oficio N° 0152-2026-2027", "estado": "ENVIADO"},
                                         {"ref": "doc:3", "numero": "Oficio N° 0100-2026-2027", "estado": "ARCHIVADO"},
                                         {"ref": "doc:12", "numero": "Borrador sin número", "estado": "BORRADOR"}]}
    ms = {m["clave"]: m for m in o.modelos_para(ficha, HOY)}
    assert ms["reiterativo"]["sugerido"] and ms["reiterativo"]["referencia"] == "Oficio N° 0152-2026-2027"
    assert "mediante el Oficio N° 0152-2026-2027" in ms["reiterativo"]["parrafos"][0]
    solo_borrador = {**_ficha(), "documentos": [{"ref": "doc:12", "numero": "Borrador sin número", "estado": "BORRADOR"}]}
    assert "reiterativo" not in [m["clave"] for m in o.modelos_para(solo_borrador, HOY)]


def test_el_cuadro_de_varios_cui():
    fichas = [_ficha(), {**_ficha(monto_despacho="S/ 1,000,000.00"), "clave": "2519492", "distrito": "Tambo"},
              {**_ficha(monto_despacho=None), "clave": "2333003"}]
    t = o.cuadro(fichas)
    assert t["type"] == "table" and t["attrs"]["anchos"] == "contenido"
    texto = lambda celda: celda["content"][0]["content"][0]["text"]  # noqa: E731
    filas = [[texto(c) for c in f["content"]] for f in t["content"]]
    assert filas[0] == ["N°", "Distrito", "Proyecto de inversión", "Código único de inversión", "Monto (S/)"]
    assert filas[1][0] == "1" and filas[1][3] == "2502788" and filas[1][4] == "14,000,000.00"
    assert filas[2][1] == "Tambo" and filas[2][4] == "1,000,000.00"
    # Sin monto de la relación, el del MEF; sin ninguno, «—» y no suma.
    assert filas[3][4] == "—"
    assert filas[-1] == ["Total", "15,000,000.00"] and t["content"][-1]["content"][0]["attrs"]["colspan"] == 4


def test_los_modelos_de_varios_cui():
    fichas = [_ficha(), {**_ficha(estado_expediente="Sin expediente técnico registrado"), "clave": "2519492"}]
    ms = {m["clave"]: m for m in o.modelos_varios_para(fichas, HOY, "Ayacucho")}
    assert list(ms) == ["credito_suplementario", "presupuesto", "informacion"]
    c = ms["credito_suplementario"]
    assert c["asunto"] == "Solicito considerar el financiamiento de proyectos de inversión de la región Ayacucho en el marco del crédito suplementario"
    assert c["entidad"] == "Comisión de Presupuesto y Cuenta General de la República de la Cámara de Diputados"
    assert any("los 2 proyectos de inversión" in p and "S/ 28,000,000.00 (VEINTIOCHO MILLONES Y 00/100 SOLES)" in p
               and "1 de ellos cuentan con viabilidad" in p for p in c["antes"])
    assert c["despues"][-1] == o.catalogo()["cierre"]
    assert ms["presupuesto"]["nombre"] == "Priorización en el Presupuesto 2027"
    # La entidad común: si todos son de la misma, el pedido de información va a ella.
    assert ms["informacion"]["entidad"] == "Gobierno Regional de Ayacucho" and ms["informacion"]["cargo"] == "Gobernador regional"
    otra = {**_ficha(), "clave": "1", "entidad": "Municipalidad Distrital de Tambo", "departamento": "Lima"}
    mezcla = {m["clave"]: m for m in o.modelos_varios_para([fichas[0], otra], HOY, "Ayacucho")}
    assert mezcla["informacion"]["entidad"] == "" and "región Ayacucho" in mezcla["credito_suplementario"]["asunto"]


def test_sin_condicion_el_parrafo_queda():
    assert o.llenar("Total {total}. {condicion}", {"total": "S/ 1.00", "condicion": ""}) == "Total S/ 1.00."



def test_el_cuadro_con_las_columnas_elegidas():
    fichas = [_ficha(), {**_ficha(monto_despacho="S/ 1,000,000.00"), "clave": "2519492", "distrito": "Tambo", "provincia": "La Mar"}]
    texto = lambda celda: (celda["content"][0].get("content") or [{"text": ""}])[0]["text"]  # noqa: E731
    t = o.cuadro(fichas, ["cui", "provincia", "monto", "fase", "nada", "cui"])
    filas = [[texto(c) for c in f["content"]] for f in t["content"]]
    assert filas[0] == ["N°", "Código único de inversión", "Provincia", "Monto (S/)", "Fase"]
    # El total ocupa hasta la primera columna que suma; lo que sigue y no suma, vacío.
    assert filas[-1] == ["Total", "15,000,000.00", ""] and t["content"][-1]["content"][0]["attrs"]["colspan"] == 3
    # Sin columnas que sumen, no hay fila de total; sin columnas, las de siempre.
    assert [texto(c) for c in o.cuadro(fichas, ["distrito"])["content"][-1]["content"]][1] == "Tambo"
    assert o.columnas_validas([]) == ["distrito", "proyecto", "cui", "monto"]
    v = o.vista_previa(fichas)
    assert v[1]["cui"] == "2519492" and v[1]["monto"] == "1,000,000.00" and set(o.COLUMNAS_CUADRO) <= set(v[0])


def test_los_destinos_de_varios_cui():
    fichas = [_ficha(), {**_ficha(), "clave": "2519492"}]
    ms = {m["clave"]: m for m in o.modelos_varios_para(fichas, HOY, "Ayacucho")}
    p = ms["presupuesto"]
    assert p["destino"] == "comision_presupuesto" and "Cámara de Diputados" in p["entidad"] and p["cargo"] == "Presidente"
    nombres = [d["nombre"] for d in p["destinos"]]
    assert nombres[:2] == ["Comisión de Presupuesto (Cámara de Diputados)", "Ministerio de Economía y Finanzas"]
    assert any(d["entidad"].startswith("Gobierno Regional de ") for d in p["destinos"])


def test_las_columnas_del_oficio_en_la_fuente_casos_siguen_la_regla_del_cuadro():
    """2026-11-12: la tabla vinculada a un oficio con varios CUI usa `monto_oficio`, `entidad_oficio` y `proyecto_oficio` de la
    fuente «casos»: el monto de la entidad o, si falta, el del MEF; la unidad ejecutora o la entidad; el nombre del MEF o el título."""
    from punku.consolidados import columnas_oficio

    sin_despacho = {"titulo": "Pistas", "entidad": "Municipalidad Distrital de Apata",
                    "datos": {"monto_inversion": "14,507,966.11", "unidad_ejecutora": "UEI de la Municipalidad Distrital de Apata"}}
    assert columnas_oficio(sin_despacho) == {"monto_oficio": 14507966.11, "entidad_oficio": "UEI de la Municipalidad Distrital de Apata",
                                             "proyecto_oficio": "Pistas"}
    con_despacho = {"titulo": "x", "entidad": "MTC", "datos": {"monto_despacho": 33018214.34, "monto_inversion": 1, "nombre_proyecto": "Camino"}}
    assert columnas_oficio(con_despacho) == {"monto_oficio": 33018214.34, "entidad_oficio": "MTC", "proyecto_oficio": "Camino"}
    assert columnas_oficio({"datos": {}}) == {"monto_oficio": None, "entidad_oficio": None, "proyecto_oficio": None}


def test_el_monto_del_oficio_es_el_costo_total_actualizado_de_la_fase_de_ejecucion():
    """2026-11-12, Edison: los montos de los documentos son el «Costo total de la inversión actualizado (a+b+c+d)» del SSI
    (MTO_F8_C); sin formato 8, la relación de la entidad; si no, el costo según el MEF."""
    from punku.consolidados import columnas_oficio
    from punku.mef import separados

    assert separados({"MTO_F8_C": 14595013.91, "COSTO_ACTUALIZADO": 14507966.11}, {})["costo_total_actualizado"] == "S/ 14,595,013.91"
    assert not separados({"MTO_F8_C": 0}, {}).get("costo_total_actualizado")
    con_f8 = {"datos": {"costo_total_actualizado": "S/ 14,595,013.91", "monto_despacho": 1, "monto_inversion": "14,507,966.11"}}
    assert columnas_oficio(con_f8)["monto_oficio"] == 14595013.91
    sin_f8 = {"datos": {"monto_despacho": 2, "monto_inversion": 3}}
    assert columnas_oficio(sin_f8)["monto_oficio"] == 2


def test_los_costos_de_la_ficha_del_ssi_que_se_ignoraban():
    """2026-11-12 (Edison: «no puede ser que esos datos se estén ignorando»): el costo total viable (a+b) y su control
    concurrente (b) de formulación; el control concurrente (b), las controversias (c) y la carta fianza (d) de ejecución, con
    su cero cuando la ficha dice 0.00 (solo si hay formato 8); el código SNIP. Con los números del CUI 2413414."""
    from punku.mef import separados

    d = {"MTO_VIABLE": 10940009.93, "MTO_TOT_VIAB": 10940009.93, "MTO_CCONCURR_FYE": 0, "COSTO_ACTUALIZADO": 32416497.52,
         "MTO_F8_C": 33018214.34, "MTO_CCONCURR_EJE": 601716.82, "MTO_LAUDO": 0, "MTO_CartFza": 0, "COD_SNIP": "2413414"}
    s = separados(d, {})
    assert s["costo_total_viable"] == "S/ 10,940,009.93" and s["control_concurrente_viable"] == "S/ 0.00"
    assert s["control_concurrente"] == "S/ 601,716.82" and s["costo_controversias"] == "S/ 0.00" and s["carta_fianza"] == "S/ 0.00"
    assert s["codigo_snip"] == "2413414"
    # El total suma las controversias y la carta fianza a MTO_F8_C (que ya es a+b), como la ficha del SSI (CUI 2194679).
    from punku.mef import costo_total_actualizado
    assert costo_total_actualizado({"MTO_F8_C": 224203116.46, "MTO_LAUDO": 34808.89, "MTO_CartFza": 0}) == 224237925.35
    # Sin formato 8, la ficha no muestra los costos de ejecución: no se inventan ceros.
    sin_f8 = separados({"MTO_VIABLE": 5, "MTO_TOT_VIAB": 5, "MTO_CCONCURR_FYE": 0, "MTO_CCONCURR_EJE": 0, "COD_SNIP": "0"}, {})
    assert not sin_f8.get("control_concurrente") and not sin_f8.get("carta_fianza") and not sin_f8.get("codigo_snip")


def test_lo_que_la_ficha_del_ssi_muestra_de_otras_consultas():
    """2026-11-12: el decreto de emergencia (DES_EXCEPCION, como el SSI), el avance y el saldo acumulados sobre el costo total,
    el primer y el último devengado, la alerta de pérdida de viabilidad y el aviso de cierre."""
    from punku import mef_detalle
    from punku.mef import separados

    base = {"CODIGO_UNICO": "2194679", "MTO_F8_C": 224203116.46, "MTO_LAUDO": 34808.89, "MTO_CartFza": 0, "DEV_ACUMULADO": 100000000}
    s = separados(base, {})
    assert s["emergencia"] == "No" and not s.get("decreto_emergencia")
    assert s["avance_acumulado_pct"] == "44.6" and s["saldo_acumulado"] == "S/ 124,237,925.35"
    s2 = separados({**base, "DES_EXCEPCION": "D.S. N° 001-2026-PCM"}, {})
    assert s2["emergencia"] == "Sí" and s2["decreto_emergencia"] == "D.S. N° 001-2026-PCM"
    crudos = {"mensual": [{"NUM_ANIO": "2024", "COD_MES": "3", "MTO_DEVEN": 0}, {"NUM_ANIO": "2024", "COD_MES": "5", "MTO_DEVEN": 10},
                          {"NUM_ANIO": "2026", "COD_MES": "10", "MTO_DEVEN": 5}],
              "alertas_viabilidad": [{"DES_ALERTA_VIAB": "PERDIÓ VIGENCIA"}],
              "brechas": [{"DES_BRECHA": "Porcentaje", "DES_GLOSA_PEND": "Registre el cierre", "NUM_DIAS_PEND": 30}]}
    det = mef_detalle.normalizar(crudos)
    f = mef_detalle.para_filtros(det)
    assert f["primer_devengado"] == "2024-05" and f["ultimo_devengado"] == "2026-10"
    assert f["alerta_viabilidad"] and "vigencia" in f["alerta_viabilidad"].lower()
    assert f["aviso_cierre"].startswith("Registre el cierre") and "(30 días)" in f["aviso_cierre"]
    assert "alertas_viabilidad" in mef_detalle.SERVICIOS
