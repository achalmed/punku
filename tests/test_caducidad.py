"""LA CADUCIDAD DE LO RECIBIDO (2026-12-03, Edison: «las invitaciones, que se eliminen automáticamente; archivos de
agendas y otros que no tiene relevancia mantener en Qillqa… un tiempo prudente y luego que se elimine automáticamente»).

Lo puro: a qué regla toca cada recibido, cuándo caduca, qué lo ancla para siempre y qué dice el resumen. Los casos de
aquí son los reales de la Mesa de Partes de la entidad (los números de registro que los descubrieron).
"""
from __future__ import annotations

from types import SimpleNamespace

from punku import caducidad as cad

HOY = "2026-12-03"


def recibido(**campos):
    """Un recibido con lo que la caducidad mira; lo que no se diga, vacío."""
    base = dict(id=1, registro_anio=2026, registro_numero=246, asunto="", resumen="", texto="", documento="",
                clase="otro", categoria="", tipo_documental="", via="std", dirigido="", estado="nueva", plazo="",
                fecha_documento="", fecha_recepcion="", atencion="conocimiento", responsable_id=None,
                respuesta_documento_id=None, responde_a_documento_id=None, requiere_atencion_fijada=False,
                origen_campos={}, ampliaciones=[], proyecto_ley={}, etiquetas=[], ficha_extra={}, unida_a=None,
                bytes=250_000)
    base.update(campos)
    return SimpleNamespace(**base)


# --- a qué regla toca -------------------------------------------------------------------------------------------------


def test_la_invitacion_a_un_acto_que_ya_paso_toca_la_regla_del_evento():
    # REC-2026-00272: «Invitación al Concierto por el Día del Músico», el acto fue el 25 de noviembre.
    e = recibido(clase="invitacion", tipo_documental="invitacion", fecha_documento="2026-11-20",
                 asunto="Invitación al Concierto por el Día del Músico el 25 de noviembre de 2026")
    regla, desde, razon = cad.regla_de(e, HOY)
    assert regla is not None and regla.clave == "evento"
    assert desde == "2026-11-25" and "ya pasó" in razon


def test_la_invitacion_a_un_acto_por_venir_no_toca_ninguna_regla():
    e = recibido(clase="invitacion", tipo_documental="invitacion", fecha_documento="2026-12-01",
                 asunto="Invitación a la ceremonia del 20 de diciembre de 2026")
    assert cad.regla_de(e, HOY)[0] is None


def test_la_agenda_de_una_sesion_toca_su_propia_regla_no_la_del_evento():
    # REC-2026-00306: «Agenda del Pleno — Martes 1 de diciembre de 2026».
    e = recibido(clase="citacion", tipo_documental="otro", fecha_documento="2026-11-30", fecha_recepcion="2026-11-30",
                 asunto="Agenda del Pleno — Martes 1 de diciembre de 2026 — Primera Legislatura Ordinaria")
    regla, desde, _ = cad.regla_de(e, HOY)
    assert regla is not None and regla.clave == "agenda"
    assert desde == "2026-12-01"


def test_la_agenda_se_fecha_por_su_titulo_no_por_las_fechas_que_enumera():
    """REC-2026-00306: su resumen enumera los proyectos de la sesión y arrastra sus fechas; un «26 de noviembre» sin año
    se iba a 2027 y la agenda no caducaba nunca. La fecha de una agenda está en su título, y es la primera."""
    e = recibido(clase="citacion", tipo_documental="otro", fecha_documento="2026-11-30", fecha_recepcion="2026-11-30",
                 asunto="Agenda del Pleno — Martes 1 de diciembre de 2026 — Primera Legislatura Ordinaria 2026-2027",
                 resumen="Dictamen del Proyecto de Ley 123, visto el 26 de noviembre; moción del 7 de diciembre de 2026")
    regla, desde, _ = cad.regla_de(e, HOY)
    assert regla is not None and regla.clave == "agenda" and desde == "2026-12-01"


def test_la_agenda_sin_fecha_en_el_titulo_se_cuenta_desde_que_llego():
    e = recibido(clase="citacion", tipo_documental="agenda", fecha_documento="2026-10-01",
                 fecha_recepcion="2026-10-02", asunto="Agenda de la sesión ordinaria de la comisión")
    regla, desde, _ = cad.regla_de(e, HOY)
    assert regla is not None and regla.clave == "agenda" and desde == "2026-10-02"


def test_pedir_que_se_agende_algo_no_es_una_agenda():
    # REC-2026-00262: «Solicito… se sirva agendar una reunión de trabajo»: espera una decisión, no caduca.
    e = recibido(asunto="Solicito con carácter urgente se sirva agendar una reunión de trabajo en Huanta",
                 atencion="agendar", fecha_recepcion="2026-09-01", fecha_documento="2026-09-01")
    assert cad.es_agenda(e) is False
    assert cad.regla_de(e, HOY)[0] is None


def test_la_distribucion_masiva_sin_asunto_que_seguir_caduca_desde_la_recepcion():
    e = recibido(dirigido="masivo", tipo_documental="comunicado", fecha_recepcion="2026-09-15",
                 asunto="Pronunciamiento institucional")
    regla, desde, _ = cad.regla_de(e, HOY)
    assert regla is not None and regla.clave == "masivo" and desde == "2026-09-15"


def test_la_masiva_de_un_asunto_que_se_sigue_no_caduca():
    # REC-2026-00298 (denuncia) y REC-2026-00268 (pedido de iniciativa) llegaron como masivas: se siguen igual.
    for tipo in ("denuncia", "pedido_iniciativa", "proyecto_inversion", "articulado_presupuestal"):
        e = recibido(dirigido="masivo", tipo_documental=tipo, fecha_recepcion="2026-09-15", asunto="Pedimos apoyo")
        assert cad.regla_de(e, HOY)[0] is None, tipo


def test_un_recibido_cualquiera_no_caduca():
    e = recibido(tipo_documental="proyecto_inversion", fecha_recepcion="2026-08-20",
                 asunto="Solicita priorización del proyecto de inversión con CUI 2192844")
    assert cad.regla_de(e, HOY)[0] is None


# --- cuándo -----------------------------------------------------------------------------------------------------------


def _evento_del(fecha: str, **campos):
    return recibido(clase="invitacion", tipo_documental="invitacion", fecha_documento="2026-08-01",
                    asunto=f"Invitación a la ceremonia del {fecha}", **campos)


def test_cuenta_los_dias_desde_el_acto_no_desde_que_llego():
    reglas = (cad.Regla("evento", "Evento", 30, ""),)
    v = cad.veredicto(_evento_del("20 de octubre de 2026"), HOY, None, reglas)
    assert v is not None and v.desde == "2026-10-20" and v.caduca_el == "2026-11-19"
    assert v.situacion == "caducado" and v.dias == -14


def test_lo_que_esta_por_caducar_se_avisa_antes():
    reglas = (cad.Regla("evento", "Evento", 30, ""),)
    v = cad.veredicto(_evento_del("10 de noviembre de 2026"), HOY, None, reglas)
    assert v is not None and v.caduca_el == "2026-12-10" and v.situacion == "por_caducar" and v.dias == 7


def test_el_aviso_nunca_es_mas_largo_que_el_plazo_de_su_regla():
    """Con un plazo de 7 días, avisar con 15 de antelación sería avisar desde antes de que el acto ocurra."""
    reglas = (cad.Regla("evento", "Evento", 7, ""),)
    v = cad.veredicto(_evento_del("1 de diciembre de 2026"), HOY, None, reglas)
    assert v is not None and v.caduca_el == "2026-12-08" and v.dias == 5 and v.situacion == "por_caducar"
    # El mismo recibido con un plazo largo todavía no entra al aviso.
    lejos = cad.veredicto(_evento_del("1 de diciembre de 2026"), HOY, None, (cad.Regla("evento", "Evento", 60, ""),))
    assert lejos is not None and lejos.situacion == "vigente"


def test_lo_que_falta_mucho_sigue_vigente():
    reglas = (cad.Regla("evento", "Evento", 90, ""),)
    v = cad.veredicto(_evento_del("10 de noviembre de 2026"), HOY, None, reglas)
    assert v is not None and v.situacion == "vigente"


# --- las anclas -------------------------------------------------------------------------------------------------------


def test_lo_de_la_mesa_virtual_nunca_caduca():
    e = _evento_del("20 de octubre de 2026", via="mesa_virtual")
    assert "mesa virtual" in cad.conservar(e)
    v = cad.veredicto(e, HOY)
    assert v is not None and v.situacion == "conservado"


def test_lo_que_tiene_respuesta_vinculada_nunca_caduca():
    assert cad.conservar(_evento_del("20 de octubre de 2026", respuesta_documento_id=12)) != ""


def test_lo_que_una_persona_toco_nunca_caduca():
    # REC-2026-00006: alguien escribió su remitente y su vía a mano.
    e = _evento_del("20 de octubre de 2026", origen_campos={"remitente": "persona", "asunto": "documento"})
    assert "persona escribió" in cad.conservar(e)


def test_lo_que_esta_en_atencion_o_tiene_responsable_nunca_caduca():
    assert cad.conservar(_evento_del("20 de octubre de 2026", estado="en_atencion")) != ""
    assert cad.conservar(_evento_del("20 de octubre de 2026", responsable_id=7)) != ""
    assert cad.conservar(_evento_del("20 de octubre de 2026", requiere_atencion_fijada=True)) != ""


def test_lo_que_alimenta_un_caso_un_analisis_o_una_agenda_nunca_caduca():
    e = _evento_del("20 de octubre de 2026")
    for clave in ("caso", "analisis", "agenda_pedido", "compartido", "unidas", "conservar"):
        assert cad.conservar(e, {clave: True}) != "", clave


def test_la_etiqueta_conservar_es_la_puerta_de_salida():
    e = _evento_del("20 de octubre de 2026")
    assert cad.ETIQUETA_CONSERVAR in cad.conservar(e, {"conservar": True})


def test_archivado_a_mano_si_caduca():
    """Archivar es el final normal de lo que ya no tiene nada que hacer: no es un ancla (si lo fuera, nada caducaría)."""
    assert cad.conservar(_evento_del("20 de octubre de 2026", estado="archivada")) == ""


# --- el resumen -------------------------------------------------------------------------------------------------------


def test_el_resumen_cuenta_por_situacion_y_por_regla():
    reglas = (cad.Regla("evento", "Invitación o citación a un acto que ya pasó", 30, ""),)
    viejo = cad.veredicto(_evento_del("20 de octubre de 2026"), HOY, None, reglas)
    anclado = cad.veredicto(_evento_del("20 de octubre de 2026", via="mesa_virtual"), HOY, None, reglas)
    assert viejo is not None and anclado is not None
    r = cad.resumen([viejo, anclado])
    assert r["cuenta"]["caducado"] == 1 and r["cuenta"]["conservado"] == 1
    assert r["bytes"] == 250_000 and r["aviso_dias"] == cad.AVISO_DIAS and r["papelera_dias"] == 30
    evento = next(x for x in r["reglas"] if x["clave"] == "evento")
    assert evento["caducados"] == 1 and evento["alcanza"] == 2
    assert [x["etiqueta"] for x in r["caducados"]] == ["REC-2026-00246"]


def test_la_politica_toma_los_dias_de_la_configuracion():
    claves = [r.clave for r in cad.politica()]
    assert claves == ["evento", "agenda", "masivo"]
    assert all(r.dias > 0 and r.etiqueta and r.texto for r in cad.politica())
