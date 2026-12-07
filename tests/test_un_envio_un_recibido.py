"""UN ENVÍO ES UN RECIBIDO (2026-12-03): lo que la secretaria sube como un solo conjunto no se parte en varias fichas.

Edison: «no sé cuál haya sido el criterio de separar estos documentos en dos; la secretaria dice que subió como un solo
conjunto; ya son varias veces, y en otro salieron más separaciones». Lo que pasó, visto en los recibidos:

- REC-2026-00330 y REC-2026-00331, los dos del trámite 2544426 del STD, registrados en el mismo segundo y salidos del
  MISMO pegado: el prompt describió el Oficio 02316 dos veces (como anexo en `fichas_anexos` y, otra vez, en
  `documentos`), y los dos documentos nombraban el MISMO archivo; el segundo se llevó al vecino, que solo se le parecía
  por el sufijo «(1)» con que el navegador nombra una descarga repetida.
- REC-2026-00310 y REC-2026-00311, los dos del trámite 2540341: dos documentos con archivo propio, pero del mismo envío.

Pruebas puras (sin base). Los números son los de los recibidos reales; los textos, inventados.
Uso: .venv/bin/python -m pytest -q tests/test_un_envio_un_recibido.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from punku import entradas as e  # noqa: E402

# Los dos archivos tal como el STD los descarga: el mismo nombre, y el navegador le pone «(1)» al segundo.
ENVIO_2544426 = ["2544426-OFICIO-03036-2026-MINEDU_DM-20261202.pdf",
                 "2544426-OFICIO-03036-2026-MINEDU_DM-20261202 (1).pdf"]


def test_la_descarga_repetida_no_se_parece_a_su_vecina():
    """«x (1).pdf» y «x.pdf» son dos archivos distintos: nombrar uno no puede llevar al otro por parecido."""
    assert e.indice_principal(ENVIO_2544426[1], ENVIO_2544426) == 1
    assert e.indice_principal(ENVIO_2544426[0], ENVIO_2544426) == 0
    # Si solo se subió la descarga repetida, el nombre sin el sufijo sigue casando con ella.
    assert e.indice_principal(ENVIO_2544426[0], [ENVIO_2544426[1]]) == 0
    # Y lo de siempre sigue igual: por contenido, uno solo; dos a medias, ninguno.
    assert e.indice_principal("Oficio", ["Anexo 1.pdf", "Oficio 045-2026.pdf"]) == 1
    assert e.indice_principal("Anexo", ["Anexo 1.pdf", "Anexo 2.pdf"]) is None


def test_dos_documentos_que_nombran_el_mismo_archivo_no_se_llevan_el_del_vecino():
    """REC-2026-00330/00331: los dos decían venir en «…(1).pdf»; el segundo se quedaba con «….pdf» y nacía otra ficha."""
    reparto = e.reparto_de_documentos([[ENVIO_2544426[1]], [ENVIO_2544426[1]]], ENVIO_2544426)
    assert reparto == [[1], []]


def test_el_mismo_tramite_del_std_es_un_solo_envio():
    assert e.un_solo_tramite(ENVIO_2544426) == "2544426"
    assert e.un_solo_tramite(["2540341-OFICIO CIRCULAR-N°001-20261130.pdf",
                              "2540341-OFICIO CIRCULAR-N°001-20261130 (1).pdf"]) == "2540341"
    # Trámites distintos, o un archivo sin n.º de trámite en el nombre: no se afirma que sean el mismo envío.
    assert e.un_solo_tramite(["2544426-OFICIO.pdf", "2544427-OFICIO.pdf"]) == ""
    assert e.un_solo_tramite(["2544426-OFICIO.pdf", "Scan20261202.pdf"]) == ""
    assert e.un_solo_tramite([]) == ""


def test_los_documentos_del_mismo_tramite_pasan_a_ser_anexos():
    """REC-2026-00310/00311: cada documento traía su archivo, pero los dos eran del trámite 2540341."""
    envio = ["2540341-OFICIO CIRCULAR-N°001-20261130.pdf", "2540341-OFICIO CIRCULAR-N°001-20261130 (1).pdf"]
    val = {"documento": "Oficio Circular N° 001-2026-2027/JACC", "archivos": [envio[0]],
           "documentos": [{"documento": "Oficio N° 019-2026/2027-CTSS", "clase": "oficio", "asunto": "Invitación",
                           "observaciones": ["Sin canal de ingreso."], "archivos": [envio[1]]}]}
    crudo = {"documentos": [dict(val["documentos"][0])]}
    avisos = e.documentos_a_anexos(val, envio, crudo)
    assert len(avisos) == 1 and "2540341" in avisos[0] and "no se registra aparte" in avisos[0]
    assert val["documentos"] == [] and crudo["documentos"] == []
    # Su ficha queda en el archivo que le toca, para que el anexo diga qué documento es.
    assert val["fichas_anexos"] == [{"archivo": envio[1], "documento": "Oficio N° 019-2026/2027-CTSS", "clase": "oficio",
                                     "asunto": "Invitación", "observaciones": "Sin canal de ingreso."}]


def test_un_documento_dentro_del_archivo_de_otro_no_es_un_recibido_aparte():
    """Sin n.º de trámite en los nombres, la otra regla: el que no trae archivo propio viene dentro del de otro, y la
    separación automática lo saca como anexo al registrar."""
    envio = ["Scan20261202.pdf"]
    val = {"archivos": [envio[0]], "documentos": [{"documento": "Informe N° 12-2026", "archivos": [envio[0]]}]}
    avisos = e.documentos_a_anexos(val, envio)
    assert len(avisos) == 1 and "dentro del archivo de otro" in avisos[0]
    assert val["documentos"] == [] and "fichas_anexos" not in val


def test_los_documentos_de_tramites_distintos_se_siguen_registrando_aparte():
    """El caso del esquema v8 (2026-11-03) no cambia: varios documentos con archivo propio de envíos distintos."""
    envio = ["2544426-OFICIO-001-20261202.pdf", "2544427-MEMORANDO-045-20261202.pdf"]
    val = {"archivos": [envio[0]], "documentos": [{"documento": "Memorando N° 045-2026", "archivos": [envio[1]]}]}
    crudo = {"documentos": [dict(val["documentos"][0])]}
    assert e.documentos_a_anexos(val, envio, crudo) == []
    assert len(val["documentos"]) == 1 and len(crudo["documentos"]) == 1
    # Y sin los archivos del envío a la vista (cada documento se lee suelto), no se toca nada.
    assert e.documentos_a_anexos(val, []) == []
