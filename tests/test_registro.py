"""El registro revisado antes de registrar (2026-11-14): canal, destino, naturaleza, respuesta, delegación, códigos repetidos,
el anexo olvidado y el archivo de Descargas (punku/registro.py, punku/duplicados.py `pertenece_a`, punku/descargas.py,
punku/aviso.py)."""
import hashlib

from punku import aviso
from punku import descargas
from punku import duplicados as dupl
from punku import registro as reg


def test_del_pegado_solo_lo_del_vocabulario():
    x = reg.del_pegado({"naturaleza": "invitacion_ceremonia", "respuesta_tipo": "autoriza", "dirigido_finalidad": "revision",
                        "via_confianza": "media", "via_evidencia": "  cabecera de correo:\n De mesadepartes ", "anexo_de": "",
                        "responde_por_delegacion": True, "responde_a_dirigido_a": "Rector de la Universidad"})
    assert x == {"naturaleza": "invitacion_ceremonia", "respuesta_tipo": "autoriza", "dirigido_finalidad": "revision",
                 "via_confianza": "media", "via_evidencia": "cabecera de correo: De mesadepartes",
                 "responde_a_dirigido_a": "Rector de la Universidad", "responde_por_delegacion": True}
    assert reg.del_pegado({"naturaleza": "fiesta", "respuesta_tipo": "", "responde_por_delegacion": "si"}) == {}


def test_distribucion_masiva_por_el_numero_de_destinatarios():
    assert reg.dirigido_de("", 85) == "masivo"
    assert reg.dirigido_de("copia", 120) == "masivo"
    assert reg.dirigido_de("traslado", 90) == "traslado"     # se nos remite a nosotros: no se pisa
    assert reg.dirigido_de("despacho", 3) == "despacho"
    assert reg.dirigido_de("", None) == ""
    assert reg.dirigido_de("otro", "x") == ""


def test_ingreso_pide_confirmar_lo_propuesto():
    i = reg.ingreso({"via_evidencia": "sello de recepción", "via_confianza": "alta", "dirigido_finalidad": "conocimiento"},
                    {"via": "mesa_partes", "dirigido": "traslado"})
    assert i["via_etiqueta"] == "Mesa de partes física" and i["dirigido_etiqueta"] == "Se nos remite"
    assert i["finalidad"] == "conocimiento" and i["confirmar"] is True
    assert reg.ingreso({}, {})["confirmar"] is False


def test_aviso_valido_descarta_lo_ajeno():
    x = reg.aviso_valido({"naturaleza": "boda", "aviso_prioridad": "alta", "aviso_texto": "  ", "aviso_accion": " Confirmar ",
                          "otro": 1})
    assert x == {"aviso_prioridad": "alta", "aviso_accion": "Confirmar", "otro": 1}


def test_codigos_repetidos_del_envio():
    # REC-2026-00203: cinco informes salieron con el mismo código.
    docs = ["Informe N° 001-2026-PARA", "Informe N.º 001-2026-PARA", "Informe N° 002-2026-PARA", "Oficio sin número", ""]
    assert reg.codigos_repetidos(docs) == ["Informe N° 001-2026-PARA"]
    assert reg.codigos_repetidos(["Informe N° 001-2026-PARA-EP", "Informe N° 001-2026-PARA-FCS"]) == []


def test_delegacion_la_decana_responde_lo_dirigido_al_rector():
    # REC-2026-00204: responde a nuestro Oficio 213, dirigido al rector; firma la decana.
    extra = {"responde_a_dirigido_a": "Rector de la Universidad Nacional", "responde_por_delegacion": True}
    t = reg.delegacion(extra, "Dra. Ana Quispe", "Decana de la Facultad de Ciencias Sociales")
    assert t == ("Respondió Dra. Ana Quispe, Decana de la Facultad de Ciencias Sociales a lo que dirigimos a: "
                 "Rector de la Universidad Nacional")
    # Sin la marca del prompt: lo dirigido que no es quien firma también es delegación.
    assert reg.delegacion({"responde_a_dirigido_a": "Rector"}, "Ana Quispe", "Decana").startswith("Respondió Ana Quispe")
    assert reg.delegacion({"responde_a_dirigido_a": "Ana Quispe, Rectora"}, "Ana Quispe", "Rectora") == ""
    assert reg.delegacion({}, "Ana", "Decana") == ""


def _reg(i, documento="", std="", remitente="", asunto=""):
    return dupl.Huella(id=i, codigo=f"REC-2026-{i:05d}", documento=documento, std=std, remitente=remitente, asunto=asunto,
                       sha256=f"{i:064x}")


def test_pertenece_a_por_lo_que_dice_el_prompt():
    registrados = [_reg(204, "Oficio N.° 045-2026-UNIV-FAC"), _reg(203, "Informe N° 007-2026-PARA")]
    p = dupl.pertenece_a(dupl.Huella(sha256="a" * 64), registrados, "Anexo 2 del Oficio N° 0045-2026-UNIV-FAC")
    assert p["id"] == 204 and p["codigo"] == "REC-2026-00204" and p["seguro"] is True


def test_pertenece_a_por_el_mismo_std_y_no_a_si_mismo():
    registrados = [_reg(10, "Oficio 1-2026-X", std="2437652")]
    assert dupl.pertenece_a(dupl.Huella(std="2437652", documento="Informe técnico 3-2026"), registrados)["id"] == 10
    # El mismo archivo es un duplicado, no un anexo.
    assert dupl.pertenece_a(dupl.Huella(std="2437652", sha256=f"{10:064x}"), registrados) is None
    # Lo anexo de un registrado no cuenta como principal.
    anexo = dupl.Huella(id=11, std="999", anexo=True)
    assert dupl.pertenece_a(dupl.Huella(std="999"), [anexo]) is None


def test_pertenece_a_por_el_texto_solo_sin_numero_propio():
    registrados = [_reg(30, "Oficio N° 213-2026-DC/CRP")]
    texto = "CUADRO DE METAS. Adjunto al Oficio N.º 0213-2026-DC/CRP, se detalla lo siguiente…"
    assert dupl.pertenece_a(dupl.Huella(texto=texto), registrados)["motivo"].startswith("su texto cita")
    # Con número propio es un documento en sí (una respuesta que cita nuestro oficio no es su anexo).
    assert dupl.pertenece_a(dupl.Huella(texto=texto, documento="Oficio N° 50-2026-GR"), registrados) is None
    # Un número corto no casa con cualquier texto.
    assert dupl.pertenece_a(dupl.Huella(texto="el oficio 1 dice"), [_reg(31, "Oficio 1")]) is None


def test_pertenece_a_por_remitente_y_asunto():
    registrados = [_reg(40, "Carta 5-2026", remitente="Ana Quispe", asunto="Solicita apoyo para la feria regional")]
    h = dupl.Huella(remitente="ANA QUISPE", asunto="Solicita apoyo para la feria regional.")
    assert dupl.pertenece_a(h, registrados)["id"] == 40
    assert dupl.pertenece_a(dupl.Huella(remitente="Ana Quispe", asunto="Corto"), registrados) is None


def test_descargas_busca_por_huella_y_nunca_sigue_enlaces(tmp_path):
    contenido = b"%PDF-1.7 oficio"
    sha = hashlib.sha256(contenido).hexdigest()
    (tmp_path / "Oficio 213 (1).pdf").write_bytes(contenido)
    (tmp_path / "otro.pdf").write_bytes(b"%PDF-1.7 otra cosa")
    assert descargas.buscar(sha, "Oficio 213.pdf", en=tmp_path).name == "Oficio 213 (1).pdf"
    # Sin el mismo nombre, por el tamaño.
    assert descargas.buscar(sha, "renombrado.pdf", len(contenido), en=tmp_path).name == "Oficio 213 (1).pdf"
    # Sin nombre ni tamaño no se hashea la carpeta a ciegas.
    assert descargas.buscar(sha, "", None, en=tmp_path) is None
    enlace = tmp_path / "enlace.pdf"
    (tmp_path / "Oficio 213 (1).pdf").rename(tmp_path / "fuera.bin")
    enlace.symlink_to(tmp_path / "fuera.bin")
    assert descargas.buscar(sha, "enlace.pdf", en=tmp_path) is None
    assert descargas.buscar("no-es-huella", "fuera.bin", en=tmp_path) is None


def test_claves_del_aviso():
    c = aviso.claves({"naturaleza": "invitacion_evento", "respuesta_tipo": "autoriza", "aviso_prioridad": "media",
                      "aviso_texto": " Hola ", "accion_requerida": "Confirmar asistencia"}, "masivo", 85, "Ana", "Decana")
    assert c["etiqueta_naturaleza"] == "Invitación a un evento" and c["dirigido"] == "masivo" and c["destinatarios_total"] == 85
    assert c["etiqueta_respuesta_tipo"] == "Autoriza" and c["aviso_prioridad"] == "media" and c["aviso_texto"] == "Hola"
    assert aviso.claves({}, "raro")["dirigido"] == ""


def test_la_edicion_corrige_lo_del_registro():
    """2026-11-14 (REC-2026-00204): la naturaleza, el tipo de respuesta y la delegación también se corrigen después de
    registrar; van a `ficha_extra` sumados, sin reemplazar lo demás."""
    from punku.api_entradas import CAMPOS_REGISTRO, Cambio
    from punku import registro as reg

    c = Cambio(respuesta_tipo="autoriza", responde_a_dirigido_a="Dr. Tito Doroteo Acosta Castro, Rector",
               responde_por_delegacion=True)
    datos = c.model_dump(exclude_unset=True)
    assert set(datos) <= set(CAMPOS_REGISTRO)
    assert reg.del_pegado(datos) == {"respuesta_tipo": "autoriza",
                                     "responde_a_dirigido_a": "Dr. Tito Doroteo Acosta Castro, Rector",
                                     "responde_por_delegacion": True}


def test_el_remitente_se_lee_en_el_documento():
    # Oficio N° 1153-2026-D-FCSYH (2026-11-15): firma la decana; la IA puso a quien mandó el correo por encargo.
    texto = ("Me complace informarle que se autoriza el uso del auditorio de la facultad. Atentamente, "
             "Dra. Liliana Isabel Castillo Vento DECANA")
    assert reg.remitente_en_texto("Dra. Liliana Isabel Castillo Vento", texto) is True
    assert reg.remitente_en_texto("LILIANA CASTILLO", texto) is True
    assert reg.remitente_en_texto("Rocío Vargas Huamán", texto) is False
    assert reg.remitente_en_texto("Rocío Vargas", "") is None          # un escaneo sin texto: no se puede comprobar
    assert reg.remitente_en_texto("Dra.", texto) is None


def test_ingreso_dice_quien_lo_envio():
    i = reg.ingreso({"enviado_por": "Rocío Vargas, por encargo de la Sra. Decana"}, {"via": "correo"})
    assert i["enviado_por"] == "Rocío Vargas, por encargo de la Sra. Decana"
    assert reg.del_pegado({"enviado_por": " Rocío  Vargas "})["enviado_por"] == "Rocío Vargas"


def test_la_prioridad_que_dice_el_aviso():
    assert aviso.prioridad_del_texto("✅ *ACCIÓN REQUERIDA:* Agendar\n🚦 *PRIORIDAD:* 🟡 MEDIA") == "Media"
    assert aviso.prioridad_del_texto("🚦 PRIORIDAD: 🔴 ALTA — PLAZO VENCIDO (2 días)") == "Alta"
    assert aviso.prioridad_del_texto("sin prioridad") == ""


def test_la_hora_programada_del_aviso():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    import pytest

    ahora = datetime(2026, 11, 15, 10, 0, tzinfo=ZoneInfo("America/Lima"))
    m = aviso.momento_programado("2026-11-16T08:30", ahora)
    assert m.isoformat() == "2026-11-16T08:30:00-05:00"
    for malo in ("2026-11-15T09:00", "2026-11-15T10:00", "2027-03-01T08:00", "mañana"):
        with pytest.raises(ValueError):
            aviso.momento_programado(malo, ahora)


def test_quien_firma_al_final_del_texto():
    texto = "UNIVERSIDAD DE ENSAYO\nOFICIO N.° 1153-2026-D\nMe complace informarle…\nAtentamente,\nDra. Liliana Isabel Castillo Vento\nDECANA\ncc. Archivo"
    assert reg.firmante_del_texto(texto) == "Dra. Liliana Isabel Castillo Vento"
    assert reg.firmante_del_texto("Atentamente,\nJUAN PÉREZ QUISPE\nGerente General\n") == "JUAN PÉREZ QUISPE"
    assert reg.firmante_del_texto("UNIVERSIDAD DE ENSAYO\nAsunto: algo\n") == ""
    assert reg.firmante_del_texto("") == ""


# --- quién firma por la firma digital y el pegado de otro documento (2026-11-17, REC-2026-00224) -------------------------

# Un oficio con su sello de firma digital, un visto bueno y, detrás, el informe técnico que remite (otro autor): nombres
# inventados. El cuerpo se repite para que el texto tenga la extensión de un oficio real.
_CUERPO = ("Tengo el agrado de dirigirme a usted, en atención al documento de la referencia, mediante el cual solicita la "
           "intervención sanitaria en la avenida principal y su entorno, ante la presunta acumulación de residuos sólidos y la "
           "venta de alimentos en la vía pública. Al respecto, de acuerdo con la evaluación técnica de la dirección de salud "
           "ambiental, la vigilancia de las ferias es competencia de la municipalidad provincial, conforme a la ley.\n") * 6
_OFICIO = ("DIRECCION REGIONAL DE SALUD\n"
           "Firmado digitalmente por QUISPE\nROJAS Ana Lucia FAU 20100000001\nsoft\nCargo: Directora Encargada\n"
           "Motivo: Soy el autor del documento\nFecha: 17.11.2026 08:38:41 -05:00\n"
           "Huamanga, 17 de noviembre del 2026\nOFICIO N° 002600-2026-GR/DRS-DG\n"
           "Señor:\nPEDRO PABLO TITULAR MAMANI\nDIPUTADO DE LA REPÚBLICA\nPresente.\n"
           "Asunto: Respuesta sobre la vigilancia sanitaria de alimentos en la vía pública\n" + _CUERPO +
           "Atentamente,\nDOCUMENTO FIRMADO DIGITALMENTE POR:\nANA LUCÍA QUISPE ROJAS\nDIRECTORA ENCARGADA\n"
           "DIRECCIÓN REGIONAL DE SALUD\n"
           "Firmado digitalmente por\nCONDORI\nHUAMAN Luis FAU 20100000001 soft\nMotivo: Doy V° B°\n\f"
           "Firmado digitalmente por TORRES\nVEGA Rosa Elena FAU\n20100000001 soft\nMotivo: Soy el autor del documento\n"
           "INFORME N° 000105-2026-GR/DRS-DVC\n" + _CUERPO +
           "DOCUMENTO FIRMADO DIGITALMENTE POR:\nROSA ELENA TORRES VEGA\nESPECIALISTA EN SALUD AMBIENTAL I\n")


def test_las_firmas_digitales_del_texto():
    firmas = reg.firmas_digitales(_OFICIO)
    assert [(f["nombre"], f["autor"]) for f in firmas] == [
        ("Ana Lucia Quispe Rojas", True), ("Luis Condori Huaman", False), ("Rosa Elena Torres Vega", True)]
    assert firmas[0]["cargo"] == "Directora Encargada" and firmas[1]["motivo"] == "Doy V° B°"
    # Un sello leído por OCR con columnas mezcladas no es limpio.
    roto = reg.firmas_digitales("Firmado digitalmente por:\nPEREZ LOPEZ Juan\nGRATUIDAD\nEDUCATIVA\nCarlos FAU 2010 soft\n"
                                "Motivo: Soy el autor del documento\n")
    assert roto and not roto[0]["limpio"]


def test_quien_firma_es_el_autor_del_primer_documento():
    # El autor del oficio (no el visto bueno ni el autor del informe que va detrás), con el nombre como lo escribe el pie.
    assert reg.firmante(_OFICIO) == {"nombre": "Ana Lucía Quispe Rojas", "cargo": "Directora Encargada", "fuente": "firma_digital"}
    # Solo el informe: su autora, con el cargo del pie.
    informe = _OFICIO.split("\f", 1)[1]
    assert reg.firmante(informe) == {"nombre": "Rosa Elena Torres Vega", "cargo": "Especialista En Salud Ambiental I",
                                     "fuente": "firma_digital"}
    # Sin sello, el pie; sin nada, la regla del nombre junto a su cargo.
    pie = "Atentamente,\nDOCUMENTO FIRMADO DIGITALMENTE POR:\nJUSTO CHAVEZ GUILLEN\nGERENTE GENERAL REGIONAL\n"
    assert reg.firmante(pie) == {"nombre": "Justo Chavez Guillen", "cargo": "Gerente General Regional", "fuente": "pie_de_firma"}
    assert reg.firmante("Atentamente,\nMaría Elena Paredes Soto\nDecana de la Facultad\n")["fuente"] == "regla"
    assert reg.firmante("") == {}


def test_la_firma_del_destinatario_no_es_la_del_remitente():
    # El despacho adjunta su propio oficio, firmado por el titular: si va primero, no es quien remite.
    propio = ("Firmado digitalmente por: TITULAR MAMANI Pedro\nPablo FAU 20100000002 soft\nMotivo: Soy el autor del documento\n"
              "Señor:\nANA LUCÍA QUISPE ROJAS\n" + _CUERPO)
    assert reg.firmante(propio + "\f" + _OFICIO, excluir=["Pedro Pablo Titular Mamani, Diputado"])["nombre"] == "Ana Lucía Quispe Rojas"


def test_mismo_nombre():
    assert reg.mismo_nombre("Ana Lucía Quispe Rojas", "QUISPE ROJAS Ana")
    assert reg.mismo_nombre("Dra. Ana Quispe", "Ana Lucia Quispe Rojas")
    assert not reg.mismo_nombre("Ana Quispe Rojas", "Rosa Torres Vega")
    assert not reg.mismo_nombre("", "Rosa Torres Vega")


def test_un_escaneo_con_letras_rotas_no_es_legible():
    assert reg.legible(_OFICIO)
    roto = "lnBumplimiE!ntD dE las NDrmi]s dEl SistE!ma dE nEI:ursi]s HumEnl]s de la que " * 40
    assert not reg.legible(roto)
    assert not reg.legible("Oficio breve.")


def test_el_resultado_de_otro_documento_es_ajeno():
    ajeno = {"asunto": "Invitación a conformar un grupo de trabajo parlamentario multipartidario por la educación básica",
             "documento": "Estimado señor diputado", "remitente": "Juana Gisela Ventura Cahuana"}
    co = reg.coherencia(ajeno, _OFICIO)
    assert co["ajeno"] and co["legible"] and co["remitente"] is False and co["asunto"] < 0.34
    propio = {"asunto": "Respuesta sobre la vigilancia sanitaria de alimentos en la vía pública",
              "documento": "Oficio N° 002600-2026-GR/DRS-DG", "remitente": "Ana Lucía Quispe Rojas"}
    co = reg.coherencia(propio, _OFICIO)
    assert not co["ajeno"] and co["asunto"] == 1.0 and co["documento"] is True and co["remitente"] is True
    # Con UNA señal que coincida (el número, aunque el remitente y el asunto vengan mal), no es ajeno: lo dice el aviso del
    # remitente, no se rechaza.
    assert not reg.coherencia({**ajeno, "documento": "Oficio N° 2600-2026"}, _OFICIO)["ajeno"]
    # Un escaneo ilegible no se juzga.
    assert not reg.coherencia(ajeno, "lnBumplimiE!ntD dE las NDrmi]s de la que " * 80)["ajeno"]


def test_la_firma_de_la_pagina_propia_y_la_de_un_anexo_no_cuentan():
    # El oficio propio de la entidad adjunto, con sus siglas en el encabezado: su firma no es la del remitente, aunque vaya
    # primero y el bloque no diga a quién va dirigido.
    propio = ("Firmado digitalmente por: TITULAR MAMANI Pedro\nPablo FAU 20100000002 soft\nMotivo: Soy el autor del documento\n"
              "OFICIO N° 0208-2026-2027-PPTM-CD/CRP\n" + _CUERPO)
    assert reg.firmante(propio + "\f" + _OFICIO, siglas_propias="PPTM-CD/CRP")["nombre"] == "Ana Lucía Quispe Rojas"
    # Pero que la respuesta CITE el oficio propio en su referencia no la vuelve propia.
    cita = _OFICIO.replace("Asunto:", "Referencia: OFICIO N° 0208-2026-2027-PPTM-CD/CRP\nAsunto:")
    assert reg.firmante(cita, siglas_propias="PPTM-CD/CRP")["nombre"] == "Ana Lucía Quispe Rojas"
    # Una carta escaneada (firma en tinta) con un dictamen firmado digitalmente detrás: el sello es del dictamen.
    carta = "OFICIO N° 011-2026-SINDICATO\nSeñor presidente\n" + _CUERPO + "Atentamente,\nJuan Pérez Huamán\nSecretario General\n"
    assert reg.firmante(carta + "\f" + _OFICIO) == {"nombre": "Juan Pérez Huamán", "cargo": "", "fuente": "regla"}


def test_la_ficha_se_revisa_contra_el_pdf_despues_del_ocr():
    ajena = {"remitente": "Juana Gisela Ventura Cahuana", "documento": "Estimado señor diputado",
             "asunto": "Invitación a conformar un grupo de trabajo parlamentario multipartidario por la educación básica"}
    r = reg.revision_de_ficha(ajena, {"remitente": "pegado", "asunto": "pegado"}, {}, _OFICIO)
    assert r["motivo"] == "ajeno" and r["firma"] == "Ana Lucía Quispe Rojas" and "otro documento" in r["mensaje"]
    # El remitente que no firma, con quien firma y su cargo.
    otro = {"remitente": "Rosa Elena Torres Vega", "documento": "Oficio N° 002600-2026-GR/DRS-DG",
            "asunto": "Respuesta sobre la vigilancia sanitaria de alimentos en la vía pública"}
    r = reg.revision_de_ficha(otro, {"remitente": "pegado"}, {}, _OFICIO)
    assert r["motivo"] == "no_firma" and r["firma_cargo"] == "Directora Encargada" and r["firma_fuente"] == "firma_digital"
    # Lo que puso una persona no se discute; la ficha correcta y un escaneo ilegible no dicen nada.
    assert reg.revision_de_ficha(otro, {"remitente": "persona"}, {}, _OFICIO) is None
    assert reg.revision_de_ficha({**otro, "remitente": "Ana Quispe Rojas"}, {}, {}, _OFICIO) is None
    assert reg.revision_de_ficha(ajena, {}, {}, "lnBumplimiE!ntD dE las NDrmi]s de la que " * 80) is None
    # El destinatario que declara el bloque no es quien firma.
    extra = {"dirigido_a": "Ana Lucía Quispe Rojas, Directora"}
    assert reg.revision_de_ficha({**otro, "remitente": "Rosa Elena Torres Vega"}, {}, extra, _OFICIO) is None


# --- volver a pegar sobre una ficha registrada (2026-11-17, REC-2026-00224) ----------------------------------------------

def test_volver_a_pegar_reemplaza_lo_del_pegado_anterior():
    viejo = {
        "personas": [{"nombre": "Persona Del Otro Documento", "rol": "firma"}], "enviado_por": "Quien Mandó El Correo",
        "pedidos_al_despacho": ["Confirmar interés"], "observaciones": ["Es un correo"], "via_evidencia": "correo: x@y",
        "remitente_institucion": "Otra Entidad", "remitente_tipo": "congreso", "remitente_tipo_origen": "pegado",
        "separado": [{"archivo": 0}], "ficha_principal": {"documento": "Oficio N° 1"}, "aviso_texto": "ajustado a mano",
        "remitente_departamento": "Cusco", "remitente_departamento_origen": "persona", "recibido_impreso": True,
        "pedido_presupuesto": {"pide": False},
    }
    nuevo = {"personas": [{"nombre": "Ana Lucía Quispe Rojas", "rol": "firma"}], "remitente_tipo": "entidad_publica",
             "remitente_tipo_origen": "pegado", "remitente_departamento": "Ayacucho", "remitente_departamento_origen": "pegado",
             "remitente_institucion": "Dirección Regional de Salud de Ayacucho"}
    r = reg.extra_repegado(viejo, nuevo)
    # Lo del pegado anterior se va; lo del nuevo entra.
    assert r["personas"] == nuevo["personas"] and r["remitente_tipo"] == "entidad_publica"
    assert r["remitente_institucion"] == "Dirección Regional de Salud de Ayacucho"
    for k in ("enviado_por", "pedidos_al_despacho", "observaciones", "via_evidencia"):
        assert k not in r
    # Lo que la Mesa de Partes guarda por su cuenta, el aviso ajustado y lo que fijó una persona se quedan.
    assert r["separado"] == viejo["separado"] and r["ficha_principal"] == viejo["ficha_principal"]
    assert r["aviso_texto"] == "ajustado a mano" and r["recibido_impreso"] is True
    assert (r["remitente_departamento"], r["remitente_departamento_origen"]) == ("Cusco", "persona")
    # «No es un pedido de presupuesto» lo dice una persona: sin bloque nuevo, se queda.
    assert r["pedido_presupuesto"] == {"pide": False}


def test_la_nota_reemplaza_sus_lineas_del_pegado():
    actual = ("Relación con lo registrado: nuevo\nPrioridad: media\nOrigen: interno\n"
              "Acción requerida: Confirmar interés\nSeparado en 2 documentos (…).\nLlamó la secretaria el lunes.")
    etiquetas = ["Relación con lo registrado", "Prioridad", "Origen", "Acción requerida", "Norma o dispositivo citado"]
    lineas = ["Relación con lo registrado: respuesta", "Prioridad: baja", "Origen: externo"]
    assert reg.nota_repegada(actual, lineas, etiquetas) == (
        "Separado en 2 documentos (…).\nLlamó la secretaria el lunes.\n"
        "Relación con lo registrado: respuesta\nPrioridad: baja\nOrigen: externo")
    assert reg.nota_repegada("", lineas, etiquetas) == "\n".join(lineas)


# --- el resultado en otro archivo del envío y el orden de partida (2026-11-18) -------------------------------------------

_ENVIO_OFICIO = ("Lima, 20 de agosto de 2026. OFICIO N° 031-2026-SINATBISSA-ESSALUD-CN. Señor Diputado. Presente. Asunto: solicitamos "
           "su intervención para que se concrete una reunión con la presidenta ejecutiva de EsSalud. De mi consideración: me "
           "dirijo a usted para saludarlo. Atentamente, Lariza Begazo Begazo, Secretaria General.")
_ENVIO_MATRIZ = ("MATRIZ DE CONSOLIDACIÓN DE APORTES Y/O COMENTARIOS: PROYECTO DE REGLAMENTO DE LA LEY N° 32568 APLICABLE A ESSALUD. "
           "La presente matriz tiene carácter referencial. Artículo 1. Objeto. El presente reglamento tiene por objeto.")
_ENVIO_BLOQUE = {"documento": "Oficio N° 031-2026-SINATBISSA-ESSALUD-CN", "remitente": "Lariza Begazo Begazo",
           "asunto": "Solicitamos su intervención para que se concrete una reunión con la presidenta ejecutiva de EsSalud"}


def test_el_resultado_se_busca_en_cada_archivo_del_envio():
    # La matriz llegó primero; el resultado es del oficio, que es el segundo archivo.
    assert not reg.coincide(reg.coherencia(_ENVIO_BLOQUE, _ENVIO_MATRIZ))
    assert reg.archivo_del_resultado(_ENVIO_BLOQUE, [_ENVIO_MATRIZ, "", _ENVIO_OFICIO]) == 2
    # En ninguno: None (se rechaza como antes).
    assert reg.archivo_del_resultado(_ENVIO_BLOQUE, [_ENVIO_MATRIZ, ""]) is None


# El envío del 2026-12-08: un oficio de una confederación y dos informes del MEF. El oficio llegó con el nombre del
# DESTINATARIO por archivo, así que su nombre no decía nada; el informe ganaba por llamarse «Informe-…» y quedaba de
# principal (Edison: «este es el doc principal pero lo puso como anexo 2»).
_CONAOMP = ("CONFEDERACIÓN NACIONAL DE OBREROS MUNICIPALES DEL PERU «CONAOMP». Registro de Confederación ROOSP MTPE "
            "N° 014240-2023-MTPE/1/20.2. OFICIO N° 022-2026. SEÑOR: RAMOS TINEO, CÉSAR AUGUSTO. DIPUTADO DEL "
            "CONGRESO PERUANO. De nuestra mayor consideración; Le hacemos llegar nuestros saludos a nombre del Comité "
            "Ejecutivo Nacional para expresar y solicitar lo siguiente:")
_INFORME_MEF = ("MINISTERIO DE ECONOMÍA Y FINANZAS. INFORME N° 1052-2022-EF/53.04. Para: Director General de Gestión "
                "Fiscal. Asunto: aplicación del sueldo mínimo a los obreros municipales. Referencia: Oficio N° "
                "000006-2022-SERVIR. Me dirijo a usted con relación al documento de la referencia. Atentamente,")


def test_el_oficio_encabeza_aunque_el_archivo_se_llame_como_el_destinatario():
    """2026-12-08: el membrete dice «OFICIO N° 022-2026» aunque el archivo se llame «DIPUTADO RAMOS TINEO….pdf»."""
    oficio = reg.puntaje_principal("DIPUTADO RAMOS TINEO, CÉSAR AUGUSTO.pdf", _CONAOMP)
    informe = reg.puntaje_principal("Informe-1052-2022-EF-53.04-LPDerecho.pdf", _INFORME_MEF)
    suelto = reg.puntaje_principal("_APLICACION_DEL_SUELDO_MINIMO_.pdf", "Aplicación del sueldo mínimo vital a los obreros municipales.")
    assert oficio > informe > suelto


def test_el_informe_que_cita_un_oficio_sigue_siendo_el_informe():
    """Manda el PRIMER código de la cabecera: el propio va en el membrete, el citado en la referencia."""
    assert reg._puntos_del_membrete(reg._plano("INFORME N° 1052-2022-EF/53.04. Referencia: Oficio N° 000006-2022.")) == 1
    assert reg._puntos_del_membrete(reg._plano("OFICIO N° 022-2026. Adjunto el Informe N° 1052-2022-EF.")) == 3
    # Sin código en la cabecera no se inventa nada; una palabra suelta, sin su número, tampoco cuenta.
    assert reg._puntos_del_membrete(reg._plano("Matriz de consolidación de aportes.")) == 0
    assert reg._puntos_del_membrete(reg._plano("En respuesta a su oficio del mes pasado.")) == 0


def test_las_formulas_de_cortesia_tambien_en_plural():
    """2026-12-08: una confederación escribe «De nuestra mayor consideración» y «Le hacemos llegar nuestros saludos»."""
    plural = reg._plano("De nuestra mayor consideración; le hacemos llegar nuestros saludos. Nos dirigimos a usted.")
    singular = reg._plano("De mi consideración: me dirijo a usted. Tengo el agrado de saludarlo.")
    assert len(reg._RE_TEXTO_REMITE.findall(plural)) >= 3
    assert len(reg._RE_TEXTO_REMITE.findall(singular)) >= 3


def test_el_que_remite_tiene_mas_puntos_que_la_matriz_y_la_norma():
    oficio = reg.puntaje_principal("OFICIO 031-2026 SINATBISSA ESSALUD CN - DIPUTADO.pdf", _ENVIO_OFICIO)
    matriz = reg.puntaje_principal("MATRIZ DE CONSOLIDACIÓN DE APORTES ESSALUD 24.08.2026.pdf", _ENVIO_MATRIZ)
    ley = reg.puntaje_principal("LEY 32568 -EL PERUANO.PDF", "NORMAS LEGALES Diario Oficial El Peruano. EL PRESIDENTE DE LA REPÚBLICA POR CUANTO")
    resolucion = reg.puntaje_principal("Resolución Ministerial N° 179-2026-tr.pdf", "SE RESUELVE: Artículo 1. Regístrese, comuníquese")
    assert oficio > 0 > matriz and oficio > ley and oficio > resolucion
    # Un nombre que no dice nada: decide el texto (el saludo y el «Atentamente»).
    assert reg.puntaje_principal("scan0001.pdf", _ENVIO_OFICIO) > reg.puntaje_principal("scan0002.pdf", _ENVIO_MATRIZ)
