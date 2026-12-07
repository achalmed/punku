"""La consulta del contrato «recibidos.v1» para el bot (2026-11-10): los filtros, el listado, la exportación, la ficha
completa, los casos y las acciones pendientes. Pruebas puras: la sesión y los servicios de la web son de mentira."""
import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace as N

import pytest

from punku import api_analitica as analitica
from punku import api_casos, contrato, exportar, puertos
from punku import entradas as svc
from punku import tipologia
from punku.api_analitica import Filtros


def _fila(**k) -> dict:
    base = {"id": 1, "registro": "REC-2026-00001", "fecha_recepcion": "2026-11-02", "fecha_documento": "2026-11-01", "mes": "2026-11",
            "documento": "Oficio N° 001-2026-ENTIDAD", "asunto": "Pedido de prueba", "resumen": "", "entidad": "Entidad de prueba",
            "remitente_cargo": "", "tipo_documental": "presupuestal", "categoria": "", "clase": "", "via": "std", "estado": "nueva",
            "pedido": "", "atencion": "responder", "campana": "", "departamento": "Región Uno", "provincia": "Provincia Uno",
            "distrito": "Distrito Uno", "responsable": "", "plazo": "", "vencida": False, "abierta": True, "std_numero": "",
            "responsable_id": None, "por_vencer": False, "tema_chat": "recibidos", "cui": [], "pl": [], "codigos": [], "con_cui": False,
            "caso_tipo": "", "casos": [], "acciones_pendientes": 0, "dias_atencion": None, "dias_abierta": 3}
    return {**base, **k}


def _con_filas(monkeypatch, filas: list[dict]) -> list:
    """El contrato lee `filas` en vez de la base; devuelve dónde quedan los filtros con que las pidió."""
    pedidos: list = []

    async def filas_de(_sesion, f):
        pedidos.append(f)
        return [dict(x) for x in filas]

    @asynccontextmanager
    async def sesion():
        yield N()

    monkeypatch.setattr(analitica, "_filas", filas_de)
    monkeypatch.setattr(contrato, "SesionPunku", sesion)
    return pedidos


# --- los filtros (puras) -------------------------------------------------------------------------------------------

def test_filtros_de_un_diccionario():
    f = Filtros.de({"estado": "abiertas", "responsable": 7, "por_vencer": 1, "atencion": "responder", "desde": "2026-01-01",
                    "hasta": "2026-12-31", "caso_id": "12", "entidad": "  Municipalidad  "})
    assert (f.estado, f.responsable, f.por_vencer, f.atencion, f.caso_id, f.entidad) == ("abiertas", "7", True, "responder", 12, "Municipalidad")
    assert f.vencidas is False and f.q == "" and f.via == ""
    assert Filtros.de(None).descripcion() == {}


@pytest.mark.parametrize("valores, dice", [
    ({"color": "rojo"}, "El filtro «color» no existe"),
    ({"estado": "perdida"}, "Estado no válido: «perdida»"),
    ({"via": "paloma"}, "Vía de ingreso no válido: «paloma»"),
    ({"atencion": "ignorar"}, "Tipo de atención no válido: «ignorar»"),
    ({"desde": "ayer"}, "Desde: «ayer» no es una fecha"),
    ({"hasta": "2026-02-30"}, "Hasta: «2026-02-30» no es una fecha"),
    ({"desde": "2026-05-01", "hasta": "2026-04-01"}, "El rango de fechas está al revés"),
    ({"responsable": "Rosa"}, "El responsable se indica con el número de su cuenta o con «sin»"),
    ({"caso_id": "doce"}, "El caso se indica con su número"),
])
def test_filtros_que_no_existen_se_rechazan_con_su_texto(valores, dice):
    with pytest.raises(ValueError, match=dice):
        Filtros.de(valores)


def test_los_filtros_como_los_dice_el_bot():
    f, tema, lugar, _tipo = contrato._filtros_de({"materia": "presupuesto", "texto": "puente", "vencidos": True, "canal": "mano",
                                           "sin_responsable": True, "tema_chat": "recibidos-region", "lugar": "  Distrito  Úno "})
    assert (f.tipo_documental, f.q, f.vencidas, f.via, f.responsable) == ("presupuestal", "puente", True, "mano", "sin")
    assert (tema, lugar) == ("recibidos-region", "distrito uno")
    assert contrato._filtros_de(None)[0].descripcion() == {}
    assert contrato._filtros_de({"materia": "otro"})[0].tipo_documental == "otro"   # una clave de la tipología pasa tal cual


@pytest.mark.parametrize("dicho, valor, vale", [
    (dicho, valor, vale) for dicho in ("vencidos", "vencidas", "por_vencer", "pendientes", "sin_responsable")
    for valor, vale in (("no", False), ("No", False), ("false", False), ("0", False), (0, False), ("", False), (None, False),
                        (False, False), ("sí", True), ("Si", True), ("true", True), ("1", True), (1, True), (True, True))
])
def test_los_filtros_de_si_o_no_entienden_el_no(dicho, valor, vale):
    """«no», «false» y «0» nunca valen por sí (lo que hacía `bool(valor)`)."""
    f = contrato._filtros_de({dicho: valor})[0]
    if dicho == "sin_responsable":
        assert f.responsable == ("sin" if vale else "")
    else:
        assert getattr(f, {"vencidos": "vencidas"}.get(dicho, dicho)) is vale


@pytest.mark.parametrize("dicho", ["vencidos", "vencidas", "por_vencer", "pendientes", "sin_responsable"])
def test_un_si_o_no_absurdo_se_rechaza_con_el_nombre_del_filtro(dicho):
    for absurdo in ("quizá", 2, "²", ["sí"]):
        with pytest.raises(ValueError, match=f"El filtro «{dicho}» va con sí o no"):
            contrato._filtros_de({dicho: absurdo})


def test_un_numero_con_cifras_raras_o_un_limite_malo_se_rechazan_en_espanol(monkeypatch):
    with pytest.raises(ValueError, match="El caso se indica con su número: «²»"):
        contrato._filtros_de({"caso_id": "²"})
    with pytest.raises(ValueError, match="El responsable se indica con el número de su cuenta"):
        contrato._filtros_de({"responsable": "²"})
    with pytest.raises(ValueError, match="El recibido se indica con su número: «²»"):
        contrato._numero("²", "El recibido")
    pedidos = _con_filas(monkeypatch, [_fila()])
    for malo in ("abc", None, 0, -1, "²", 2.5):
        with pytest.raises(ValueError, match="El límite se indica con su número"):
            asyncio.run(contrato.listar(limite=malo))
        with pytest.raises(ValueError, match="El límite se indica con su número"):
            asyncio.run(contrato.casos(limite=malo))
        with pytest.raises(ValueError, match="El límite se indica con su número"):
            asyncio.run(contrato.acciones_pendientes(limite=malo))
    assert asyncio.run(contrato.listar(limite="99999"))["total"] == 1
    for malo in ("puente", ["estado"], 3):
        with pytest.raises(ValueError, match="Los filtros de los recibidos van como pares nombre y valor"):
            asyncio.run(contrato.listar(malo))
        with pytest.raises(ValueError, match="Los filtros de los casos van como pares nombre y valor"):
            asyncio.run(contrato.casos(malo))
    assert len(pedidos) == 1   # solo leyó el listado con el límite bueno


def test_la_analitica_web_no_revienta_con_un_responsable_de_cifras_raras():
    """`_filas` con `responsable=²` (lo que puede llegar por la web) no filtra en vez de dar 500 en `int()`."""
    vistas: list[str] = []

    class Sesion:
        async def execute(self, q):
            vistas.append(str(q.compile(compile_kwargs={"literal_binds": True})))
            return N(scalars=lambda: N(all=lambda: []), all=lambda: [])

    f = Filtros.vacios()
    f.responsable = "²"
    assert asyncio.run(analitica._filas(Sesion(), f)) == [] and "entradas.responsable_id =" not in vistas[0]


@pytest.mark.parametrize("filtros, dice", [
    ({"tema_chat": "novedades"}, "El tema «novedades» no es de la Mesa de Partes"),
    ({"materia": "presupuesto", "tipo_documental": "denuncia"}, "«materia» y «tipo_documental» son el mismo filtro"),
    ({"sin_responsable": True, "responsable": 4}, "no van juntos"),
    ({"materia": "zzz"}, "La materia «zzz» no existe"),
    ({"canal": "paloma"}, "Vía de ingreso no válido"),
])
def test_los_filtros_del_bot_que_no_proceden(filtros, dice):
    with pytest.raises(ValueError, match=dice):
        contrato._filtros_de(filtros)


def test_resolver_la_materia_que_escribe_una_persona():
    assert tipologia.resolver_materia("presupuestal") == "presupuestal"
    assert tipologia.resolver_materia("  Presupuesto ") == "presupuestal"
    assert tipologia.resolver_materia("Fiscalización") == "fiscalizacion"
    assert tipologia.resolver_materia(tipologia.materias()["denuncia"]) == "denuncia"
    with pytest.raises(ValueError, match="puede ser más de una materia"):
        tipologia.resolver_materia("ley")
    with pytest.raises(ValueError, match="La materia «zzz» no existe. Opciones: "):
        tipologia.resolver_materia("zzz")
    with pytest.raises(ValueError, match="Diga la materia"):
        tipologia.resolver_materia("  ")


def test_numero_fecha_y_atencion():
    assert contrato._numero(" 12 ", "El recibido") == 12
    for malo in (0, -3, "doce", None, True, "1.5", ""):
        with pytest.raises(ValueError, match="El recibido se indica con su número"):
            contrato._numero(malo, "El recibido")
    assert contrato._fecha_de(" 2026-12-01 ", "El plazo") == "2026-12-01"
    for malo in ("mañana", "2026-13-01", "01/12/2026", "20261201", ""):
        with pytest.raises(ValueError, match="El plazo: .* no es una fecha; va como AAAA-MM-DD"):
            contrato._fecha_de(malo, "El plazo")
    assert contrato._atencion_de("Emitir opinión") == "emitir_opinion"
    assert contrato._atencion_de("emitir_opinion") == "emitir_opinion"
    assert contrato._atencion_de("PARA CONOCIMIENTO") == "conocimiento"
    with pytest.raises(ValueError, match="El tipo de atención «ignorar» no existe. Opciones: responder \\(Responder\\)"):
        contrato._atencion_de("ignorar")
    with pytest.raises(ValueError, match="Diga el tipo de atención"):
        contrato._atencion_de("")


# --- el listado y su exportación ---------------------------------------------------------------------------------------

def test_listar_filtra_por_tema_y_lugar_y_corta(monkeypatch):
    filas = [_fila(id=3, tema_chat="recibidos-region", distrito="San José"), _fila(id=2, tema_chat="recibidos"),
             _fila(id=1, tema_chat="recibidos-region", distrito="Otro Lugar")]
    pedidos = _con_filas(monkeypatch, filas)
    r = asyncio.run(contrato.listar({"tema_chat": "recibidos-region", "estado": "abiertas"}))
    assert r["total"] == 2 and [x["id"] for x in r["items"]] == [3, 1]
    assert pedidos[0].estado == "abiertas"
    assert r["items"][0]["estado_etiqueta"] == "Nueva" and r["items"][0]["atencion_etiqueta"] == "Responder"   # con sus etiquetas
    r = asyncio.run(contrato.listar({"lugar": "san jose"}))
    assert [x["id"] for x in r["items"]] == [3]
    r = asyncio.run(contrato.listar(limite=2))
    assert r["total"] == 3 and len(r["items"]) == 2


def test_listar_por_plazo_pone_arriba_el_mas_proximo(monkeypatch):
    _con_filas(monkeypatch, [_fila(id=4), _fila(id=3, plazo="2026-12-10"), _fila(id=2, plazo="2026-11-20"), _fila(id=1)])
    assert [x["id"] for x in asyncio.run(contrato.listar(orden="plazo"))["items"]] == [2, 3, 4, 1]
    assert [x["id"] for x in asyncio.run(contrato.listar())["items"]] == [4, 3, 2, 1]
    with pytest.raises(ValueError, match="El orden «azar» no existe"):
        asyncio.run(contrato.listar(orden="azar"))


def test_un_filtro_malo_no_llega_a_leer(monkeypatch):
    pedidos = _con_filas(monkeypatch, [_fila()])
    with pytest.raises(ValueError, match="El filtro «color» no existe"):
        asyncio.run(contrato.listar({"color": "rojo"}))
    assert pedidos == []


def test_exportar_a_filas_simples_y_a_csv(monkeypatch):
    _con_filas(monkeypatch, [_fila(id=2, cui=["2345678", "2345679"], casos=["CUI 2345678"], plazo="2026-11-20"), _fila(id=1)])
    r = asyncio.run(contrato.exportar_filas({"estado": "nueva"}))
    assert r["total"] == 2 and r["columnas"] == [titulo for _, titulo in analitica.COLUMNAS_REGISTROS]
    assert all(len(f) == len(r["columnas"]) for f in r["filas"])
    assert all(isinstance(v, (str, int, float)) for f in r["filas"] for v in f)   # nada de listas ni None
    claves = [c for c, _ in analitica.COLUMNAS_REGISTROS]
    assert r["filas"][0][claves.index("cui")] == "2345678; 2345679"
    assert r["filas"][0][claves.index("estado_etiqueta")] == "Nueva"
    c = asyncio.run(contrato.exportar_csv())
    assert c["total"] == 2 and c["nombre"].startswith("mesa-de-partes-") and c["nombre"].endswith(".csv")
    assert c["contenido"] == exportar.a_csv(analitica.COLUMNAS_REGISTROS, analitica._legibles([_fila(id=2, cui=["2345678", "2345679"], casos=["CUI 2345678"], plazo="2026-11-20"), _fila(id=1)]))
    assert "REC-2026-00001" in c["contenido"].decode("utf-8-sig")


def test_la_exportacion_no_lleva_formulas(monkeypatch):
    """Asunto y remitente los escribe un tercero (también por la mesa virtual pública): nada se abre como fórmula."""
    _con_filas(monkeypatch, [_fila(asunto='=HYPERLINK("http://x";"ver")', entidad="@SUM(1+1)", documento="+51 999", resumen="-2+3",
                                   acciones_pendientes=-1)])
    claves = [c for c, _ in analitica.COLUMNAS_REGISTROS]
    fila = asyncio.run(contrato.exportar_filas())["filas"][0]
    for clave in ("asunto", "entidad", "documento"):
        if clave in claves:
            assert str(fila[claves.index(clave)]).startswith("'")
    texto = asyncio.run(contrato.exportar_csv())["contenido"].decode("utf-8-sig")
    assert ";=" not in texto and ";@" not in texto and '"=' not in texto and "'=HYPERLINK" in texto
    assert exportar.celda_segura(-1) == -1 and exportar.celda_segura("Oficio") == "Oficio" and exportar.celda_segura("\t=1") == "'\t=1"


# --- la ficha completa, los casos y las acciones -------------------------------------------------------------------------

def _entrada(**k):
    base = dict(id=5, asunto="Pedido de prueba", documento="Oficio N° 001-2026-ENTIDAD", nombre_original="oficio.pdf", std_numero="",
                clase="", via="std", remitente="Entidad de prueba", remitente_cargo="", remitente_persona_id=None,
                remitente_institucion_id=None, fecha_documento="2026-11-01", fecha_recepcion="2026-11-02", resumen="", atencion="responder",
                estado="nueva", requiere_atencion=True, responsable_id=None, plazo="", respuesta_documento_id=None,
                responde_a_documento_id=None, pedido="", departamento="Región Uno", provincia="Provincia Uno", distrito="Distrito Uno",
                categoria="", ficha_extra={}, registro_anio=2026, registro_numero=5, tipo_documental="presupuestal", referencia="",
                nota="", creado_en=None, creado_por=3, ampliaciones=[], respondida_en=None, archivada_en=None, original="", archivo="")
    return N(**{**base, **k})


def _con_entrada(monkeypatch, entrada, casos=None, acciones=None) -> dict:
    """Una sesión de mentira que devuelve `entrada` (o nada) y los servicios de casos con lo que se les da."""
    visto: dict = {}

    class Sesion:
        async def get(self, _modelo, _id):
            visto["pedido"] = _id
            return entrada

        async def execute(self, _q):
            return N(scalars=lambda: N(all=lambda: []))

    @asynccontextmanager
    async def sesion():
        yield Sesion()

    async def casos_de(_sesion, eid):
        return {"casos": casos or [], "identificadores": [{"tipo": "cui", "valor": "2345678"}], "por_vincular": [], "por_crear": []}

    async def pendientes(_sesion, responsable_id=None, caso_ids=None, limite=200):
        visto["acciones"] = {"responsable_id": responsable_id, "caso_ids": caso_ids}
        return list(acciones or [])

    async def nombres_de(ids):
        return {i: f"Persona {i}" for i in ids if i}

    monkeypatch.setattr(contrato, "SesionPunku", sesion)
    monkeypatch.setattr(api_casos, "casos_de", casos_de)
    monkeypatch.setattr(api_casos, "acciones_pendientes", pendientes)
    monkeypatch.setattr(puertos, "nombres_de", nombres_de)
    monkeypatch.setattr(svc, "hoy_lima", lambda: "2026-11-10")
    return visto


def test_la_ficha_completa(monkeypatch):
    e = _entrada(responsable_id=8, plazo="2026-11-11", estado="en_atencion", nota="2026-11-03 Persona 8: se llamó a la entidad")
    visto = _con_entrada(monkeypatch, e, casos=[{"id": 21, "clave": "2345678", "titulo": "Proyecto de prueba"}],
                         acciones=[{"id": 9, "caso_id": 21, "descripcion": "Pedir el expediente"}])
    f = asyncio.run(contrato.ficha_completa("5"))
    assert visto["pedido"] == 5 and visto["acciones"]["caso_ids"] == [21]
    assert f["id"] == 5 and "texto" not in f
    assert f["registro"] == "REC-2026-00005" and f["etiqueta_estado"] == "En atención"
    assert f["tipo_documental"] == "presupuestal" and f["etiqueta_materia"] == tipologia.etiqueta_tipo("presupuestal")
    assert (f["departamento"], f["provincia"], f["distrito"]) == ("Región Uno", "Provincia Uno", "Distrito Uno")
    assert f["responsable_id"] == 8 and f["responsable"] == "Persona 8"
    assert f["vencida"] is False and f["por_vencer"] is True   # vence mañana
    assert f["nota"].endswith("se llamó a la entidad")
    assert f["historia"][0]["texto"].startswith("Registrado") and f["historia"][0]["usuario"] == "Persona 3"
    assert f["casos"][0]["clave"] == "2345678" and f["acciones"][0]["id"] == 9
    assert f["identificadores"] == [{"tipo": "cui", "valor": "2345678"}] and f["adjuntos"] == []


def test_la_ficha_completa_lleva_los_archivos_con_su_ruta(monkeypatch, tmp_path):
    pdf = tmp_path / "REC-2026-00005_OF-1.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    _con_entrada(monkeypatch, _entrada(archivo="2026/REC-2026-00005_OF-1.pdf"))
    monkeypatch.setattr(svc, "ruta_de", lambda rel: pdf if rel else None)
    f = asyncio.run(contrato.ficha_completa(5))
    assert f["adjuntos"] == [{"nombre": pdf.name, "ruta": str(pdf)}]
    assert f["responsable"] == "" and f["vencida"] is False and f["por_vencer"] is False


def test_lo_que_no_existe(monkeypatch):
    _con_entrada(monkeypatch, None)
    assert asyncio.run(contrato.ficha_completa(99)) is None
    assert asyncio.run(contrato.casos_de(99)) is None
    with pytest.raises(ValueError, match="El documento recibido no existe"):
        asyncio.run(contrato.acciones_pendientes(entrada_id=99))
    with pytest.raises(ValueError, match="El recibido se indica con su número"):
        asyncio.run(contrato.ficha_completa("doce"))


def test_las_acciones_pendientes_de_una_cuenta_o_de_un_recibido(monkeypatch):
    acciones = [{"id": i, "caso_id": 21, "descripcion": f"Acción {i}"} for i in (1, 2, 3)]
    visto = _con_entrada(monkeypatch, _entrada(), casos=[{"id": 21}, {"id": 22}], acciones=acciones)
    r = asyncio.run(contrato.acciones_pendientes(responsable_id=8, limite=2))
    assert r["total"] == 3 and len(r["items"]) == 2 and visto["acciones"] == {"responsable_id": 8, "caso_ids": None}
    asyncio.run(contrato.acciones_pendientes(entrada_id=5))
    assert visto["acciones"] == {"responsable_id": None, "caso_ids": [21, 22]}
    assert asyncio.run(contrato.casos_de(5))["identificadores"][0]["valor"] == "2345678"
    with pytest.raises(ValueError, match="El responsable se indica con su número"):
        asyncio.run(contrato.acciones_pendientes(responsable_id="Rosa"))


def test_el_cuadro_de_casos(monkeypatch):
    pedido: dict = {}

    async def filtrar(_sesion, tipo, estado, q, provincia, distrito, semaforo, pendientes, limite):
        pedido.update(tipo=tipo, estado=estado, q=q, provincia=provincia, distrito=distrito, semaforo=semaforo, pendientes=pendientes)
        return [{"id": i, "titulo": f"Caso {i}", "n_pendientes": 1} for i in (3, 2, 1)]

    @asynccontextmanager
    async def sesion():
        yield N()

    monkeypatch.setattr(contrato, "SesionPunku", sesion)
    monkeypatch.setattr(api_casos, "_filtrar", filtrar)
    r = asyncio.run(contrato.casos())
    assert r["total"] == 3 and pedido["estado"] == "abiertos" and pedido["pendientes"] is False
    r = asyncio.run(contrato.casos({"tipo": "proyecto_inversion", "texto": "puente", "semaforo": "rojo", "pendientes": True, "estado": "todos"}, limite=1))
    assert len(r["items"]) == 1 and pedido == {"tipo": "proyecto_inversion", "estado": "todos", "q": "puente", "provincia": "",
                                              "distrito": "", "semaforo": "rojo", "pendientes": True}
    for filtros, dice in (({"color": "rojo"}, "El filtro «color» no existe"), ({"tipo": "novela"}, "El tipo de caso «novela» no existe"),
                          ({"estado": "perdido"}, "El estado «perdido» no existe"), ({"semaforo": "azul"}, "El semáforo «azul» no existe")):
        with pytest.raises(ValueError, match=dice):
            asyncio.run(contrato.casos(filtros))


def test_el_vocabulario_y_la_superficie():
    v = asyncio.run(contrato.vocabulario())
    assert v["atenciones"]["emitir_opinion"] == "Emitir opinión" and v["estados"]["archivada"] == "Archivada"
    assert v["vias"]["mano"] == "En mano" and "presupuestal" in v["materias"] and "compromiso" in v["tipos_accion"]
    assert "recibidos-region" in v["temas_chat"] and v["ordenes"] == ["recientes", "plazo"]
    assert {"materia", "sin_responsable", "vencidos", "por_vencer", "entidad", "distrito", "lugar", "canal", "desde", "hasta",
            "atencion", "texto", "estado", "responsable", "tema_chat"} <= set(v["filtros"])
    ofrecidas = dir(contrato.RECIBIDOS_V1)
    for nombre in ("listar", "exportar_filas", "exportar_csv", "ficha_completa", "casos", "casos_de", "acciones_pendientes", "vocabulario",
                   "asignar_responsable", "clasificar_atencion", "cambiar_plazo", "cambiar_materia", "anotar", "archivar", "reabrir",
                   "registrar_accion"):
        assert nombre in ofrecidas and asyncio.iscoroutinefunction(getattr(contrato.RECIBIDOS_V1, nombre))
    assert not any("elimin" in n or "borr" in n for n in ofrecidas)   # eliminar un recibido no se ofrece


def test_los_filtros_nuevos_llegan_a_la_consulta(monkeypatch):
    """`atencion` y `responsable` filtran en la base: se mira el SQL que arma `_filas`, sin ejecutarlo."""
    vistas: list[str] = []

    class Sesion:
        async def execute(self, q):
            vistas.append(str(q.compile(compile_kwargs={"literal_binds": True})))
            return N(scalars=lambda: N(all=lambda: []), all=lambda: [])

    async def nombres_de(_ids):
        return {}

    monkeypatch.setattr(puertos, "nombres_de", nombres_de)
    assert asyncio.run(analitica._filas(Sesion(), Filtros.de({"responsable": "sin", "atencion": "responder", "estado": "abiertas"}))) == []
    assert "entradas.responsable_id IS NULL" in vistas[0] and "entradas.atencion = 'responder'" in vistas[0]
    vistas.clear()
    asyncio.run(analitica._filas(Sesion(), Filtros.de({"responsable": "7", "via": "mano", "desde": "2026-01-01"})))
    assert "entradas.responsable_id = 7" in vistas[0] and "entradas.via = 'mano'" in vistas[0]
    assert "entradas.fecha_recepcion >= '2026-01-01'" in vistas[0]


def test_las_fechas_de_los_filtros_quedan_en_aaaa_mm_dd():
    """«20261110» se acepta y se guarda «2026-11-10» (2026-11-12): comparado como texto con `fecha_recepcion`, el formato
    sin guiones dejaba fuera días del rango."""
    f = Filtros.de({"desde": "20261101", "hasta": "2026-11-10"})
    assert (f.desde, f.hasta) == ("2026-11-01", "2026-11-10")
    assert "2026-11-10" <= f.hasta and "2026-11-01" >= f.desde


def test_asunto_y_documento_buscan_solo_en_su_campo(monkeypatch):
    """`asunto` y `documento` (2026-11-12): cada palabra en ese campo, nunca en el remitente ni en el resumen; «%» y «_»
    no hacen de comodín."""
    vistas: list[str] = []

    class Sesion:
        async def execute(self, q):
            vistas.append(str(q.compile(compile_kwargs={"literal_binds": True})))
            return N(scalars=lambda: N(all=lambda: []), all=lambda: [])

    monkeypatch.setattr(puertos, "nombres_de", lambda _ids: asyncio.sleep(0, {}))
    asyncio.run(analitica._filas(Sesion(), Filtros.de({"asunto": "agua  potable", "documento": "oficio 12"})))
    sql_ = vistas[0].lower()
    for palabra in ("'%agua%'", "'%potable%'", "'%oficio%'", "'%12%'"):
        assert palabra in sql_
    assert "entradas.remitente" not in sql_.split("where", 1)[1] and "entradas.resumen" not in sql_.split("where", 1)[1]
    assert analitica.palabras_de("50% a_b") == ["50\\%", "a\\_b"]
    assert Filtros.de({"asunto": " x "}).asunto == "x"
