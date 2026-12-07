"""La tipología documental (punku/tipologia.yml, punku/tipologia.py): coherente y útil para proponer."""
from punku import tipologia as t


def test_la_tipologia_es_coherente():
    assert t.validar() == []
    assert "general" in t.perfiles() and "otro" in t.tipos()


def test_propone_por_senales():
    assert t.proponer("", "Remite expediente técnico del proyecto con CUI 2345678")[0] == "expediente_tecnico"
    assert t.proponer("Solicitamos la asignación presupuestal y priorización en la ley de presupuesto", "Priorización de presupuesto")[0] == "presupuestal"
    assert t.proponer("", "Solicita modificar el artículo 3 del Proyecto de Ley 123/2026-CD")[0] == "solicitud_legislativa"
    assert t.proponer("", "Invitación a la ceremonia")[0] == "invitacion"
    assert t.proponer("", "")[0] == ""


def test_perfil_y_caso():
    assert t.perfil_de("expediente_tecnico") == "expediente_tecnico"
    assert t.perfil_de("proyecto_inversion") == "inversion_publica"
    assert t.caso_de("expediente_tecnico") == "proyecto_inversion"
    assert t.perfil_de("", categoria="proyecto_ley") == "legislativo"
    assert t.perfil_de("", pedido="parcial") == "respuesta_pedido"
    assert t.perfil_de("") == "general"
    assert "expediente_tecnico" in t.lista_para_prompt()


def test_el_numero_del_documento_pesa_mas():
    assert t.proponer("", "Situación del expediente técnico", "", "Informe Técnico N° 012-2026-PCM/OGPP")[0] == "informe_tecnico"
    assert t.proponer("En atención a su oficio de la referencia", "Respuesta al pedido de información sobre el proyecto")[0] == "respuesta_pedido"
    assert t.proponer("El proyecto con CUI 2345678 tiene avance", "Cuadro de avance")[0] != "expediente_tecnico"


def test_el_contenido_gana_a_la_forma():
    assert t.proponer("Remito la opinión institucional sobre el proyecto de ley 123/2026", "Opinión sobre el proyecto de ley", "", "Memorando N° 12-2026")[0] in ("opinion_legislativa", "proyecto_ley")
    assert t.proponer("Saludo y remito", "Saludo", "", "Oficio N° 1-2026")[0] == "oficio"
