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
