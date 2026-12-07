"""La extracción estructurada de un recibido y su mapa de relaciones (2026-11-14; punku/extraccion.py)."""
from punku import extraccion as ex

BLOQUE = {"extraccion": {
    "montos": [{"concepto": "costo actualizado", "monto": "S/ 1 234 567,89", "cui": "2-312-187", "cita": "por S/ 1 234 567,89"},
               {"concepto": "PIM 2026", "monto": "2,500,000.00"}, {"concepto": "sin cifra", "monto": "por definir"}],
    "plazos": [{"que": "remitir el informe", "dias": "10", "tipo_dias": "hábiles", "cita": "en un plazo de 10 días hábiles"},
               {"que": "audiencia", "fecha": "2026-11-31"}],
    "normas": [{"norma": "Ley N.º 32185", "articulos": ["artículo 17"], "cita": "17.1 Autorízase…", "uso": "base legal"},
               {"norma": "Ley 32185", "articulos": ["numeral 17.2"], "cita": "17.2 Dispónese…"},
               {"norma": "D.S. N° 284-2018-EF", "uso": "menciona"}, {"norma": "la Constitución"}],
    "cuis": [{"cui": "2312187", "nombre": "Mejoramiento del camino", "provincia": "Huanta", "monto": "S/ 3 000 000", "pide": "priorizar"},
             {"cui": "12345"}, {"cui": "2312187"}],
    "instituciones": [{"nombre": "Gobierno Regional de Ayacucho", "siglas": "GRA", "rol": "unidad ejecutora"},
                      {"nombre": "Ministerio de Economía y Finanzas", "siglas": "MEF", "rol": "algo raro"}],
    "documentos_citados": [{"documento": "Oficio N° 0216-2026", "relacion": "respuesta"}],
}}


def test_montos_como_numero():
    assert ex.monto("S/ 1 234 567,89") == 1234567.89
    assert ex.monto("1,234,567.89") == 1234567.89
    assert ex.monto("S/. 2 500 000") == 2500000.0
    assert ex.monto("12.500") == 12500.0           # el punto de miles con tres cifras no es decimal
    assert ex.monto("por definir") is None


def test_clave_de_la_norma_es_la_del_mapa():
    assert ex.clave_norma("Ley N.º 27795") == "ley-27795"
    assert ex.clave_norma("D.S. N° 004-2019-JUS") == "ds-004-2019-jus"
    assert ex.clave_norma("Decreto Legislativo N.º 1442") == "dleg-1442"
    assert ex.clave_norma("Decreto de Urgencia 018-2026") == "du-018-2026"
    assert ex.clave_norma("la Constitución") == ""


def test_del_pegado_valida_y_normaliza():
    e = ex.del_pegado(BLOQUE)
    assert [m["monto"] for m in e["montos"]] == [1234567.89, 2500000.0]
    assert e["montos"][0]["cui"] == "2312187"
    assert e["plazos"] == [{"que": "remitir el informe", "fecha": "", "dias": 10, "tipo_dias": "habiles", "cita": "en un plazo de 10 días hábiles"}]
    normas = {n["clave"]: n for n in e["normas"]}
    assert normas["ley-32185"]["articulos"] == ["artículo 17", "numeral 17.2"]     # la misma norma se junta
    assert "17.2" in normas["ley-32185"]["cita"]
    assert normas["ds-284-2018-ef"]["uso"] == "menciona"
    assert any(n["clave"] == "" and n["norma"] == "la Constitución" for n in e["normas"])
    assert [c["cui"] for c in e["cuis"]] == ["2312187"]
    assert e["cuis"][0]["monto"] == 3000000.0
    assert [i["rol"] for i in e["instituciones"]] == ["mencionada", "mencionada"]
    assert e["documentos_citados"][0]["relacion"] == "referencia"


def test_sin_bloque_no_hay_extraccion():
    assert ex.del_pegado({}) is None
    assert ex.del_pegado({"extraccion": {"montos": [], "normas": []}}) is None


def test_identificadores_de_la_extraccion():
    ids = ex.identificadores(ex.del_pegado(BLOQUE))
    assert ("cui", "2312187") in {(i["tipo"], i["valor"]) for i in ids}
    assert sum(1 for i in ids if i["tipo"] == "cui") == 1
    assert sum(1 for i in ids if i["tipo"] == "norma") == 2


def test_el_mapa_usa_los_ids_del_mapa_y_solo_lo_que_existe():
    e = ex.del_pegado(BLOQUE)
    directorio = ex.indice_directorio(
        [(4, "Gobierno Regional de Ayacucho", "GRA", None), (9, "Ministerio de Economía y Finanzas", "MEF", None),
         (10, "Otro ministerio", "MEF", None)],
        [(7, "Juan Pérez Rojas", 4, "Gerente"), (8, "Ana Díaz", 4, ""), (11, "Ana Díaz", 9, "")])
    personas = [{"nombre": "Juan Pérez Rojas", "rol": "firma", "cargo": "Gerente"}, {"nombre": "Ana Díaz"}, {"nombre": "Nadie"}]
    codigos = [{"tipo": "pl", "valor": "123-2026", "texto": "PL 123/2026-CR"}, {"tipo": "cui", "valor": "2345678", "texto": "CUI 2345678"}]
    rel = ex.mapa(5, e, codigos, personas, directorio)
    destinos = {(r["destino"], r["tipo"]) for r in rel}
    assert ("norma:ley-32185", "referencia_normativa") in destinos
    assert ("norma:ds-284-2018-ef", "referencia_normativa") in destinos
    assert ("cui:2312187", "menciona") in destinos and ("cui:2345678", "menciona") in destinos
    assert ("pl:123-2026", "menciona") in destinos
    assert ("persona:7", "menciona") in destinos
    assert not any(d.startswith("persona:8") or d.startswith("persona:11") for d, _ in destinos)   # homónimos: no se adivina
    assert ("inst:4", "menciona") in destinos
    assert ("inst:9", "menciona") in destinos          # por el nombre; las siglas «MEF» las comparten dos
    assert all(r["origen"] == "entrada:5" and r["contexto"] == "extraccion" and r["fuente"] == "auto" for r in rel)
    assert len(rel) == len(destinos)


def test_lo_que_ya_no_prueba_se_quita():
    viejas = [{"destino": "norma:ley-1", "tipo": "referencia_normativa", "contexto": "extraccion", "fuente": "auto"},
              {"destino": "doc:3", "tipo": "responde", "contexto": "referencia", "fuente": "auto"},
              {"destino": "cui:2312187", "tipo": "menciona", "contexto": "extraccion", "fuente": "auto"}]
    nuevas = [{"destino": "cui:2312187", "tipo": "menciona"}]
    assert ex.por_quitar(viejas, nuevas) == [viejas[0]]


def test_el_contrato_ofrece_la_extraccion_y_los_cui_de_un_texto():
    from punku.contrato import RECIBIDOS_V1

    for nombre in ("extraccion", "mencionan", "cuis_del_texto"):
        assert callable(getattr(RECIBIDOS_V1, nombre))


def test_la_edicion_acepta_la_extraccion():
    """2026-11-14: `PUT /api/entradas/{id}` con solo `extraccion` la guardaba en silencio en ningún lado (el modelo no tenía
    el campo y pydantic lo descartaba)."""
    from punku.api_entradas import Cambio

    c = Cambio(extraccion={"normas": [{"norma": "Ley N° 27444"}]})
    assert c.model_dump(exclude_unset=True) == {"extraccion": {"normas": [{"norma": "Ley N° 27444"}]}}
