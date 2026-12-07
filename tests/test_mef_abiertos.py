"""Las inversiones del territorio en los datos abiertos del MEF (2026-11-11; punku/mef_abiertos.py) y los contratistas del
SEACE (punku/mef_detalle.py `contratistas_de`, punku/laboratorio_cui.py)."""
from punku import consolidados, laboratorio_cui, mef_abiertos
from punku.mef_detalle import contratistas_de, para_filtros

CABECERA = ('"NIVEL","SECTOR","ENTIDAD","CODIGO_UNICO","NOMBRE_INVERSION","NOMBRE_UEI","ESTADO","SITUACION","MONTO_VIABLE",'
            '"COSTO_ACTUALIZADO","FUNCION","MARCO","TIPO_INVERSION","DES_MODALIDAD","EXPEDIENTE_TECNICO","DEVEN_ACUMUL_ANIO_ANT",'
            '"DEV_ANIO_ACTUAL","PIA_ANIO_ACTUAL","PIM_ANIO_ACTUAL","AVANCE_FISICO","DEPARTAMENTO","PROVINCIA","DISTRITO","LATITUD",'
            '"LONGITUD","ULTIMO_DEVENGADO","FECHA_VIABILIDAD","ANIO_PROCESO"\n')
FILAS = (
    '"GL","GOBIERNOS LOCALES","MUNICIPALIDAD DISTRITAL DE AYAHUANCO","2502788","MEJORAMIENTO DEL SERVICIO\n EDUCATIVO",'
    '"UEI DE LA MUNICIPALIDAD","ACTIVO","VIABLE","1000.0","1200.0","EDUCACIÓN","INVIERTE","PROYECTO DE INVERSION",'
    '"ADMINISTRACIÓN DIRECTA,ADMINISTRACIÓN INDIRECTA - POR CONTRATA","SI","300.0","50.0","","200","40.0","AYACUCHO",'
    '"HUANTA","AYAHUANCO","-12.5","-74.3","202610","2026-01-09 00:00:00","2026"\n'
    '"GR","GOBIERNOS REGIONALES","GOBIERNO REGIONAL CUSCO","2700001","CREACION DE UN PUENTE","","ACTIVO","VIABLE","5.0","5.0",'
    '"TRANSPORTE","INVIERTE","INVERSIONES IOARR","ADMINISTRACIÓN DIRECTA","NO","0.0","0.0","","0","","CUSCO","CUSCO","CUSCO",'
    '"0.0","0.0","","",""\n'
    '"GN","EDUCACION","MINISTERIO","2700002","AMPLIACION","","ACTIVO","APROBADO","9.0","9.0","EDUCACIÓN","SNIP","PIP MENOR (SNIP)",'
    '"","NO","0.0","0.0","","0","","Ayacucho","HUAMANGA","AYACUCHO","0.0","0.0","","","2026"\n'
)


def test_las_lineas_conservan_el_salto_aunque_lleguen_partidas():
    texto = CABECERA + FILAS
    trozos = [texto[i:i + 7] for i in range(0, len(texto), 7)]
    assert "".join(mef_abiertos.lineas(trozos)) == texto
    assert all(x.endswith("\n") for x in mef_abiertos.lineas(trozos))


def test_quedan_solo_las_del_departamento_aunque_un_nombre_ocupe_dos_lineas():
    leidas = []
    filas = list(mef_abiertos.filas_del_departamento(mef_abiertos.lineas([CABECERA, FILAS]), "Ayacucho", leidas.append))
    assert [f["CODIGO_UNICO"] for f in filas] == ["2502788", "2700002"]
    assert "\n" in filas[0]["NOMBRE_INVERSION"]
    assert leidas  # el avance se informa al terminar


def test_una_fila_del_archivo_en_los_campos_de_la_ficha():
    fila = next(mef_abiertos.filas_del_departamento(mef_abiertos.lineas([CABECERA, FILAS]), "AYACUCHO"))
    d = mef_abiertos.fila_de(fila)
    assert d["cui"] == "2502788" and d["nombre"] == "Mejoramiento del servicio educativo"
    assert d["nivel_gobierno"] == "Gobierno local" and d["provincia"] == "Huanta" and d["marco"] == "Invierte.pe"
    assert d["modalidad_ejecucion"] == "Administración directa; Administración indirecta - por contrata"
    assert d["pim_anio"] == "S/ 200.00" and d["devengado_anio"] == "S/ 50.00" and d["devengado_acumulado"] == "S/ 350.00"
    assert d["avance_financiero_pct"] == "25.00" and d["pim_sin_devengado"] == "No" and d["anio_fiscal"] == "2026"
    assert d["ultimo_devengado"] == "2026-10" and d["fecha_viabilidad"] == "2026-01-09" and d["latitud"] == "-12.5"
    assert "pia_anio" not in d  # vacío en el archivo: no se inventa


def test_sin_pim_no_hay_avance_ni_pim_sin_devengado_y_las_coordenadas_en_cero_no_se_toman():
    filas = list(mef_abiertos.filas_del_departamento(mef_abiertos.lineas([CABECERA, FILAS]), "ayacucho"))
    d = mef_abiertos.fila_de(filas[1])
    assert "avance_financiero_pct" not in d and "pim_sin_devengado" not in d and "latitud" not in d
    assert d["pim_anio"] == "S/ 0.00" and d["tipo_inversion"] == "PIP menor (SNIP)"


def test_las_filas_del_territorio_dicen_si_tienen_ficha_y_a_donde_llevan():
    filas = consolidados.filas_territorio([{"cui": "2502788", "modalidad_ejecucion": "A; B", "consulta_mef": "https://mef/2502788"},
                                           {"cui": "2700002", "consulta_mef": "https://mef/2700002"}], {"2502788": 7})
    assert filas[0]["en_qillqa"] == "Sí" and filas[0]["ficha"] == 7 and filas[0]["_enlace"] == "/recibidos?vista=casos&caso=7"
    assert filas[0]["modalidad_ejecucion"] == ["A", "B"]
    assert filas[1]["en_qillqa"] == "No" and filas[1]["_enlace"] == "https://mef/2700002"


def test_la_fuente_del_territorio_suma_el_pim_de_un_solo_anio():
    fuente = next(f for f in consolidados.fuentes_declaradas() if f.clave == "inversiones_territorio")
    assert fuente.campo("pim_anio").periodo == "anio_fiscal" and fuente.campo("costo_actualizado").periodo == ""


def test_los_contratistas_una_vez_por_ruc():
    detalle = {"contratos": [{"contratista": "Consorcio Sur", "ruc": "20100"}, {"contratista": "CONSORCIO SUR S.A.C.", "ruc": "20100"},
                             {"contratista": "Obras del Centro", "ruc": "20200"}, {"contratista": ""}]}
    assert contratistas_de(detalle) == "Consorcio Sur; Obras del Centro"
    assert para_filtros(detalle)["contratistas"] == "Consorcio Sur; Obras del Centro"
    assert "contratistas" not in para_filtros({"contratos": []})


def test_el_tablero_cuenta_cada_cui_en_cada_contratista():
    fichas = [{"id": 1, "clave": "1", "titulo": "A", "datos": {"anio_fiscal": "2026", "pim_anio": "S/ 100.00", "devengado_anio": "S/ 50.00",
                                                                "contratistas": "Consorcio Sur; Obras del Centro"}},
              {"id": 2, "clave": "2", "titulo": "B", "datos": {"anio_fiscal": "2026", "pim_anio": "S/ 10.00", "devengado_anio": "S/ 0.00",
                                                                "mef_detalle": {"contratos": [{"contratista": "Consorcio Sur", "ruc": "1"}]}}},
              {"id": 3, "clave": "3", "titulo": "C", "datos": {}}]
    dim = next(d for d in laboratorio_cui.tablero(fichas, "2026-11-11")["dimensiones"] if d["campo"] == "contratistas")
    por = {i["valor"]: i for i in dim["items"]}
    assert por["Consorcio Sur"]["ids"] == [1, 2] and por["Consorcio Sur"]["pim"] == 110
    assert por["Obras del Centro"]["ids"] == [1] and por["(sin dato)"]["ids"] == [3]


def test_solo_se_trae_un_archivo_nuevo():
    assert mef_abiertos.hay_archivo_nuevo("2026-11-11T19:00:00+00:00", "2026-11-10T19:03:05+00:00")
    assert not mef_abiertos.hay_archivo_nuevo("2026-11-10T19:03:05+00:00", "2026-11-10T19:03:05+00:00")
    assert not mef_abiertos.hay_archivo_nuevo("", "2026-11-10T19:03:05+00:00")  # el MEF no respondió
    assert mef_abiertos.hay_archivo_nuevo("2026-11-10T19:03:05+00:00", "")      # nunca se trajo
    assert mef_abiertos.fecha_iso("Tue, 10 Nov 2026 19:03:05 GMT") == "2026-11-10T19:03:05+00:00"


def test_el_manifiesto_lanza_la_puesta_al_dia():
    from punku.manifiesto import MANIFIESTO

    assert any(getattr(t, "__name__", "") == "_datos_abiertos" for t in MANIFIESTO.tareas)
