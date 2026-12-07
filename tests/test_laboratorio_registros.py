"""El mismo laboratorio para lo que no es un CUI (2026-11-11; punku/laboratorio_registros.py): los oficios enviados, los
recibidos y las acciones de un caso, con las filas del Generador."""
from punku import laboratorio_registros as lab

OFICIOS = [
    {"_id": 1, "numero": "OF-1", "asunto": "Pide informe", "entidad": "Gobierno Regional", "situacion": "vencido", "situacion_etiqueta": "Vencido sin respuesta",
     "dias_para_vencer": -40, "con_respuesta": False, "casos": ["Pedido de información P1"], "estado": "firmado", "_enlace": "/documentos/1"},
    {"_id": 2, "numero": "OF-2", "asunto": "Reitera", "entidad": "Gobierno Regional", "situacion": "vencido", "situacion_etiqueta": "Vencido sin respuesta",
     "dias_para_vencer": -5, "con_respuesta": False, "casos": [], "estado": "firmado", "_enlace": "/documentos/2"},
    {"_id": 3, "numero": "OF-3", "asunto": "Consulta", "entidad": "Municipalidad", "situacion": "respondido", "situacion_etiqueta": "Respondido",
     "dias_para_vencer": -2, "con_respuesta": True, "primera_respuesta": "2026-11-01", "casos": ["Pedido de información P1"], "estado": "firmado",
     "_enlace": "/documentos/3"},
    {"_id": 4, "numero": "OF-4", "asunto": "Otro", "entidad": None, "situacion": "por_vencer", "situacion_etiqueta": "Por vencer",
     "dias_para_vencer": 2, "con_respuesta": False, "casos": [], "estado": "firmado", "_enlace": "/documentos/4"},
]


def test_el_tablero_de_los_oficios_cuenta_respondidos_y_vencidos():
    t = lab.tablero_oficios(OFICIOS)
    tarjetas = {c["etiqueta"]: c for c in t["tarjetas"]}
    assert t["total"] == 4 and tarjetas["Respondidos"]["valor"] == "1" and tarjetas["Respondidos"]["proporcion"] == 0.25
    assert tarjetas["Vencidos sin respuesta"]["valor"] == "2" and tarjetas["Vencidos sin respuesta"]["detalle"] == "mediana 22 días"
    assert tarjetas["Oficios"]["detalle"] == "a 2 entidades"
    alertas = {a["clave"]: a for a in t["alertas"]}
    assert alertas["vencido"]["ids"] == ["1", "2"] and alertas["por_vencer"]["ids"] == ["4"]
    assert t["ranking"]["ids"] == ["1", "2"]  # el que venció hace más tiempo, primero
    assert t["registros"]["1"]["detalle"] == "Gobierno Regional · venció hace 40 días" and t["registros"]["3"]["detalle"].endswith("2026-11-01")


def test_la_distribucion_por_entidad_y_por_caso_cuadra_con_la_tabla():
    t = lab.tablero_oficios(OFICIOS)
    por = {d["campo"]: {i["valor"]: i for i in d["items"]} for d in t["dimensiones"]}
    assert por["entidad"]["Gobierno Regional"]["cuantos"] == 2 and por["entidad"]["Gobierno Regional"]["parte"] == 0
    assert por["entidad"]["(sin dato)"]["ids"] == ["4"]
    assert list(por["entidad"])[-1] == "(sin dato)"
    assert por["casos"]["Pedido de información P1"]["cuantos"] == 2 and por["casos"]["Pedido de información P1"]["parte"] == 1
    assert sum(i["cuantos"] for i in por["situacion_etiqueta"].values()) == 4


RECIBIDOS = [
    {"_id": 10, "registro": "R-1", "documento": "Oficio 1", "entidad": "Ugel", "abierta": True, "vencida": True, "dias_abierta": 45, "responsable": "",
     "estado_etiqueta": "Nueva", "tipo_documental_etiqueta": "Oficio", "mes": "2026-10", "con_cui": "si", "_enlace": "/recibidos?ver=10"},
    {"_id": 11, "registro": "R-2", "documento": "Carta", "entidad": "Ugel", "abierta": False, "vencida": False, "dias_atencion": 4, "responsable": "Ana",
     "estado_etiqueta": "Respondida", "tipo_documental_etiqueta": "Carta", "mes": "2026-10", "con_cui": "no", "_enlace": "/recibidos?ver=11"},
    {"_id": 12, "registro": "R-3", "documento": "Solicitud", "entidad": "Vecinos", "abierta": True, "vencida": False, "dias_abierta": 3, "responsable": "Ana",
     "estado_etiqueta": "En atención", "tipo_documental_etiqueta": "Solicitud", "mes": "2026-11", "con_cui": "no", "_enlace": "/recibidos?ver=12"},
]


def test_el_tablero_de_los_recibidos():
    t = lab.tablero_recibidos(RECIBIDOS)
    tarjetas = {c["etiqueta"]: c for c in t["tarjetas"]}
    assert tarjetas["Por atender"]["valor"] == "2" and tarjetas["Plazo vencido"]["valor"] == "1" and tarjetas["Con CUI"]["valor"] == "1"
    assert tarjetas["Días hasta atender"]["valor"] == "4 días" and tarjetas["Días hasta atender"]["proporcion"] is None
    alertas = {a["clave"]: a["ids"] for a in t["alertas"]}
    assert alertas == {"vencido": ["10"], "antiguo": ["10"], "sin_responsable": ["10"]}
    assert t["ranking"]["ids"] == ["10", "12"]
    por = {i["valor"]: i for i in next(d for d in t["dimensiones"] if d["campo"] == "entidad")["items"]}
    assert por["Ugel"]["cuantos"] == 2 and por["Ugel"]["parte"] == 1
    assert t["registros"]["10"]["detalle"] == "Ugel · 45 días por atender"


def test_sin_registros_el_tablero_no_falla():
    assert lab.tablero_oficios([])["total"] == 0 and lab.tablero_recibidos([])["alertas"] == []


def test_las_acciones_del_caso():
    acciones = [{"id": 1, "estado": "pendiente", "plazo": "2026-11-01", "descripcion": "Reiterar"},
                {"id": 2, "estado": "pendiente", "plazo": "2026-12-01", "descripcion": "Visitar"},
                {"id": 3, "estado": "hecha", "plazo": "2026-10-01"}, {"id": 4, "estado": "pendiente", "plazo": ""}]
    a = lab.acciones_del_caso(acciones, "2026-11-11")
    assert (a["total"], a["pendientes"], a["vencidas"], a["hechas"]) == (4, 3, 1, 1)
    assert a["vencidas_detalle"] == [{"id": 1, "texto": "Reiterar", "plazo": "2026-11-01"}]


def test_las_citas_del_pedido():
    from punku.casos import citas_del_pedido

    titulo = "Pedido Oficio Múltiple N°0011-2026-2027-XYZ-CD/CRP: Pedido de información parlamentaria"
    assert citas_del_pedido(titulo, "0011-2026-2027-XYZ-CD/CRP") == (
        "Pedido Oficio Múltiple N° 0011-2026-2027-XYZ-CD/CRP",
        ["Oficio N° 0011-2026-2027-XYZ-CD/CRP", "Oficio Múltiple N° 0011-2026-2027-XYZ-CD/CRP"])
    assert citas_del_pedido("Pedido de información al municipio", "0011-2026-2027-XYZ-CD/CRP")[0] == ""
    assert citas_del_pedido("Algo", "") == ("", [])


def test_la_cita_del_titulo_es_segura_y_trae_la_serie():
    from punku.entradas import cita_propia_segura, referencia_citada

    cita = referencia_citada("Pedido Oficio Múltiple N° 0011-2026-2027-XYZ-CD/CRP")
    assert cita["numero"] == 11 and cita["anio"] == 2026 and cita["serie"] != referencia_citada("Oficio N° 0011-2026-2027-XYZ-CD/CRP")["serie"]
    assert cita_propia_segura(cita, "Pedido Oficio Múltiple N°0011-2026-2027-XYZ-CD/CRP", "XYZ-CD/CRP")
    assert not cita_propia_segura(cita, "Pedido Oficio Múltiple N°0011-2026-2027-OTRA", "XYZ-CD/CRP")


def test_un_oficio_sin_seguimiento_se_ve_y_se_dice():
    sin = lab.oficio_sin_seguimiento({"id": 9, "numero": "OF-9", "asunto": "Pide", "estado": "APROBADO"}, [])
    con = lab.oficio_sin_seguimiento({"id": 8, "numero": "OF-8", "asunto": "Pide", "estado": "ENVIADO"}, ["2026-11-02", "2026-10-30"])
    assert con["con_respuesta"] and con["primera_respuesta"] == "2026-10-30" and con["_enlace"] == "/documentos/8"
    t = lab.tablero_oficios([sin, con])
    alertas = {a["clave"]: a["ids"] for a in t["alertas"]}
    assert alertas == {"sin_seguimiento": ["9"]}  # el respondido no alerta
    assert t["registros"]["9"]["detalle"] == "aprobado, sin seguimiento de respuesta"
    assert {c["etiqueta"]: c["valor"] for c in t["tarjetas"]}["Respondidos"] == "1"
