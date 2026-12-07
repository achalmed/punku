"""Los TIPOS DE CASO de 2026-11-14 (punku/tipologia.yml `casos:`), la regla que los propone (casos.proponer_casos), la
reclasificación de lo registrado (punku/reclasificar_casos.py) y lo que el contrato expone (temas y mapa). Puras."""
from types import SimpleNamespace

from punku import casos as svc
from punku import contrato
from punku import reclasificar_casos as rc
from punku import tipologia

NUEVOS = ("control_politico", "iniciativa_legislativa", "implementacion_norma", "demanda_laboral", "servicio_publico",
          "emergencia", "conflicto_social", "demarcacion_territorial", "derechos_humanos", "financiamiento")


def _p(**k):
    return svc.proponer_casos(**k)


def test_la_tipologia_trae_los_tipos_nuevos_con_perfil_y_campos_agrupados():
    assert tipologia.validar() == []
    casos = tipologia.casos()
    for t in NUEVOS:
        c = casos[t]
        assert c["perfil"] in tipologia.perfiles(), t
        assert c["campos"], t
        agrupados = {x for g in c.get("grupos") or [] for x in g["campos"]}
        assert agrupados == set(c["campos"]), f"{t}: todo campo en un grupo"
    # Los perfiles nuevos alimentan su caso y nombran su prompt.
    for perfil in ("conflicto_social", "demanda_laboral", "demarcacion_territorial", "derechos_humanos", "implementacion_normativa"):
        p = tipologia.perfiles()[perfil]
        assert p["ficha"] in casos and p["prompt"].startswith("prompts/06 legislativo/analisis/prompt_")


def test_las_materias_nuevas_alimentan_su_caso():
    assert tipologia.caso_de("demanda_laboral") == "demanda_laboral"
    assert tipologia.caso_de("emergencia") == "emergencia"
    assert tipologia.caso_de("servicio_publico") == "servicio_publico"
    assert tipologia.caso_de("pedido_iniciativa") == "iniciativa_legislativa"
    assert "conflicto_social" in tipologia.materias()


def test_una_demanda_gremial_va_a_demanda_laboral_aunque_su_materia_sea_legislativa():
    r = _p(asunto="Solicitamos apoyo a la homologación del CAFAE de los trabajadores del sindicato regional",
           tipo_documental="solicitud_legislativa")
    assert r[0]["tipo"] == "demanda_laboral" and r[0]["principal"] and "homologacion" in r[0]["motivo"] + "cafae sindicato"


def test_un_pedido_presupuestal_con_cui_es_el_proyecto_y_sin_cui_es_financiamiento():
    con = _p(asunto="Solicito interceder para el financiamiento del proyecto con CUI N° 2345678",
             tipo_documental="proyecto_inversion", identificadores=[{"tipo": "cui", "valor": "2345678"}])
    assert (con[0]["tipo"], con[0]["clave"]) == ("proyecto_inversion", "2345678")
    sin = _p(asunto="Solicito gestión de presupuesto para la obra de pistas del barrio", tipo_documental="presupuestal")
    assert sin[0]["tipo"] == "financiamiento" and sin[0]["clave"] == ""


def test_el_proyecto_de_ley_del_asunto_es_la_clave_y_el_del_texto_es_un_antecedente():
    r = _p(asunto="Solicitamos priorizar el Proyecto de Ley N.° 00721/2026-2031-CD", tipo_documental="solicitud_legislativa",
           identificadores=[{"tipo": "pl", "valor": "721-2026"}, {"tipo": "pl", "valor": "13000-2025"}])
    assert (r[0]["tipo"], r[0]["clave"]) == ("proyecto_ley", "721-2026")
    # Pedir una moción que cita en el texto un proyecto archivado: el pedido de iniciativa, no ese proyecto.
    m = _p(asunto="Solicito promover una Moción de Orden del Día por los caminos de la comunidad",
           tipo_documental="solicitud_legislativa", texto="antecedente: Proyecto de Ley 13000/2025-CR",
           identificadores=[{"tipo": "pl", "valor": "13000-2025"}])
    assert m[0]["tipo"] == "iniciativa_legislativa"


def test_el_numero_del_proyecto_se_reconoce_en_sus_formas():
    assert svc._nombra("pl", "3883-2022", tipologia._plano("Proyecto de Ley N° 3883-22"))
    assert svc._nombra("pl", "12-2026", tipologia._plano("Proposiciones N.os 00012-2026-2031-CD"))
    assert not svc._nombra("pl", "12-2026", tipologia._plano("Proyecto 112/2026"))


def test_una_respuesta_a_un_pedido_va_a_su_pedido_y_cabe_la_ley_que_implementa():
    r = _p(asunto="Atención de pedido de información respecto de la implementación de la Ley N° 30001",
           tipo_documental="informe_actividades", categoria="respuesta", pedido="atiende", clave_pedido="0024-2026-2027-XX-CD/CRP")
    assert (r[0]["tipo"], r[0]["clave"]) == ("pedido_informacion", "0024-2026-2027-XX-CD/CRP")
    assert ("implementacion_norma", "LEY 30001") in {(x["tipo"], x["clave"]) for x in r}


def test_la_ley_en_implementacion_no_nace_de_una_norma_citada():
    # Citar una ley como fundamento no propone su caso ni vincula solo (por_codigo: false).
    assert "norma" not in svc.tipos_por_identificador()
    r = _p(asunto="Solicito información sobre la ejecución del gasto", identificadores=[{"tipo": "norma", "valor": "LEY 27444"}])
    assert all(x["tipo"] != "implementacion_norma" for x in r)


def test_una_invitacion_no_abre_caso_salvo_por_su_asunto():
    assert _p(asunto="Invitación al foro sobre reforma legislativa", tipo_documental="opinion_legislativa") == []
    r = _p(asunto="Invitación a la conmemoración de las víctimas de la protesta de diciembre")
    assert r and r[0]["tipo"] == "derechos_humanos"


def test_un_incendio_forestal_es_emergencia_y_una_mesa_de_dialogo_conflicto():
    assert _p(asunto="Apoyo a las comunidades afectadas por el incendio forestal")[0]["tipo"] == "emergencia"
    assert _p(asunto="Instalación de una mesa de diálogo por la contaminación de la cabecera de cuenca")[0]["tipo"] == "conflicto_social"
    assert _p(asunto="Impulso del proyecto de creación del distrito de Qochapampa")[0]["tipo"] == "demarcacion_territorial"


def test_no_se_propone_el_tipo_en_que_ya_esta():
    r = _p(asunto="Solicitud de fiscalización por presuntas irregularidades", ya_en={"fiscalizacion"})
    assert all(x["tipo"] != "fiscalizacion" for x in r)


def test_el_prompt_pesa_pero_no_decide_solo():
    r = _p(asunto="Remite información", propuesto="control_politico")
    assert r[0]["tipo"] == "control_politico" and r[0]["fuente"] == "prompt"
    assert _p(asunto="Remite información", propuesto="no_existe") == []


def _e(i, asunto, std=""):
    return SimpleNamespace(id=i, asunto=asunto, remitente="Gremio", std_numero=std)


def test_la_reclasificacion_agrupa_por_clave_y_por_envio():
    filas = [
        rc.fila(_e(1, "a", "STD-1"), [{"tipo": "demanda_laboral", "etiqueta": "x", "clave": "", "motivo": "m", "fuente": "senal", "puntos": 3}], {}, "R1"),
        rc.fila(_e(2, "b", "STD-1"), [{"tipo": "demanda_laboral", "etiqueta": "x", "clave": "", "motivo": "m", "fuente": "senal", "puntos": 3}], {}, "R2"),
        rc.fila(_e(3, "c"), [{"tipo": "demanda_laboral", "etiqueta": "x", "clave": "", "motivo": "m", "fuente": "senal", "puntos": 3}], {}, "R3"),
        rc.fila(_e(4, "d"), [{"tipo": "proyecto_ley", "etiqueta": "y", "clave": "5-2026", "motivo": "m", "fuente": "materia", "puntos": 3}],
                {("proyecto_ley", "5-2026"): 77}, "R4"),
        rc.fila(_e(5, "e"), [], {}, "R5"),
    ]
    assert filas[3]["accion"] == "vincular" and filas[3]["caso_id"] == 77 and filas[4]["accion"] == ""
    gs = rc.grupos(filas)
    assert [g["ids"] for g in gs] == [[1, 2], [3], [4]]
    res = rc.resumen(filas, gs)
    assert res["fichas_nuevas"] == 2 and res["vinculos"] == 4 and res["sin_propuesta"] == 1


def test_el_contrato_da_los_temas_del_observatorio_y_el_nodo_de_la_clave():
    fila = contrato.con_temas({"caso_tipo": ["demanda_laboral", "proyecto_inversion"]})
    assert fila["temas"] == ["empleo", "inversion"]
    assert fila["caso_tipo_etiqueta"][0] == tipologia.casos()["demanda_laboral"]["etiqueta"]
    assert contrato.nodo_de_clave("implementacion_norma", "LEY 30001") == "norma:ley-30001"
    assert contrato.nodo_de_clave("proyecto_inversion", "2345678") == "cui:2345678"
    assert contrato.nodo_de_clave("conflicto_social", "") == ""
    assert "mapa_casos" in dir(contrato.RECIBIDOS_V1) and contrato.RECIBIDOS_V1.mapa_casos is contrato.mapa_casos
