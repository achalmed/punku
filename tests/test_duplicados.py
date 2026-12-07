"""Duplicados y parentescos (punku/duplicados.py) e identificadores (punku/identificadores.py): puras, sin base."""
from punku import duplicados as d
from punku import identificadores as ids

OFICIO = ("Oficio N° 0456-2026-MPH/A. Señor diputado: en atención a su pedido remitimos el informe técnico del proyecto "
          "de mejoramiento del servicio de agua potable del distrito, con CUI 2345678, cuyo expediente técnico está en "
          "revisión por la unidad formuladora. Se adjuntan los cuadros de avance físico y financiero del año 2026. ") * 4
INFORME = ("Informe Técnico N° 012-2026-MPH/GIDU. Asunto: situación del expediente técnico. El proyecto con CUI 2345678 "
           "presenta observaciones del evaluador sobre el estudio de suelos y la disponibilidad hídrica; se recomienda "
           "levantar las observaciones en treinta días calendario y actualizar el presupuesto de obra. ") * 4


def test_cinco_archivos_del_mismo_envio_std_no_son_duplicados():
    """El caso de Edison: cinco archivos de una respuesta, todos con el prefijo del STD; ninguno bloquea."""
    textos = [OFICIO, INFORME, "Cuadro de avance físico " * 60, "Panel fotográfico de la obra " * 60, "Acta de visita " * 60]
    hs = [d.Huella(nombre=f"2437652_{i}.pdf", sha256=f"sha{i}", texto=t, std="2437652") for i, t in enumerate(textos)]
    for h in hs:
        lista = d.parientes(h, hs)
        assert d.duplicado_de(lista) is None
        assert all(p["grado"] in ("mismo_envio", "relacionado") for p in lista)


def test_mismo_archivo_bloquea():
    a = d.Huella(nombre="a.pdf", sha256="x", texto=OFICIO)
    b = d.Huella(nombre="b.pdf", id=7, sha256="x", texto=OFICIO)
    p = d.parentesco(a, b)
    assert p["grado"] == "identico" and p["bloquea"]
    assert d.duplicado_de([p])["id"] == 7


def test_mismo_contenido_con_otros_bytes_avisa_sin_bloquear():
    a = d.Huella(sha256="1", texto=OFICIO)
    b = d.Huella(sha256="2", texto=OFICIO.upper().replace(".", " . "), id=3)
    p = d.parentesco(a, b)
    assert p["grado"] == "mismo_contenido" and not p["bloquea"] and p["confirmar"]


def test_otra_version_del_mismo_documento():
    cambiado = OFICIO.replace("treinta", "cuarenta").replace("2026. ", "2026, con la firma del gerente. ")
    a = d.Huella(sha256="1", texto=OFICIO, documento="Oficio N° 0456-2026-MPH/A", remitente="Municipalidad")
    b = d.Huella(sha256="2", texto=cambiado + " Fe de erratas.", documento="Oficio N.º 456-2026-MPH/A", remitente="municipalidad", id=9)
    assert d.parentesco(a, b)["grado"] == "version"


def test_documentos_distintos_que_comparten_cui_solo_se_relacionan():
    a = d.Huella(sha256="1", texto=OFICIO, identificadores=frozenset({"cui:2345678"}))
    b = d.Huella(sha256="2", texto=INFORME, identificadores=frozenset({"cui:2345678"}), id=4)
    p = d.parentesco(a, b)
    assert p["grado"] == "relacionado" and "2345678" in p["motivo"] and not p["bloquea"]


def test_escaneo_sin_texto_no_es_mismo_contenido():
    assert d.huella_texto("hoja 1") == ""
    a, b = d.Huella(sha256="1", texto=""), d.Huella(sha256="2", texto="")
    assert d.parentesco(a, b) is None


def test_numero_documental():
    assert d.numero_documental("Oficio N.º 0456-2026-MPVA/ALC") == d.numero_documental("OFICIO N° 456-2026-MPVA-ALC")
    assert d.numero_documental("Carta simple") == ""


def test_identificadores_del_texto():
    t = ("Ref.: Oficio N° 123. Proyecto con CUI N° 2483904 (Código SNIP 123456). Se remite el Proyecto de Ley N.º 1234/2025-CR, "
         "el Expediente N° 2026-0012345 y la Resolución Ministerial N.º 123-2026-MINEDU, conforme a la Ley N.º 32185. RUC 20123456789.")
    hallados = {(x["tipo"], x["valor"]) for x in ids.extraer(t)}
    assert ("cui", "2483904") in hallados
    assert ("snip", "123456") in hallados
    assert ("pl", "1234-2025") in hallados
    assert ("expediente", "2026-0012345") in hallados
    assert ("ruc", "20123456789") in hallados
    assert any(t == "norma" and "32185" in v for t, v in hallados)


def test_un_numero_suelto_no_es_un_cui():
    assert ids.extraer("Se atendió a 2345678 personas en el año") == []
    assert ids.extraer("CUI 12345") == []     # un CUI tiene siete dígitos


def test_identificadores_del_pegado():
    l = ids.del_pegado([{"tipo": "cui", "valor": "2-345-678"}, {"tipo": "CUI", "valor": "2345678"}, {"tipo": "pl", "valor": "PL 0123/2026-CD"},
                        {"tipo": "cui", "valor": "null"}, {"tipo": "Código de obra", "valor": "OB-12"}])
    assert [(x["tipo"], x["valor"]) for x in l] == [("cui", "2345678"), ("pl", "123-2026"), ("codigo_de_obra", "OB-12")]
    assert ids.claves(l) == frozenset({"cui:2345678", "pl:123-2026"})


def test_cui_con_el_n_que_lee_el_ocr():
    for t in ("Liquidación del PI\ncon CUI N? 2225084.", "PIP CON CUI N*2225084", "con CUI Nº 2225084", "CUI N.° 2225084"):
        assert [(x["tipo"], x["valor"]) for x in ids.extraer(t)] == [("cui", "2225084")], t


def test_el_numero_de_un_pedido_empieza_en_su_primera_cifra():
    from punku import identificadores as idents

    assert idents.normalizar("pedido", "Oficio Múltiple N°0011-2026-2027-XXXX-CD/CRP") == "0011-2026-2027-XXXX-CD/CRP"
    assert idents.normalizar("pedido", "0011-2026-2027-XXXX-CD/CRP") == "0011-2026-2027-XXXX-CD/CRP"
    assert idents.normalizar("oficio", "OFICIO N° 001748-2026-GRA/GR-GG") == "001748-2026-GRA/GR-GG"


def test_la_cota_nunca_queda_bajo_la_semejanza():
    import random

    azar = random.Random(7)
    for _ in range(300):
        a = frozenset(azar.sample(range(200), azar.randint(1, 120)))
        b = frozenset(azar.sample(range(200), azar.randint(1, 120)))
        assert d.cota(a, b) >= d.semejanza(a, b)


def test_la_cota_no_cambia_ningun_parentesco(monkeypatch):
    """Saltar el cruce de tejas cuando la cota no alcanza (2026-11-09) da los mismos grados, motivos y semejanzas que
    cruzarlas siempre: textos de tamaños distintos, con y sin número, STD o identificadores compartidos."""
    import random

    azar = random.Random(11)
    frases = [OFICIO, INFORME, "Cuadro de avance físico del proyecto " * 30, "Acta de visita a la obra con CUI 2345678 " * 25]
    hs = []
    for i in range(40):
        partes = azar.sample(frases, azar.randint(1, 3))
        texto = " ".join(p[: azar.randint(200, len(p))] for p in partes)
        hs.append(d.Huella(nombre=f"{i}.pdf", id=i, sha256=f"s{i}", texto=texto, std=azar.choice(["", "2437652", "2437653"]),
                           documento=azar.choice(["", "Oficio N° 0456-2026-MPH/A", "Informe N° 012-2026"]),
                           identificadores=frozenset(azar.sample(["cui:2345678", "pl:12-2026", ""], 1)) - {""}))
    con_cota = [d.parientes(h, hs) for h in hs]
    monkeypatch.setattr(d, "cota", lambda a, b: 1.0)
    sin_cota = [d.parientes(h, hs) for h in hs]
    assert con_cota == sin_cota
    assert any(p for lista in con_cota for p in lista)


def test_metadatos_primero_el_texto_solo_con_candidatos():
    """2026-11-09: casi el mismo texto sin ningún metadato en común no se mide por defecto; sí al pedirlo («por texto»)."""
    a = d.Huella(nombre="a.pdf", sha256="a", texto=OFICIO + " posdata")
    b = d.Huella(nombre="b.pdf", id=3, sha256="b", texto=OFICIO)
    assert not d.candidato(a, b)
    assert d.parentesco(a, b) is None
    p = d.parentesco(a, b, por_texto=True)
    assert p["grado"] == "version" and p["confirmar"]


def test_el_remitente_solo_no_basta_con_la_fecha_si():
    base = dict(texto=OFICIO, remitente="Municipalidad Provincial de Huanta")
    a = d.Huella(nombre="a.pdf", sha256="a", fecha="2026-11-03", paginas=2, **{**base, "texto": OFICIO + " posdata"})
    otro_dia = d.Huella(nombre="b.pdf", id=4, sha256="b", fecha="2026-10-01", paginas=5, **base)
    mismo_dia = d.Huella(nombre="c.pdf", id=5, sha256="c", fecha="2026-11-03", paginas=7, **base)
    assert not d.candidato(a, otro_dia) and d.parentesco(a, otro_dia) is None
    assert d.candidato(a, mismo_dia) and d.parentesco(a, mismo_dia)["grado"] == "version"


def test_fecha_y_paginas_sin_remitente_hacen_candidato():
    a = d.Huella(nombre="a.pdf", sha256="a", fecha="2026-11-03", paginas=3)
    b = d.Huella(nombre="b.pdf", id=6, sha256="b", fecha="2026-11-03", paginas=3)
    c = d.Huella(nombre="c.pdf", id=7, sha256="c", fecha="2026-11-03", paginas=4)
    assert d.candidato(a, b) and not d.candidato(a, c)


# --- la detección robusta de los CUI (2026-11-14) ------------------------------------------------------------------

def _cuis(t: str) -> list[str]:
    return [x["valor"] for x in ids.extraer(t) if x["tipo"] == "cui"]


def test_una_lista_de_cui_tras_un_solo_rotulo():
    assert _cuis("Los proyectos con CUI N° 2312187, 2345678 y 2456789 del distrito") == ["2312187", "2345678", "2456789"]
    assert _cuis("CUI 2312187 2345678") == ["2312187", "2345678"]
    assert _cuis("CUI N° 2312187; N° 2345678 / 2456789") == ["2312187", "2345678", "2456789"]


def test_los_rotulos_largos_y_el_ocr():
    assert _cuis("Código Único de Inversión (CUI) N° 2312187.") == ["2312187"]
    assert _cuis("Cód. Único de Inversiones: 2-312-187") == ["2312187"]
    assert _cuis("el código de inversión 2484001 en ejecución") == ["2484001"]
    assert _cuis("con CUl N° 2312187") == ["2312187"]
    assert _cuis("en la cultura 2312187") == []


def test_los_cui_de_un_cuadro_con_su_columna():
    t = ("N°  CUI      NOMBRE DEL PROYECTO        MONTO\n"
         "1   2312187  Mejoramiento del camino    1,234,567.00\n"
         "2   2345678  Creación del puesto        2500000.00\n"
         "    Teléfono 2999999.5  DNI 23456789\n")
    hallados = ids.extraer(t)
    assert [x["valor"] for x in hallados if x["tipo"] == "cui"] == ["2312187", "2345678"]
    assert hallados[0]["texto"].startswith("cuadro con columna CUI")
    # Sin la columna «CUI», siete cifras sueltas no son un CUI.
    assert _cuis("1   2312187  Mejoramiento del camino") == []
