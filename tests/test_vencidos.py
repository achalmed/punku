"""¿Qué recibido vence sin respuesta y cómo se cuenta? (2026-11-23, Edison: 15 a 25 avisos de vencidos por la noche, incluso
de lo atendido o de lo que no pide respuesta, tapaban lo importante.)"""
from __future__ import annotations

from types import SimpleNamespace

from punku import atencion as at
from punku import entradas as svc


def test_lo_que_no_requiere_atencion_no_vence():
    assert at.vence_sin_respuesta(requiere=False, atencion="responder") == (False, "No requiere atención")


def test_lo_que_es_para_conocimiento_no_vence():
    assert at.vence_sin_respuesta(requiere=True, atencion="conocimiento")[0] is False
    assert at.vence_sin_respuesta(requiere=True, atencion="")[0] is False


def test_el_analisis_sin_accion_del_despacho_no_vence():
    for accion in ("Ninguna — solo conocimiento.", "No requiere respuesta", "Para conocimiento y fines"):
        vence, motivo = at.vence_sin_respuesta(requiere=True, atencion="responder", accion_requerida=accion)
        assert vence is False and "ninguna acción" in motivo


def test_la_invitacion_que_ya_esta_en_la_agenda_no_vence():
    assert at.vence_sin_respuesta(requiere=True, atencion="agendar", agendada=True) == (False, "Ya está en la agenda")
    assert at.vence_sin_respuesta(requiere=True, atencion="agendar", agendada=False) == (True, "")


def test_lo_que_pide_algo_al_despacho_vence():
    assert at.vence_sin_respuesta(requiere=True, atencion="responder", accion_requerida="Remitir el informe") == (True, "")
    assert at.vence_sin_respuesta(requiere=True, atencion="interceder")[0] is True
    # Estar «en la agenda» solo cuenta para lo que se pedía agendar.
    assert at.vence_sin_respuesta(requiere=True, atencion="responder", agendada=True)[0] is True


def test_el_resumen_junta_todas_las_vencidas_de_la_pasada():
    filas = [SimpleNamespace(id=i, documento=f"OFICIO N.° {i}", remitente="Municipalidad", asunto="Pide apoyo", plazo="2026-11-20",
                             responsable_id=3) for i in range(1, 36)]
    r = svc.resumen_de_vencidas(filas, "2026-11-23")
    assert r["n"] == 35 and len(r["recibidos"]) == svc.MAX_EN_EL_RESUMEN and r["fecha"] == "2026-11-23"
    assert r["recibidos"][0] == {"id": 1, "documento": "OFICIO N.° 1", "remitente": "Municipalidad", "asunto": "Pide apoyo",
                                 "plazo": "2026-11-20", "responsable_id": 3}
    assert r["ruta"] == "/recibidos?vencidas=1"


def test_el_asunto_viaja_entero_en_el_resumen():
    """2026-12-03 (el diputado, por Edison: «el asunto también está poniendo resumido»): aquí no se recorta; quien escribe
    el aviso decide cuánto cabe."""
    asunto = "Solicitud de reunión para gestionar el apoyo a la implementación de " + "la mejora del servicio educativo " * 8
    r = svc.resumen_de_vencidas([SimpleNamespace(id=1, documento="CARTA N.° 9", remitente="FENDUP", asunto=asunto,
                                                 plazo="2026-12-02", responsable_id=None)], "2026-12-03")
    assert r["recibidos"][0]["asunto"] == asunto


def test_sin_asunto_el_resumen_lleva_el_documento():
    r = svc.resumen_de_vencidas([SimpleNamespace(id=1, documento="CARTA N.° 9", remitente="", asunto="", plazo="2026-12-02",
                                                 responsable_id=None)], "2026-12-03")
    assert r["recibidos"][0]["asunto"] == "CARTA N.° 9"


def test_en_la_agenda_por_los_vinculos(monkeypatch):
    import asyncio

    import tiqsi.modulo

    class Vinculos:
        async def de_nodo(self, nodo):
            return [{"origen": "evento:9", "destino": nodo}] if nodo == "entrada:5" else [{"origen": "tarea:2", "destino": nodo}]

    class Agenda:
        async def evento(self, _id):
            return {"estado": estado, "inicio": "2026-11-18T15:00", "fin": "2026-11-18T16:00", "recurrencia": None}

    monkeypatch.setattr(tiqsi.modulo, "opcional", lambda nombre: {"vinculos.v1": Vinculos(), "agenda.v1": Agenda()}.get(nombre))
    estado = "confirmado"
    assert asyncio.run(svc._en_la_agenda(5)) is True
    estado = "propuesto"   # lo propuesto aún espera que alguien decida (2026-11-25)
    assert asyncio.run(svc._en_la_agenda(5)) is False
    assert asyncio.run(svc._en_la_agenda(6)) is False
    monkeypatch.setattr(tiqsi.modulo, "opcional", lambda nombre: None)
    assert asyncio.run(svc._en_la_agenda(5)) is False


def _pasada(monkeypatch, filas, en_agenda=()):
    """Corre `avisar_vencidas` sobre `filas` con los eventos y avisos capturados. → (cuántas, emitidos, avisos)."""
    import asyncio

    from punku import eventos as punku_eventos

    class Resultado:
        def scalars(self):
            return SimpleNamespace(all=lambda: filas)

    class Sesion:
        async def execute(self, _consulta):
            return Resultado()

    emitidos, avisos = [], []
    monkeypatch.setattr(punku_eventos, "emitir", lambda s, nombre, entidad, datos=None, clave=None, usuario_id=None:
                        emitidos.append((nombre, entidad, datos, clave)))
    monkeypatch.setattr(punku_eventos, "avisar", lambda s, uid, texto, tipo="", evitar=None, destino="": avisos.append(destino))
    monkeypatch.setattr(svc, "tema_chat_de", lambda e: "recibidos")

    async def en_la_agenda(i):
        return i in en_agenda

    monkeypatch.setattr(svc, "_en_la_agenda", en_la_agenda)
    return asyncio.run(svc.avisar_vencidas(Sesion(), "2026-11-23")), emitidos, avisos


def test_pocas_vencidas_van_cada_una_por_su_cuenta(monkeypatch):
    """2026-12-03 (Edison, por el diputado): «si son menos de 5 sería bueno que mande por separado con sus documentos
    adjuntos». Menos de `MINIMO_PARA_EL_RESUMEN`: ningún resumen, y cada «entrada.vencida» con `aparte` en «si», que es
    lo que enciende la regla de Qillqa que publica el aviso suelto con la ficha y los archivos del recibido."""
    filas = [SimpleNamespace(id=i, estado="nueva", requiere_atencion=True, plazo="2026-11-20", atencion="responder",
                             ficha_extra={}, responsable_id=None, creado_por=7, asunto=f"Asunto {i}", documento=f"OFICIO {i}",
                             remitente="Gobierno Regional", aviso_vencida_en=None) for i in range(1, 5)]
    cuantas, emitidos, _avisos = _pasada(monkeypatch, filas)
    assert cuantas == 4
    assert [e[0] for e in emitidos] == ["entrada.vencida"] * 4   # sin «entrada.vencidas»: no se junta nada
    assert {e[2]["aparte"] for e in emitidos} == {"si"}


def test_de_cinco_en_adelante_se_juntan_en_el_resumen(monkeypatch):
    filas = [SimpleNamespace(id=i, estado="nueva", requiere_atencion=True, plazo="2026-11-20", atencion="responder",
                             ficha_extra={}, responsable_id=None, creado_por=7, asunto=f"Asunto {i}", documento=f"OFICIO {i}",
                             remitente="Gobierno Regional", aviso_vencida_en=None) for i in range(1, 6)]
    cuantas, emitidos, _avisos = _pasada(monkeypatch, filas)
    assert cuantas == 5 and svc.MINIMO_PARA_EL_RESUMEN == 5
    assert [e[0] for e in emitidos] == ["entrada.vencida"] * 5 + ["entrada.vencidas"]
    assert {e[2]["aparte"] for e in emitidos[:5]} == {"no"}   # cada una queda contada, pero no se publica suelta
    assert emitidos[-1][2]["n"] == 5


def test_una_pasada_avisa_cada_vencida_y_un_solo_resumen(monkeypatch):
    import asyncio

    from punku import eventos as punku_eventos

    def entrada(i, atencion="responder", accion=None):
        return SimpleNamespace(id=i, estado="nueva", requiere_atencion=True, plazo="2026-11-20", atencion=atencion,
                               ficha_extra={"accion_requerida": accion} if accion else {}, responsable_id=None, creado_por=7,
                               asunto=f"Asunto {i}", documento=f"OFICIO {i}", remitente="Gobierno Regional", aviso_vencida_en=None)

    filas = [entrada(1), entrada(2, "agendar"), entrada(3, accion="Ninguna, solo conocimiento"), entrada(4, "interceder")]

    class Resultado:
        def scalars(self):
            return SimpleNamespace(all=lambda: filas)

    class Sesion:
        async def execute(self, _consulta):
            return Resultado()

    emitidos, avisos = [], []
    monkeypatch.setattr(punku_eventos, "emitir", lambda s, nombre, entidad, datos=None, clave=None, usuario_id=None:
                        emitidos.append((nombre, entidad, datos, clave)))
    monkeypatch.setattr(punku_eventos, "avisar", lambda s, uid, texto, tipo="", evitar=None, destino="": avisos.append(destino))
    monkeypatch.setattr(svc, "tema_chat_de", lambda e: "recibidos")

    async def en_la_agenda(i):
        return i == 2

    monkeypatch.setattr(svc, "_en_la_agenda", en_la_agenda)
    assert asyncio.run(svc.avisar_vencidas(Sesion(), "2026-11-23")) == 2
    assert avisos == ["entrada:1", "entrada:4"]
    # Dos vencidas son menos de cinco: van sueltas, sin resumen (2026-12-03).
    assert [e[0] for e in emitidos] == ["entrada.vencida", "entrada.vencida"]
    assert [e[1] for e in emitidos] == ["entrada:1", "entrada:4"]
    assert [e[3] for e in emitidos] == ["entrada:1:vencida:2026-11-20", "entrada:4:vencida:2026-11-20"]
    # Lo que no venció queda sin marcar (si una persona lo cambia, se vuelve a mirar); lo avisado, marcado.
    assert filas[0].aviso_vencida_en is not None and filas[1].aviso_vencida_en is None and filas[2].aviso_vencida_en is None
