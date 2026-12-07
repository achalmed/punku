"""tests/test_consolidados.py — lo que la Mesa de Partes aporta al motor de consolidados (punku/consolidados.py): las fuentes
se declaran sin errores y con los campos de toda la tipología; la fila de una ficha lleva cada campo (o None) y su procedencia."""
from datetime import datetime, timezone
from types import SimpleNamespace

from tiqsi.consolidados import Fuente

from punku import consolidados as c
from punku import contrato


def test_las_fuentes_se_declaran_bien_y_viajan():
    fuentes = c.fuentes_declaradas()
    assert [f.clave for f in fuentes] == ["recibidos", "casos", "acciones_caso", "analisis", "enviados_seguimiento", "inversiones_territorio",
                                         "agenda_pedidos", "agenda_pronunciamientos"]
    for f in fuentes:
        assert f.errores() == [], f.errores()
        assert Fuente.desde_dict(f.como_dict()) == f
    casos = next(f for f in fuentes if f.clave == "casos")
    claves = {x.clave for x in casos.campos}
    # Los campos propios de cada tipo de caso, una vez cada uno, con su procedencia.
    assert {"datos_monto_inversion", "datos_monto_despacho", "datos_pim", "datos_titulo_ley", "datos_solicitado", "datos_problemas"} <= claves
    assert casos.campo("datos_pim").procedencia == "consulta del MEF" and casos.campo("datos_pim").tipo == "monto"
    assert casos.campo("datos_monto_despacho").procedencia == "la relación de la entidad"
    assert "Proyecto de inversión" in casos.campo("datos_problemas").etiqueta   # lo comparten dos tipos
    assert casos.enlaces["clave"] == "cui"


def test_la_fila_de_un_caso():
    caso = SimpleNamespace(id=12, tipo="proyecto_inversion", clave="2519492", titulo="I. E. San Martín de Porras", entidad="", institucion_id=None,
                           departamento="Ayacucho", provincia="La Mar", distrito="Tambo", estado="abierto", semaforo="", situacion="", situacion_fuente="",
                           datos={"pim": "S/ 796,838.00 (2017)", "monto_despacho": "S/ 31,335,705.20", "consulta_mef": "2026-11-07 · ACTIVO"},
                           resumen="", nota="", creado_en=datetime(2026, 11, 7, tzinfo=timezone.utc), actualizado_en=datetime(2026, 11, 8, tzinfo=timezone.utc))
    f = c.fila_de_caso(caso, 3, 1, 2, ["REC-2026-00012 · Oficio 1 · asunto"], ["OF-0123 · pedido"], ["REC-2026-00012 · UGEL"], ["Por verificar: x"])
    assert f["_id"] == 12 and f["_enlace"] == "/recibidos?vista=casos&caso=12"
    assert f["_procedencia"] == "ficha de caso 12 (Mesa de Partes); MEF: 2026-11-07"
    assert f["datos_pim"] == "S/ 796,838.00 (2017)" and f["datos_monto_despacho"] == "S/ 31,335,705.20"
    assert f["datos_monto_inversion"] is None and f["datos_titulo_ley"] is None     # faltantes, nunca inventados
    assert f["n_documentos"] == 3 and f["n_pendientes"] == 1 and f["n_analisis"] == 2 and f["oficios"] == ["OF-0123 · pedido"]
    assert f["tipo_etiqueta"] == "Proyecto de inversión" and f["distrito"] == "Tambo"


def test_el_contrato_las_ofrece():
    assert "fuentes" in dir(contrato.RECIBIDOS_V1) and "consolidado" in dir(contrato.RECIBIDOS_V1)


def test_el_panel_de_la_mesa_con_las_claves_de_la_fuente_recibidos():
    """Fase 4 del plan de los filtros (2026-11-10): las facetas de la lista de recibidos usan las claves de la fuente
    «recibidos» (así se abren tal cual en el Generador), en sus grupos, con el lugar en cascada y sin las que no sirven."""
    from tiqsi import facetas as fc

    from punku import consolidados as cons

    filas = [
        {"_id": 1, "estado_etiqueta": "Nueva", "abierta": True, "vencida": False, "entidad": "Gobierno Regional", "departamento": "Ayacucho",
         "provincia": "Huamanga", "distrito": "Ayacucho", "cui": ["2502788"], "fecha_recepcion": "2026-11-09", "campana": None},
        {"_id": 2, "estado_etiqueta": "Archivada", "abierta": False, "vencida": False, "entidad": "MEF", "departamento": "Lima",
         "provincia": "Lima", "distrito": "Lima", "cui": [], "fecha_recepcion": "2026-10-01", "campana": None},
        {"_id": 3, "estado_etiqueta": "Respondida", "abierta": False, "vencida": True, "entidad": "MEF", "departamento": "Ayacucho",
         "provincia": "Lucanas", "distrito": "Puquio", "cui": ["2325712"], "fecha_recepcion": "2026-11-01", "campana": None},
    ]
    facetas = cons.facetas_de_la_mesa(filas, cons.SELECCION_INICIAL_MESA)
    por = {f["clave"]: f for f in facetas}
    assert [f["clave"] for f in facetas][:2] == ["cui", "estado_etiqueta"] and "campana" not in por
    assert (por["abierta"]["etiqueta"], por["provincia"]["padre"], por["distrito"]["grupo"]) == ("Por atender", "departamento", "Lugar")
    assert por["estado_etiqueta"]["orden"][0] == "Nueva" and por["fecha_recepcion"]["tipo"] == "fecha"
    # Lo inicial deja fuera lo archivado; la entidad cuenta con lo demás elegido.
    assert [r["_id"] for r in fc.filtrar(filas, facetas, cons.SELECCION_INICIAL_MESA)] == [1, 3]
    assert fc.opciones(filas, facetas, cons.SELECCION_INICIAL_MESA, por["entidad"]) == [{"valor": "Gobierno Regional", "cuenta": 1}, {"valor": "MEF", "cuenta": 1}]
