"""El laboratorio documental (2026-11-07): casos, análisis, analítica, formatos y exportación (lo puro, sin base)."""
import io
import types
from pathlib import Path

import pytest

from punku import analisis, api_analitica, casos, exportar, formatos


def test_la_regla_solo_vincula_casos_que_existen_por_su_clave():
    ids = [{"tipo": "cui", "valor": "2345678"}, {"tipo": "norma", "valor": "LEY 32185"}, {"tipo": "pl", "valor": "123-2026"}]
    existentes = {("proyecto_inversion", "2345678"): 4}
    assert casos.vinculos_por_regla(ids, existentes) == [{"caso_id": 4, "motivo": "el mismo CUI (inversión pública): 2345678"}]
    propuestas = casos.propuestas_de_caso(ids, existentes)
    assert [(p["tipo"], p["clave"]) for p in propuestas] == [("proyecto_ley", "123-2026")]


def test_cambios_de_un_caso():
    c = types.SimpleNamespace(titulo="A", entidad="", estado="abierto", datos={"fase": "Formulación"}, semaforo="")
    l = casos.cambios(c, {"titulo": "B", "estado": "abierto"}, {"fase": "Ejecución", "pim": "100"})
    assert ("titulo", "A", "B") in l and ("datos.fase", "Formulación", "Ejecución") in l and ("datos.pim", "", "100") in l
    assert all(x[0] != "estado" for x in l)


def test_contexto_del_analisis_lleva_perfil_caso_y_texto():
    caso = {"tipo": "proyecto_inversion", "tipo_etiqueta": "Proyecto de inversión", "clave": "2345678", "titulo": "Agua potable",
            "situacion": "En ejecución", "situacion_fuente": "SSI del MEF", "datos": {"fase": "Ejecución"}}
    t = analisis.contexto("inversion_publica", {"documento": "Informe 12", "asunto": "Avance"}, [{"tipo": "cui", "valor": "2345678", "etiqueta": "CUI"}],
                          caso, [{"fecha": "2026-10-01", "titulo": "Oficio 3", "resumen": "pide avance"}],
                          [{"tipo": "oficiar", "tipo_etiqueta": "Oficio por emitir", "descripcion": "reiterar"}], [], "TEXTO DEL INFORME")
    for parte in ("`inversion_publica`", "CUI 2345678", "Situación OFICIAL registrada: En ejecución (fuente: SSI del MEF)",
                  "`unidad_ejecutora`", "Oficio 3", "reiterar", "TEXTO DEL INFORME", "Nunca la situación oficial"):
        assert parte in t, parte


def test_propuesta_del_analisis_frente_al_caso():
    valores = {"perfil": "inversion_publica", "naturaleza": "solicita",
               "actualizar": [{"campo": "fase", "valor": "Ejecución", "certeza": "consta"},
                              {"campo": "situacion", "valor": "archivado"}, {"campo": "titulo", "valor": "Agua"}],
               "acciones": [{"tipo": "oficiar", "descripcion": "x"}]}
    p = analisis.propuesta(valores, {"tipo": "proyecto_inversion", "titulo": "Agua", "datos": {"fase": "Formulación"}})
    estados = {f["campo"]: f["estado"] for f in p["actualizaciones"]}
    assert estados == {"fase": "distinto", "titulo": "igual"}
    assert [a["campo"] for a in p["ajenas"]] == ["situacion"]     # la situación oficial nunca se propone
    assert not p["decision_formal"] and p["acciones"][0]["indice"] == 0


def test_agrupar_y_cruzar():
    filas = [{"mes": "2026-10", "provincia": "Huanta", "caso_tipo": ["proyecto_inversion"]},
             {"mes": "2026-09", "provincia": "Huanta", "caso_tipo": []},
             {"mes": "2026-10", "provincia": "", "caso_tipo": ["proyecto_inversion", "proyecto_ley"]}]
    assert [x["valor"] for x in api_analitica.agrupar(filas, "mes")] == ["2026-09", "2026-10"]
    assert api_analitica.agrupar(filas, "provincia")[0] == {"valor": "Huanta", "etiqueta": "Huanta", "total": 2}
    c = api_analitica.cruzar(filas, "mes", "caso_tipo")
    assert c["celdas"]["2026-10"]["proyecto_inversion"] == 2 and c["totales_filas"]["2026-10"] == 3


def test_deteccion_por_firma():
    assert formatos.detectar(b"%PDF-1.7", "x.docx") == ".pdf"
    assert formatos.detectar(b"PK\x03\x04....", "cuadro.xlsx") == ".xlsx"
    assert formatos.detectar(b"PK\x03\x04....", "virus.exe") == ""
    assert formatos.detectar(b"MZ\x90\x00", "falso.pdf") == ""
    assert formatos.detectar(b"\xd0\xcf\x11\xe0", "viejo.xls") == ".xls"
    assert formatos.detectar("CUI;Nombre\n2345678;Agua".encode(), "lista.csv") == ".csv"
    assert formatos.familia_de(".pptx") == "presentacion"


def test_texto_de_tablas():
    t = formatos.texto_csv("CUI;Nombre;Monto\n2345678;Agua potable;1500000\n;;\n".encode("latin-1"))
    assert t.splitlines() == ["## CSV", "CUI | Nombre | Monto", "2345678 | Agua potable | 1500000"]


def _xlsx(tmp_path: Path) -> Path:
    from openpyxl import Workbook

    libro = Workbook()
    h = libro.active
    h.title = "Proyectos"
    h.append(["CUI", "Nombre", "Monto"])
    h.append([2345678, "Agua potable", 1500000.0])
    ruta = tmp_path / "proyectos.xlsx"
    libro.save(ruta)
    return ruta


def test_texto_de_excel(tmp_path):
    assert "2345678 | Agua potable | 1500000" in formatos.texto_xlsx(_xlsx(tmp_path))


@pytest.mark.skipif(not __import__("shutil").which("soffice"), reason="sin LibreOffice")
def test_preparar_un_excel_conserva_el_original_y_hace_su_pdf(tmp_path):
    origen = _xlsx(tmp_path)
    trabajo = tmp_path / "trabajo"
    trabajo.mkdir()
    p = formatos.preparar(origen, "proyectos.xlsx", trabajo)
    assert p.formato == "xlsx" and p.familia == "hoja" and p.original == origen
    assert p.pdf.read_bytes()[:4] == b"%PDF" and "Agua potable" in p.texto


def test_exportar_csv_y_xlsx():
    columnas = [("a", "Columna A"), ("b", "Lista")]
    filas = [{"a": "uno", "b": ["x", "y"]}]
    assert exportar.a_csv(columnas, filas).decode("utf-8-sig").splitlines() == ["Columna A;Lista", 'uno;"x; y"']
    from openpyxl import load_workbook

    libro = load_workbook(io.BytesIO(exportar.a_xlsx([("Hoja", columnas, filas)], {"Filtro": "x"})))
    assert libro.sheetnames == ["Hoja", "Acerca de"] and libro["Hoja"]["B2"].value == "x; y"
    md = exportar.caso_markdown({"titulo": "Caso", "tipo_etiqueta": "Proyecto", "clave": "1", "documentos": [], "acciones": []})
    assert md.startswith("# Caso")


def test_fichas_de_anexos_por_nombre_y_por_orden():
    from punku.entradas import fichas_de_anexos

    fichas = [{"archivo": "Informe técnico 12.pdf", "documento": "Informe 12", "asunto": "Avance"},
              {"archivo": "otro.pdf", "documento": "Cuadro"}]
    assert fichas_de_anexos(fichas, ["cuadro.xlsx", "INFORME TECNICO 12.pdf"]) == [{"documento": "Cuadro"}, {"documento": "Informe 12", "asunto": "Avance"}]
    assert fichas_de_anexos([], ["a.pdf"]) == [{}]


def test_parrafos_de_inasistencia_sin_rayas():
    import types

    from punku.entradas import parrafos_inasistencia

    p = parrafos_inasistencia(types.SimpleNamespace(asunto="Invitación a la ceremonia de aniversario.", documento="Oficio N.º 12-2026-MPH"))
    assert p[0].startswith("Es grato dirigirme a usted") and "Oficio N.º 12-2026-MPH" in p[0] and "«Invitación a la ceremonia de aniversario»" in p[0]
    assert not any("—" in x or "–" in x for x in p)


def test_el_contexto_lleva_anexos_pedido_original_e_inteligencia_cuando_el_perfil_lo_necesita():
    anexos = [{"nombre": "informe.pdf", "descripcion": "Informe N° 7", "tipo_documental": "informe", "documento": "Informe N° 7", "resumen": "deuda"}]
    pedido = {"numero": "Oficio N° 0019", "asunto": "Pedido sobre la opinión 78/2025", "fecha": "2026-08-11", "puntos": ["acciones adoptadas", "posición del Estado"]}
    intel = {"normas": [{"legible": "Ley 27444", "vigencia": "vigente", "titulo": "Procedimiento administrativo"}],
             "proyectos": [{"numero": "01234/2025-CR", "titulo": "Ley de X", "estado": "EN COMISIÓN"}], "clase_nombre": "Administrativo y legal"}
    t = analisis.contexto("respuesta_pedido", {"documento": "Oficio 9"}, [], None, [], [], [], "TEXTO", anexos=anexos, pedido=pedido, inteligencia=intel)
    for parte in ("Los archivos del mismo envío (1 anexos", "Informe N° 7", "El pedido original de la entidad", "acciones adoptadas"):
        assert parte in t, parte
    # El perfil de respuesta no pide Inteligencia Legislativa, pero hay un proyecto de ley: se dice igual.
    assert "Proyecto de ley 01234/2025-CR" in t and "Ley 27444" in t
    # Un perfil que no necesita anexos no los lleva.
    t2 = analisis.contexto("invitacion", {"documento": "Oficio 9"}, [], None, [], [], [], "TEXTO", anexos=anexos, pedido=pedido)
    assert "Los archivos del mismo envío" not in t2 and "El pedido original" not in t2
