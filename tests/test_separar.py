"""Separar un PDF con varios documentos (2026-11-08): dónde empieza cada uno, qué no es un encabezado y qué es nuestro."""
from punku.separar import Pagina, cabecera, proponer


def P(n, *lineas, membrete=""):
    return Pagina(n, list(lineas), membrete)


def test_cabeceras():
    assert cabecera(["Ayacucho, 22 de octubre del 2026", "OFICIO N* 001748-2026-GRA/GR-GG"]) == "Oficio N° 001748-2026-GRA/GR-GG"
    assert cabecera(["INFORME N.° 01508-2026-MINEDU/VMGP-DIGEDD-DITEN"]).startswith("Informe N° 01508")
    assert cabecera(["OFICIO Nº 0 049-2026-FENATEPERU-CEN/SG"]) == "Oficio N° 0049-2026-FENATEPERU-CEN/SG"
    assert cabecera(["INFORME N° 00800-2024-MINEDU/VMGP-", "DIGEDD-DIFODS"]) == "Informe N° 00800-2024-MINEDU/VMGP-DIGEDD-DIFODS"


def test_una_cita_del_cuerpo_no_es_cabecera():
    assert cabecera(["Resolución Directoral N*0001-2025-EF/50.01, que modifica la Directiva"]) == ""
    assert cabecera(["Informe N* 000516-2025-GRA/GG-ORSLPI-YLM, la aprobación del expediente"]) == ""


def test_proponer_con_documento_propio_y_anexos():
    paginas = [P(1, "OFICIO N° 001748-2026-GRA/GR-GG", membrete="gobierno regional"),
               P(2, "INFORME N° 001007-2026-GRA/GG-GRI", membrete="gobierno regional"),
               P(3, "texto", membrete="gobierno regional"),
               P(4, "OFICIO N°0108-2026-2027-ABC-CD/CRP", membrete="despacho diputado de la republica"),
               P(5, "sigue", membrete="despacho diputado de la republica"),
               P(6, "RESOLUCION sin numero", membrete="otra cosa"),
               P(7, "cuadro", membrete="")]
    s = proponer(paginas, "ABC-CD/CRP")
    assert [(x.desde, x.hasta, x.propio) for x in s] == [(1, 1, False), (2, 3, False), (4, 5, True), (6, 7, False)]
    assert s[3].encabezado == ""


def test_un_solo_documento_no_se_separa():
    assert len(proponer([P(1, "OFICIO N° 1-2026-X"), P(2, "texto")])) == 1
