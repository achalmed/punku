"""tests/test_punku.py — la Mesa de Partes (proyecto Punku P1b, 2026-10-20): un documento propio que responde un
recibido cambia la entrada en la sesión de quien llama y deja su evento y su aviso en la bandeja de Punku; la relación
no la escribe Punku (la registra Qillqa, dueña del grafo)."""
import asyncio
from types import SimpleNamespace

from punku.modelos import SalidaPunku
from punku import entradas


class Sesion:
    def __init__(self):
        self.agregados = []

    def add(self, obj):
        self.agregados.append(obj)


def _entrada(**kw):
    base = dict(id=12, estado="nueva", respuesta_documento_id=None, respondida_en=None, responsable_id=4, creado_por=2,
                asunto="Pedido de información", documento="Oficio 15", std_numero="123", remitente="MEF")
    return SimpleNamespace(**{**base, **kw})


def test_un_oficio_firmado_responde_el_recibido_por_la_bandeja():
    s, e = Sesion(), _entrada()
    cambio = asyncio.run(entradas.vincular(s, e, {"id": 7, "estado": "FIRMADO"}, 3, "responder"))
    assert cambio and e.estado == "respondida" and e.respuesta_documento_id == 7 and e.respondida_en is not None
    assert all(isinstance(x, SalidaPunku) for x in s.agregados)
    tipos = [x.tipo for x in s.agregados]
    assert tipos == ["entrada.respondida", "aviso.nuevo"]
    evento, aviso = s.agregados
    assert evento.datos["entidad"] == "entrada:12" and evento.datos["datos"]["documento"] == "doc:7"
    assert evento.datos["usuario_id"] == 3 == evento.datos["emitido_por"] and evento.origen == "recibidos"
    assert aviso.datos["usuario_id"] == 4 and aviso.datos["destino"] == "entrada:12"


def test_un_borrador_solo_pone_el_recibido_en_atencion_y_no_avisa():
    s, e = Sesion(), _entrada()
    assert asyncio.run(entradas.vincular(s, e, {"id": 7, "estado": "BORRADOR"}, 3, "manual"))
    assert e.estado == "en_atencion" and not s.agregados


def test_nadie_se_avisa_a_si_mismo():
    s, e = Sesion(), _entrada(estado="en_atencion", responsable_id=3)
    asyncio.run(entradas.vincular(s, e, {"id": 7, "estado": "ENVIADO"}, 3, "manual"))
    assert [x.tipo for x in s.agregados] == ["entrada.respondida"]


def test_la_relacion_que_acompana_a_vincular():
    r = entradas.relacion_respuesta(_entrada(), 7, "referencia", 3)
    assert r == {"origen": "doc:7", "destino": "entrada:12", "tipo": "responde", "contexto": "referencia", "fuente": "auto",
                 "texto": entradas.texto_cita(_entrada()), "usuario_id": 3}


def test_la_bitacora_sale_por_la_bandeja_con_la_hora_del_cambio():
    from datetime import datetime

    from punku import eventos as punku_eventos

    s = Sesion()
    punku_eventos.bitacora(s, 3, "ajustes", "Configuración de la mesa de partes virtual")
    (fila,) = s.agregados
    assert fila.tipo == "bitacora.nueva" and fila.origen == "recibidos"
    assert fila.datos["usuario_id"] == 3 and fila.datos["accion"] == "ajustes"
    assert datetime.fromisoformat(fila.datos["fecha"]).tzinfo is not None


def test_el_proyecto_de_ley_se_guarda_y_se_cuenta_por_la_bandeja():
    """Prompt 25 (2026-11-03): la ficha queda en el recibido; compartir deja `entrada.proyecto_ley` con lo que el recibido
    sabe y la ficha no trajo, con una clave por vez; guardar sin compartir no publica."""
    s, e = Sesion(), _entrada(proyecto_ley={}, fecha_recepcion="2026-11-02", via="correo")
    ficha = {"titulo": "Ley que promueve las ferias de productores", "pedido": "patrocinar", "observaciones": ["duda"]}
    entradas.guardar_proyecto_ley(s, e, ficha, "⚖️ PROYECTO DE LEY RECIBIDO\n", 3)
    assert e.proyecto_ley["ficha"] == ficha and e.proyecto_ley["compartido"] == 1
    assert e.proyecto_ley["mensaje"].startswith("⚖️")
    evento = next(x for x in s.agregados if x.tipo == "entrada.proyecto_ley")
    datos = evento.datos["datos"]
    assert evento.datos["entidad"] == "entrada:12" and evento.datos["clave"] == "entrada:12:proyecto_ley:1"
    assert (datos["fecha_recepcion"], datos["via"], datos["std_numero"], datos["responsable_id"]) == ("2026-11-02", "correo", "123", 4)
    assert "observaciones" not in datos and datos["documento"] == "Oficio 15"
    # Corregir y volver a compartir publica de nuevo; guardar sin compartir, no.
    entradas.guardar_proyecto_ley(s, e, ficha, "", 3)
    entradas.guardar_proyecto_ley(s, e, ficha, "", 3, compartir=False)
    claves = [x.datos["clave"] for x in s.agregados if x.tipo == "entrada.proyecto_ley"]
    assert claves == ["entrada:12:proyecto_ley:1", "entrada:12:proyecto_ley:2"] and e.proyecto_ley["compartido"] == 2
    assert sum(1 for x in s.agregados if x.tipo == "bitacora.nueva") == 3


def test_la_ficha_del_proyecto_manda_sobre_el_recibido():
    e = _entrada(fecha_recepcion="2026-11-02", via="mesa_virtual")
    datos = entradas.datos_proyecto_ley(e, {"via": "whatsapp", "fecha_recepcion": "2026-11-01"})
    assert (datos["via"], datos["fecha_recepcion"]) == ("whatsapp", "2026-11-01")


def test_el_mensaje_del_grupo_sin_su_cerca():
    assert entradas.mensaje_sin_cerca("\n```text\n⚖️ PROYECTO DE LEY RECIBIDO\n📌 *Ley X*\n```\n") == "⚖️ PROYECTO DE LEY RECIBIDO\n📌 *Ley X*"
    assert entradas.mensaje_sin_cerca("⚖️ PROYECTO DE LEY RECIBIDO") == "⚖️ PROYECTO DE LEY RECIBIDO"


# --- «entrada.archivada» (2026-11-09, el tema «Atendidos · Para conocimiento») --------------------------------------


def test_archivar_lo_que_era_para_conocimiento_se_cuenta_una_vez():
    s, e = Sesion(), _entrada(estado="archivada", atencion="conocimiento")
    assert entradas.anunciar_archivada(s, e, "en_atencion", 3)
    (ev,) = s.agregados
    assert isinstance(ev, SalidaPunku) and ev.tipo == "entrada.archivada" and ev.origen == "recibidos"
    assert ev.datos["entidad"] == "entrada:12" and ev.datos["clave"] == "entrada:12:archivada"
    assert ev.datos["datos"] == {"asunto": "Pedido de información", "remitente": "MEF"}
    assert ev.datos["usuario_id"] == 3 == ev.datos["emitido_por"]


def test_archivar_lo_que_pedia_una_accion_o_lo_ya_archivado_no_se_cuenta():
    s = Sesion()
    assert not entradas.anunciar_archivada(s, _entrada(estado="archivada", atencion="responder"), "nueva", 3)
    assert not entradas.anunciar_archivada(s, _entrada(estado="archivada", atencion="conocimiento"), "archivada", 3)
    assert not entradas.anunciar_archivada(s, _entrada(estado="en_atencion", atencion="conocimiento"), "nueva", 3)
    assert not s.agregados


def test_el_boton_archivar_cuenta_lo_que_era_para_conocimiento():
    from punku import api_entradas

    e = _entrada(estado="nueva", atencion="conocimiento", nota="", via="presencial", asunto="", documento="Carta 3")

    class SesionApi(Sesion):
        async def get(self, _modelo, eid):
            return e if eid == 12 else None

        async def commit(self):
            self.commits = getattr(self, "commits", 0) + 1

    s, u = SesionApi(), SimpleNamespace(id=5, rol="asesor")
    assert asyncio.run(api_entradas.archivar(12, None, u, s)) == {"ok": True, "estado": "archivada"}
    (ev,) = [x for x in s.agregados if x.tipo == "entrada.archivada"]
    assert ev.datos["datos"] == {"asunto": "Carta 3", "remitente": "MEF"} and ev.datos["usuario_id"] == 5 and s.commits == 1


# --- cerrar y reabrir por el PUT de la ficha (2026-12-07, las tres fases: Por atender · En atención · Atendido) ------


def test_cerrar_y_reabrir_por_el_put_hace_lo_mismo_que_los_botones(monkeypatch):
    """Las tres fases de la ficha pasan por `PUT /{id}`, no por «Archivar» y «Reabrir». Así que este camino tiene que
    decirlo en el SEGUIMIENTO PÚBLICO de la mesa virtual —si no, el remitente sigue leyendo «En revisión» de un trámite
    ya atendido— y tiene que borrar las fechas de cierre al reabrir: un recibido abierto con `archivada_en` puesto
    miente a las cifras y al archivo."""
    from punku import api_entradas as api

    dicho: list[tuple[str, str]] = []

    async def falso_mesa(_sesion, _e, estado, accion, _nota, _usuario, solo_desde=""):
        dicho.append((estado, accion))

    async def tal_cual(_sesion, datos):
        return datos

    async def nada(*_a, **_k):
        return None

    monkeypatch.setattr(api, "_mesa_sigue", falso_mesa)
    monkeypatch.setattr(api, "_validar", tal_cual)
    monkeypatch.setattr(api, "despues_de_vincular", nada)
    monkeypatch.setattr(api.puertos, "propagar", nada)

    class SesionApi(Sesion):
        async def commit(self):
            pass

    e = _entrada(estado="en_atencion", atencion="responder", via="mesa_virtual", archivada_en=None,
                 responde_a_documento_id=None, responsable_id=None, ficha_extra={})
    s, u = SesionApi(), SimpleNamespace(id=5, rol="asesor", nombre_completo="Ana")

    # «Atendido»: cierra, sella la fecha y lo dice en el seguimiento público.
    asyncio.run(api.aplicar_cambio(s, e, {}, u, "archivada"))
    assert e.estado == "archivada" and e.archivada_en is not None
    assert dicho == [("archivado", "archivado")]

    # «Por atender»: reabre, borra las dos fechas de cierre y vuelve a decirlo.
    asyncio.run(api.aplicar_cambio(s, e, {}, u, "nueva"))
    assert e.estado == "nueva" and e.archivada_en is None and e.respondida_en is None
    assert dicho == [("archivado", "archivado"), ("en_revision", "reabierto")]

    # Entre dos estados ABIERTOS no hay nada que decir ahí: no es ni cerrar ni reabrir.
    asyncio.run(api.aplicar_cambio(s, e, {}, u, "en_atencion"))
    assert len(dicho) == 2
