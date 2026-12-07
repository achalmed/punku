"""tests/test_atencion.py — ¿requiere atención un recibido? (2026-11-09, punku/atencion.py): una respuesta a un documento
propio no queda por atender salvo que pida algo al despacho; lo que no es respuesta, como siempre; lo que fija una persona
manda; el análisis pegado se prefiere a la regla del texto; las fórmulas de cortesía no son pedidos.

Pruebas puras (sin base de datos). Los textos son INVENTADOS: ninguna institución, persona ni número es real.
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from types import SimpleNamespace  # noqa: E402

from punku import atencion as a  # noqa: E402
from punku import entradas as svc  # noqa: E402

CABEZA = """UNIDAD DE GESTIÓN EDUCATIVA DE EJEMPLO
OFICIO N° 0456-2026-UGEL-E/D
ASUNTO     : Remito informe de pago de CTS
REFERENCIA : Oficio Múltiple N° 0013-2026-XYZ-CD/CRP
"""

SOLO_RESPONDE = CABEZA + """Tengo el agrado de dirigirme a usted, en atención al documento de la referencia, para remitirle el informe
de pago de CTS a los docentes. Sírvase encontrar adjunto el informe. Solicito tener por atendido su pedido.
Agradeceré su atención. Atentamente,
"""

PIDE_REUNION = CABEZA + """En atención al documento de la referencia remito el informe pedido. Asimismo, solicito a su despacho una
reunión de trabajo con los directores para revisar la deuda pendiente.
"""

PIDE_PRORROGA = CABEZA + """En atención al documento de la referencia, solicitamos una ampliación del plazo de diez días hábiles para
remitir la información.
"""


def test_cortesia_no_es_pedido():
    assert a.pide_al_despacho(SOLO_RESPONDE) == ""


def test_pedido_en_primera_persona():
    assert a.pide_al_despacho(PIDE_REUNION) == "pide una reunión"
    assert a.pide_al_despacho("Le pido emitir su opinión sobre el proyecto.") == "pide una opinión"
    # Lo que el remitente dice remitir o informar no es información que nos pida.
    assert a.pide_al_despacho("Solicito tenga presente que cumplo con remitir la información requerida.") == ""
    assert a.pide_al_despacho("Solicitamos su pronunciamiento sobre el proyecto de ley.") == "pide una opinión"
    assert a.pide_al_despacho("Agradeceremos se sirva informarnos el estado del trámite.") == "pide información o una precisión"


def test_prorroga_no_pide_al_despacho():
    assert a.pide_al_despacho(PIDE_PRORROGA) == "pide un plazo o una ampliación"
    assert a.pide_al_despacho(PIDE_PRORROGA, pedido="prorroga") == ""


def test_lo_que_no_es_respuesta_requiere_como_siempre():
    assert a.requiere_atencion(texto="Remito saludos.") == (True, "")


def test_respuesta_sin_pedido_no_requiere():
    assert a.requiere_atencion(responde_a_documento_id=7, texto=SOLO_RESPONDE) == (False, a.RAZON_SIN_PEDIDO)
    assert a.requiere_atencion(categoria="respuesta", texto=SOLO_RESPONDE)[0] is False
    assert a.requiere_atencion(pedido="atiende", texto=SOLO_RESPONDE)[0] is False


def test_respuesta_que_pide_requiere():
    valor, razon = a.requiere_atencion(responde_a_documento_id=7, texto=PIDE_REUNION)
    assert valor is True and razon == "Es una respuesta, pero pide una reunión"
    assert a.requiere_atencion(pedido="prorroga", texto=PIDE_PRORROGA)[0] is False


def test_el_analisis_manda_sobre_el_texto():
    assert a.requiere_atencion(responde_a_documento_id=7, texto=PIDE_REUNION,
                               ficha_extra={"accion_requerida": "Ninguna"})[0] is False
    assert a.requiere_atencion(responde_a_documento_id=7, texto=SOLO_RESPONDE,
                               ficha_extra={"pedidos_al_despacho": ["Convocar a una mesa de trabajo"]})[0] is True
    assert a.requiere_atencion(responde_a_documento_id=7, texto=SOLO_RESPONDE,
                               ficha_extra={"pedidos_al_despacho": [], "accion_requerida": "Gestionar ante el MEF"})[0] is True


def test_lo_que_marco_una_persona():
    assert a.requiere_atencion(responde_a_documento_id=7, texto=SOLO_RESPONDE, origen_atencion="persona",
                               atencion="agendar")[0] is True
    assert a.requiere_atencion(responde_a_documento_id=7, texto=SOLO_RESPONDE, origen_atencion="pegado",
                               atencion="agendar")[0] is False
    assert a.requiere_atencion(fijada=False, razon_fijada="Lo marcó Ana: ya se atendió",
                               texto="Solicito una reunión") == (False, "Lo marcó Ana: ya se atendió")
    assert a.requiere_atencion(fijada=True, responde_a_documento_id=7, texto=SOLO_RESPONDE) == (True, "Lo marcó una persona")


def test_recalcular_una_entrada():
    e = SimpleNamespace(requiere_atencion=True, requiere_atencion_razon="", requiere_atencion_fijada=None,
                        responde_a_documento_id=7, categoria="respuesta", pedido="atiende", atencion="conocimiento",
                        origen_campos={}, ficha_extra={}, texto=SOLO_RESPONDE)
    assert a.recalcular(e) is True and e.requiere_atencion is False
    assert a.recalcular(e) is False   # idempotente
    e.requiere_atencion_fijada, e.requiere_atencion_razon = True, "Lo marcó Ana"
    assert a.recalcular(e) is True and (e.requiere_atencion, e.requiere_atencion_razon) == (True, "Lo marcó Ana")


# NADA QUE HACER (2026-12-07): lo que no vence tampoco es «nos toca».
def test_lo_marcado_para_conocimiento_no_es_nos_toca():
    # No es respuesta —llega por primera vez— y hasta hoy eso bastaba para contarlo.
    assert a.requiere_atencion(atencion="conocimiento", texto="Solicito una reunión") == (False, "Es para conocimiento")
    assert a.requiere_atencion(atencion="responder", texto="Solicito una reunión")[0] is True
    # Sin decidir la atención sí toca: alguien tiene que mirarlo.
    assert a.requiere_atencion(atencion="", texto="Solicito una reunión")[0] is True


def test_lo_que_pide_agendar_y_ya_esta_en_la_agenda_no_es_nos_toca():
    assert a.requiere_atencion(atencion="agendar", agendada=True, texto="Invitación") == (False, "Ya está en la agenda")
    assert a.requiere_atencion(atencion="agendar", agendada=False, texto="Invitación")[0] is True


def test_el_analisis_sin_accion_vale_aunque_no_sea_respuesta():
    assert a.requiere_atencion(ficha_extra={"accion_requerida": "Ninguna — solo conocimiento"}, texto="Oficio")[0] is False
    assert a.requiere_atencion(ficha_extra={"accion_requerida": "Responder al remitente"}, texto="Oficio")[0] is True


def test_una_persona_manda_sobre_nada_que_hacer():
    # «Requiere atención: Sí» reabre lo que la regla dejaría fuera.
    assert a.requiere_atencion(fijada=True, atencion="conocimiento") == (True, "Lo marcó una persona")


def test_lo_que_no_hay_que_hacer_no_vence_y_dice_lo_mismo():
    # Una sola regla para los dos lectores: la cifra y el aviso de vencidos no pueden discrepar.
    for atencion, extra, agendada in (("conocimiento", {}, False), ("agendar", {}, True),
                                      ("responder", {"accion_requerida": "Ninguna"}, False)):
        nada, porque = a.nada_que_hacer(atencion=atencion, accion_requerida=extra.get("accion_requerida"), agendada=agendada)
        assert nada is True
        assert a.vence_sin_respuesta(requiere=True, atencion=atencion, accion_requerida=extra.get("accion_requerida"),
                                     agendada=agendada) == (False, porque)


def test_el_resumen_no_cuenta_de_mas_lo_que_sale_de_la_cifra():
    """El número que se lee ANTES de aplicar un cambio masivo (2026-12-07): decía 107 donde eran 59."""
    cambios = [
        {"id": 1, "estado": "nueva", "antes": True, "despues": False, "razon": "Es para conocimiento"},
        {"id": 2, "estado": "en_atencion", "antes": True, "despues": False, "razon": "Ya está en la agenda"},
        # Ya estaba en «no»: solo le cambia la razón, así que NO sale de la cifra; contarlo la inflaba.
        {"id": 3, "estado": "nueva", "antes": False, "despues": False, "razon": "Es para conocimiento"},
        # Cerrado: cambia, pero la cifra solo mira lo abierto.
        {"id": 4, "estado": "archivada", "antes": True, "despues": False, "razon": "El evento ya pasó"},
    ]
    linea = a.resumen_de(327, cambios)
    assert linea == ("Simulación: 327 revisados, 4 cambian "
                     "(3 abiertos: 2 dejan de estar por atender; 1 solo cambian de razón).")
    # Sin nadie que solo cambie de razón, esa parte no se dice.
    assert "solo cambian de razón" not in a.resumen_de(10, cambios[:2])
    # Y si alguno PASA a requerir atención, se dice aparte: nunca se suma con los que salen.
    entra = [{"id": 5, "estado": "nueva", "antes": False, "despues": True, "razon": "Pide algo al despacho"}]
    linea2 = a.resumen_de(10, cambios[:1] + entra, aplicado=True)
    assert linea2.startswith("Aplicado:")
    assert "1 dejan de estar por atender; 1 pasan a estarlo" in linea2
