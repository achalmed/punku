"""Lo que un recibido cambia en la agenda (2026-11-11): la propuesta de Tareas y Agenda («agenda.v1».cambio_propuesto) en
las propuestas de lo pegado, con el evento que ya está para las pestañas viejas. Pura."""
from punku import api_entradas

OBJ = {"clave": "75:2026-11-11", "evento_id": 75, "ocurrencia": "2026-11-11", "titulo": "Sesión ordinaria de la Comisión de Educación",
       "inicio": "2026-11-11T15:00:00-05:00"}


def test_lo_que_actualiza_es_el_evento_que_ya_esta():
    p = {"evento_existente": None}
    api_entradas._con_cambio_de_agenda(p, {"accion": "actualizar", "objetivo": OBJ, "cambios": ["Estado: confirmado → suspendido"]})
    assert p["agenda_cambio"]["accion"] == "actualizar"
    assert p["evento_existente"] == {"id": 75, "titulo": OBJ["titulo"], "inicio": OBJ["inicio"]}


def test_si_hay_que_elegir_no_se_vincula_a_ciegas():
    p = {"evento_existente": {"id": 9, "titulo": "Parecido", "inicio": "2026-11-11T15:00:00-05:00"}}
    api_entradas._con_cambio_de_agenda(p, {"accion": "elegir", "objetivo": None, "candidatos": [OBJ, {**OBJ, "evento_id": 76}]})
    assert p["evento_existente"] is None and len(p["agenda_cambio"]["candidatos"]) == 2


def test_lo_nuevo_deja_lo_parecido_y_sin_agenda_nada_cambia():
    previo = {"id": 9, "titulo": "Parecido", "inicio": "2026-11-11T15:00:00-05:00"}
    p = {"evento_existente": previo}
    api_entradas._con_cambio_de_agenda(p, {"accion": "crear", "objetivo": None})
    assert p["evento_existente"] == previo and p["agenda_cambio"]["accion"] == "crear"
    vacio = {"evento_existente": None}
    api_entradas._con_cambio_de_agenda(vacio, None)
    assert vacio == {"evento_existente": None}


# --- la respuesta que concede la reunión que el despacho pidió (2026-12-11) -------------------------------------------

from punku import registro as reg  # noqa: E402

NUESTRO = {"id": 602, "numero": "Oficio N°0282-2026", "asunto": "Solicita reunión de trabajo y facilidades de ambiente sobre la deuda social"}
BLOQUE = {"titulo": "Reunión de trabajo solicitada por el despacho", "inicio": "2026-12-14 11:00"}
VAL = {"documento": "Oficio N° 002729-2026-DREA", "respuesta_tipo": "autoriza"}


def test_la_respuesta_a_un_oficio_nuestro_va_a_la_agenda_con_el_oficio_y_si_lo_concede():
    act = reg.actividad_de_respuesta(BLOQUE, VAL, NUESTRO)
    assert act == {**BLOQUE, "responde_a": "doc:602", "documento": "Oficio N° 002729-2026-DREA", "confirma": True}
    assert BLOQUE == {"titulo": "Reunión de trabajo solicitada por el despacho", "inicio": "2026-12-14 11:00"}   # no lo toca
    # Sin vínculo seguro con un documento nuestro, el bloque va como vino: es una solicitud como cualquiera.
    assert reg.actividad_de_respuesta(BLOQUE, VAL, None) == BLOQUE
    assert reg.actividad_de_respuesta({}, VAL, NUESTRO) == {}


def test_lo_que_niega_deriva_o_solo_acusa_recibo_no_confirma():
    for tipo in ("niega", "deriva", "prorroga", "acusa_recibo", "pide_datos", "parcial"):
        act = reg.actividad_de_respuesta(BLOQUE, {**VAL, "respuesta_tipo": tipo}, NUESTRO)
        assert act["responde_a"] == "doc:602" and act["confirma"] is False, tipo


def test_sin_tipo_de_respuesta_confirma_solo_si_nuestro_oficio_pedia_la_reunion():
    assert reg.actividad_de_respuesta(BLOQUE, {"respuesta_tipo": None}, NUESTRO)["confirma"] is True
    assert reg.actividad_de_respuesta(BLOQUE, {"respuesta_tipo": "informa"}, NUESTRO)["confirma"] is True
    otro = {"id": 9, "asunto": "Pedido de información sobre la ejecución presupuestal"}
    assert reg.actividad_de_respuesta(BLOQUE, {"respuesta_tipo": None}, otro)["confirma"] is False
    assert reg.actividad_de_respuesta(BLOQUE, {"respuesta_tipo": "confirma"}, otro)["confirma"] is True


def test_lo_que_la_entidad_concede_y_no_estaba_en_la_agenda_nace_confirmado():
    p = {"evento": {"titulo": "Reunión", "inicio": "2026-12-14T11:00"}, "evento_existente": None}
    api_entradas._con_cambio_de_agenda(p, {"accion": "crear", "objetivo": None, "confirma": True})
    assert p["evento"]["estado"] == "confirmado"
    q = {"evento": {"titulo": "Reunión", "inicio": "2026-12-14T11:00"}, "evento_existente": None}
    api_entradas._con_cambio_de_agenda(q, {"accion": "crear", "objetivo": None, "confirma": False})
    assert "estado" not in q["evento"]   # lo que un recibido pide sigue entrando por confirmar
