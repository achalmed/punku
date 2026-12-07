"""Los recibidos de un documento propio por «recibidos.v1» (2026-11-12, Edison: «las respuestas ingresan por nuestra mesa
de partes… integrémoslo»): la sección «Documentos recibidos y relacionados» de Gestión documental lee, vincula y registra
lo recibido solo por el contrato, con el mismo servicio que la ficha. Pruebas puras: la sesión, las cuentas y los
servicios son de mentira."""
import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace as N

import pytest

from punku import api_entradas, contrato, puertos
from punku import entradas as svc

CUENTAS = {4: {"id": 4, "nombre_completo": "Persona Cuatro", "activo": True, "rol": "asesor"},
           6: {"id": 6, "nombre_completo": "Persona Seis", "activo": True, "rol": "invitado"}}
DOCS = {12: {"id": 12, "numero": "OF-012-2026", "estado": "ENVIADO", "asunto": "Pedido"},
        13: {"id": 13, "numero": "OF-013-2026", "estado": "BORRADOR", "asunto": "Otro"}}


def _entrada(**k):
    base = dict(id=5, asunto="Respuesta de prueba", documento="Oficio N° 001-2026-ENTIDAD", nombre_original="oficio.pdf",
                std_numero="", clase="oficio", via="std", remitente="Entidad de prueba", remitente_cargo="",
                remitente_persona_id=None, remitente_institucion_id=None, fecha_documento="2026-11-01",
                fecha_recepcion="2026-11-02", resumen="", atencion="conocimiento", estado="nueva", requiere_atencion=False,
                responsable_id=None, plazo="", respuesta_documento_id=None, responde_a_documento_id=None,
                responde_a_propuesto=None, responde_a_motivo="", responde_a_destinatario="", pedido="", departamento="",
                provincia="", distrito="", categoria="", ficha_extra={}, origen_campos={}, registro_anio=2026,
                registro_numero=39, tipo_documental="", referencia="", nota="", creado_por=None, archivo="recibidos/x.pdf",
                original="")
    return N(**{**base, **k})


@pytest.fixture
def mesa(monkeypatch):
    m = N(entrada=_entrada(), llamadas=[], commits=0, vinculos=[])

    class Sesion:
        async def get(self, _modelo, _id):
            return m.entrada

        async def commit(self):
            m.commits += 1

        async def execute(self, _q):
            return N(scalar=lambda: "MPV-2026-00003")

    @asynccontextmanager
    async def sesion():
        yield Sesion()

    async def cuenta(uid):
        return CUENTAS.get(uid)

    async def breves(ids):
        return {i: DOCS[i] for i in ids if i in DOCS}

    async def despues_de_vincular(e, antes, uid):
        m.llamadas.append(("despues_de_vincular", antes, e.responde_a_documento_id, uid))

    async def vincular(_sesion, e, doc, uid, contexto):
        m.llamadas.append(("vincular", doc["id"], uid, contexto))
        e.respuesta_documento_id = doc["id"]
        return True

    async def registrar_relaciones(lista):
        m.llamadas.append(("relaciones", [(r["origen"], r["destino"], r["tipo"]) for r in lista]))

    async def quitar_relacion(origen, destino, tipo, contexto=None, fuente=None):
        m.llamadas.append(("quitar", origen, destino, tipo))

    async def vinculos(_sesion, _e):
        return m.vinculos

    monkeypatch.setattr(contrato, "SesionPunku", sesion)
    monkeypatch.setattr(puertos, "identidad", N(cuenta=cuenta))
    monkeypatch.setattr(puertos, "breves", breves)
    monkeypatch.setattr(puertos, "registrar_relaciones", registrar_relaciones)
    monkeypatch.setattr(puertos, "quitar_relacion", quitar_relacion)
    monkeypatch.setattr(api_entradas, "despues_de_vincular", despues_de_vincular)
    monkeypatch.setattr(api_entradas, "_vinculos", vinculos)
    monkeypatch.setattr(svc, "vincular", vincular)
    return m


def _corre(co):
    return asyncio.run(co)


def test_el_vinculo_se_lee_desde_el_documento():
    assert contrato.vinculo_con(_entrada(responde_a_documento_id=12), 12) == "respondido"
    assert contrato.vinculo_con(_entrada(respuesta_documento_id=12), 12) == "responde"
    assert contrato.vinculo_con(_entrada(ficha_extra={"roles_vinculo": {"12": "traslado"}}), 12) == "responde"
    assert contrato.vinculo_con(_entrada(responde_a_propuesto=12), 12) == "propuesto"
    assert contrato.vinculo_con(_entrada(responde_a_documento_id=13), 12) == ""


def test_la_ficha_lleva_su_registro_su_visor_y_su_enlace():
    f = contrato._ficha_de_documento(_entrada(responde_a_documento_id=12), 12)
    assert f["registro"] == "REC-2026-00039" and f["vinculo"] == "respondido"
    assert f["pdf"] == "/api/entradas/5/pdf" and f["enlace"] == "/recibidos?ver=5"
    assert contrato._ficha_de_documento(_entrada(archivo="", registro_numero=None), 12)["pdf"] == ""


def test_respondido_usa_el_mismo_camino_que_la_ficha(mesa):
    f = _corre(contrato.vincular_documento(5, 12, "respondido", 4))
    e = mesa.entrada
    assert e.responde_a_documento_id == 12 and e.origen_campos["responde_a"] == "persona" and mesa.commits == 1
    assert mesa.llamadas == [("despues_de_vincular", None, 12, 4)] and f["vinculo"] == "respondido"


def test_un_recibido_que_responde_a_otro_documento_no_se_cambia_desde_aqui(mesa):
    mesa.entrada.responde_a_documento_id = 13
    with pytest.raises(ValueError, match="ya responde a OF-013-2026"):
        _corre(contrato.vincular_documento(5, 12, "respondido", 4))
    assert mesa.entrada.responde_a_documento_id == 13 and mesa.commits == 0 and mesa.llamadas == []


def test_responde_vincula_el_oficio_y_registra_la_relacion(mesa):
    f = _corre(contrato.vincular_documento(5, 12, "responde", 4))
    assert mesa.llamadas == [("vincular", 12, 4, "manual"), ("relaciones", [("doc:12", "entrada:5", "responde")])]
    assert f["vinculo"] == "responde"


def test_nadie_sin_cuenta_ni_un_documento_que_no_existe(mesa):
    with pytest.raises(ValueError, match="invitado"):
        _corre(contrato.vincular_documento(5, 12, "respondido", 6))
    with pytest.raises(ValueError, match="no existe"):
        _corre(contrato.vincular_documento(5, 99, "respondido", 4))
    with pytest.raises(ValueError, match="El vínculo es"):
        _corre(contrato.vincular_documento(5, 12, "otro", 4))
    with pytest.raises(ValueError, match="El vínculo es"):
        _corre(contrato.registrar_para_documento([], 12, "relacionado", 4))
    assert mesa.llamadas == [] and mesa.commits == 0


def test_desvincular_quita_la_respuesta_y_avisa_al_seguimiento(mesa):
    mesa.entrada.responde_a_documento_id = 12
    r = _corre(contrato.desvincular_documento(5, 12, 4))
    assert r["ok"] and mesa.entrada.responde_a_documento_id is None
    assert mesa.llamadas == [("despues_de_vincular", 12, None, 4)]


def test_desvincular_el_oficio_que_lo_atiende_lo_reabre(mesa):
    e = mesa.entrada
    e.respuesta_documento_id, e.estado = 12, "respondida"
    mesa.vinculos = [{"id": 12, "estado": "ENVIADO"}]
    _corre(contrato.desvincular_documento(5, 12, 4))
    assert e.respuesta_documento_id is None and e.estado == "en_atencion"
    assert mesa.llamadas == [("quitar", "doc:12", "entrada:5", "responde")]


def test_la_superficie():
    ofrecidas = dir(contrato.RECIBIDOS_V1)
    for nombre in ("de_documento", "buscar_para_vincular", "vincular_documento", "desvincular_documento",
                   "registrar_para_documento", "por_huellas", "registrar_archivo"):
        assert nombre in ofrecidas and asyncio.iscoroutinefunction(getattr(contrato.RECIBIDOS_V1, nombre))
    assert not any("elimin" in n or "borr" in n for n in ofrecidas)


@pytest.fixture
def entrada_por_contrato(mesa, monkeypatch, tmp_path):
    """La puerta de entrada de mentira: lo que `_registrar` recibió (`mesa.items`) y los anexos que se sumaron."""
    from punku import archivo as arch
    from punku import formatos

    mesa.items, mesa.anexos, mesa.analisis = [], [], {"duplicado": None}

    def preparar(ruta, nombre, _tmp):
        return N(pdf=ruta, original=None, formato="pdf", texto="", familia="pdf")

    async def contexto(_sesion):
        return None, [], [], "2026-11-12"

    async def huellas(_sesion):
        return []

    async def analizar(_sesion, nombre, *_a, **_k):
        return {"token": "abc", "nombre": nombre, "ficha": {"asunto": "Leído por la ficha", "documento": ""},
                "identificadores": [], **mesa.analisis}

    async def registrar(_sesion, item, usuario, _existentes):
        mesa.items.append(item)
        e = mesa.entrada
        e.responde_a_documento_id = item.responde_a_documento_id
        e.asunto = item.asunto
        return e, None

    async def sumar(_sesion, _e, partes, _uid):
        mesa.anexos.extend(p.nombre for p in partes)
        return len(partes)

    async def despues(_e, _uid):
        mesa.llamadas.append(("despues_de_registrar",))

    monkeypatch.setattr(formatos, "preparar", preparar)
    monkeypatch.setattr(api_entradas, "_contexto", contexto)
    monkeypatch.setattr(api_entradas, "_huellas", huellas)
    monkeypatch.setattr(api_entradas, "_analizar_uno", analizar)
    monkeypatch.setattr(api_entradas, "_registrar", registrar)
    monkeypatch.setattr(api_entradas, "_sumar_anexos", sumar)
    monkeypatch.setattr(api_entradas, "despues_de_registrar", despues)
    monkeypatch.setattr(arch, "ocr_despues", lambda _eid: None)
    for nombre in ("oficio.pdf", "anexos.pdf"):
        (tmp_path / nombre).write_bytes(b"%PDF-1.4 prueba")
    return [(tmp_path / "oficio.pdf", "oficio.pdf"), (tmp_path / "anexos.pdf", "anexos.pdf")]


def test_la_respuesta_entra_por_la_mesa_ya_vinculada_y_con_sus_anexos(mesa, entrada_por_contrato):
    r = _corre(contrato.registrar_para_documento(entrada_por_contrato, 12, "respondido", 4,
                                                 {"documento": "Oficio N° 77-2026-ENTIDAD", "asunto": ""}))
    item = mesa.items[0]
    assert item.responde_a_documento_id == 12 and item.origen_campos["responde_a"] == "persona"
    assert item.documento == "Oficio N° 77-2026-ENTIDAD" and item.asunto == "Leído por la ficha"   # lo vacío no pisa
    assert item.origen_campos["documento"] == "persona"
    assert mesa.anexos == ["anexos.pdf"] and r["id"] == 5 and "REC-2026-00039" in r["texto"]
    assert r["ficha"]["vinculo"] == "respondido" and r["duplicado"] is None


def test_el_documento_al_que_responde_nace_atendido_por_el_oficio(mesa, entrada_por_contrato):
    r = _corre(contrato.registrar_para_documento(entrada_por_contrato[:1], 12, "responde", 4))
    assert mesa.items[0].responde_a_documento_id is None
    assert ("vincular", 12, 4, "manual") in mesa.llamadas
    assert ("relaciones", [("doc:12", "entrada:5", "responde")]) in mesa.llamadas and r["ficha"]["vinculo"] == "responde"


def test_un_archivo_ya_registrado_no_se_crea_otra_vez(mesa, entrada_por_contrato):
    mesa.analisis = {"duplicado": {"id": 5, "motivo": "mismo archivo (huella idéntica)"}}
    r = _corre(contrato.registrar_para_documento(entrada_por_contrato, 12, "respondido", 4))
    assert r["id"] is None and mesa.items == [] and mesa.anexos == [] and mesa.commits == 0
    assert r["duplicado"]["id"] == 5 and r["duplicado"]["ficha"]["registro"] == "REC-2026-00039"


def test_lo_de_la_mesa_virtual_se_nombra_por_su_expediente(mesa):
    mesa.entrada.via, mesa.entrada.registro_numero = "mesa_virtual", None
    f = _corre(contrato.vincular_documento(5, 12, "respondido", 4))
    assert f["registro"] == "MPV-2026-00003"
