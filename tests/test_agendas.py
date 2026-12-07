"""Las agendas de pedidos (punku/agendas.py, 2026-11-18): reconocer, clasificar, partir una transcripción, leer la
postura y contrastar. Puras; los textos imitan los asuntos que llegaron a la Mesa de Partes (sin datos de nadie)."""
import pytest

from punku import agendas as ag

P27 = ag.presupuesto(2027)


def test_la_agenda_del_presupuesto_nace_con_sus_tipos():
    assert P27["nombre"] == "Presupuesto 2027" and P27["etiqueta"] == "Presupuesto 2027" and P27["anio"] == "2027"
    claves = [t["clave"] for t in P27["tipos"]]
    assert claves[:3] == ["remuneraciones", "nombramiento", "deuda_social"] and "otros" not in claves
    assert ag.nombres_de_tipos(P27)["otros"] == "Otros pedidos"


def test_validar_limpia_y_exige_lo_esencial():
    v = ag.validar({"nombre": "  Reforma   de pensiones ", "anio": "año 2027", "palabras": "pension; jubilacion; pension",
                    "tipos": [{"nombre": "Bono para cesantes", "senales": "bono\ncesante*"}, {"nombre": "Otros", "clave": "otros"},
                              {"nombre": "Bono para cesantes"}]})
    assert v["nombre"] == "Reforma de pensiones" and v["etiqueta"] == "Reforma de pensiones" and v["anio"] == "2027"
    assert v["palabras"] == ["pension", "jubilacion"]
    assert v["tipos"] == [{"clave": "bono_para_cesantes", "nombre": "Bono para cesantes", "senales": ["bono", "cesante*"]}]
    with pytest.raises(ValueError):
        ag.validar({"nombre": "", "palabras": ["x"]})
    with pytest.raises(ValueError):
        ag.validar({"nombre": "Sin palabras"})


def test_reconoce_los_pedidos_y_no_las_respuestas():
    p = ag.pertenece(P27, asunto="Solicitamos oralizar y sustentar la propuesta de actualización de la escala remunerativa del personal "
                                 "del RENIEC – D. Leg. 728, en la ley de presupuesto 2027.")
    assert p and p["confianza"] == "media"
    # El año en el documento, no en el asunto.
    p = ag.pertenece(P27, asunto="Solicito interceder ante la comisión de presupuesto la inclusión de los siguientes proyectos",
                     texto="… para el año fiscal 2027 …")
    assert p and "documento" in p["motivo"]
    # Sin el año de la agenda: otra agenda (el crédito suplementario 2026).
    assert ag.pertenece(P27, asunto="Solicito la incorporación de proyectos de continuidad en el crédito suplementario 2026.") is None
    # Una respuesta a un pedido de la entidad no es un pedido.
    assert ag.pertenece(P27, asunto="Remito información sobre la asignación presupuestal 2027", es_respuesta=True) is None
    # Informar no es pedir.
    assert ag.pertenece(P27, asunto="Informe de ejecución presupuestal al 2027") is None
    # La etiqueta puesta (por el prompt o una persona) basta.
    assert ag.pertenece(P27, asunto="Solicitamos REUNIÓN.", con_etiqueta=True)["confianza"] == "alta"
    # Solo en las primeras páginas: baja, por revisar.
    p = ag.pertenece(P27, asunto="Saludo y agenda de la federación", texto="Pedimos incorporar en la ley de presupuesto 2027 …")
    assert p and p["confianza"] == "baja"


def test_clasifica_por_tipo_de_pedido():
    c = ag.clasificar(P27, asunto="Propuesta de incorporación de disposición complementaria final en la ley de presupuesto 2027 para la "
                                  "actualización de la escala remunerativa del personal del RENIEC")
    assert c["tipos"][0] == "remuneraciones" and not c["por_revisar"]
    c = ag.clasificar(P27, asunto="Solicitud de impulso de disposiciones sobre el pase del régimen CAS al régimen del Decreto Legislativo "
                                  "N° 728 en la ONPE y el JNE")
    assert c["tipos"][0] == "nombramiento"
    c = ag.clasificar(P27, asunto="Solicitamos oralizar la propuesta de cumplimiento de mandatos judiciales firmes y consentidos")
    assert c["tipos"][0] == "deuda_social"
    c = ag.clasificar(P27, asunto="Solicito gestión en la incorporación de los PI a la ley de presupuesto 2027")
    assert c["tipos"] == ["inversion"]
    c = ag.clasificar(P27, asunto="Exigimos la aprobación del reglamento de la ley de jubilaciones dignas y la asignación presupuestal")
    assert c["tipos"][0] == "pensiones"
    c = ag.clasificar(P27, asunto="Solicitamos priorizar un presupuesto institucional suficiente para el Ministerio Público, que permita "
                                  "financiar la incorporación progresiva de los trabajadores")
    assert c["tipos"][:2] == ["institucional", "nombramiento"] or set(c["tipos"][:2]) == {"institucional", "nombramiento"}
    c = ag.clasificar(P27, asunto="Solicitamos REUNIÓN.")
    assert c["tipos"] == ["otros"] and c["por_revisar"]


def test_la_clase_de_quien_pide():
    assert ag.clase_remitente("Sindicato Nacional de Trabajadores del Registro") == "Sindicato o federación"
    assert ag.clase_remitente("FENTRASEP") == "Sindicato o federación"
    assert ag.clase_remitente("Juan Pérez", "Municipalidad Distrital de Saurama") == "Municipalidad"
    assert ag.clase_remitente("Ana Ruiz", cargo="Gerente Regional de Infraestructura") == "Gobierno regional"
    assert ag.clase_remitente("Ana Ruiz", tipo="particular") == "Ciudadana o ciudadano"
    assert ag.clase_remitente("Ana Ruiz") == "Sin identificar"
    # El membrete ayuda, pero el Congreso del membrete es el destinatario, no quien escribe.
    assert ag.clase_remitente("Ana Ruiz", membrete="FEDERACIÓN NACIONAL DE TRABAJADORES …") == "Sindicato o federación"
    assert ag.clase_remitente("Ana Ruiz", tipo="particular", membrete="Señores del Congreso de la República") == "Ciudadana o ciudadano"


ACTA = """
El señor PRESIDENTE.— Tiene la palabra el señor ministro.

El señor MINISTRO DE ECONOMÍA Y FINANZAS (Fulano de Tal).— Gracias, presidente. En el proyecto de ley hemos considerado
S/ 1 200 millones para el pago de la deuda social y de las sentencias judiciales con calidad de cosa juzgada.

Sobre la escala remunerativa del RENIEC, no hay espacio fiscal este año; lo evaluaremos para el 2028.

La señora MINISTRA DE SALUD.— Lo que queremos decir es lo siguiente: el nombramiento de los trabajadores CAS se hará de
manera progresiva, siempre que exista disponibilidad presupuestal.
"""


def test_parte_un_acta_por_orador():
    trozos = ag.partir(ACTA)
    oradores = [t["orador"] for t in trozos]
    assert oradores[0].startswith("El señor MINISTRO DE ECONOMÍA") and "PRESIDENTE" not in " ".join(oradores)  # lo breve se descarta
    assert any(o.startswith("La señora MINISTRA DE SALUD") for o in oradores)
    # «Lo que queremos decir es lo siguiente:» no es un orador.
    assert not any(o.startswith("Lo que queremos") for o in oradores)


def test_parte_subtitulos_y_texto_de_corrido():
    srt = "\n".join(f"{i}\n00:{i:02d}:00,000 --> 00:{i:02d}:05,000\nEl ministro dice que el presupuesto {i} considera los bonos.\n" for i in range(1, 6))
    trozos = ag.partir(srt, orador_por_omision="Ministro de Economía")
    assert trozos and trozos[0]["minuto"] == "00:01:00" and trozos[0]["orador"] == "Ministro de Economía"
    largo = " ".join(["Hemos incluido el financiamiento del nombramiento docente."] * 40)
    trozos = ag.partir(largo, orador_por_omision="Ministra")
    assert len(trozos) > 1 and all(len(t["texto"]) <= 1000 for t in trozos)
    marcado = "[01:23:45] Hemos incorporado la partida para la universidad pública en el proyecto de ley."
    assert ag.partir(marcado)[0]["minuto"] == "01:23:45"


def test_lee_la_postura():
    assert ag.leer_postura("En el proyecto hemos considerado S/ 1 200 millones")["postura"] == "compromete"
    assert ag.leer_postura("No hay espacio fiscal; no está considerado en el proyecto")["postura"] == "descarta"
    assert ag.leer_postura("Se hará de manera progresiva, siempre que exista disponibilidad")["postura"] == "condiciona"
    assert ag.leer_postura("Hemos incluido el bono, sujeto a la regla fiscal")["postura"] == "condiciona"
    assert ag.leer_postura("El tema de los cesantes es importante")["postura"] == "menciona"


def test_montos_y_autoridades():
    assert ag.montos("hemos considerado S/ 1 200 millones y S/ 350 000 para el resto") == [1_200_000_000.0, 350_000.0]
    assert ag.tipo_autoridad("Ministro de Economía y Finanzas") == "ministro"
    assert ag.tipo_autoridad("Viceministra de Hacienda") == "viceministro"
    assert ag.tipo_autoridad("Jefe nacional", "RENIEC") == "organismo_autonomo"
    assert ag.tipo_autoridad("Fiscal de la Nación") == "organismo_autonomo"
    assert ag.tipo_autoridad("Presidenta de la Comisión de Presupuesto") == "congreso"


def test_los_pronunciamientos_de_una_carga_solo_los_de_la_agenda():
    prs = ag.pronunciamientos(P27, ag.partir(ACTA), autoridad="Fulano de Tal", cargo="Ministro de Economía y Finanzas")
    assert prs and all(p["tipos"] for p in prs)
    deuda = next(p for p in prs if "deuda_social" in p["tipos"])
    assert deuda["postura"] == "compromete" and deuda["montos"] == [1_200_000_000.0]
    escala = next(p for p in prs if "RENIEC" in p["texto"])
    assert escala["postura"] in ("descarta", "condiciona")


def test_las_claves_que_distinguen_un_pedido():
    c = ag.claves_de("Propuesta de escala remunerativa del personal del RENIEC – D. Leg. 728, CAS", "continuidad de la Ley N.º 32504",
                     "CUI 2638004; PL 00450/2026-2031-CD; EXIGENCIA DE RESPALDO")
    assert "reniec" in c and "ley 32504" in c and "2638004" in c and "00450" in c
    assert "cas" not in c and "728" not in c and "exigencia" not in c and "respaldo" not in c


def test_el_contraste():
    pedidos = [
        {"id": 1, "tipos": ["remuneraciones"], "claves": ["reniec"]},
        {"id": 2, "tipos": ["deuda_social"], "claves": ["fentrasep"]},
        {"id": 3, "tipos": ["pensiones"], "claves": ["ley 31923"]},
        {"id": 4, "tipos": ["inversion"], "claves": ["2638004"]},
    ]
    pronuncias = [
        {"id": 10, "autoridad": "Ministro de Economía", "tipo_autoridad": "ministro", "tipos": ["remuneraciones"], "postura": "descarta",
         "texto": "Sobre la escala del RENIEC no hay espacio fiscal."},
        {"id": 11, "autoridad": "Ministro de Economía", "tipo_autoridad": "ministro", "tipos": ["deuda_social"], "postura": "compromete",
         "texto": "Hemos considerado la deuda social."},
        {"id": 12, "autoridad": "Jefa del RENIEC", "tipo_autoridad": "organismo_autonomo", "tipos": ["remuneraciones"], "postura": "compromete",
         "texto": "La nueva escala del RENIEC está considerada en nuestro pliego."},
    ]
    c = ag.contraste(P27, pedidos, pronuncias)
    estados = {p["id"]: p["estado"] for p in c["pedidos"]}
    # El RENIEC lo nombran dos: la mejor postura de lo directo manda (lo incluye su jefa, aunque el MEF lo descarte).
    assert estados == {1: "considerado", 2: "solo_tema", 3: "sin_pronunciamiento", 4: "sin_pronunciamiento"}
    assert c["pedidos"][0]["cita"]["autoridad"] == "Jefa del RENIEC" and c["pedidos"][0]["directos"] == [12, 10]
    rem = next(t for t in c["por_tipo"] if t["clave"] == "remuneraciones")
    assert rem["pedidos"] == 1 and rem["pronunciamientos"] == 2 and rem["posturas"]["descarta"] == 1 and rem["atendidos"] == 1
    pen = next(t for t in c["por_tipo"] if t["clave"] == "pensiones")
    assert "ninguna autoridad" in pen["lectura"]
    assert [f["autoridad"] for f in c["matriz"]] == ["Ministro de Economía", "Jefa del RENIEC"]
    assert c["matriz"][0]["dominante"] == {"remuneraciones": "descarta", "deuda_social": "compromete"}
    assert c["atendidos"] == 1 and c["n_pronunciamientos"] == 3


def test_la_fila_del_pedido_para_el_motor():
    from punku.consolidados import fila_agenda_pedido

    nombres = ag.nombres_de_tipos(P27)
    p = {"entrada_id": 7, "registro": "REC-2026-00007", "fecha": "2026-11-10", "remitente": "Ana", "institucion": "", "clase_remitente": "Sindicato o federación",
         "asunto": "Escala del RENIEC", "tipos": ["remuneraciones", "reglas"], "estado": "incluido", "origen": "regla", "confianza": "media",
         "contraste_etiqueta": "Una autoridad lo descarta", "cita": {"autoridad": "Ministro", "postura": "descarta", "texto": "No hay espacio fiscal."},
         "directos": [3], "por_tema": [4, 5]}
    f = fila_agenda_pedido("Presupuesto 2027", p, nombres)
    assert f["tipos"] == ["Remuneraciones, escalas y bonos", "Reglas de gasto y texto de la ley"] and f["tipo_principal"] == "Remuneraciones, escalas y bonos"
    assert f["institucion"] is None and f["mes"] == "2026-11" and f["estado"] == "Incluido" and f["origen"] == "la regla"
    assert f["contraste"] == "Una autoridad lo descarta" and f["postura"] == "Lo descarta" and f["n_directos"] == 1 and f["n_tema"] == 2
    assert f["_enlace"] == "/recibidos?ver=7"
    # Un posible (sin contraste): las columnas del contraste quedan vacías, no «sin pronunciamiento».
    g = fila_agenda_pedido("Presupuesto 2027", {**p, "estado": "posible", "cita": None, "contraste_etiqueta": None}, nombres)
    del p["cita"], p["contraste_etiqueta"]
    h = fila_agenda_pedido("Presupuesto 2027", {**p, "estado": "posible"}, nombres)
    assert h["contraste"] is None and h["autoridad"] is None and g["autoridad"] is None


def test_la_referencia_apa_de_una_carga():
    from punku.api_agendas import referencia_apa
    from punku.modelos import AgendaCarga

    c = AgendaCarga(titulo="Sustentación del pliego ante la Comisión de Presupuesto", clase="transcripcion", autoridad="Fulano",
                    entidad="Ministerio de Economía y Finanzas", fecha="2026-11-18",
                    fuente={"medio": "Congreso TV", "url": "https://example.org/v"})
    assert referencia_apa(c) == ("Ministerio de Economía y Finanzas. (2026, 18 de noviembre). Sustentación del pliego ante la Comisión de "
                                 "Presupuesto [Transcripción]. Congreso TV. https://example.org/v")
    assert "(s. f.)" in referencia_apa(AgendaCarga(titulo="Nota", clase="nota", autoridad="Ana", fuente={}))


def test_el_nombre_del_orador_limpio():
    assert ag.nombre_orador("El señor MINISTRO DE ECONOMÍA Y FINANZAS") == "Ministro de Economía y Finanzas"
    assert ag.nombre_orador("La señora JEFA DEL RENIEC") == "Jefa del RENIEC"
    assert ag.nombre_orador("El señor MINISTRO DE SALUD (Fulano de Tal).") == "Ministro de Salud (Fulano de Tal)"
    assert ag.nombre_orador("Ministra de Salud") == "Ministra de Salud"
    prs = ag.pronunciamientos(P27, ag.partir(ACTA), autoridad="Fulano")
    assert prs[0]["orador"].startswith("Ministro de Economía y Finanzas") and prs[0]["cargo"].startswith("Ministro de Economía")


def test_la_postura_de_su_tema():
    c = ag.contraste(P27, [{"id": 1, "tipos": ["inversion"], "claves": ["2638004"]}],
                     [{"id": 9, "autoridad": "Ministro", "tipos": ["inversion"], "postura": "compromete", "texto": "Obras para los gobiernos locales."}])
    assert c["pedidos"][0]["estado"] == "solo_tema" and c["pedidos"][0]["tema_postura"] == "compromete"
    assert c["por_tipo"][0]["lectura"] == "1 pedido; 1 con su tema tratado; de las autoridades, 1 con compromiso."
