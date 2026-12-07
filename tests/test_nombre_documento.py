"""El nombre de un documento (2026-11-08): el tipo y el número identificados, sin mayúsculas sostenidas en el tipo y con
el número tal cual; la clave que reconoce un oficio propio devuelto como anexo; el principal que es solo un enlace."""
from punku.api_entradas import _clave_numero, solo_enlace, titulo_de_archivo
from punku.texto import nombre_documento


def test_el_tipo_baja_y_el_numero_queda():
    assert nombre_documento("INFORME EXTERNO N° D000193-2025-JUS/PGE-PPES") == "Informe Externo N° D000193-2025-JUS/PGE-PPES"
    assert nombre_documento("OFICIO MULTIPLE N° D000732-2026-PCM-SC") == "Oficio Múltiple N° D000732-2026-PCM-SC"
    assert nombre_documento("INFORME TECNICO N° 000077-2026-GRA/DREA-UGELHTA-AGAIE-ORH").startswith("Informe Técnico N° 000077")
    assert nombre_documento("HOJA DE ENVIO N° 23") == "Hoja de Envío N° 23"


def test_una_abreviatura_se_respeta():
    assert nombre_documento("OF. RE (MIN) N° 3-0-A/251 e.a.") == "OF. RE (MIN) N° 3-0-A/251 e.a."
    assert nombre_documento("") == ""


def test_la_clave_junta_las_grafias_y_separa_los_tipos():
    assert _clave_numero("OFICIO MÚLTIPLE N°0014-2026-2027-ABC-CD/CRP") == _clave_numero("Oficio Multiple N° 0014-2026-2027-ABC-CD/CRP")
    assert _clave_numero("Oficio N°0014-2026-2027-ABC-CD/CRP") != _clave_numero("Oficio Múltiple N°0014-2026-2027-ABC-CD/CRP")
    assert _clave_numero("Solicitud sin número") == ""


def test_el_titulo_es_el_documento_o_lo_que_haya():
    assert titulo_de_archivo("INFORME N° 000070-2026-GRA", "x", "y.pdf") == "Informe N° 000070-2026-GRA"
    assert titulo_de_archivo("", "Enlace a los anexos", "y.pdf") == "Enlace a los anexos"
    assert titulo_de_archivo("", "", "0000041913.pdf") == "0000041913"


def test_solo_enlace():
    assert solo_enlace("DRIVE DEL OFICIO 2557 https://drive.google.com/drive/folders/14-QIX?usp=sharing")
    assert not solo_enlace("Informe con mucho texto. " * 20 + "https://ejemplo.pe")
    assert not solo_enlace("Sin enlace")


def test_el_destinatario_y_el_despacho_no_son_remitente():
    from punku.entradas import cruzar_remitente, es_nombre_de_persona, mismo_nombre
    texto = ("MINISTERIO DE DESARROLLO E INCLUSIÓN SOCIAL\nOFICIO N° D001583-2026-MIDIS-SG\nSeñor:\nRICARDO ELÍAS VEGA SOTO\n"
             "Diputado de la República\nPresente.-\nAsunto: Remisión de la respuesta\nTexto.\nAtentamente,\nJULIO ERNESTO SALAS BECERRA\nSecretario General")
    insts = [(19, "Ministerio de Desarrollo e Inclusión Social", "MIDIS"), (1992, "Despacho del Diputado", "ABC-CD")]
    personas = [(150, "Ricardo Elías Vega Soto", 1992, "Diputado de la República"), (900, "Julio Ernesto Salas Becerra", 19, "Secretario General")]
    r = cruzar_remitente(texto, insts, personas, "ABC-CD/CRP")
    assert r.persona_id == 900 and r.institucion_id == 19
    # Aunque el despacho no estuviera en las siglas, el bloque del destinatario no cuenta.
    assert cruzar_remitente(texto, insts, personas[:1]).persona_id is None
    assert mismo_nombre("Cavero Cárdenas Jans Erik", "Jans Erik Cavero Cárdenas")
    assert not mismo_nombre("Julio Ernesto Salas Becerra", "Ricardo Elías Vega Soto")
    assert es_nombre_de_persona("Julio Ernesto Salas Becerra") and not es_nombre_de_persona("Presidente de la Junta de Estudiantes «BAE»")
