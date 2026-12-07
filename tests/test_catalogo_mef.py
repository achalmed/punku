"""El catálogo de filtros de un CUI (punku/catalogo_mef.py, 2026-11-12): la jerarquía de la ficha del SSI del MEF, en la
fuente «casos» del Generador (el panel de la izquierda) y, con las mismas palabras, en la lista de casos (filtrosCui.ts)."""
import re
from pathlib import Path

from tiqsi import facetas as fc

from punku import catalogo_mef as m
from punku.consolidados import fuentes_declaradas

TS = Path(__file__).resolve().parents[1] / "web/src/componentes/casos/filtrosCui.ts"
# Las claves que la lista de casos arma aparte (facetasCasos.ts `registroDeFicha`).
ALIAS = {"clave": "cui", "estado_inversion": "estado", "situacion_viabilidad": "situacion", "fase_ciclo": "fase",
         "expediente_tecnico": "expediente", "pim_anio": "pim", "devengado_anio": "devengado", "avance_financiero_pct": "avance_financiero"}


def test_el_catalogo_esta_bien_y_en_el_orden_de_la_ficha():
    assert m.errores() == []
    secciones = [s for _, ss in m.GRUPOS for s in ss]
    assert "IV. DETALLE POR UNIDAD EJECUTORA PRESUPUESTAL (S/)" in secciones and "I. INFORMACIÓN FINANCIERA (S/)" in secciones


def test_la_fuente_casos_ofrece_el_catalogo_con_sus_grupos_aunque_no_se_muestre():
    casos = next(f for f in fuentes_declaradas() if f.clave == "casos")
    assert casos.errores() == []
    filas = [{"_id": 1, "clave": "2502788", "datos_estado_inversion": "Activo", "datos_opmi": "OPMI A", "datos_pim_anio": "S/ 3,659,753.00",
              "datos_situacion_viabilidad": "Viable", "departamento": "Ayacucho", "provincia": "Huamanga", "semaforo": "verde"},
             {"_id": 2, "clave": "2623312", "datos_estado_inversion": "Desactivado temporal", "datos_opmi": "OPMI B", "datos_pim_anio": None,
              "datos_situacion_viabilidad": "Viable", "departamento": "Ayacucho", "provincia": "Huanta", "semaforo": "rojo"}]
    fs = fc.facetas_de(casos, filas, claves=["titulo", "semaforo"])
    por = {f["clave"]: f for f in fs}
    assert [f["clave"] for f in fs][:3] == ["clave", "datos_estado_inversion", "datos_opmi"]
    assert por["datos_opmi"]["grupo"] == "Datos Generales" and por["datos_opmi"]["seccion"] == "I. INSTITUCIONALIDAD"
    assert por["datos_pim_anio"]["seccion"] == "I. INFORMACIÓN FINANCIERA (S/)" and por["datos_pim_anio"]["tipo"] == "rango"
    assert por["datos_estado_inversion"]["etiqueta"] == "Estado de la inversión"
    assert por["provincia"]["padre"] == "departamento" and por["provincia"]["grupo"] == "Lugar"
    assert "datos_situacion_viabilidad" not in por            # un solo valor: no sirve para filtrar
    assert por["semaforo"]["grupo"] == "Datos"                # fuera del catálogo: solo porque se muestra
    elegidas = fc.filtrar(filas, fs, {"datos_estado_inversion": {"valores": ["Activo"]}})
    assert [r["_id"] for r in elegidas] == [1]
    # La columna conserva su etiqueta; el filtro lleva la oficial.
    assert casos.campo("datos_expediente_tecnico").etiqueta == "Expediente técnico registrado (MEF)"


def test_la_lista_de_casos_dice_lo_mismo_que_el_servidor():
    texto = TS.read_text(encoding="utf-8")
    constantes = dict(re.findall(r"^const (\w+) = '([^']*)'$", texto, re.M))
    ts = {}
    for linea in re.findall(r"^  \{ clave: .*\},$", texto, re.M):
        clave = re.search(r"clave: '([^']+)'", linea).group(1)
        etiqueta = re.search(r"etiqueta: '([^']+)'", linea).group(1)
        grupo = constantes[re.search(r"grupo: (\w+)", linea).group(1)]
        s = re.search(r"seccion: (\w+)", linea)
        ts[clave] = (etiqueta, grupo, constantes[s.group(1)] if s else "")
    esperado = [ALIAS.get(f.clave, f.clave) for f in m.CATALOGO if f.clave != "interes"]
    assert list(ts) == esperado
    for f in m.CATALOGO:
        if f.clave != "interes":
            assert ts[ALIAS.get(f.clave, f.clave)] == (f.etiqueta, f.grupo, f.seccion), f.clave


def test_las_secciones_que_faltaban_salen_del_detalle_del_ssi():
    """2026-11-12: específicas, unidades ejecutoras, fuentes, brecha, FONIPREL, objeto de la contratación y OxI."""
    from punku import mef_detalle

    crudos = {
        "especificas": [{"NUM_ANIO": "2025", "COD_ESPECIFICA": "2.6.22.2", "DES_ESPECIFICA": None, "MTO_DEVEN": 10},
                        {"NUM_ANIO": "2026", "COD_ESPECIFICA": "2.6.81.3", "DES_ESPECIFICA": "ELABORACION DE EXPEDIENTES TECNICOS", "MTO_DEVEN": 5},
                        {"NUM_ANIO": "2026", "COD_ESPECIFICA": "2.6.22.2", "MTO_DEVEN": 3}],
        "unidades": [{"DES_UEP": "REGION AYACUCHO-SEDE CENTRAL", "MTO_DEVEN": 7164121}],
        "fuentes": [{"NUM_ANIO": "2026", "DES_FUENTE_FINANC": "RECURSOS DETERMINADOS", "DES_UEP": "X"}],
        "brechas": [{"DES_BRECHA": "PORCENTAJE DE LOCALES", "IND_CIE_BRE": "En Programación"}],
        "foniprel": [{"CODIGO_UNICO": 0, "DES_CONVOCATORIA": None, "ID_PRODUCTO": 0}],
        "oxi": [],
        "contratos": [{"OBJETO_CONTRATAC": "OBRA", "NOM_CONTRATISTA": "A"}, {"OBJETO_CONTRATAC": "BIEN", "NOM_CONTRATISTA": "B"},
                      {"OBJETO_CONTRATAC": "Obra", "NOM_CONTRATISTA": "A"}],
        "sin_respuesta": [],
    }
    d = mef_detalle.para_filtros(mef_detalle.normalizar(crudos))
    assert d["especificas_gasto"] == "2.6.22.2; 2.6.81.3 Elaboración de expedientes técnicos"
    assert d["unidad_ejecutora_presupuestal"] == "Región Ayacucho-Sede Central"
    assert d["fuente_financiamiento"] == "Recursos determinados"
    assert d["brecha_indicador"] == "Porcentaje de locales" and d["brecha_etapa"] == "En Programación"
    assert d["foniprel"] == "No" and "foniprel_ganador" not in d       # la fila vacía del servicio no es una convocatoria
    assert d["objeto_contratacion"] == "Obra; Bienes"
    assert d["obras_por_impuestos"] == "No"
    # Lo que no respondió no dice «No».
    sin = mef_detalle.para_filtros(mef_detalle.normalizar({"sin_respuesta": ["foniprel", "oxi", "contratos"]}))
    assert "foniprel" not in sin and "obras_por_impuestos" not in sin and "objeto_contratacion" not in sin
