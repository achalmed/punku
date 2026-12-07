"""La gestión del contrato «recibidos.v1» para el bot (2026-11-10): asignar, clasificar, plazo, materia, nota, archivar,
reabrir y registrar una acción. Cada una pasa por el servicio de la web y toca solo lo suyo. Pruebas puras: la sesión,
las cuentas y los servicios son de mentira."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from types import SimpleNamespace as N

import pytest
from fastapi import HTTPException

from punku import api_casos, api_entradas, contrato, puertos
from punku import entradas as svc

CUENTAS = {4: {"id": 4, "nombre_completo": "Persona Cuatro", "activo": True, "rol": "asesor"},
           6: {"id": 6, "nombre_completo": "Persona Seis", "activo": True, "rol": "invitado"},
           7: {"id": 7, "nombre_completo": "Persona Siete", "activo": False, "rol": "asesor"}}


def _entrada(**k):
    base = dict(id=5, asunto="Pedido de prueba", documento="Oficio N° 001-2026-ENTIDAD", nombre_original="oficio.pdf", std_numero="",
                clase="", via="std", remitente="Entidad de prueba", remitente_cargo="", remitente_persona_id=None,
                remitente_institucion_id=None, fecha_documento="2026-11-01", fecha_recepcion="2026-11-02", resumen="", atencion="responder",
                estado="nueva", requiere_atencion=True, responsable_id=None, plazo="", respuesta_documento_id=None,
                responde_a_documento_id=None, pedido="", departamento="", provincia="", distrito="", categoria="", ficha_extra={},
                registro_anio=2026, registro_numero=5, tipo_documental="", referencia="", nota="", creado_en=None, creado_por=None,
                ampliaciones=[], respondida_en=None, archivada_en=None, original="", archivo="")
    return N(**{**base, **k})


@pytest.fixture
def mesa(monkeypatch):
    """Lo que rodea al contrato, de mentira: `mesa.entrada` es el recibido que hay (None = no existe); `mesa.llamadas`,
    lo que el contrato le pidió a cada servicio de la web."""
    m = N(entrada=_entrada(), caso=N(id=21, tipo="proyecto_inversion", clave="2345678", titulo="Proyecto de prueba"), llamadas=[],
          falla=None)

    class Sesion:
        async def get(self, modelo, _id):
            return m.caso if modelo.__name__ == "Caso" else m.entrada

        async def execute(self, _q):
            return N(scalars=lambda: N(all=lambda: []))

    @asynccontextmanager
    async def sesion():
        yield Sesion()

    async def cuenta(uid):
        return CUENTAS.get(uid)

    async def nombres_de(ids):
        return {i: CUENTAS[i]["nombre_completo"] for i in ids if i in CUENTAS}

    async def aplicar_cambio(_sesion, e, datos, usuario, estado=None):
        if m.falla:
            raise m.falla
        m.llamadas.append(("aplicar_cambio", dict(datos), usuario.id))
        for clave, valor in datos.items():
            if clave != "origen_campos":
                setattr(e, clave, valor)

    async def archivar_recibido(_sesion, e, usuario, nota="", nota_publica=None):
        m.llamadas.append(("archivar_recibido", nota, nota_publica, usuario.id))
        e.estado = "archivada"

    async def reabrir_recibido(_sesion, e, usuario):
        m.llamadas.append(("reabrir_recibido", usuario.id))
        e.estado = "nueva"

    async def casos_de(_sesion, _eid):
        return {"casos": [], "identificadores": [], "por_vincular": [], "por_crear": []}

    async def pendientes(_sesion, responsable_id=None, caso_ids=None, limite=200):
        return []

    async def registrar_accion(_sesion, c, datos, usuario):
        if m.falla:
            raise m.falla
        m.llamadas.append(("registrar_accion", c.id, datos, usuario.id))
        return N(id=31, caso_id=c.id, tipo=datos.tipo, descripcion=datos.descripcion, quien=datos.quien, fuente_ref=datos.fuente_ref,
                 responsable_id=datos.responsable_id, plazo=datos.plazo, estado="pendiente", origen=datos.origen,
                 creado_en=datetime(2026, 11, 10, 9, 0), cerrada_en=None)

    monkeypatch.setattr(contrato, "SesionPunku", sesion)
    monkeypatch.setattr(puertos, "identidad", N(cuenta=cuenta))
    monkeypatch.setattr(puertos, "nombres_de", nombres_de)
    monkeypatch.setattr(api_entradas, "aplicar_cambio", aplicar_cambio)
    monkeypatch.setattr(api_entradas, "archivar_recibido", archivar_recibido)
    monkeypatch.setattr(api_entradas, "reabrir_recibido", reabrir_recibido)
    monkeypatch.setattr(api_casos, "casos_de", casos_de)
    monkeypatch.setattr(api_casos, "acciones_pendientes", pendientes)
    monkeypatch.setattr(api_casos, "registrar_accion", registrar_accion)
    monkeypatch.setattr(svc, "hoy_lima", lambda: "2026-11-10")
    return m


def _corre(co):
    return asyncio.run(co)


# --- quién puede y sobre qué -------------------------------------------------------------------------------------------

TODAS = [lambda u: contrato.asignar_responsable(5, 4, u), lambda u: contrato.clasificar_atencion(5, "agendar", u),
         lambda u: contrato.cambiar_plazo(5, "2026-12-01", u), lambda u: contrato.cambiar_materia(5, "denuncia", u),
         lambda u: contrato.anotar(5, "Se llamó a la entidad", u), lambda u: contrato.archivar(5, u), lambda u: contrato.reabrir(5, u),
         lambda u: contrato.registrar_accion(21, "Pedir el expediente", u)]


@pytest.mark.parametrize("orden", range(len(TODAS)))
def test_ninguna_cambia_nada_sin_una_cuenta_que_pueda(mesa, orden):
    for usuario, dice in ((6, "La cuenta de invitado solo puede consultar"), (7, "Su cuenta no existe o está desactivada"),
                          (99, "Su cuenta no existe o está desactivada"), (0, "Quien pide el cambio se indica con su número"),
                          (None, "Quien pide el cambio se indica con su número")):
        with pytest.raises(ValueError, match=dice):
            _corre(TODAS[orden](usuario))
    assert mesa.llamadas == []


@pytest.mark.parametrize("orden", range(len(TODAS) - 1))
def test_el_recibido_que_no_existe(mesa, orden):
    mesa.entrada = None
    with pytest.raises(ValueError, match="El documento recibido no existe"):
        _corre(TODAS[orden](4))
    assert mesa.llamadas == []


def test_el_rechazo_de_la_web_sale_con_su_texto(mesa):
    mesa.falla = HTTPException(422, "El responsable no es una cuenta activa.")
    with pytest.raises(ValueError, match="^El responsable no es una cuenta activa.$"):
        _corre(contrato.asignar_responsable(5, 7, 4))
    with pytest.raises(ValueError, match="^El responsable no es una cuenta activa.$"):
        _corre(contrato.registrar_accion(21, "Pedir el expediente", 4, responsable_id=7))


# --- cada una toca solo lo suyo ------------------------------------------------------------------------------------------

def test_asignar_y_quitar_el_responsable(mesa):
    f = _corre(contrato.asignar_responsable("5", "4", 4))
    assert mesa.llamadas == [("aplicar_cambio", {"responsable_id": 4}, 4)]
    assert f["id"] == 5 and f["responsable_id"] == 4 and f["responsable"] == "Persona Cuatro" and "adjuntos" in f
    with pytest.raises(ValueError, match="Esa persona ya es la responsable del recibido"):
        _corre(contrato.asignar_responsable(5, 4, 4))
    f = _corre(contrato.asignar_responsable(5, None, 4))
    assert mesa.llamadas[-1] == ("aplicar_cambio", {"responsable_id": None}, 4) and f["responsable"] == ""
    with pytest.raises(ValueError, match="El recibido no tiene responsable que quitar"):
        _corre(contrato.asignar_responsable(5, None, 4))
    for malo in (0, "Rosa", -1):
        with pytest.raises(ValueError, match="El responsable se indica con su número"):
            _corre(contrato.asignar_responsable(5, malo, 4))
    assert len(mesa.llamadas) == 2


def test_clasificar_la_atencion(mesa):
    f = _corre(contrato.clasificar_atencion(5, "Emitir opinión", 4))
    assert mesa.llamadas == [("aplicar_cambio", {"atencion": "emitir_opinion", "origen_campos": {"atencion": "persona"}}, 4)]
    assert f["atencion"] == "emitir_opinion" and f["etiqueta_atencion"] == "Emitir opinión"
    with pytest.raises(ValueError, match="El tipo de atención «ignorar» no existe"):
        _corre(contrato.clasificar_atencion(5, "ignorar", 4))
    assert len(mesa.llamadas) == 1


def test_cambiar_y_quitar_el_plazo(mesa):
    f = _corre(contrato.cambiar_plazo(5, "2026-11-11", 4))
    assert mesa.llamadas == [("aplicar_cambio", {"plazo": "2026-11-11", "origen_campos": {"plazo": "persona"}}, 4)]
    assert f["plazo"] == "2026-11-11" and f["por_vencer"] is True
    f = _corre(contrato.cambiar_plazo(5, None, 4))
    assert mesa.llamadas[-1][1]["plazo"] == "" and f["plazo"] == "" and f["por_vencer"] is False
    with pytest.raises(ValueError, match="El recibido no tiene plazo que quitar"):
        _corre(contrato.cambiar_plazo(5, None, 4))
    for malo in ("mañana", "", "30/11/2026"):
        with pytest.raises(ValueError, match="El plazo: .* no es una fecha"):
            _corre(contrato.cambiar_plazo(5, malo, 4))
    assert len(mesa.llamadas) == 2


def test_cambiar_y_quitar_la_materia(mesa):
    f = _corre(contrato.cambiar_materia(5, "Presupuesto", 4))
    assert mesa.llamadas == [("aplicar_cambio", {"tipo_documental": "presupuestal"}, 4)]
    assert f["tipo_documental"] == "presupuestal" and f["etiqueta_materia"]
    f = _corre(contrato.cambiar_materia(5, None, 4))
    assert mesa.llamadas[-1] == ("aplicar_cambio", {"tipo_documental": ""}, 4) and f["etiqueta_materia"] == ""
    with pytest.raises(ValueError, match="El recibido no tiene materia que quitar"):
        _corre(contrato.cambiar_materia(5, None, 4))
    with pytest.raises(ValueError, match="La materia «zzz» no existe"):
        _corre(contrato.cambiar_materia(5, "zzz", 4))
    with pytest.raises(ValueError, match="Diga la materia"):
        _corre(contrato.cambiar_materia(5, "", 4))
    assert len(mesa.llamadas) == 2


def test_anotar_no_pisa_la_nota(mesa):
    mesa.entrada.nota = "Lo que ya decía"
    f = _corre(contrato.anotar(5, "  Se llamó   a la entidad\n y quedó en responder ", 4))
    esperado = "Lo que ya decía\n2026-11-10 Persona Cuatro: Se llamó a la entidad y quedó en responder"
    assert mesa.llamadas == [("aplicar_cambio", {"nota": esperado}, 4)] and f["nota"] == esperado
    mesa.entrada.nota = ""
    assert _corre(contrato.anotar(5, "Primera nota", 4))["nota"] == "2026-11-10 Persona Cuatro: Primera nota"
    with pytest.raises(ValueError, match="Diga la nota"):
        _corre(contrato.anotar(5, "   ", 4))
    with pytest.raises(ValueError, match="La nota es muy larga"):
        _corre(contrato.anotar(5, "x" * 2001, 4))
    assert len(mesa.llamadas) == 2


def test_archivar_y_reabrir_segun_el_estado(mesa):
    with pytest.raises(ValueError, match="El recibido no está archivado: no hay nada que reabrir"):
        _corre(contrato.reabrir(5, 4))
    f = _corre(contrato.archivar(5, 4, "  Repetido  del anterior "))
    assert mesa.llamadas == [("archivar_recibido", "Repetido del anterior", "", 4)]   # el motivo no se publica
    assert f["estado"] == "archivada" and f["etiqueta_estado"] == "Archivada" and f["abierta"] is False
    with pytest.raises(ValueError, match="El recibido ya está archivado"):
        _corre(contrato.archivar(5, 4))
    f = _corre(contrato.reabrir(5, 4))
    assert mesa.llamadas[-1] == ("reabrir_recibido", 4) and f["estado"] == "nueva" and f["abierta"] is True
    assert len(mesa.llamadas) == 2


def test_el_motivo_publico_solo_en_la_mesa_virtual(mesa):
    with pytest.raises(ValueError, match="no entró por la mesa virtual"):
        _corre(contrato.archivar(5, 4, motivo_publico="Ya fue atendido"))
    assert mesa.llamadas == []
    mesa.entrada.via = "mesa_virtual"
    assert _corre(contrato.ficha_completa(5))["seguimiento_publico"] is True
    _corre(contrato.archivar(5, 4, "Repetido", motivo_publico="  Ya fue  atendido "))
    assert mesa.llamadas == [("archivar_recibido", "Repetido", "Ya fue atendido", 4)]
    mesa.entrada.estado, mesa.llamadas[:] = "nueva", []
    _corre(contrato.archivar(5, 4, motivo_publico="Ya fue atendido"))   # sin motivo interno, la nota guarda el público
    assert mesa.llamadas == [("archivar_recibido", "Ya fue atendido", "Ya fue atendido", 4)]


# --- las acciones son de un caso -----------------------------------------------------------------------------------------

def test_registrar_una_accion_en_un_caso(mesa):
    a = _corre(contrato.registrar_accion("21", "  Pedir el expediente técnico ", 4, tipo="compromiso", plazo="2026-12-01",
                                         responsable_id=4, quien="  Entidad   de prueba "))
    nombre, cid, datos, usuario = mesa.llamadas[0]
    assert (nombre, cid, usuario) == ("registrar_accion", 21, 4)
    assert (datos.tipo, datos.descripcion, datos.plazo, datos.responsable_id, datos.quien, datos.origen) == \
        ("compromiso", "Pedir el expediente técnico", "2026-12-01", 4, "Entidad de prueba", "persona")
    assert a["id"] == 31 and a["estado"] == "pendiente" and a["tipo_etiqueta"] == "Compromiso"
    assert (a["caso_tipo"], a["caso_clave"], a["caso_titulo"]) == ("proyecto_inversion", "2345678", "Proyecto de prueba")


@pytest.mark.parametrize("argumentos, dice", [
    (dict(caso_id="veintiuno", descripcion="Pedir el expediente"), "El caso se indica con su número"),
    (dict(caso_id=21, descripcion=" x "), "la acción necesita su descripción"),
    (dict(caso_id=21, descripcion="x" * 4001), "La descripción es muy larga"),
    (dict(caso_id=21, descripcion="Pedir el expediente", tipo="castigo"), "El tipo de acción «castigo» no existe"),
    (dict(caso_id=21, descripcion="Pedir el expediente", plazo="pronto"), "El plazo: «pronto» no es una fecha"),
    (dict(caso_id=21, descripcion="Pedir el expediente", responsable_id="Rosa"), "El responsable se indica con su número"),
])
def test_la_accion_que_no_procede(mesa, argumentos, dice):
    with pytest.raises(ValueError, match=dice):
        _corre(contrato.registrar_accion(usuario_id=4, **argumentos))
    assert mesa.llamadas == []


def test_la_accion_de_un_caso_que_no_existe(mesa):
    mesa.caso = None
    with pytest.raises(ValueError, match="El caso no existe"):
        _corre(contrato.registrar_accion(21, "Pedir el expediente", 4))
    assert mesa.llamadas == []


# --- con los servicios de la web de verdad (sin base: la sesión es de mentira) ----------------------------------------------

@pytest.fixture
def de_verdad(monkeypatch):
    """El contrato sobre `aplicar_cambio`, `archivar_recibido` y `reabrir_recibido` reales: solo son de mentira la
    sesión, las cuentas, los eventos y el chat. `hechos` junta lo que salió (eventos, avisos, commits, propagaciones)."""
    from punku import eventos as punku_eventos

    m = N(entrada=_entrada(origen_campos={"asunto": "documento"}, aviso_vencida_en="2026-11-01"), hechos=[])

    class Sesion:
        async def get(self, _modelo, _id):
            return m.entrada

        async def execute(self, _q):
            return N(scalars=lambda: N(all=lambda: []), first=lambda: None)

        async def commit(self):
            m.hechos.append(("commit",))

    @asynccontextmanager
    async def sesion():
        yield Sesion()

    async def cuenta(uid):
        return CUENTAS.get(uid)

    async def cuenta_activa(uid):
        return bool(CUENTAS.get(uid, {}).get("activo"))

    async def nombres_de(ids):
        return {i: CUENTAS[i]["nombre_completo"] for i in ids if i in CUENTAS}

    async def propagar(entidad):
        m.hechos.append(("propagar", entidad))

    async def casos_de(_sesion, _eid):
        return {"casos": [], "identificadores": [], "por_vincular": [], "por_crear": []}

    async def pendientes(_sesion, responsable_id=None, caso_ids=None, limite=200):
        return []

    monkeypatch.setattr(contrato, "SesionPunku", sesion)
    monkeypatch.setattr(puertos, "identidad", N(cuenta=cuenta))
    monkeypatch.setattr(puertos, "cuenta_activa", cuenta_activa)
    monkeypatch.setattr(puertos, "nombres_de", nombres_de)
    monkeypatch.setattr(puertos, "propagar", propagar)
    monkeypatch.setattr(punku_eventos, "emitir", lambda _s, tipo, entidad, datos, clave="", usuario_id=None:
                        m.hechos.append(("evento", tipo, entidad, clave, usuario_id)))
    monkeypatch.setattr(punku_eventos, "avisar", lambda _s, a_quien, texto, **k: m.hechos.append(("aviso", a_quien, texto)))
    monkeypatch.setattr(api_casos, "casos_de", casos_de)
    monkeypatch.setattr(api_casos, "acciones_pendientes", pendientes)
    monkeypatch.setattr(svc, "hoy_lima", lambda: "2026-11-10")
    return m


def _otros_campos(e) -> dict:
    return {k: v for k, v in vars(e).items() if k not in ("responsable_id", "estado", "plazo", "atencion", "tipo_documental", "nota",
                                                         "origen_campos", "aviso_vencida_en", "archivada_en", "respondida_en")}


def test_asignar_de_verdad_pone_en_atencion_avisa_y_emite(de_verdad):
    antes = _otros_campos(de_verdad.entrada)
    f = _corre(contrato.asignar_responsable(5, 4, 4))
    assert f["estado"] == "en_atencion" and f["responsable"] == "Persona Cuatro"
    assert ("evento", "entrada.asignada", "entrada:5", "entrada:5:asignada:4", 4) in de_verdad.hechos
    assert [h[1] for h in de_verdad.hechos if h[0] == "aviso"] == [4]
    assert ("commit",) in de_verdad.hechos and de_verdad.hechos[-1] == ("propagar", "entrada:5")
    assert _otros_campos(de_verdad.entrada) == antes   # nada más cambió
    assert de_verdad.entrada.origen_campos == {"asunto": "documento"} and de_verdad.entrada.plazo == ""
    with pytest.raises(ValueError, match="^El responsable no es una cuenta activa.$"):
        _corre(contrato.asignar_responsable(5, 7, 4))
    de_verdad.hechos.clear()
    f = _corre(contrato.asignar_responsable(5, None, 4))   # quitarlo no cambia el estado ni emite
    assert f["responsable_id"] is None and f["estado"] == "en_atencion"
    assert not [h for h in de_verdad.hechos if h[0] in ("evento", "aviso")]


def test_plazo_atencion_materia_y_nota_de_verdad_tocan_solo_lo_suyo(de_verdad):
    e, antes = de_verdad.entrada, _otros_campos(de_verdad.entrada)
    _corre(contrato.cambiar_plazo(5, "2026-12-01", 4))
    assert e.plazo == "2026-12-01" and e.aviso_vencida_en is None   # un plazo nuevo vuelve a avisar si vence
    assert e.origen_campos == {"asunto": "documento", "plazo": "persona"}
    _corre(contrato.clasificar_atencion(5, "interceder", 4))
    assert e.atencion == "interceder" and e.origen_campos["atencion"] == "persona"
    _corre(contrato.cambiar_materia(5, "denuncia", 4))
    assert e.tipo_documental == "denuncia" and e.origen_campos["tipo_documental"] == "persona"
    _corre(contrato.anotar(5, "Se llamó a la entidad", 4))
    assert e.nota == "2026-11-10 Persona Cuatro: Se llamó a la entidad"
    assert (e.estado, e.responsable_id, e.plazo) == ("nueva", None, "2026-12-01")
    assert _otros_campos(e) == antes
    assert not [h for h in de_verdad.hechos if h[0] in ("evento", "aviso")]   # ninguno de estos cambios emite evento
    assert [h for h in de_verdad.hechos if h[0] == "propagar"] == [("propagar", "entrada:5")] * 4


def test_archivar_y_reabrir_de_verdad(de_verdad):
    e = de_verdad.entrada
    e.atencion, e.responsable_id = "conocimiento", 4
    f = _corre(contrato.archivar(5, 4, "Solo para conocimiento"))
    assert f["estado"] == "archivada" and e.archivada_en is not None and e.nota == "Archivada: Solo para conocimiento"
    assert ("evento", "entrada.archivada", "entrada:5", "entrada:5:archivada", 4) in de_verdad.hechos
    f = _corre(contrato.reabrir(5, 4))
    assert f["estado"] == "en_atencion" and e.archivada_en is None   # tiene responsable
    e.atencion, e.responsable_id = "responder", None
    de_verdad.hechos.clear()
    _corre(contrato.archivar(5, 4))
    assert not [h for h in de_verdad.hechos if h[0] == "evento"]   # lo que pedía una acción y se archiva no se anuncia
    assert _corre(contrato.reabrir(5, 4))["estado"] == "nueva" and e.nota == "Archivada: Solo para conocimiento"


def test_en_la_mesa_virtual_el_remitente_no_lee_el_motivo_interno(de_verdad, monkeypatch):
    """En la mesa virtual el seguimiento es público: el `motivo` del chat queda en la nota y no llega al remitente; el
    `motivo_publico`, sí. La web (sin `nota_publica`) sigue publicando su motivo, como dice su campo."""
    from punku import api_entradas as web
    from punku import mesa_virtual as mv

    publicados: list = []
    tramite = N(id=40, estado="en_revision")

    async def tramite_de_entrada(_sesion, _eid):
        return tramite

    monkeypatch.setattr(mv, "tramite_de_entrada", tramite_de_entrada)
    monkeypatch.setattr(mv, "poner_estado", lambda t, _u, estado: setattr(t, "estado", estado))
    monkeypatch.setattr(mv, "movimiento", lambda _s, t, accion, nota="", publico=True, usuario_id=None:
                        publicados.append((accion, nota, publico)))
    e = de_verdad.entrada
    e.via = "mesa_virtual"
    _corre(contrato.archivar(5, 4, "Comentario interno del equipo"))
    assert publicados == [("archivado", "", True)] and e.nota == "Archivada: Comentario interno del equipo"
    _corre(contrato.reabrir(5, 4))
    publicados.clear()
    tramite.estado = "en_revision"
    _corre(contrato.archivar(5, 4, "Interno", motivo_publico="Su pedido ya fue atendido"))
    assert publicados == [("archivado", "Su pedido ya fue atendido", True)]
    publicados.clear()
    tramite.estado, e.estado = "en_revision", "nueva"
    _corre(web.archivar_recibido(N(commit=_sin_nada), e, N(id=4), "Lo lee el remitente"))   # la web, como antes
    assert publicados == [("archivado", "Lo lee el remitente", True)]


async def _sin_nada():
    return None


# --- un bloque pegado que corrige un recibido ya registrado (2026-12-07) -----------------------------------------------

def test_lo_que_el_sistema_asigno_no_entra_por_la_puerta_del_pegado(mesa):
    """La puerta rechaza lo intocable aunque el llamador lo mande, y no escribe nada (Qillqa ya lo filtra: esta es la
    segunda línea). El motivo dice qué fue y adónde ir."""
    for campo, valor in (("estado", "archivada"), ("registro_numero", 7), ("responsable_id", 9),
                         ("responde_a_documento_id", 41), ("fecha_recepcion", "2026-01-01")):
        with pytest.raises(ValueError) as e:
            _corre(contrato.actualizar_por_pegado(5, {"asunto": "Otro", campo: valor}, 4))
        assert campo in str(e.value) and "Mesa de Partes" in str(e.value)
    assert mesa.llamadas == []


def test_un_pegado_sin_ningun_dato_no_toca_el_recibido(mesa):
    with pytest.raises(ValueError, match="no cambia ningún dato"):
        _corre(contrato.actualizar_por_pegado(5, {}, 4))
    assert mesa.llamadas == []


def test_corrige_la_ficha_y_lo_anota_en_la_nota_y_en_la_bitacora(de_verdad, monkeypatch):
    from punku import eventos as punku_eventos

    bitacora = []
    monkeypatch.setattr(punku_eventos, "bitacora",
                        lambda _s, uid, accion, detalle="": bitacora.append((uid, accion, detalle)))
    e = de_verdad.entrada
    e.nota = "Llegó por mesa de partes."
    ficha = _corre(contrato.actualizar_por_pegado(5, {"asunto": "Pedido de información sobre el canal",
                                                      "remitente": "Ana Quispe"}, 4))
    assert e.asunto == "Pedido de información sobre el canal" and e.remitente == "Ana Quispe"
    # La historia no se pierde: la nota anterior sigue y debajo queda quién, cuándo y qué cambió.
    assert e.nota.startswith("Llegó por mesa de partes.\n2026-11-10 Persona Cuatro: ficha actualizada desde")
    assert "(2 dato(s): asunto, remitente)" in e.nota
    assert bitacora and bitacora[0][1] == "entradas" and "ficha actualizada" in bitacora[0][2]
    assert ficha["id"] == 5
