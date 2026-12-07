"""tests/test_etiquetas.py — las etiquetas de lo recibido (punku/etiquetas.py): las automáticas, breves y exactas, y la
limpieza de los ids."""
from punku import etiquetas as e


def test_las_automaticas_del_consolidado_de_cui():
    assert [a["nombre"] for a in e.automaticas({"2502788": True})] == ["CUI en el consolidado"]
    assert [a["nombre"] for a in e.automaticas({"2502788": True, "2198272": True})] == ["2 CUI en el consolidado"]
    algunos = e.automaticas({"2502788": True, "2198272": False, "2333003": False})
    assert algunos[0]["nombre"] == "1 de 3 CUI en el consolidado" and algunos[0]["color"] == e.AUTO_POR_CONSOLIDAR[1]
    assert e.automaticas({"2502788": False})[0]["nombre"] == "CUI por consolidar"
    assert e.automaticas({}) == []


def test_las_otras_automaticas_y_las_apagadas():
    a = e.automaticas({}, pl_en_seguimiento=1, responde=True, apagadas=["auto:Seguimiento:respuesta"])
    assert [(x["nombre"], x["apagada"]) for x in a] == [("PL en seguimiento", False), ("Responde a un oficio", True)]
    assert all(x["auto"] and x["clave"].startswith("auto:") for x in a)


def test_limpiar_y_color():
    assert e.limpiar([3, "1", 3, 9, "x"], [1, 2, 3]) == [1, 3]
    assert e.color_valido("#1967D2") == "#1967D2" and e.color_valido("rojo") == e.GRIS
    assert len({n for _, n, _ in e.POR_OMISION}) == len(e.POR_OMISION)          # sin nombres repetidos


def test_la_citacion_que_nombra_un_cui_de_paso_no_lleva_etiqueta_de_cui_2026_11_10():
    """REC-2026-00078 (citación al Pleno): el CUI 2192844 venía de una moción en la agenda adjunta y el recibido salía con
    «CUI por consolidar». Solo un recibido que pide algo sobre sus CUI lleva la etiqueta."""
    from punku import priorizacion

    assert e.cuis_de_la_etiqueta(["2192844"], atencion="agendar", clase="citacion") == []
    assert e.cuis_de_la_etiqueta(["2192844"], atencion="conocimiento", clase="oficio") == []
    assert e.cuis_de_la_etiqueta(["2502788", "2192844"], atencion="interceder", clase="oficio") == ["2192844", "2502788"]
    assert e.cuis_de_la_etiqueta(["2192844"], atencion="conocimiento", clase="oficio", pedido="atiende") == ["2192844"]
    # Un pedido con muchos CUI no pasa solo al consolidado, pero sí lleva su etiqueta (la persona los agrega a mano).
    muchos = [f"25{i:05d}" for i in range(12)]
    assert priorizacion.cuis_para_consolidar(muchos, "interceder", "oficio") == []
    assert len(e.cuis_de_la_etiqueta(muchos, "interceder", "oficio")) == 12
    assert priorizacion.cuis_para_consolidar(["2192844"], "agendar", "citacion") == []
    assert priorizacion.pide_sus_cui("agendar", "invitacion") and not priorizacion.pide_sus_cui("agendar", "citacion")


def test_las_preparadas_que_pone_la_regla_al_registrar_2026_11_10():
    assert e.sugeridas("proyecto_inversion", "inversion")[0][0] == e.POR_REGLA_INVERSION
    assert [n for n, _ in e.sugeridas("oficio", "comunicacion", cuis_pedidos=2)] == [e.POR_REGLA_INVERSION]
    assert [n for n, _ in e.sugeridas("representacion", "representacion")] == [e.POR_REGLA_SEMANA]
    assert e.sugeridas("citacion", "agenda") == [] and e.sugeridas("", "") == []
    assert e.sugeridas("representacion", "representacion", clase="citacion") == []      # REC-2026-00078, el Pleno
    # Las dos existen entre las preparadas (si alguien las renombra o retira, la regla no inventa otra).
    preparadas = {n for _, n, _ in e.POR_OMISION}
    assert {e.POR_REGLA_INVERSION, e.POR_REGLA_SEMANA} <= preparadas
    catalogo = [{"id": 7, "nombre": "Inversión pública", "activa": True}, {"id": 9, "nombre": "Para la Semana", "activa": False}]
    assert e.ids_por_nombre(["inversión pública", "Para la Semana", "Salud"], catalogo) == [7]
