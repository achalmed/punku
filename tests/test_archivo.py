"""El archivo de lo recibido (2026-10-31, punku/archivo.py y punku/papelera.py): la convención de nombres y carpetas,
el plan de un recibido, las mudanzas sin pisar nada, el principal que dice el prompt, la historia y la papelera."""
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from punku import archivo as arch
from punku import entradas as e
from punku import papelera


# --- nombres ---------------------------------------------------------------------------------------------------


def test_el_numero_de_registro_y_su_carpeta():
    assert arch.texto_registro(2026, 12) == "REC-2026-00012"
    assert arch.carpeta_de("REC-2026-00012") == "recibidos/2026/REC-2026-00012"
    assert arch.carpeta_de("MPV-2027-00001") == "recibidos/2027/MPV-2027-00001"
    assert arch.carpeta_de("raro") == "recibidos/sin-numero/raro"


def test_el_principal_dice_numero_quien_y_que():
    n = arch.nombre_principal("REC-2026-00012", "SUTE Huanta", "Delegación de facultades")
    assert n == "REC202600012_SUTE-Huanta_Delegacion-de-facultades.pdf"
    assert arch.nombre_principal("REC-2026-00012", "", "") == "REC202600012.pdf"
    largo = arch.nombre_principal("MPV-2026-00001", "Sindicato Unitario de Trabajadores " * 4, "Pedido " * 40)
    assert largo.startswith("MPV202600001_") and largo.endswith(".pdf") and len(largo) <= arch.VISIBLE


def test_con_tipo_y_numero_el_nombre_es_corto_y_con_pocas_rayas():
    """2026-11-09, Edison: «por tipo y número, pero sin abusar de las rayas: debe verse bien en el celular»."""
    assert arch.identidad("Oficio N° 000411-2026-GRA/GR", "2026") == "OF-411-GRA"
    assert arch.identidad("Oficio N° 011-CGGP.1969/ID", "2026") == "OF-11-CGGP"
    assert arch.identidad("RESOLUCIÓN DE ALCALDÍA N° 589-2018", "2026") == "RA-589-2018"
    assert arch.identidad("Informe Externo N° D000193-2025-JUS/PGE-PPES", "2026") == "IE-D193-2025-JUS"
    assert arch.identidad("OFICIO MÚLTIPLE Nº 0045-2026-GRA/GG", "2026") == "OM-45-GRA"
    assert arch.identidad("Carta s/n", "2026") == ""
    assert arch.identidad("Oficio N° -2026-SERVIR-PE", "2026") == "OF-SN-SERVIR"
    assert arch.identidad("CARTA S/N-2026", "2026") == "CARTA-SN"
    assert arch.identidad("Carta S/N-2025", "2026") == "CARTA-SN-2025"
    assert arch.identidad("Memorando N° 2086-2026-EF/50.07", "2026") == "MEM-2086-EF"
    assert arch.identidad("Oficio N° 2016-2026-MINEDU", "2026") == "OF-2016-MINEDU"
    # Las siglas de Gestión documental (entradas.SERIES_PROPIAS): carta, memorando, informe, solicitud, acta.
    assert arch.identidad("Carta N° 15-2026-SUTE", "2026") == "CARTA-15-SUTE"
    assert arch.identidad("Memorándum N° 080-2026-GRA", "2026") == "MEM-80-GRA"
    assert arch.identidad("Solicitud N° 3", "2026") == "SOL-3"
    assert arch.identidad("Acta N° 2-2026-CR", "2026") == "ACT-2-CR"
    assert arch.junto("REC-2026-00039") == "REC202600039"
    assert arch.identidad("", "2026") == ""
    n = arch.nombre_principal("REC-2026-00039", "Moisés Paucar Toro", "Solicitamos audiencia", documento="Oficio N° 011-CGGP.1969/ID")
    assert n == "REC202600039_OF-11-CGGP.pdf"
    assert arch.nombre_derivado("anexo", "REC-2026-00039", "OF-411-GRA", 1) == "ADJ-REC202600039_01_OF-411-GRA.pdf"


def test_los_derivados_llevan_prefijo_y_orden():
    assert arch.nombre_derivado("anexo", "REC-2026-00012", "Informe técnico", 2) == "ADJ-REC202600012_02_Informe-tecnico.pdf"
    assert arch.nombre_derivado("subsanacion", "MPV-2026-00001", "DNI", 1, ".jpg") == "SUB-MPV202600001_01_DNI.jpg"
    assert arch.nombre_derivado("respuesta", "MPV-2026-00001", "OF-0061-2026-2027") == "RESP-MPV202600001_OF-0061-2026-2027.pdf"
    assert arch.nombre_derivado("version", "REC-2026-00012", "foliado") == "VER-REC202600012_foliado.pdf"
    assert arch.que_de_version("ENT-1234567_foliado.pdf") == "foliado"
    assert arch.que_de_version("salida.pdf") == "version"
    assert "/" not in arch.nombre_derivado("version", "REC-2026-00012", arch.que_de_version("x_../../otro.pdf"))
    assert len(arch.nombre_derivado("anexo", "MPV-2026-00001", "Muy " * 40, 3)) <= arch.VISIBLE


# --- el plan de un recibido ------------------------------------------------------------------------------------


def test_el_plan_ordena_todo_en_la_carpeta_del_numero():
    piezas = [
        arch.Pieza("recibidos/entradas/2026-10/ENT-SN_Pedido.pdf", "principal"),
        arch.Pieza("recibidos/entradas/2026-10/ENT-SN_Pedido/01_Planos.pdf", "anexo", numero=1, que="Planos"),
        arch.Pieza("recibidos/entradas/2026-10/ENT-SN_Pedido/02_Planos.pdf", "anexo", numero=2, que="Planos"),
        arch.Pieza("recibidos/entradas/2026-10/ENT-SN_Pedido_foliado.pdf", "version", que="foliado"),
    ]
    d = arch.plan("REC-2026-00003", "Municipio", "Pedido de agua", piezas)
    c = "recibidos/2026/REC-2026-00003"
    assert d[piezas[0].archivo] == f"{c}/REC202600003_Municipio_Pedido-de-agua.pdf"
    assert d[piezas[1].archivo] == f"{c}/ADJ-REC202600003_01_Planos.pdf"
    assert d[piezas[2].archivo] == f"{c}/ADJ-REC202600003_02_Planos.pdf"
    assert d[piezas[3].archivo] == f"{c}/VER-REC202600003_foliado.pdf"
    # Ya en su sitio: el mismo destino (idempotente).
    ya = [arch.Pieza(v, p.rol, p.numero, p.que) for p, v in zip(piezas, d.values())]
    # Un anexo cuya ficha dice su tipo y número se nombra por ellos.
    con = [arch.Pieza("x/a.pdf", "anexo", numero=1, que="Planos", documento="Oficio N° 000411-2026-GRA/GR")]
    assert arch.plan("REC-2026-00003", "Municipio", "Pedido", con)["x/a.pdf"] == f"{c}/ADJ-REC202600003_01_OF-411-GRA.pdf"
    assert all(a == b for a, b in arch.plan("REC-2026-00003", "Municipio", "Pedido de agua", ya).items())


def test_dos_destinos_iguales_se_distinguen_y_el_original_sigue_a_su_gemelo():
    piezas = [
        arch.Pieza("a/principal.pdf", "principal"),
        arch.Pieza("a/v1.pdf", "version", que="foliado"),
        arch.Pieza("a/v2.pdf", "version", que="foliado"),
        arch.Pieza("a/.original/principal.pdf", "original", gemelo="a/principal.pdf"),
    ]
    d = arch.plan("MPV-2026-00001", "Ana", "Pedido", piezas)
    assert d["a/v1.pdf"].endswith("VER-MPV202600001_foliado.pdf")
    assert d["a/v2.pdf"].endswith("VER-MPV202600001_foliado-2.pdf")
    assert d["a/.original/principal.pdf"] == "recibidos/2026/MPV-2026-00001/.original/MPV202600001_Ana_Pedido.pdf"


def test_mudar_no_pisa_y_quita_las_carpetas_vacias(tmp_path, monkeypatch):
    from punku import config as cfg

    monkeypatch.setattr(cfg, "raiz", lambda: tmp_path)
    viejo = tmp_path / "recibidos/entradas/2026-10"
    (viejo / "ENT-SN").mkdir(parents=True)
    (viejo / "ENT-SN.pdf").write_bytes(b"%PDF-principal")
    (viejo / "ENT-SN/01_a.pdf").write_bytes(b"%PDF-a")
    (viejo / "ENT-SN/02_b.pdf").write_bytes(b"%PDF-b")
    # Intercambiar los nombres de dos anexos: ninguno pisa al otro.
    finales = arch.mudar({
        "recibidos/entradas/2026-10/ENT-SN.pdf": "recibidos/2026/REC-2026-00001/REC-2026-00001.pdf",
        "recibidos/entradas/2026-10/ENT-SN/01_a.pdf": "recibidos/entradas/2026-10/ENT-SN/02_b.pdf",
        "recibidos/entradas/2026-10/ENT-SN/02_b.pdf": "recibidos/entradas/2026-10/ENT-SN/01_a.pdf",
    })
    assert (tmp_path / finales["recibidos/entradas/2026-10/ENT-SN/01_a.pdf"]).read_bytes() == b"%PDF-a"
    assert finales["recibidos/entradas/2026-10/ENT-SN/01_a.pdf"].endswith("02_b.pdf")
    assert (tmp_path / "recibidos/2026/REC-2026-00001/REC-2026-00001.pdf").read_bytes() == b"%PDF-principal"
    assert not list((viejo / "ENT-SN").glob(".~mudanza-*"))
    # Una carpeta que queda vacía se quita; la raíz de lo recibido, nunca.
    arch.mudar({k: f"recibidos/2026/REC-2026-00001/{k.rsplit('/', 1)[1]}" for k in
                ("recibidos/entradas/2026-10/ENT-SN/01_a.pdf", "recibidos/entradas/2026-10/ENT-SN/02_b.pdf")})
    assert not (tmp_path / "recibidos/entradas").exists() and (tmp_path / "recibidos").is_dir()


def test_mover_a_no_pisa_otro(tmp_path, monkeypatch):
    from punku import config as cfg

    monkeypatch.setattr(cfg, "raiz", lambda: tmp_path)
    for contenido in (b"%PDF-uno", b"%PDF-dos"):
        llega = tmp_path / "llega.pdf"
        llega.write_bytes(contenido)
        rel = arch.mover_a(llega, "recibidos/2026/REC-2026-00001/VER-REC-2026-00001_foliado.pdf")
        assert (tmp_path / rel).read_bytes() == contenido and not llega.exists()
    assert sorted(p.name for p in (tmp_path / "recibidos/2026/REC-2026-00001").iterdir()) == [
        "VER-REC-2026-00001_foliado-2.pdf", "VER-REC-2026-00001_foliado.pdf"]


def test_absoluta_no_sale_de_la_raiz(tmp_path, monkeypatch):
    from punku import config as cfg

    monkeypatch.setattr(cfg, "raiz", lambda: tmp_path / "docs")
    (tmp_path / "docs").mkdir()
    (tmp_path / "fuera.pdf").write_bytes(b"x")
    assert arch.absoluta("../fuera.pdf") is None and arch.absoluta("") is None
    assert arch.original_de("recibidos/2026/X/X.pdf") == "recibidos/2026/X/.original/X.pdf"


# --- el principal que dice el prompt ---------------------------------------------------------------------------


def test_indice_del_principal():
    nombres = ["Anexo 1 planos.pdf", "Oficio 045-2026.pdf", "Fotos.pdf"]
    assert e.indice_principal("Oficio 045-2026.pdf", nombres) == 1
    assert e.indice_principal("oficio 045-2026", nombres) == 1          # sin extensión ni mayúsculas
    assert e.indice_principal("Oficio", nombres) == 1                   # contenido, uno solo
    assert e.indice_principal("Anexo", ["Anexo 1.pdf", "Anexo 2.pdf"]) is None   # dos a medias: ninguno
    assert e.indice_principal("", nombres) is None
    assert e.indice_principal("Carta.pdf", nombres) is None


# --- la historia de la sección «Recepción» -----------------------------------------------------------------------


def test_la_historia_de_un_recibido():
    r = SimpleNamespace(via="correo", creado_en=datetime(2026, 10, 14, 15, 20, tzinfo=timezone.utc), creado_por=3,
                        ampliaciones=[{"en": "2026-10-20T10:00:00+00:00", "dias": 7, "antes": "2026-10-21", "plazo": "2026-10-30",
                                       "usuario_id": 3}],
                        respondida_en=None, archivada_en=datetime(2026, 10, 31, tzinfo=timezone.utc), estado="archivada")
    h = e.historia(r, {3: "Ana"})
    assert [x["texto"] for x in h] == ["Registrado · llegó por correo", "Plazo ampliado 7 días hábiles", "Archivado"]
    assert h[0]["usuario"] == "Ana" and h[1]["nota"] == "Del 2026-10-21 al 2026-10-30."
    # Archivado y reabierto: la fecha queda, el paso no.
    r.estado = "nueva"
    assert "Archivado" not in [x["texto"] for x in e.historia(r, {})]


# --- la papelera -------------------------------------------------------------------------------------------------


def _recibido(**kw):
    base = dict(via="correo", respuesta_documento_id=None, registro_anio=2026, registro_numero=5)
    return SimpleNamespace(**{**base, **kw})


def test_solo_se_elimina_el_ultimo_numero_y_nunca_la_mesa_virtual():
    assert papelera.por_que_no(_recibido(), 5) == ""
    assert papelera.por_que_no(_recibido(), 7) == ""            # 2026-11-03: también uno intermedio (su número queda reservado)
    assert "mesa virtual" in papelera.por_que_no(_recibido(via="mesa_virtual"), 5)
    assert "respuesta" in papelera.por_que_no(_recibido(respuesta_documento_id=9), 5)
    # Lo registrado antes de la convención (sin número) no deja hueco.
    assert papelera.por_que_no(_recibido(registro_anio=None, registro_numero=None), None) == ""


def test_la_fila_viaja_a_la_papelera_y_vuelve_igual():
    from punku.modelos import Entrada

    fila = Entrada(id=12, sha256="a" * 64, archivo="recibidos/2026/REC-2026-00005/x.pdf", asunto="Pedido",
                   creado_en=datetime(2026, 10, 31, 12, tzinfo=timezone.utc), registro_anio=2026, registro_numero=5,
                   ampliaciones=[{"dias": 7}], origen_campos={"asunto": "pegado"})
    d = papelera.a_json(fila)
    assert d["creado_en"] == "2026-10-31T12:00:00+00:00"
    vuelta = papelera.de_json(Entrada, d)
    assert vuelta["creado_en"] == fila.creado_en and vuelta["ampliaciones"] == [{"dias": 7}]
    assert vuelta["registro_numero"] == 5 and vuelta["archivo"] == fila.archivo


@pytest.mark.skipif(not arch.hay_ocr(), reason="sin ocrmypdf")
def test_el_ocr_no_toca_un_pdf_que_ya_tiene_texto(tmp_path, monkeypatch):
    import shutil
    import subprocess

    from punku import config as cfg

    if not shutil.which("pdflatex") and not shutil.which("lualatex"):
        pytest.skip("sin LaTeX para fabricar un PDF con texto")
    monkeypatch.setattr(cfg, "raiz", lambda: tmp_path)
    tex = tmp_path / "t.tex"
    tex.write_text("\\documentclass{article}\\begin{document}" + "Oficio de prueba con texto suficiente. " * 5
                   + "\\end{document}")
    motor = "lualatex" if shutil.which("lualatex") else "pdflatex"
    subprocess.run([motor, "-interaction=batchmode", "-output-directory", str(tmp_path), str(tex)], capture_output=True, timeout=120)
    destino = tmp_path / "recibidos/2026/REC-2026-00001"
    destino.mkdir(parents=True)
    shutil.move(str(tmp_path / "t.pdf"), destino / "REC-2026-00001.pdf")
    antes = (destino / "REC-2026-00001.pdf").read_bytes()
    assert not arch.ocr_en_sitio("recibidos/2026/REC-2026-00001/REC-2026-00001.pdf")
    assert (destino / "REC-2026-00001.pdf").read_bytes() == antes and not (destino / ".original").exists()


def test_lo_registrado_antes_toma_los_numeros_libres_mas_bajos():
    # Los nuevos registrados antes de migrar saltaron los reservados (1 a 3): lo de antes los toma, en orden.
    assert arch.numeros_libres({4, 5}, 3) == [1, 2, 3]
    assert arch.numeros_libres({1, 3}, 3) == [2, 4, 5]
    assert arch.numeros_libres(set(), 0) == []


def test_una_capa_de_texto_ilegible_pide_ocr():
    from punku.archivo import texto_ilegible

    basura = "¡¢ £¤¥¦£§¨¦©§ ª¤«¬ ¬­¤ ®®¯¤¤°±  3r3struzvzwtxxys ¥¦§¨©ª« ¬­®°̄±²³´µ¶´·¸µ¹°±°ºµ»¼­­°½°¾ ¿¼ÀÁÂ°²´µ²®µ­°µÃ®ÀÄÅ­¼½°« ¶³Æµ¶Á±Ç±µÈÉµÊÊËÌ" * 2
    assert texto_ilegible(basura)
    assert not texto_ilegible("OFICIO N° 001716-2026-GRA/DREA-UGELHTA-DIR. Respuesta a solicitud de información sobre la retención del 0,5 % de la bonificación extraordinaria de S/ 487,00 a docentes y auxiliares de educación (Huanta, 2026).")
    assert not texto_ilegible("corto")
    # Una fuente que cambia unas letras por otras: letras «normales» sin ninguna palabra del castellano.
    assert texto_ilegible(" ".join(["JGBHAIJ DEC?F?GB KD@ELMN OPQRSTU VWXYZAB CDEFGHI"] * 15))


# --- por año y mes (2026-11-21) -------------------------------------------------------------------------------


def test_la_carpeta_va_por_anio_mes_y_numero():
    from datetime import date

    assert arch.carpeta_de("REC-2026-00259", "2026-11-03") == "recibidos/2026/11/REC-2026-00259"
    assert arch.carpeta_de("MPV-2026-00001", date(2026, 10, 9)) == "recibidos/2026/10/MPV-2026-00001"
    # La fecha de recepción manda; sin ella (o ilegible), la del registro.
    assert arch.carpeta_de("REC-2026-00012", "", datetime(2026, 9, 30, 12, tzinfo=timezone.utc)) == "recibidos/2026/09/REC-2026-00012"
    assert arch.carpeta_de("REC-2026-00012", "30/09/2026", "2026-08-01") == "recibidos/2026/08/REC-2026-00012"
    # Sin fecha, la carpeta de antes; sin número, sin mes.
    assert arch.carpeta_de("REC-2026-00012") == "recibidos/2026/REC-2026-00012"
    assert arch.carpeta_de("raro", "2026-11-03") == "recibidos/sin-numero/raro"


def test_el_mes_se_mira_en_la_hora_del_despacho():
    # 1 de diciembre a las 02:00 UTC es todavía 30 de noviembre en Lima.
    assert arch.mes_de("REC-2026-00300", datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)) == "11"


def test_el_anio_de_la_carpeta_es_siempre_el_del_numero():
    # Recibido en diciembre y registrado en enero: va al primer mes del año de su número.
    assert arch.carpeta_de("REC-2027-00001", "2026-12-29") == "recibidos/2027/01/REC-2027-00001"
    # Con la del registro como respaldo, del mismo año, rige esa.
    assert arch.carpeta_de("REC-2027-00001", "2026-12-29", "2027-01-04") == "recibidos/2027/01/REC-2027-00001"
    assert arch.mes_de("MPV-2026-00090", "2027-01-02") == "12"


def test_el_plan_lleva_al_mes_de_la_recepcion_y_es_idempotente():
    e = SimpleNamespace(fecha_recepcion="2026-11-05", creado_en=datetime(2026, 11, 6, 15, tzinfo=timezone.utc))
    assert arch.fechas_de(e)[0] == "2026-11-05"
    piezas = [arch.Pieza("recibidos/2026/REC-2026-00003/REC202600003_Municipio_Pedido.pdf", "principal"),
              arch.Pieza("recibidos/2026/REC-2026-00003/.original/REC202600003_Municipio_Pedido.pdf", "original",
                         gemelo="recibidos/2026/REC-2026-00003/REC202600003_Municipio_Pedido.pdf")]
    d = arch.plan("REC-2026-00003", "Municipio", "Pedido", piezas, fechas=arch.fechas_de(e))
    assert d[piezas[0].archivo] == "recibidos/2026/11/REC-2026-00003/REC202600003_Municipio_Pedido.pdf"
    assert d[piezas[1].archivo] == "recibidos/2026/11/REC-2026-00003/.original/REC202600003_Municipio_Pedido.pdf"
    ya = [arch.Pieza(d[p.archivo], p.rol, gemelo=d.get(p.gemelo, "")) for p in piezas]
    assert all(a == b for a, b in arch.plan("REC-2026-00003", "Municipio", "Pedido", ya, fechas=arch.fechas_de(e)).items())
