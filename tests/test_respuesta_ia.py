"""«Copiar el prompt de respuesta» (2026-11-16, punku/respuesta_ia.py): el contexto que va debajo del prompt 35."""
import yaml

from punku import respuesta_ia as rsp

CAMPOS = {"destinatario_nombre": "Nombre Apellido", "destinatario_cargo": "Gerente Regional de Infraestructura",
          "destinatario_institucion": "Gobierno Regional de Región Ejemplo", "destinatario_tratamiento": "Señor:",
          "asunto": "Atención a lo solicitado: Pide apoyo", "referencia": "Oficio N° 045-2026-GR/GRI (Reg. STD N° 123)"}
FICHA = {"registro": "REC-2026-0045", "documento": "Oficio N° 045-2026-GR/GRI", "remitente": "Gobierno Regional",
         "remitente_cargo": "Gerente", "asunto": "Pide apoyo para priorizar el CUI 2312187", "fecha_recepcion": "2026-11-10",
         "atencion_etiqueta": "Responder", "plazo": "2026-11-20"}


def _bloque(texto: str) -> dict:
    """El YAML del bloque actual, tal como lo verá la IA."""
    return yaml.safe_load(texto.split("```yaml\n", 1)[1].split("\n```", 1)[0])


def test_bloque_actual_con_las_claves_del_formato():
    b = yaml.safe_load(rsp.bloque_actual(CAMPOS))
    assert b["tipo"] == "documento-administrativo" and b["version"] == 1 and b["tipo_documental"] == "oficio"
    assert b["destinatario_nombre"] == ["Nombre Apellido"]
    assert b["referencia"] == ["Oficio N° 045-2026-GR/GRI (Reg. STD N° 123)"]
    assert "cuerpo" not in b and "numero" not in b


def test_bloque_sin_destinatario_conserva_el_asunto_vacio():
    b = yaml.safe_load(rsp.bloque_actual({"referencia": "Carta s/n"}))
    assert b["asunto"] == "" and "destinatario_nombre" not in b


def test_contexto_completo():
    r = rsp.contexto(
        campos=CAMPOS, ficha=FICHA,
        extraccion={"plazos": [{"que": "remitir la opinión", "dias": 10, "tipo_dias": "habiles", "cita": "en diez días"}],
                    "montos": [{"concepto": "inversión", "texto": "S/ 2 000 000", "cui": "2312187"}]},
        pedido={"numero": "OFICIO N° 010-2026", "asunto": "Pedido de información", "puntos": ["El estado del proyecto"], "texto": "Solicito…"},
        casos=[{"tipo_etiqueta": "Proyecto de inversión", "clave": "2312187", "titulo": "Mejoramiento del camino", "situacion": "En ejecución"}],
        codigos=[{"etiqueta": "CUI", "valor": "2312187"}, {"etiqueta": "CUI", "valor": "2312187"}],
        anexos=[{"nombre": "informe.pdf", "descripcion": "Informe técnico", "texto": "Hallazgos del informe"}],
        vinculos=[{"numero": "OFICIO N° 020-2026", "asunto": "Traslado", "estado": "ENVIADO", "rol": "traslado"}],
        texto="Por medio del presente solicito apoyo.", hoy="2026-11-16")
    t = r["texto"]
    assert r["con_texto"] is True
    assert _bloque(t)["destinatario_cargo"] == "Gerente Regional de Infraestructura"
    assert "- Asunto (literal): Pide apoyo para priorizar el CUI 2312187" in t
    assert "Plazo de atención registrado: 20/11/2026" in t
    assert "remitir la opinión (10 días hábiles)" in t
    assert "(CUI 2312187)" in t
    assert "El oficio nuestro al que responde: OFICIO N° 010-2026" in t and "- El estado del proyecto" in t
    assert "Proyecto de inversión 2312187: Mejoramiento del camino. Situación: En ejecución" in t
    assert t.count("CUI 2312187,") == 0 and "- CUI 2312187" in t   # el código repetido, una vez
    assert "traslado a otra entidad, enviado" in t
    assert "### informe.pdf: Informe técnico" in t and "Hallazgos del informe" in t
    assert "Por medio del presente solicito apoyo." in t and "Fecha de hoy: 16/11/2026" in t


def test_sin_texto_pide_adjuntar_el_pdf():
    r = rsp.contexto(campos=CAMPOS, ficha=FICHA, texto="   ")
    assert r["con_texto"] is False
    assert rsp.SIN_TEXTO in r["texto"]


def test_topes_de_largo():
    largo = "a" * (rsp.TEXTO_MAXIMO + 50)
    anexos = [{"nombre": f"a{i}.pdf", "texto": "b" * (rsp.POR_ANEXO + 10)} for i in range(5)]
    t = rsp.contexto(campos=CAMPOS, ficha=FICHA, texto=largo, anexos=anexos)["texto"]
    assert "el documento sigue por 50 caracteres más" in t
    assert t.count("b" * rsp.POR_ANEXO) == rsp.ANEXOS_EN_TOTAL // rsp.POR_ANEXO
    assert "se omite su texto: el prompt ya es largo" in t
