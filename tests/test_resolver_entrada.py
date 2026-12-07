"""tests/test_resolver_entrada.py — la referencia «recibidos:entrada:<id>» tiene resolutor (2026-11-12, auditoría de
integraciones de Qillqa, pendiente 9). Sin base; datos inventados."""


def test_el_recibido_se_resuelve_por_su_referencia(monkeypatch):
    import asyncio

    from punku import contrato, manifiesto

    async def fichas(ids):
        return {5: {"id": 5, "documento": "OF-12", "asunto": "Pedido de información", "estado": "por_atender"}} if 5 in set(ids) else {}

    monkeypatch.setattr(contrato, "fichas", fichas)
    assert asyncio.run(contrato.resolver_entrada("5")) == {"titulo": "Recibido: OF-12 — Pedido de información", "estado": "por_atender"}
    assert asyncio.run(contrato.resolver_entrada("6")) is None and asyncio.run(contrato.resolver_entrada("x")) is None
    assert manifiesto.MANIFIESTO.resolutores["entrada"] is contrato.resolver_entrada
    assert contrato.titulo_de_recibido({"id": 9}) == "Recibido: Recibido 9"
