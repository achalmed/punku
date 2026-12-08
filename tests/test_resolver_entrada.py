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

    # Los campos del recibido cuelgan de `datos["entrada"]`, no de la raíz: ahí están también anexos, archivos y
    # versiones. Leerlo mal no se notaba, porque el respaldo a la etiqueta devolvía igual un nombre (2026-12-07).
    assert _ficha_de_papelera(fila(datos={"entrada": {"documento": "Oficio N° 31-2026"}, "archivos": {}}))["documento"] \
        == "Oficio N° 31-2026"
    assert _ficha_de_papelera(fila(datos={"documento": "Oficio N° 31-2026"}))["documento"] == "REC-2026-00265"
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
    assert _con_titulo({**muerta, "estado": "eliminada"})["titulo"] == "Recibido: REC-2026-00265 — Citación (eliminado)"

    sin_nada = {"id": 9, "documento": "", "nombre_original": "", "asunto": "", "estado": "nueva"}
    assert _con_titulo(sin_nada)["titulo"] == "Recibido: Recibido 9"


def test_lo_descartado_conserva_su_nombre_y_nada_más():
    """`descartar` borraba la fila entera y con ella lo único que podía decir qué era ese recibido: los eventos y las
    tareas que lo citan le sobreviven (2026-12-07). Ahora se va todo menos el nombre, y lo que queda no se lista ni se
    restaura. Sin base: se comprueba sobre la fila."""
    import asyncio
    from types import SimpleNamespace

    from punku import papelera
    from punku.contrato import _con_titulo, _ficha_de_papelera

    class SesionFalsa:
        borradas: list = []

        async def delete(self, f):
            self.borradas.append(f)

    f = SimpleNamespace(entrada_id=268, etiqueta="REC-2026-00265", asunto="Citación a la Séptima Sesión",
                        remitente="Comisión de Justicia", carpeta="", eliminado_en=None,
                        datos={"entrada": {"documento": "SO-007-CITACION", "sha256": "abc", "resumen": "…largo…"},
                               "archivos": {"a": "b"}, "anexos": [1, 2], "versiones": [3]})
    s = SesionFalsa()
    asyncio.run(papelera.descartar(s, f))

    assert s.borradas == []                       # la fila se queda: es lo único que sabe quién era
    assert papelera.solo_el_nombre(f) is True
    assert f.datos["entrada"] == {"documento": "SO-007-CITACION", "nombre_original": ""}
    assert "archivos" not in f.datos and "anexos" not in f.datos and "versiones" not in f.datos
    assert "sha256" not in f.datos["entrada"] and "resumen" not in f.datos["entrada"]
    assert f.remitente == ""                      # el nombre del recibido, no el de quien lo firma

    # Y sigue diciendo qué era, con el mismo nombre que tenía vivo.
    # Y dice «eliminado», no «en la papelera»: de la papelera se vuelve, y de esto no.
    assert _ficha_de_papelera(f)["estado"] == "eliminada"
    assert _con_titulo(_ficha_de_papelera(f))["titulo"] == "Recibido: SO-007-CITACION — Citación a la Séptima Sesión (eliminado)"

    # Descartarlo otra vez no vuelve a tocarlo ni lo borra.
    asyncio.run(papelera.descartar(s, f))
    assert s.borradas == [] and f.datos["entrada"]["documento"] == "SO-007-CITACION"
