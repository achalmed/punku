"""Qué venció de verdad (2026-11-25, Edison: 99 vencidos; los eventos que pasaron se cierran solos, las reuniones no). Los
casos son los de la Mesa de Partes, con los nombres cambiados."""
from __future__ import annotations

import asyncio
from datetime import date
from types import SimpleNamespace

import pytest

from punku import atencion, plazos

HOY = "2026-11-25"


def rec(**k):
    base = dict(id=1, estado="nueva", requiere_atencion=True, requiere_atencion_fijada=None, requiere_atencion_razon="",
                atencion="responder", clase="oficio", categoria="comunicacion", tipo_documental="", asunto="", resumen="", texto="",
                plazo="", ampliaciones=[], origen_campos={"plazo": "documento"}, ficha_extra={}, fecha_documento="2026-11-10",
                fecha_recepcion="2026-11-11", responde_a_documento_id=None, pedido="")
    return SimpleNamespace(**{**base, **k})


@pytest.mark.parametrize("asunto, extra, evento, reunion", [
    ("Invitación a la presentación del libro «Hermana agua»", {}, True, False),
    ("Invitación y solicitud de apoyo para la conmemoración", {"tipo_documental": "representacion"}, True, False),
    ("Invitación a una reunión de coordinación del Consejo Regional", {"atencion": "agendar"}, True, False),
    ("Invitación a la Gran Audiencia Pública", {"clase": "invitacion"}, True, False),
    ("Citación a la Séptima Sesión Ordinaria", {"clase": "citacion"}, True, False),
    ("Sesiones del Pleno", {"clase": "citacion", "atencion": "agendar"}, True, False),
    ("Presentación de un sistema de asistencia", {"clase": "invitacion"}, True, False),
    ("Invitación a entrevista en vivo", {"clase": "carta"}, False, True),
    ("Solicitamos REUNIÓN.", {"atencion": "agendar"}, False, True),
    ("Solicitud de Reunión con Diputados para presentar la propuesta", {"atencion": "agendar"}, False, True),
    ("Solicito audiencia y mesa de trabajo para la propuesta", {}, False, True),
    ("Confirmación de fecha para mesa de trabajo conjunta", {"atencion": "agendar"}, False, True),
    ("Solicita reunión para presentar proposición legislativa", {"clase": "invitacion"}, False, True),
    ("Solicitamos intervención por irregularidades", {"tipo_documental": "denuncia", "clase": "invitacion"}, False, False),
    ("Citación judicial", {"tipo_documental": "documento_judicial", "clase": "citacion"}, False, False),
    ("Solicito interceder para el financiamiento del proyecto", {"atencion": "interceder"}, False, False),
])
def test_evento_o_reunion(asunto, extra, evento, reunion):
    e = rec(asunto=asunto, **extra)
    assert (plazos.es_evento(e), plazos.es_reunion(e)) == (evento, reunion)


def test_las_fechas_del_texto():
    desde = date(2026, 11, 10)
    assert plazos.fechas_en("el miércoles 18 de noviembre de 2026 a las 15:00", desde) == [date(2026, 11, 18)]
    assert plazos.fechas_en("del 2022: los días 13, 14 y 15 de diciembre", desde) == [date(2026, 12, 15)]
    assert plazos.fechas_en("la protesta del 15 de diciembre de 2022", desde) == []
    assert plazos.fechas_en("el 2026-11-27 de 10:00 a 12:00 y el 28/11/2026", desde) == [date(2026, 11, 27), date(2026, 11, 28)]
    # Sin año y ya pasada: el año que viene (ante la duda, por venir: no se cierra).
    assert plazos.fechas_en("el pasado 7 de octubre", desde) == [date(2027, 10, 7)]
    assert plazos.fechas_en("el martes 17 de noviembre de 2026, el miércoles 18 y el jueves 19", desde) == [
        date(2026, 11, 17), date(2026, 11, 18), date(2026, 11, 19)]
    assert plazos.fechas_en("30 de febrero de 2027", desde) == []


def test_el_evento_que_paso_deja_de_requerir_atencion():
    e = rec(asunto="Invitación a la presentación del libro", resumen="Es el miércoles 18 de noviembre de 2026.", atencion="agendar")
    assert plazos.evento_pasado(e, HOY) == "El evento fue el 18 de noviembre de 2026: ya pasó"
    assert plazos.evento_pasado(e, "2026-11-18") == ""   # el mismo día todavía se puede ir
    e2 = rec(asunto="Invitación a la ceremonia", resumen="El 9 de diciembre de 2026. Confirmar hasta el 13 de noviembre de 2026.")
    assert plazos.evento_pasado(e2, HOY) == ""
    assert plazos.evento_pasado(rec(asunto="Invitación a un foro"), HOY) == ""   # sin fecha segura no se cierra
    sin_fecha = {"asunto": "Invitación al concierto", "plazo": "2026-11-24"}
    assert plazos.evento_pasado(rec(**sin_fecha), HOY) == ""   # el plazo lo puso la regla
    assert plazos.evento_pasado(rec(**sin_fecha, origen_campos={"plazo": "pegado"}), HOY) == "El plazo de la invitación venció el 24 de noviembre de 2026"
    assert plazos.evento_pasado(rec(asunto="Solicito audiencia", resumen="el 2 de noviembre de 2026"), HOY) == ""
    assert plazos.evento_pasado(rec(asunto="Cancelación a la invitación a la mesa técnica", ficha_extra={"naturaleza": "invitacion_evento"}), HOY)


def test_una_persona_manda(monkeypatch):
    from punku import entradas as svc

    monkeypatch.setattr(svc, "hoy_lima", lambda: HOY)
    e = rec(asunto="Invitación a la presentación del libro", resumen="El 18 de noviembre de 2026.", atencion="agendar")
    assert atencion.recalcular(e) is True and e.requiere_atencion is False and "ya pasó" in e.requiere_atencion_razon
    assert plazos.de_ficha(e, HOY)["evento_pasado"] is True
    e.requiere_atencion_fijada, e.requiere_atencion_razon = True, "Lo marcó Ana"
    assert atencion.recalcular(e) is True and e.requiere_atencion is True
    assert plazos.de_ficha(e, HOY)["evento_pasado"] is False


def test_la_fecha_de_la_agenda_manda_si_es_posterior():
    e = rec(asunto="Invitación al concierto", ficha_extra={"agenda_evento": {"fecha": "2026-11-24", "confirmado": False}})
    assert plazos.evento_pasado(e, HOY)
    e = rec(asunto="Invitación al foro", resumen="El 18 de noviembre de 2026", ficha_extra={"agenda_evento": {"fecha": "2026-12-02", "confirmado": True}})
    assert plazos.evento_pasado(e, HOY) == ""   # se reprogramó


def test_vencida_demorada_o_por_vencer():
    sit = lambda **k: plazos.situacion(rec(**k), HOY)   # noqa: E731
    fijado = {"plazo": "persona"}
    assert sit(plazo="2026-11-18", asunto="Solicito interceder") == "demorada"            # lo puso la regla
    assert sit(plazo="2026-11-18", asunto="Solicito interceder", origen_campos=fijado) == "vencida"
    assert sit(plazo="2026-11-18", origen_campos={"plazo": "pegado"}) == "vencida"        # lo dice el documento
    assert sit(plazo="2026-11-18", ampliaciones=[{"dias": 5}]) == "vencida"               # se amplió: alguien lo fijó
    assert sit(plazo="2026-11-18", asunto="Solicitamos audiencia urgente") == "vencida"   # una reunión espera decisión
    assert sit(plazo="2026-11-18", asunto="Solicitamos audiencia", ficha_extra={"agenda_evento": {"fecha": "", "confirmado": True}}, atencion="agendar") == ""
    assert sit(plazo="2026-11-18", atencion="conocimiento", origen_campos=fijado) == ""
    assert sit(plazo="2026-11-18", estado="respondida", origen_campos=fijado) == ""
    assert sit(plazo="2026-11-18", requiere_atencion=False, origen_campos=fijado) == ""
    assert sit(plazo="2026-11-27", origen_campos=fijado) == "por_vencer"
    assert sit(plazo="2026-12-20", origen_campos=fijado) == ""
    # El evento cuenta por su día, no por el plazo que puso la regla.
    assert sit(plazo="2026-11-23", atencion="agendar", asunto="Invitación a la mesa técnica", resumen="El 2026-11-27 de 10:00 a 12:00") == "por_vencer"
    assert sit(plazo="2026-11-17", atencion="agendar", asunto="Invitación a la conmemoración", resumen="13, 14 y 15 de diciembre") == ""
    # El plazo para confirmar lo fija el documento.
    assert sit(plazo="2026-11-13", atencion="agendar", asunto="Invitación a la ceremonia", resumen="9 de diciembre de 2026",
               origen_campos={"plazo": "pegado"}) == "vencida"


def test_el_evento_que_paso_no_vence():
    """2026-12-16: la invitación a un encuentro del 14 y 15 de diciembre, con el plazo de 2 días hábiles que puso la regla
    (25 de noviembre), salió a Telegram como «VENCIÓ EL PLAZO SIN RESPUESTA (21 días)» la madrugada del 16."""
    inv = dict(atencion="agendar", plazo="2026-11-25", fecha_documento="2026-11-20", fecha_recepcion="2026-11-23",
               asunto="Invitación a la Gran Audiencia y al Encuentro Regional, a realizarse los días 14 y 15 de diciembre de 2026.")
    assert plazos.limite(rec(**inv)) == ("2026-12-15", "evento")   # cuenta el día del evento, no el de la regla
    assert plazos.situacion(rec(**inv), "2026-12-10") == ""
    assert plazos.situacion(rec(**inv), "2026-12-14") == "por_vencer"
    assert plazos.situacion(rec(**inv), "2026-12-15") == "por_vencer"   # el mismo día todavía se puede ir
    assert plazos.situacion(rec(**inv), "2026-12-16") == ""             # pasó: ni vencido ni aviso
    # Aunque el plazo lo fije el documento, pasado el evento no hay qué responder.
    assert plazos.situacion(rec(**inv, origen_campos={"plazo": "pegado"}), "2026-12-16") == ""
    # Una persona lo reabrió a mano («Requiere atención: Sí»): manda ella.
    assert plazos.situacion(rec(**inv, requiere_atencion_fijada=True), "2026-12-16") == "vencida"
    # La reunión pedida no es un evento: sigue vencida hasta que alguien decida.
    assert plazos.situacion(rec(plazo="2026-11-25", asunto="Solicitamos audiencia el 1 de diciembre de 2026"), "2026-12-16") == "vencida"


def test_el_limite_y_su_origen():
    assert plazos.limite(rec(plazo="2026-11-18")) == ("2026-11-18", "sugerido")
    assert plazos.limite(rec(plazo="2026-11-18", origen_campos={"plazo": "persona"})) == ("2026-11-18", "fijado")
    assert plazos.limite(rec(plazo="2026-11-23", asunto="Invitación", resumen="27 de noviembre de 2026")) == ("2026-11-27", "evento")
    assert plazos.limite(rec()) == ("", "")


def test_al_dia_cierra_y_reabre(monkeypatch):
    from punku import entradas as svc

    libro = rec(id=1, asunto="Invitación a la presentación", resumen="El 18 de noviembre de 2026")
    concierto = rec(id=2, asunto="Invitación al concierto")
    oficio = rec(id=3, asunto="Solicito interceder", plazo="2026-11-18")
    reunion = rec(id=4, asunto="Solicitamos reunión", plazo="2026-11-18")
    filas = [libro, concierto, oficio, reunion]

    class Sesion:
        async def execute(self, _c):
            return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: filas))

    agenda = {2: {"fecha": "2026-11-24", "confirmado": False}}

    async def en_la_agenda(i):
        return agenda.get(i, {})

    monkeypatch.setattr(svc, "hoy_lima", lambda: HOY)
    monkeypatch.setattr(plazos, "en_la_agenda", en_la_agenda)
    assert asyncio.run(plazos.al_dia(Sesion(), forzar=True)) == 2
    assert [f.requiere_atencion for f in filas] == [False, False, True, True]
    assert asyncio.run(plazos.al_dia(Sesion())) == 0   # no antes de CADA segundos
    agenda[2] = {"fecha": "2026-12-04", "confirmado": True}   # se reprogramó
    assert asyncio.run(plazos.al_dia(Sesion(), forzar=True)) == 1 and concierto.requiere_atencion is True


def test_lo_vinculado_dice_la_agenda_y_las_tareas_con_un_solo_de_nodo(monkeypatch):
    """La ficha pregunta en vivo qué tiene el recibido (2026-12-07, Edison: «un indicativo que me haga entender que ya
    están en la agenda o en la tarea»), y lee el grafo UNA sola vez."""
    import asyncio

    import tiqsi.modulo

    veces = []

    class Vinculos:
        async def de_nodo(self, nodo):
            veces.append(nodo)
            return [{"origen": "evento:9"}, {"origen": "tarea:2"}, {"origen": "tarea:3"}, {"origen": "doc:7"}]

    class Agenda:
        async def evento(self, _id):
            return {"estado": "confirmado", "inicio": "2026-12-12T09:00", "fin": "2026-12-12T10:00", "recurrencia": None}

    class Tareas:
        async def tarea(self, tid):
            return {"estado": "hecha"} if tid == 2 else {"estado": "pendiente"}

    monkeypatch.setattr(tiqsi.modulo, "opcional",
                        lambda n: {"vinculos.v1": Vinculos(), "agenda.v1": Agenda(), "tareas.v1": Tareas()}.get(n))
    dice = asyncio.run(plazos.lo_vinculado(5))
    # Con el `id` a cuál lleva el icono de la ficha (2026-12-07): el primer evento en pie y la primera tarea PENDIENTE.
    assert dice["agenda"] == {"fecha": "2026-12-12", "confirmado": True, "id": 9}
    assert dice["tareas"] == {"abiertas": 1, "hechas": 1, "id": 3}
    assert veces == ["entrada:5"]


def test_sin_tareas_y_agenda_montada_no_se_afirma_que_falta(monkeypatch):
    """`None` es «no se pudo saber», distinto de «no tiene»: la pantalla calla antes que decir que falta."""
    import asyncio

    import tiqsi.modulo

    monkeypatch.setattr(tiqsi.modulo, "opcional", lambda _n: None)
    assert asyncio.run(plazos.lo_vinculado(5)) == {"agenda": None, "tareas": None}
