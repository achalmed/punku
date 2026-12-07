"""A qué tema del chat va un recibido: la regla del contrato común de los temas (2026-11-11; punku/remitente.py `decidir`).

Respuestas aparte; «Internos» solo con dos pruebas del Congreso y ninguna en contra; «En físico» solo confirmado por una
persona; «Región» por la SEDE de quien envía (sin sede, de qué trata); «Nacional», lo demás."""
from types import SimpleNamespace as N

from punku import entradas as svc
from punku import remitente as rem


def _e(**k):
    base = dict(remitente="", remitente_cargo="", via="std", departamento="", categoria="", pedido="", responde_a_documento_id=None,
                ficha_extra={}, texto="", documento="")
    return N(**{**base, **k})


def _tipo(tipo, sede="", confianza="alta", origen="pegado", **extra):
    return {"remitente_tipo": tipo, "remitente_tipo_confianza": confianza, "remitente_tipo_origen": origen,
            **({"remitente_departamento": sede} if sede else {}), **extra}


def test_la_fendupp_no_es_internos_rec_136():
    """REC id 136: el bloque puso de remitente al Congreso (el destinatario). Con una sola prueba, no es Internos y se revisa;
    con el esquema 10 (organización, confianza alta, sede Junín), Nacional."""
    viejo = svc.decidir_tema(_e(remitente="Congreso de la República", documento="Oficio N° 029-2026-FENDUPP-H"), "Ayacucho")
    assert viejo.tema == "recibidos" and viejo.revision and "solo una prueba" in viejo.motivo
    nuevo = svc.decidir_tema(_e(remitente="Congreso de la República", documento="Oficio N° 029-2026-FENDUPP-H",
                                ficha_extra=_tipo("organizacion", "Junín", remitente_institucion=
                                                  "Federación Nacional de Docentes Universitarios del Perú")), "Ayacucho")
    assert nuevo.tema == "recibidos" and "se contradicen" in nuevo.motivo


def test_el_particular_sin_confirmar_no_es_en_fisico_rec_139():
    """REC id 139: la vía no prueba que llegó impreso; va por su sede."""
    lima = _e(remitente="Fernando Chumán Racchumi", via="mesa_partes", ficha_extra=_tipo("particular", "Lima"))
    ayacucho = _e(remitente="Fernando Chumán Racchumi", via="mesa_partes", ficha_extra=_tipo("particular", "Ayacucho"))
    assert svc.tema_chat(lima, "Ayacucho") == "recibidos"
    assert svc.tema_chat(ayacucho, "Ayacucho") == "recibidos-region"
    confirmado = _e(remitente="Fernando Chumán Racchumi", via="mesa_partes",
                    ficha_extra=_tipo("particular", "Lima", recibido_impreso=True))
    assert svc.tema_chat(confirmado, "Ayacucho") == "recibidos-fisico"
    # Lo confirmado no saca a un recibido de Internos: el Congreso va primero.
    assert svc.tema_chat(_e(remitente="Hugo Rovira", remitente_cargo="Oficial Mayor",
                            ficha_extra=_tipo("congreso", recibido_impreso=True))) == "recibidos-congreso"


def test_un_oficio_de_la_oficialia_mayor_es_internos():
    assert svc.tema_chat(_e(remitente="Hugo Rovira", remitente_cargo="Oficial Mayor", ficha_extra=_tipo("congreso"))) == "recibidos-congreso"
    # Lo viejo, sin tipo: el cargo y el membrete del PDF (la citación del Pleno, REC id 79).
    citacion = _e(remitente="Hugo Rovira", remitente_cargo="Oficial Mayor",
                  texto="CÁMARA\nDIPUTADOS\nCITACIÓN\nPLENO DE LA CAMARA DE DIPUTADOS\nSeñor (a) Diputado de la República")
    assert svc.tema_chat(citacion) == "recibidos-congreso"
    # Solo el cargo: una prueba, no basta.
    solo = svc.decidir_tema(_e(remitente="Hugo Rovira", remitente_cargo="Oficial Mayor"))
    assert solo.tema == "recibidos" and solo.revision


def test_un_oficio_de_la_ugel_huamanga_es_region():
    ugel = _e(remitente="UGEL Huamanga", remitente_cargo="Director", ficha_extra=_tipo("entidad_publica", "Ayacucho"))
    assert svc.tema_chat(ugel, "Ayacucho") == "recibidos-region"
    # La sede manda sobre de qué trata: una entidad de Lima que habla de Ayacucho es Nacional.
    assert svc.tema_chat(_e(remitente="Ministerio de Salud", departamento="Ayacucho", ficha_extra=_tipo("entidad_publica", "Lima")),
                         "Ayacucho") == "recibidos"
    # Sin sede, el departamento del que trata hace de respaldo.
    assert svc.tema_chat(_e(remitente="Municipalidad de Huanta", departamento="Ayacucho", ficha_extra=_tipo("entidad_publica")),
                         "Ayacucho") == "recibidos-region"


def test_el_congreso_solo_en_el_destinatario_no_es_internos():
    sindicato = _e(remitente="Sindicato Único de Trabajadores", ficha_extra=_tipo("organizacion", "Piura", dirigido_a="Congreso de la República"),
                   texto="SINDICATO UNICO DE TRABAJADORES DEL GOBIERNO REGIONAL PIURA\nPiura, 12 de octubre del 2026\n"
                         "OFICIO N° 409\nSres.\nDIPUTADOS\nCongreso Nacional de la Republica")
    t = svc.decidir_tema(sindicato, "Ayacucho")
    assert t.tema == "recibidos" and not t.revision
    # «Presidente del Congreso Nacional del SUTEP» es el congreso de un sindicato.
    assert not rem.pruebas_congreso("Juan Pérez", "Presidente del Congreso Nacional del SUTEP").a_favor


def test_el_congreso_bicameral_con_dos_pruebas():
    assert svc.tema_chat(_e(remitente="Iber Maraví", remitente_cargo="Senador de la República", departamento="Ayacucho",
                            ficha_extra=_tipo("congreso", "Ayacucho")), "Ayacucho") == "recibidos-congreso"
    assert svc.tema_chat(_e(remitente="Cámara de Diputados", remitente_cargo="Oficialía Mayor")) == "recibidos-congreso"
    comision = _e(remitente="Catherin Palomino", remitente_cargo="Presidenta de la Comisión de Justicia y Derechos Humanos",
                  documento="Oficio Circular N° 0007-2026-2027/CJDHH-CPC-CD")
    assert svc.tema_chat(comision) == "recibidos-congreso"
    # El tipo leído con confianza baja no cuenta; otro tipo con confianza alta contradice.
    assert svc.tema_chat(_e(remitente="Despacho congresal de X", ficha_extra=_tipo("congreso", confianza="baja"))) == "recibidos"
    assert svc.tema_chat(_e(remitente="Oficialía Mayor del Congreso", ficha_extra=_tipo("empresa"))) == "recibidos"


def test_las_respuestas_aparte():
    assert svc.tema_chat(_e(remitente="Contraloría", pedido="parcial")) == "respuestas-pedidos"
    assert svc.tema_chat(_e(remitente="Oficialía Mayor del Congreso", categoria="respuesta", ficha_extra=_tipo("congreso"))) == "respuestas-congreso"
    assert svc.tema_chat(_e(remitente="Oficialía Mayor", categoria="respuesta")) == "respuestas-externas"
    assert svc.tema_chat(_e(remitente="UGEL Huamanga", responde_a_documento_id=12)) == "respuestas-externas"


def test_quien_registra_decide():
    assert svc.tema_chat(_e(remitente="Ministerio", ficha_extra={"tema_chat": "recibidos-fisico"})) == "recibidos-fisico"
    assert svc.tema_chat(_e(remitente="Ministerio", ficha_extra={"tema_chat": "otra-cosa", **_tipo("entidad_publica")})) == "recibidos"


def test_sin_tipo_de_remitente_se_revisa():
    t = svc.decidir_tema(_e(remitente="Juan Pérez"), "Ayacucho")
    assert t.tema == "recibidos" and t.revision and "Falta el tipo de remitente" in t.motivo


def test_un_recibido_es_muestra_de_los_temas_de_lo_que_es():
    """2026-11-09: cada tema con un aviso de datos reales: la materia, la atención y el archivo también eligen tema."""
    from punku.contrato import tema_de_muestra

    base = dict(tipo_documental="", via="std", clase="oficio", estado="nueva", atencion="responder")
    assert tema_de_muestra(N(**{**base, "tipo_documental": "presupuestal"})) == ["analisis-presupuestal"]
    assert tema_de_muestra(N(**{**base, "tipo_documental": "obra_publica"})) == ["inversion-cui"]
    assert tema_de_muestra(N(**{**base, "tipo_documental": "denuncia"})) == ["denuncias"]
    assert tema_de_muestra(N(**{**base, "via": "mesa_virtual"})) == ["atencion"]
    assert tema_de_muestra(N(**{**base, "estado": "archivada", "atencion": "conocimiento"})) == ["atendidos-conocimiento"]
    assert tema_de_muestra(N(**{**base, "atencion": "agendar"})) == ["atendidos-agendados"]
    assert tema_de_muestra(N(**{**base, "estado": "respondida"})) == ["recibidos-atendidos"]
    assert tema_de_muestra(N(**base)) == []


# --- elegirlo en la ficha (2026-11-13) --------------------------------------------------------------------------------

def _con_despacho(monkeypatch, dep="Ayacucho"):
    from punku.config import config

    monkeypatch.setattr(config, "departamento_despacho", dep)


def test_el_selector_dice_lo_elegido_y_lo_que_daria_la_regla(monkeypatch):
    from punku import temas

    _con_despacho(monkeypatch)
    ugel = _e(remitente="UGEL Huamanga", ficha_extra=_tipo("entidad_publica", "Ayacucho"))
    s = temas.del_selector(ugel)
    assert not s["tema_elegido"] and s["tema_regla"] == "recibidos-region"
    assert s["tema_nombre"] == s["tema_regla_nombre"] == "Recibidos · Región Ayacucho"
    assert [t["clave"] for t in s["temas_chat"]] == list(rem.TEMAS_CHAT)
    assert {t["nombre"] for t in s["temas_chat"]} >= {"Recibidos · Nacional", "Respuestas · Pedidos de información"}
    # elegido a mano: manda, y la regla sigue a la vista para volver a ella
    ugel.ficha_extra = {**ugel.ficha_extra, "tema_chat": "recibidos-fisico"}
    s = temas.del_selector(ugel)
    assert s["tema_elegido"] and s["tema_nombre"] == "Recibidos · En físico" and s["tema_regla"] == "recibidos-region"
    # una clave que no es de lo recibido no cuenta como elección
    ugel.ficha_extra = {**ugel.ficha_extra, "tema_chat": "prensa"}
    assert not temas.del_selector(ugel)["tema_elegido"]
    assert rem.nombre_tema("recibidos-region") == "Recibidos · Región" and rem.nombre_tema("otra") == "otra"


def test_elegir_el_tema_manda_y_vaciarlo_vuelve_a_la_regla(monkeypatch):
    import asyncio

    from punku import eventos, temas

    _con_despacho(monkeypatch)

    async def sin_directorio():
        return {}

    monkeypatch.setattr(rem, "instituciones_del_directorio", sin_directorio)
    notas = []
    monkeypatch.setattr(eventos, "bitacora", lambda _s, uid, accion, detalle="": notas.append((uid, detalle)))
    # `tema_aviso`: dónde está hoy su aviso (lo recuerda la Mesa de Partes desde el 2026-11-11)
    ugel = _e(remitente="UGEL Huamanga", ficha_extra=_tipo("entidad_publica", "Ayacucho", tema_aviso="recibidos-region"))
    ugel.id, ugel.requiere_revision = 21, False
    r = asyncio.run(temas.elegir(None, ugel, "recibidos-fisico", 7))
    assert r == {"tema_antes": "recibidos-region", "tema_chat": "recibidos-fisico", "motivo": "lo eligió una persona",
                 "cambio": True, "elegido": True}
    assert ugel.ficha_extra["tema_chat"] == "recibidos-fisico" and ugel.ficha_extra["tema_aviso"] == "recibidos-fisico"
    assert notas[-1] == (7, "Recibido 21: tema elegido a mano: Recibidos · En físico "
                            "(Recibidos · Región Ayacucho → Recibidos · En físico)")
    # elegir el mismo otra vez no cambia nada ni deja constancia
    assert not asyncio.run(temas.elegir(None, ugel, "recibidos-fisico", 7))["cambio"] and len(notas) == 1
    # vacío: vuelve a la regla y el aviso, a su tema
    r = asyncio.run(temas.elegir(None, ugel, "", 7))
    assert r["tema_chat"] == "recibidos-region" and r["cambio"] and not r["elegido"] and "tema_chat" not in ugel.ficha_extra
    assert notas[-1][1].startswith("Recibido 21: el tema vuelve a la regla")
    try:
        asyncio.run(temas.elegir(None, ugel, "prensa", 7))
    except ValueError as x:
        assert "no es un tema de lo recibido" in str(x)
    else:
        raise AssertionError("una clave ajena debía rechazarse")


def test_elegir_en_un_recibido_de_antes_del_tema_aviso_tambien_mueve_su_aviso(monkeypatch):
    """Sin `tema_aviso`, dónde está el aviso lo dice la regla del 2026-11-09, que lee `tema_chat`: se mira antes de
    anotar la elección, o el aviso se quedaría en su tema viejo."""
    import asyncio

    from punku import eventos, temas

    _con_despacho(monkeypatch)

    async def sin_directorio():
        return {}

    monkeypatch.setattr(rem, "instituciones_del_directorio", sin_directorio)
    monkeypatch.setattr(eventos, "bitacora", lambda *_a, **_k: None)
    viejo = _e(remitente="Asociación de Prueba")
    viejo.id, viejo.requiere_revision = 5, False
    r = asyncio.run(temas.elegir(None, viejo, "recibidos-fisico", 7))
    assert r["tema_antes"] == "recibidos" and r["tema_chat"] == "recibidos-fisico" and r["cambio"]
