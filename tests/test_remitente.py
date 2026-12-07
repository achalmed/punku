"""tests/test_remitente.py — quién envía un recibido (punku/remitente.py, 2026-11-11): lo que trae el pegado (esquema 10 y
el 9 tal cual), el membrete y el lugar de la fecha, el tipo deducido, la pregunta del impreso y los campos de la ficha."""
import pytest

from punku import remitente as rem


def test_lo_que_trae_el_pegado_esquema_10_y_el_9_tal_cual():
    v10 = rem.del_pegado({"remitente_tipo": "organizacion", "remitente_tipo_confianza": "alta", "remitente_departamento": "JUNÍN",
                          "remitente_evidencia": "membrete: Federación…; firma: Secretario General", "indicio_impreso": False})
    assert v10 == {"remitente_tipo": "organizacion", "remitente_tipo_origen": "pegado", "remitente_tipo_confianza": "alta",
                   "remitente_departamento": "Junín", "remitente_departamento_origen": "pegado",
                   "remitente_evidencia": "membrete: Federación…; firma: Secretario General", "indicio_impreso": False}
    # El esquema 9 no los declara: se leen de lo que vino tal cual.
    v9 = rem.del_pegado({}, {"remitente_tipo": "Entidad pública", "remitente_departamento": "Lima Metropolitana", "indicio_impreso": "sí"})
    assert v9["remitente_tipo"] == "entidad_publica" and v9["remitente_tipo_confianza"] == "media"
    assert v9["remitente_departamento"] == "Lima" and v9["indicio_impreso"] is True
    assert rem.del_pegado({"remitente_tipo": "marciano", "remitente_departamento": "Narnia"}) == {}


def test_el_filtro_del_bot():
    assert [rem.tipo_de_filtro(x) for x in ("organizacion", "entidad", "Entidad pública", "empresa", "particular")] == [
        "organizacion", "entidad_publica", "entidad_publica", "empresa", "particular"]
    with pytest.raises(ValueError, match="Tipos"):
        rem.tipo_de_filtro("otra")


def test_el_membrete_y_el_lugar_de_la_fecha():
    texto = ("(((COLECTIVO SOCIAL ECOS CIUDADANOS)))\n“Año de la Esperanza”\nDocumento electrónico firmado digitalmente\n"
             "SEÑORES(AS) DIPUTADOS (AS) DEL CONGRESO DE LA REPÚBLICA\nHENRY …")
    assert rem.membrete(texto) == "(((COLECTIVO SOCIAL ECOS CIUDADANOS)))"
    assert rem.lugar_de_la_fecha("CARTA\nAyacucho, 04 noviembre de 2026.\nSEÑOR DIPUTADO") == "Ayacucho"
    assert rem.lugar_de_la_fecha("SINDICATO\nPiura, 12 de octubre del 2026\nOFICIO") == "Piura"
    assert rem.departamento_valido("Huamanga") == "Ayacucho" and rem.departamento_valido("Callao") == "Callao"


def test_el_tipo_deducido_cuando_el_prompt_no_lo_dijo():
    assert rem.deducir_tipo("Henry Delgado Chumbes", "Presidente", "(((COLECTIVO SOCIAL ECOS CIUDADANOS)))")[0] == "organizacion"
    # El directorio vinculado al Congreso no basta; el membrete manda.
    assert rem.deducir_tipo("Henry Delgado", "Presidente", "COLECTIVO SOCIAL", {"nombre": "Congreso", "del_congreso": True})[0] == "organizacion"
    assert rem.deducir_tipo("Fernando Chumán Racchumi", "Profesor Cesante UGEL 03 (D.L. 20530)")[0] == "particular"
    assert rem.deducir_tipo("Justo Chávez Guillén", "Gerente General Regional")[0] == "entidad_publica"
    assert rem.deducir_tipo("Constructora Andina S.A.C.")[0] == "empresa"
    assert rem.deducir_tipo("Ana", "", "", {"nombre": "Ministerio", "tipo": "ministerio", "del_congreso": False})[0] == "entidad_publica"
    assert rem.deducir_tipo("", "", "")[0] == ""
    dos = rem.pruebas_congreso("Hugo Rovira", "Oficial Mayor", texto_membrete="PLENO DE LA CAMARA DE DIPUTADOS")
    assert rem.deducir_tipo("Hugo Rovira", "Oficial Mayor", "", None, dos)[0] == "congreso"


def test_preguntar_si_llego_impreso():
    con_texto = "Oficio N° 12 del Ministerio de Salud, por el que se remite el informe solicitado " * 3
    assert rem.parece_escaneo("Scan20261110123940.pdf", con_texto)[0]
    assert rem.parece_escaneo("2437652_IMG_2045.pdf", con_texto)[0]
    assert rem.parece_escaneo("oficio.pdf", "\f" + con_texto)[0]                  # la primera página sin texto
    assert rem.parece_escaneo("oficio.pdf", con_texto, via="mesa_partes")[0]
    assert rem.parece_escaneo("oficio.pdf", con_texto, indicio_impreso=True)[0]
    assert rem.parece_escaneo("foto.pdf", "", formato="jpg")[0]
    assert not rem.parece_escaneo("Oficio 12 MINSA.pdf", con_texto)[0]
    assert not rem.parece_escaneo("informe.pdf", "", formato="docx")[0]          # un Word convertido no es un escaneo


def test_los_campos_de_la_ficha_van_a_lo_demas_de_la_ficha():
    from fastapi import HTTPException

    from punku.api_entradas import _campos_remitente

    datos = {"asunto": "x", "remitente_tipo": "organizacion", "remitente_departamento": "AYACUCHO", "recibido_impreso": True,
             "indicio_impreso": None, "origen_campos": {"remitente_tipo": "persona"}}
    extra = _campos_remitente(datos)
    assert datos == {"asunto": "x", "origen_campos": {"remitente_tipo": "persona"}}
    assert extra["remitente_tipo"] == "organizacion" and extra["remitente_tipo_origen"] == "persona"
    assert extra["remitente_departamento"] == "Ayacucho" and extra["recibido_impreso"] is True
    with pytest.raises(HTTPException):
        _campos_remitente({"remitente_tipo": "marciano"})
    assert _campos_remitente({"asunto": "y"}) == {}


def test_vaciar_un_campo_del_remitente_lo_borra():
    """2026-12-07 (Edison: «para Telegram sale la organización, pero arriba no tengo para actualizar esa data, con el
    correcto»): el aviso nombra la entidad del membrete, el tipo y la sede, y la ficha ya los corrige. Vaciar uno lo BORRA:
    `del_pegado` no devuelve lo vacío, así que sin esto el dato equivocado se quedaba porque la clave no viajaba."""
    from punku.api_entradas import _campos_remitente

    extra = _campos_remitente({"remitente_institucion": "", "remitente_departamento": "", "remitente_tipo": ""})
    assert extra == {"remitente_tipo": "", "remitente_departamento": "", "remitente_institucion": ""}
    # Lo que no viaja no se toca (corregir solo la entidad deja el tipo y la sede como estaban).
    assert _campos_remitente({"remitente_institucion": "  CONAOMP  "}) == {"remitente_institucion": "CONAOMP"}


def test_el_patch_de_la_ficha_acepta_la_entidad_del_membrete():
    """La entidad que el prompt lee del membrete se corrige también en un recibido ya registrado (2026-12-07)."""
    from punku.api_entradas import Cambio, _campos_remitente

    datos = Cambio(remitente_institucion="Confederación Nacional de Organizaciones").model_dump(exclude_unset=True)
    assert _campos_remitente(datos)["remitente_institucion"] == "Confederación Nacional de Organizaciones"


def test_la_regla_vieja_dice_donde_esta_el_aviso():
    """Para la reclasificación: lo registrado antes del 2026-11-11 tiene su aviso donde lo puso la regla del 2026-11-09."""
    from types import SimpleNamespace as N

    from punku.temas import tema_publicado

    base = dict(remitente="", remitente_cargo="", via="std", departamento="", categoria="", pedido="", responde_a_documento_id=None)
    assert tema_publicado(N(**{**base, "remitente": "Congreso de la República", "ficha_extra": {}}), "Ayacucho") == "recibidos-congreso"
    assert tema_publicado(N(**{**base, "via": "mesa_partes", "ficha_extra": {}}), "Ayacucho") == "recibidos-fisico"
    assert tema_publicado(N(**{**base, "via": "mesa_partes", "ficha_extra": {"tema_aviso": "recibidos"}}), "Ayacucho") == "recibidos"


def test_el_vinculo_del_directorio_se_confirma_con_el_texto():
    assert rem.vinculo_confirmado({"nombre": "Asociación de Municipalidades de Centros Poblados", "siglas": "AMUCEP"},
                                  "Wilmer Espilco", "", "", "Oficio N° 00090-2026-AMUCEP-PERU/PRESIDENCIA")
    assert not rem.vinculo_confirmado({"nombre": "Programa Juntos, Unidad Territorial Ayacucho", "siglas": ""},
                                      "Carlos Aguilar Contreras", "Secretario General Nacional", "", "Oficio N.° 709-2026-CONFENATM")


def test_el_recibido_da_el_membrete_para_decir_cual_entidad_envia():
    """2026-11-14: el aviso del chat decía «Entidad pública · Ayacucho» sin decir cuál; sin vínculo al Directorio, la
    entidad es el membrete que leyó el prompt (`ficha_extra.remitente_institucion`)."""
    from types import SimpleNamespace as NS

    from punku.api_entradas import _remitente_de

    e = NS(ficha_extra={"remitente_tipo": "organizacion", "remitente_institucion": "  Federación de\nEjemplo  "})
    assert _remitente_de(e)["remitente_membrete"] == "Federación de Ejemplo"
    assert _remitente_de(NS(ficha_extra=None))["remitente_membrete"] == ""


def test_nada_se_recibe_manana():
    """2026-11-14: «Qillqa recibió documentos de mañana». La fecha de recepción no pasa de hoy (la de la entidad)."""
    from punku import entradas as svc

    assert svc.recepcion_no_futura("2026-11-14", "2026-11-13") == "2026-11-13"
    assert svc.recepcion_no_futura("2026-11-13", "2026-11-13") == "2026-11-13"
    assert svc.recepcion_no_futura("2026-11-02", "2026-11-13") == "2026-11-02"
    assert svc.recepcion_no_futura("14/11/2026", "2026-11-13") == "14/11/2026"   # lo que no es fecha, lo rechaza `_fecha`
