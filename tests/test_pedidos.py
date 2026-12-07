"""tests/test_pedidos.py — las respuestas a los pedidos de información de la entidad (2026-10-27,
punku/entradas.py::pedido_de): cuándo un recibido lo es, su tipo (atiende, en parte, deriva, pide plazo), lo que no lo
es, el oficio propio que pedía información y la ficha automática con el interruptor.

Pruebas puras (sin base de datos). Los textos son INVENTADOS: ninguna institución, persona ni número es real.
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from punku import entradas as e  # noqa: E402

CABEZA = """GOBIERNO REGIONAL DE EJEMPLO
OFICIO N° 0789-2026-GRE/GG
ASUNTO     : Remito información solicitada
REFERENCIA : Oficio N° 0123-2026-2027-XYZ-CD/CRP
"""

ATIENDE = CABEZA + """Tengo el agrado de dirigirme a usted, en atención a su oficio de la referencia, para remitirle la información
solicitada sobre la ejecución presupuestal del proyecto de riego.
"""

PARCIAL = CABEZA + """En atención al documento de la referencia, remito la información solicitada sobre el primer tramo; el detalle
del segundo tramo se remitirá a la brevedad.
"""

DERIVA = CABEZA + """En atención a su oficio, le comunico que la información solicitada no es de nuestra competencia, por lo que ha
sido derivado a la Dirección de Ejemplo.
"""

PRORROGA = CABEZA + """En atención al oficio de la referencia, por el volumen de la información solicitada, pedimos una ampliación de
plazo de diez días hábiles.
"""

REUNION = """MINISTERIO DE PRUEBA
En respuesta a su oficio, le comunicamos que la reunión se realizará el lunes en la sede.
"""

PEDIDO_AL_DESPACHO = """SOLICITUD DE ACCESO A LA INFORMACIÓN PÚBLICA
Señor diputado: solicito copia de los informes de la Semana de representación.
"""

INVITACION = """ASOCIACIÓN DE PRODUCTORES EJEMPLO
En respuesta a su oficio, tenemos el agrado de invitarle a la feria del 30 de octubre.
"""


def test_los_cuatro_tipos_de_respuesta():
    assert e.pedido_de(ATIENDE, clase="oficio")[0] == "atiende"
    assert e.pedido_de(PARCIAL, clase="oficio")[0] == "parcial"
    assert e.pedido_de(DERIVA, clase="oficio")[0] == "deriva"
    sub, senal = e.pedido_de(PRORROGA, clase="oficio")
    assert sub == "prorroga" and senal == "pide más plazo para responder"


def test_la_referencia_propia_basta_con_la_senal_de_informacion():
    assert e.pedido_de("Remitimos el informe solicitado.", responde_a_propio=True)[0] == "atiende"


def test_por_el_oficio_que_pedia_informacion():
    # Sin decir «información», si el oficio propio que contesta la pedía, es su respuesta.
    texto = "En atención a su oficio, adjuntamos lo indicado en el anexo."
    assert e.pedido_de(texto, responde_a_propio=True) == ("", "")
    sub, senal = e.pedido_de(texto, responde_a_propio=True, pedido_propio=True)
    assert sub == "atiende" and "pedido de información" in senal
    assert e.es_pedido_de_informacion("Solicito información sobre la ejecución presupuestal")
    assert e.es_pedido_de_informacion("Pedido de copias de los contratos")
    assert not e.es_pedido_de_informacion("Invitación a la feria regional")
    assert not e.es_pedido_de_informacion("Solicito reunión con el gerente")


def test_lo_que_no_es_respuesta_a_un_pedido():
    assert e.pedido_de(REUNION, clase="oficio") == ("", "")                    # responde, pero sin información
    assert e.pedido_de(PEDIDO_AL_DESPACHO, clase="solicitud") == ("", "")      # nos piden: no responde nada nuestro
    assert e.pedido_de(INVITACION, clase="invitacion") == ("", "")             # se agenda
    assert e.pedido_de("", clase="oficio") == ("", "")


def test_la_ficha_lo_clasifica_y_el_interruptor_lo_apaga(monkeypatch):
    monkeypatch.setattr(e, "_dias_habiles", lambda base, dias: base.fromordinal(base.toordinal() + dias))
    f = e.construir_ficha("2437652.pdf", PARCIAL, hoy="2026-10-01", siglas_propias="XYZ-CD/CRP")
    assert (f.pedido, f.atencion, f.plazo) == ("parcial", "conocimiento", "")
    assert f.pedido_senal == "atiende solo una parte de lo pedido"
    apagado = e.construir_ficha("2437652.pdf", PARCIAL, hoy="2026-10-01", siglas_propias="XYZ-CD/CRP", pedidos=False)
    assert (apagado.pedido, apagado.pedido_senal) == ("", "")


def test_la_pasada_no_pisa_lo_puesto_por_una_persona():
    from punku.api_entradas import propuesta_pedido
    from punku.modelos import Entrada

    auto = Entrada(texto=ATIENDE, clase="oficio", categoria="respuesta", via="std", origen_campos={})
    assert propuesta_pedido(auto)[0] == "atiende"
    for quien in ("persona", "pegado"):
        assert propuesta_pedido(Entrada(texto=ATIENDE, clase="oficio", origen_campos={"pedido": quien})) is None
    # Un escaneo sin texto se clasifica por su ficha y por el oficio propio al que responde.
    escaneo = Entrada(texto="", remitente="Gobierno Regional de Ejemplo", clase="oficio", via="std",
                      asunto="Atención a su oficio", resumen="", responde_a_documento_id=7, origen_campos={})
    assert propuesta_pedido(escaneo) == ("", "")
    assert propuesta_pedido(escaneo, "Solicito información del proyecto de riego")[0] == "atiende"


# --- a qué documento propio responde y a qué destinatario (2026-10-28) ----------------------------------------------

def test_cita_propia_segura_exige_anio_y_siglas():
    cita = {"serie": "OF", "numero": 123, "anio": 2026}
    assert e.cita_propia_segura(cita, "Oficio N° 0123-2026-2027-XYZ-CD/CRP", "XYZ-CD/CRP")
    assert not e.cita_propia_segura(cita, "Oficio N° 0123-2026-GRE/GG", "XYZ-CD/CRP")              # otras siglas
    assert not e.cita_propia_segura({**cita, "anio": None}, "Oficio N° 0123-XYZ-CD/CRP", "XYZ-CD/CRP")  # sin año
    assert not e.cita_propia_segura(cita, "Oficio N° 0123-2026-2027-XYZ-CD/CRP", "")                # sin siglas propias


def test_asignar_destinatario_en_un_oficio_multiple():
    lineas = ["Ana Prueba Uno — Alcaldesa de la Municipalidad Distrital de Villa Norte",
              "Luis Ejemplo Dos — Alcalde de la Municipalidad Distrital de Villa Sur",
              "Rosa Muestra Tres — Alcaldesa de la Municipalidad Provincial de Pampa Ejemplo"]
    assert e.asignar_destinatario(lineas, "MUNICIPALIDAD DISTRITAL DE VILLA SUR\nOficio N° 045-2026-MDVS/A") == 1
    assert e.asignar_destinatario(lineas, "MUNICIPALIDAD PROVINCIAL DE PAMPA EJEMPLO\nRosa Muestra Tres, alcaldesa") == 2
    # «Municipalidad distrital» está en dos: no decide; sin una palabra propia, nadie.
    assert e.asignar_destinatario(lineas, "MUNICIPALIDAD DISTRITAL\nOficio N° 001-2026") is None
    assert e.asignar_destinatario(lineas[:1], "cualquier entidad") == 0
    assert e.asignar_destinatario([], "x") is None


def test_el_put_guarda_none_en_las_columnas_numericas():
    """2026-10-28: vincular un recibido por PUT limpia la propuesta con None; volverla '' tumbaba el guardado con 500."""
    from punku.api_entradas import valor_de_cambio

    assert valor_de_cambio("responde_a_propuesto", None) is None
    assert valor_de_cambio("responde_a_documento_id", None) is None
    assert valor_de_cambio("responde_a_motivo", None) == ""
    assert valor_de_cambio("asunto", None) == "" and valor_de_cambio("asunto", "x") == "x"


# --- un recibido con varios archivos (2026-10-31) ----------------------------------------------------------------

def test_descripciones_de_anexos_por_nombre_y_por_orden():
    nombres = ["Informe tecnico.pdf", "Planos.pdf", "Fotos.pdf"]
    lineas = ["Planos.pdf: planos de la obra", "Informe tecnico.pdf: informe de la Gerencia", "panel fotográfico"]
    assert e.descripciones_de_anexos(lineas, nombres) == ["informe de la Gerencia", "planos de la obra", "panel fotográfico"]
    assert e.descripciones_de_anexos([], nombres) == ["", "", ""]
    assert e.descripciones_de_anexos(["a: uno", "b: dos"], ["x.pdf"]) == ["uno"]
