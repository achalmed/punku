"""Compartir una respuesta y el caso completo (punku/compartir.py, 2026-11-14)."""
from datetime import datetime, timezone

from punku import compartir as c


def test_token_y_huella():
    t = c.token_nuevo()
    assert c.token_valido(t) and len(c.huella(t)) == 64 and c.huella(t) != c.huella(c.token_nuevo())
    assert not c.token_valido("../etc/passwd") and not c.token_valido("corto")


def test_vence_a_medianoche_de_lima_y_vigencia():
    ahora = datetime(2026, 11, 14, 20, 0, tzinfo=timezone.utc)   # 15:00 en Lima
    v = c.vence(7, ahora)
    assert v.astimezone(c.LIMA).strftime("%Y-%m-%d %H:%M") == "2026-11-21 23:59"
    assert c.fecha_larga(v) == "21 de noviembre"
    assert c.vigente(v, None, ahora) and not c.vigente(v, ahora, ahora) and not c.vigente(v, None, v)


def test_mensaje_dice_que_de_quien_a_que_pedido_y_donde():
    m = c.mensaje(destinatario="Sra. Ana Quispe", remitente="UGEL Huanta", documento="Oficio N° 0456-2026-UGEL-H/D",
                  pedido="Apoyo para el expediente técnico", enlace="https://x/api/publico/compartido/abc",
                  vence_texto="21 de noviembre", trabajador="Elmer Achalma", hora=9)
    assert m.startswith("Buenos días, Ana.")
    assert ("respuesta recibida a su pedido «Apoyo para el expediente técnico» (Oficio N° 0456-2026-UGEL-H/D; remite: "
            "UGEL Huanta).") in m
    assert "Puede verla aquí: https://x/api/publico/compartido/abc (disponible hasta el 21 de noviembre)." in m
    assert m.endswith("Saludos cordiales,\nElmer Achalma")
    sin = c.mensaje(destinatario="", remitente="", documento="", pedido="", enlace="", vence_texto="", trabajador="", hora=20)
    assert sin.startswith("Buenas noches.") and "aquí" not in sin


def test_numeros_y_enlaces():
    assert c.numero_whatsapp("987 654 321") == "51987654321"
    assert c.numero_whatsapp("+51 987654321") == "51987654321"
    assert c.numero_whatsapp("066 312345") == ""
    assert c.url_whatsapp("987654321", "Hola y adiós").startswith("https://wa.me/51987654321?text=Hola%20y%20adi")
    assert c.url_correo("a@example.com", "Asunto", "Texto").startswith("mailto:a@example.com?subject=Asunto&body=Texto")


def test_contactos_del_mas_directo_al_mas_formal_sin_repetir():
    persona = {"celular": "987654321", "celular2": "", "email": "ana@example.com", "email_alterno": "ana@example.com"}
    inst = {"email": "mesa@institucion.gob", "email_mesa_partes": "mesa@institucion.gob", "url_mesa_partes": "https://institucion.gob/mpv", "telefono": "066 31"}
    mesa = {"telefono": "987654321", "correo": "otra@example.org"}
    vias = [(x["via"], x["valor"]) for x in c.contactos(persona, inst, mesa)]
    assert vias == [("whatsapp", "987654321"), ("correo", "ana@example.com"), ("correo", "otra@example.org"),
                    ("mesa_partes", "mesa@institucion.gob"), ("mesa_partes", "https://institucion.gob/mpv"), ("correo", "mesa@institucion.gob")]
    assert c.contactos(None, None, None) == []


def test_pedidos_y_semanas_de_las_relaciones():
    rels = [{"origen": "doc:5", "destino": "entrada:10", "tipo": "referencia"},
            {"origen": "entrada:11", "destino": "doc:5", "tipo": "responde"},
            {"origen": "sr:3", "destino": "entrada:10", "tipo": "menciona"}]
    assert c.pedidos_de_relaciones(rels, 5) == [10]
    assert c.semanas_de(rels, ["sr:3", "sr:4", "doc:1"]) == [3, 4]


def test_resumen_respuestas_no_cuenta_dos_veces():
    oficios = [{"respondieron": 1, "faltan": 1, "destinatarios": [{"respuestas": [{"id": 1}]}, {"respuestas": []}],
                "copias": [{"respuestas": [{"id": 1}]}], "sin_asignar": [{"id": 2}]}]
    assert c.resumen_respuestas(oficios) == {"respondieron": 1, "faltan": 1, "respuestas": 2}


def test_la_respuesta_puede_quedar_en_el_tramite_de_la_mesa_virtual():
    """C4 (2026-11-14): la vía «tramite» se registra y su ruta pide sesión (no es pública)."""
    from fastapi.routing import APIRoute

    from punku import compartir as cmp
    from punku.api_hilo import router
    from tiqsi.puertos import usuario_actual

    assert "tramite" in cmp.VIAS
    ruta = next(r for r in router.routes if isinstance(r, APIRoute) and r.path.endswith("/{eid}/compartir/tramite"))
    assert "POST" in ruta.methods
    assert any(d.call is usuario_actual for d in ruta.dependant.dependencies)


def test_mensaje_de_un_documento_cualquiera():
    """2026-11-15: «Compartir» desde la cabecera de la ficha comparte un documento, no siempre una respuesta."""
    m = c.mensaje(destinatario="", remitente="FENCAAP", documento="Oficio N.° 038-2026-FENCAAP", pedido="", enlace="https://x/e",
                  vence_texto="21 de noviembre", trabajador="", hora=9, que_es="documento")
    assert "Le comparto el documento recibido (Oficio N.° 038-2026-FENCAAP; remite: FENCAAP)." in m
    assert "Puede verlo aquí: https://x/e" in m
