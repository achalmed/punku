"""Los pedidos de articulado para la Ley de Presupuesto (punku/presupuesto.py, 2026-11-12): reconocer, montos, fichas,
laboratorio, ayuda memoria y oficio. Puras."""
from punku import oficios_cui
from punku import presupuesto as pres


def test_montos_como_los_escribe_un_oficio():
    assert pres.monto("S/ 14 000 000,00 (CATORCE MILLONES Y 00/100 SOLES)") == 14_000_000.0
    assert pres.monto("S/ 14,000,000.00") == 14_000_000.0
    assert pres.monto("S/. 2.5 millones") == 2_500_000.0
    assert pres.monto("850 000") == 850_000.0
    assert pres.monto(1200) == 1200.0
    assert pres.monto("sin monto") is None
    assert pres.monto("") is None and pres.monto(None) is None
    assert pres.soles(14_000_000) == "S/ 14 000 000,00"
    assert pres.soles_corto(14_000_000) == "S/ 14 M"
    assert pres.soles_corto(2_500_000) == "S/ 2,5 M"


def test_el_anio_de_la_ley_es_el_siguiente_o_el_configurado():
    assert pres.anio_por_omision("2026-11-12") == 2027
    assert pres.anio_por_omision("2026-11-12", "2028") == 2028
    assert pres.etiqueta(2027) == "Presupuesto 2027"


def test_la_regla_reconoce_un_pedido_de_articulado():
    p = pres.detectar(asunto="Solicitud de inclusión de articulados en el proyecto de Ley de Presupuesto del Sector Público para el Año Fiscal 2027")
    assert p and p["pide"] and p["anio_fiscal"] == 2027 and p["instrumento"] == "ley_presupuesto" and p["confianza"] == "media"
    p = pres.detectar(asunto="Solicito incorporar un artículo en el proyecto de ley de crédito suplementario")
    assert p and p["instrumento"] == "credito_suplementario"
    # Por lo que pide al despacho, aunque el asunto sea breve.
    assert pres.detectar(asunto="Pedido de apoyo", pedidos=["incluir una disposición complementaria final en la Ley de Presupuesto 2027"])


def test_la_regla_no_confunde_lo_que_no_pide_articulado():
    # Un informe de ejecución nombra la ley de presupuesto sin pedir artículos.
    assert pres.detectar(asunto="Informe de ejecución presupuestal al tercer trimestre", resumen="Conforme a la Ley de Presupuesto 2026, el avance es de 60 %.") is None
    # Pedir priorizar un CUI (sin articulado) va por el consolidado de los CUI, no por este.
    assert pres.detectar(asunto="Solicito priorizar el proyecto con CUI 2502788 en el Presupuesto 2027") is None
    # El texto completo no decide: solo aporta el año.
    assert pres.detectar(asunto="Remite acta", texto="… inclusión de articulados en la Ley de Presupuesto …") is None
    assert pres.detectar() is None


def _bloque():
    return {"pedido_presupuesto": {
        "pide": True, "anio_fiscal": "2027", "instrumento": "ley_presupuesto", "proyecto_ley": "", "confianza": "alta",
        "evidencia": "asunto: solicitud de inclusión de articulado",
        "articulos": [
            {"titulo": "Financiamiento de la beca de la universidad", "texto": "Autorízase, durante el Año Fiscal 2027…\n\nLos recursos no pueden destinarse a fines distintos.",
             "entidad": "Universidad Nacional de Ejemplo", "pliego": "Ministerio de Educación", "monto": "S/ 14 000 000,00", "cui": "", "sustento": "Brecha de becas"},
            {"titulo": "Continuidad del programa", "texto": "Autorízase…", "monto": None, "cui": "2502788 "},
            {"titulo": "", "texto": ""},
        ]}}


def test_el_bloque_del_prompt_se_valida():
    p = pres.del_pegado(_bloque())
    assert p["anio_fiscal"] == 2027 and p["confianza"] == "alta"
    assert len(p["articulos"]) == 2    # el vacío se descarta
    a1, a2 = p["articulos"]
    assert a1["monto"] == 14_000_000.0 and a1["monto_texto"] == "S/ 14 000 000,00"
    assert a2["cui"] == "2502788" and a2["monto"] is None
    assert pres.del_pegado({"pedido_presupuesto": {"pide": False, "articulos": []}}) is None
    assert pres.del_pegado({}) is None
    # Releer lo ya validado (al registrar) da lo mismo.
    assert pres.del_pegado({"pedido_presupuesto": p}) == p


def test_lo_dicho_por_una_persona_manda_sobre_la_regla():
    asunto = "Solicitud de inclusión de articulados en la Ley de Presupuesto 2027"
    assert pres.del_recibido({}, asunto)
    assert pres.del_recibido({"pedido_presupuesto": {"pide": False}}, asunto) is None


RECIBIDO = {"registro": "REC-2026-00140", "documento": "Oficio N° 0123-2026-UNE", "asunto": "Solicitud de inclusión de articulado",
            "remitente": "Ana Pérez", "institucion": "Universidad Nacional de Ejemplo", "departamento": "Ayacucho", "fecha": "2026-11-05"}


def test_una_ficha_por_articulo_con_su_clave_y_su_origen():
    fichas = pres.fichas_de(pres.del_pegado(_bloque()), RECIBIDO, 2027)
    assert [f["clave"] for f in fichas] == ["REC-2026-00140/1", "REC-2026-00140/2"]
    d = fichas[0]["datos"]
    assert d["monto_pedido"] == 14_000_000.0 and d["oficio_origen"] == "Oficio N° 0123-2026-UNE" and d["estado_pedido"] == "recibido"
    assert d["anio_fiscal_pedido"] == "2027" and d["reconocido_por"] == "prompt" and fichas[0]["departamento"] == "Ayacucho"
    assert fichas[1]["entidad"] == "Universidad Nacional de Ejemplo" and "monto_pedido" not in fichas[1]["datos"]
    # Reconocido por la regla: una sola ficha con el asunto, sin inventar el artículo.
    sola = pres.fichas_de(pres.detectar(asunto="Inclusión de articulado en la Ley de Presupuesto 2027"), RECIBIDO, 2027)
    assert len(sola) == 1 and sola[0]["titulo"] == RECIBIDO["asunto"] and "texto_articulo" not in sola[0]["datos"]
    assert sola[0]["datos"]["reconocido_por"] == "regla"


def _casos():
    fichas = pres.fichas_de(pres.del_pegado(_bloque()), RECIBIDO, 2027)
    otra = pres.fichas_de(pres.del_pegado({"pedido_presupuesto": {"pide": True, "articulos": [
        {"titulo": "Mantenimiento de riego", "texto": "Autorízase a los gobiernos regionales…", "monto": "S/ 3 000 000", "entidad": "Junta de Usuarios"}]}}),
        {**RECIBIDO, "registro": "REC-2026-00141", "documento": "Carta N° 5-2026-JU"}, 2027)
    casos = [{"id": i, "tipo": pres.TIPO, **f} for i, f in enumerate([*fichas, *otra], 1)]
    return casos + [{"id": 99, "tipo": "proyecto_inversion", "datos": {}}]


def test_el_tablero_cuenta_suma_y_dice_lo_que_falta():
    t = pres.tablero(_casos())
    assert t["n"] == 3 and t["entidades"] == 2 and t["recibidos"] == 2
    assert t["monto_total"] == 17_000_000.0 and t["n_con_monto"] == 2
    assert t["por_entidad"][0]["valor"] == "Universidad Nacional de Ejemplo" and t["por_entidad"][0]["monto"] == 14_000_000.0
    assert t["por_estado"][0] == {"valor": "recibido", "etiqueta": "Recibido", "n": 3, "monto": 17_000_000.0}
    assert t["faltan"]["sin_monto"] == [2] and t["faltan"]["sin_texto"] == []


def test_la_ayuda_memoria_es_breve_y_en_orden():
    am = pres.ayuda_memoria(_casos(), 2027)
    assert am["titulo"] == "Ayuda memoria: articulado para el Presupuesto 2027"
    assert [f["n"] for f in am["filas"]] == [1, 2, 3]
    assert am["filas"][0]["oficio"] == "Oficio N° 0123-2026-UNE" and am["filas"][0]["monto_corto"] == "S/ 14 M"
    assert am["filas"][1]["monto_texto"] == "sin monto" and am["filas"][1]["cui"] == "2502788"
    assert am["apertura"].startswith("Señor presidente: traigo 3 pedidos de 2 entidades para el Presupuesto 2027")
    tabla = pres.tabla_ayuda_memoria(am)
    assert tabla["cabecera"][:3] == ["N°", "Oficio", "Entidad que solicita"]
    assert tabla["filas"][-1][2] == "Total" and tabla["filas"][-1][4] == "S/ 17 000 000,00"
    assert "(CUI 2502788)" in tabla["filas"][1][3]


def test_el_oficio_lleva_el_articulado_con_su_titulo_en_negrita():
    modelo = oficios_cui.catalogo()["presupuesto_articulado"]["ley_presupuesto"]
    valores = {"anio": "2027", "apertura": oficios_cui.catalogo()["apertura"], "cierre": oficios_cui.catalogo()["cierre"]}
    o = pres.oficio(_casos(), modelo, valores)
    assert o["asunto"] == "Solicitud de inclusión de articulados en la Ley de Presupuesto del Sector Público para el Año Fiscal 2027"
    assert o["referencia"] == "Carta N° 5-2026-JU; Oficio N° 0123-2026-UNE"
    assert o["n"] == 3 and o["total"] == 17_000_000.0
    negritas = [p["content"][0]["text"] for p in o["cuerpo"] if isinstance(p, dict)]
    assert negritas == ["Artículo X. Financiamiento de la beca de la universidad.", "Artículo XX. Continuidad del programa.",
                        "Artículo XXX. Mantenimiento de riego."]
    assert all(p["content"][0]["marks"] == [{"type": "bold"}] for p in o["cuerpo"] if isinstance(p, dict))
    textos = [p for p in o["cuerpo"] if isinstance(p, str)]
    assert textos[0].startswith("Es grato dirigirme a usted")
    assert "Los recursos no pueden destinarse a fines distintos." in textos     # los párrafos del artículo, separados
    assert any("oralizar y fundamentar dichos pedidos" in t for t in textos)
    assert textos[-1] == oficios_cui.catalogo()["cierre"]
    # El modelo que necesita el número del proyecto de ley, sin él, no tiene asunto (no se ofrece).
    con_pl = oficios_cui.catalogo()["presupuesto_articulado"]["ley_presupuesto_pl"]
    assert pres.oficio(_casos(), con_pl, valores)["asunto"] == ""
    assert "Proyecto de Ley 1234/2026-PE" in pres.oficio(_casos(), con_pl, {**valores, "proyecto_ley": "1234/2026-PE"})["asunto"]


def test_un_articulo_sin_texto_avisa_y_no_inventa():
    cuerpo = pres.articulado([{"titulo": "Pedido de la municipalidad", "texto": "", "entidad": "Municipalidad de Ejemplo", "oficio": "Oficio N° 9"}], "n")
    assert cuerpo[0]["content"][0]["text"] == "Artículo 1. Pedido de la municipalidad."
    assert cuerpo[1] == "[Texto del artículo por completar: pedido de Municipalidad de Ejemplo, Oficio N° 9.]"
