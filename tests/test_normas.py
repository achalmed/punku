"""punku/normas.py: ¿el archivo que llega es una norma publicada? (2026-11-18; puro)."""
from punku import normas

PERUANO = """NORMAS LEGALES
Jueves 21 de agosto de 2026 / El Peruano
PODER LEGISLATIVO
CONGRESO DE LA REPÚBLICA
LEY Nº 32568
LA PRESIDENTA DE LA REPÚBLICA
POR CUANTO:
El Congreso de la República ha dado la Ley siguiente:
LEY QUE AUTORIZA EL NOMBRAMIENTO AL RÉGIMEN LABORAL DEL DECRETO LEGISLATIVO 728
"""

RM = """PERÚ Ministerio de Trabajo y Promoción del Empleo
Decenio de la Igualdad de Oportunidades
Resolución Ministerial
RESOLUCIÓN MINISTERIAL N° 179-2026-TR
Lima, 20 de agosto de 2026
VISTOS: el Informe N° 0123-2026-MTPE/4/8 de la Oficina General de Asesoría Jurídica; y,
"""

OFICIO = """OFICIO N° 031-2026-SINATBISSA-ESSALUD-CN
Lima, 24 de agosto de 2026
Señor
Congresista de la República
Asunto: Solicitamos su intervención para que se concrete una reunión
Ref.: Ley N° 32568
De nuestra consideración: nos dirigimos a usted en relación con la
Ley N° 32568, Ley que autoriza el nombramiento al régimen laboral del Decreto Legislativo 728, a los trabajadores
"""


def test_ley_de_el_peruano():
    n = normas.detectar("LEY 32568 -EL PERUANO.PDF", PERUANO)
    assert n is not None and n.clave == "ley_32568" and n.titulo == "Ley N.° 32568"
    assert "El Peruano" in n.senal and "nombre" in n.senal
    # Sin el nombre, el encabezado de El Peruano basta.
    assert normas.detectar("documento.pdf", PERUANO).clave == "ley_32568"


def test_resolucion_ministerial():
    n = normas.detectar("Resolución Ministerial N° 179-2026-tr.pdf", RM)
    assert n.clave == "resolucion_ministerial_179-2026-tr" and n.titulo == "Resolución Ministerial N.° 179-2026-TR"
    assert normas.detectar("rm.pdf", RM).clave == "resolucion_ministerial_179-2026-tr"


def test_el_oficio_que_cita_una_ley_no_es_norma():
    assert normas.detectar("OFICIO 031-2026 SINATBISSA ESSALUD CN - DIPUTADO.pdf", OFICIO) is None
    # Aunque el nombre del archivo hable de la ley, si el texto no la trae como encabezado, no es la ley.
    assert normas.detectar("Ley 32568 comentarios.pdf", OFICIO) is None
    assert normas.detectar("MATRIZ DE CONSOLIDACIÓN DE APORTES ESSALUD 24.08.2026.pdf",
                           "MATRIZ DE CONSOLIDACIÓN DE APORTES Y/O COMENTARIOS: PROYECTO DE REGLAMENTO DE LA LEY N° 32568") is None


def test_un_escaneo_se_reconoce_por_el_nombre():
    assert normas.detectar("LEY 32568 -EL PERUANO.PDF", "").clave == "ley_32568"
    assert normas.detectar("escaneo.pdf", "") is None


def test_grafias_y_tipos():
    assert normas.del_nombre("DS_012-2021-VIVIENDA.pdf") == ("", "")   # una sigla sola no es un tipo de norma
    assert normas.del_nombre("Decreto Supremo N.º 012-2021-VIVIENDA.pdf")[0] == "decreto_supremo_012-2021-vivienda"
    assert normas.del_nombre("Decreto Legislativo 1057.pdf")[0] == "decreto_legislativo_1057"
    assert normas.del_nombre("Decreto Ley 25967.pdf")[0] == "decreto_ley_25967"
    assert normas.del_nombre("Ley 123.pdf") == ("", "")                 # una ley tiene cuatro o cinco cifras
    assert normas.del_nombre("Ordenanza Regional N° 005-2026-GR.JUNIN-CR.pdf")[0] == "ordenanza_regional_005-2026-gr.junin-cr"
