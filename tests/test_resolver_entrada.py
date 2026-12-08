"""tests/test_resolver_entrada.py — la referencia «recibidos:entrada:<id>» tiene resolutor (2026-11-12, auditoría de
integraciones de Qillqa, pendiente 9), y también lo que se fue a la papelera (2026-12-07). Sin base; datos inventados."""


def test_el_recibido_se_resuelve_por_su_referencia(monkeypatch):
    import asyncio

    from punku import contrato, manifiesto

    async def fichas(ids):
        return {5: {"id": 5, "documento": "OF-12", "asunto": "Pedido de información", "estado": "por_atender"}} if 5 in set(ids) else {}

    async def sin_papelera(_id):
        return None

    monkeypatch.setattr(contrato, "fichas", fichas)
    monkeypatch.setattr(contrato, "_de_la_papelera", sin_papelera)
    assert asyncio.run(contrato.resolver_entrada("5")) == {"titulo": "Recibido: OF-12 — Pedido de información", "estado": "por_atender"}
    assert asyncio.run(contrato.resolver_entrada("6")) is None and asyncio.run(contrato.resolver_entrada("x")) is None
    assert manifiesto.MANIFIESTO.resolutores["entrada"] is contrato.resolver_entrada
    assert contrato.titulo_de_recibido({"id": 9}) == "Recibido: Recibido 9"


def test_lo_eliminado_sigue_diciendo_qué_era(monkeypatch):
    """Un evento o una tarea vinculados a un recibido que se fue a la papelera dibujaban «entrada:268» en crudo —el
    identificador interno— porque aquí se devolvía None (2026-12-07, visto en la Agenda). La papelera sabe qué era, y
    de la papelera se vuelve: mientras pueda restaurarse, quien lo cita merece leer qué es."""
    import asyncio

    from punku import contrato

    async def nada(_ids):
        return {}

    async def en_papelera(entrada_id):
        return {"titulo": "Recibido: REC-2026-00265 — Citación a la Séptima Sesión (en la papelera)", "estado": "papelera"}

    monkeypatch.setattr(contrato, "fichas", nada)
    monkeypatch.setattr(contrato, "_de_la_papelera", en_papelera)
    assert asyncio.run(contrato.resolver_entrada("268")) == {
        "titulo": "Recibido: REC-2026-00265 — Citación a la Séptima Sesión (en la papelera)", "estado": "papelera"}


def test_la_ficha_de_la_papelera_prefiere_el_número_del_documento():
    """Lo que la persona leyó cuando el recibido estaba vivo; la etiqueta de registro («REC-2026-00265») solo si aquel
    no se guardó, porque es como la Mesa de Partes lo nombra y como una persona lo busca. Pura."""
    from types import SimpleNamespace

    from punku.contrato import _ficha_de_papelera, titulo_de_recibido

    def fila(**kw):
        return SimpleNamespace(**{"entrada_id": 268, "etiqueta": "REC-2026-00265", "asunto": "Citación",
                                  "remitente": "Congreso", "datos": {}, **kw})

    assert _ficha_de_papelera(fila(datos={"documento": "Oficio N° 31-2026"}))["documento"] == "Oficio N° 31-2026"
    assert _ficha_de_papelera(fila(datos=None))["documento"] == "REC-2026-00265"
    assert _ficha_de_papelera(fila())["estado"] == "papelera"
    # Y el nombre que se lee sale del MISMO formador que el de un recibido vivo: no hay dos maneras de nombrarlo.
    assert titulo_de_recibido(_ficha_de_papelera(fila(datos=None))) == "Recibido: REC-2026-00265 — Citación"
    assert _ficha_de_papelera(fila(etiqueta="", asunto="", datos=None))["documento"] == ""


def test_la_ficha_trae_su_propio_título_y_la_papelera_lo_dice():
    """Quien nombra un vínculo no tiene por qué saber la regla: la trae la ficha. Antes del 2026-12-07 Qillqa la tenía
    escrita a mano y el sufijo de la papelera nació duplicado en los dos lados. Pura."""
    from punku.contrato import _con_titulo

    viva = {"id": 7, "documento": "OF-12", "nombre_original": "", "asunto": "Pedido de información", "estado": "nueva"}
    assert _con_titulo(viva)["titulo"] == "Recibido: OF-12 — Pedido de información"
    assert _con_titulo(viva)["estado"] == "nueva"   # no toca nada más de la ficha

    muerta = {**viva, "id": 268, "documento": "REC-2026-00265", "asunto": "Citación", "estado": "papelera"}
    assert _con_titulo(muerta)["titulo"] == "Recibido: REC-2026-00265 — Citación (en la papelera)"

    sin_nada = {"id": 9, "documento": "", "nombre_original": "", "asunto": "", "estado": "nueva"}
    assert _con_titulo(sin_nada)["titulo"] == "Recibido: Recibido 9"
