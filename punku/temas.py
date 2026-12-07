"""EL TEMA DEL CHAT, GUARDADO Y PUESTO AL DÍA (2026-11-11, contrato común de los temas de lo recibido; la regla, pura, en
punku/remitente.py).

- `asentar(e)`: al registrar, al confirmar el impreso y al reclasificar: completa el remitente que falta (tipo y sede, por
  reglas y el directorio), decide el tema, deja su motivo (`ficha_extra.tema_motivo`), marca «por revisar» lo que no se
  pudo decidir con seguridad y recuerda el tema en que está su aviso (`ficha_extra.tema_aviso`). → (antes, ahora, Tema).
- `confirmar_impreso(sesion, e, impreso, usuario_id)`: lo que confirma una persona (la web y el bot); si el tema cambia, el
  aviso se mueve por el camino de siempre: `puertos.propagar("entrada:N")` tras el commit (los mensajes del chat sobre la
  entidad, al día; Qillqa lo lleva al tema que dice `recibidos.v1`).
- `reclasificar(sesion, aplicar, usuario_id)`: lo ya registrado con la regla nueva; simula por omisión.
- `elegir(sesion, e, tema, usuario_id)`: el tema que elige una persona en la ficha (o vuelve a la regla); `del_selector(e)`,
  lo que la ficha muestra para elegirlo (2026-11-13).
"""
from __future__ import annotations

from punku import remitente as rem

# La regla del 2026-11-09 (la que eligió el tema de los avisos ya publicados): para saber dónde está el aviso de lo que se
# registró antes de que la Mesa de Partes lo recordara (`tema_aviso`). Solo la usa `tema_publicado`.
import re as _re

_DEL_CONGRESO_2026_11_09 = _re.compile(
    r"\b(congreso|oficial(ia)? mayor|mesa directiva|despacho congresal|grupo parlamentario|bancada|parlamentari\w*|"
    r"congresista|presidencia del congreso|senado|senador(a|es)?|camara de diputados|diputad[oa]s?)\b")


def _tema_2026_11_09(e, departamento_despacho: str) -> str:
    extra = dict(getattr(e, "ficha_extra", None) or {})
    if str(extra.get("tema_chat") or "") in rem.TEMAS_CHAT:
        return str(extra["tema_chat"])
    congreso = bool(_DEL_CONGRESO_2026_11_09.search(rem.normalizar(f"{e.remitente or ''} {e.remitente_cargo or ''}")))
    if e.pedido or e.categoria == "respuesta" or e.responde_a_documento_id:
        return "respuestas-pedidos" if e.pedido else "respuestas-congreso" if congreso else "respuestas-externas"
    if congreso:
        return "recibidos-congreso"
    if e.via in ("mano", "mesa_partes"):
        return "recibidos-fisico"
    if departamento_despacho and rem.normalizar(e.departamento or "") == rem.normalizar(departamento_despacho):
        return "recibidos-region"
    return "recibidos"


def tema_publicado(e, departamento_despacho: str) -> str:
    """El tema en que está hoy su aviso, hasta donde la Mesa de Partes sabe: el que recordó (`tema_aviso`) o, si es de
    antes, el que le dio la regla del 2026-11-09 (pura)."""
    guardado = str((getattr(e, "ficha_extra", None) or {}).get("tema_aviso") or "")
    return guardado if guardado in rem.TEMAS_CHAT else _tema_2026_11_09(e, departamento_despacho)


def _despacho() -> str:
    from punku.config import config

    return config.departamento_despacho


async def asentar(e, instituciones: dict | None = None, simular: bool = False) -> tuple[str, str, rem.Tema, dict]:
    """→ (tema donde está su aviso, tema que le toca, la decisión, lo deducido del remitente). Sin `simular`, lo escribe en
    el recibido (sin commit)."""
    antes = tema_publicado(e, _despacho())
    deducido = await rem.completar(e, instituciones, simular=simular)
    if simular and deducido:
        from types import SimpleNamespace

        vista = SimpleNamespace(**{k: getattr(e, k, None) for k in (
            "remitente", "remitente_cargo", "via", "departamento", "categoria", "pedido", "responde_a_documento_id", "texto",
            "documento")}, ficha_extra={**(e.ficha_extra or {}), **deducido})
        t = rem.decidir(vista, _despacho())
    else:
        t = rem.decidir(e, _despacho())
    if not simular:
        e.ficha_extra = {**(e.ficha_extra or {}), "tema_aviso": t.tema, "tema_motivo": t.motivo[:500]}
        if t.revision:
            e.requiere_revision = True
    return antes, t.tema, t, deducido


async def confirmar_impreso(sesion, e, impreso: bool, usuario_id: int | None) -> dict:
    """Guarda lo que confirmó una persona (¿llegó impreso?), recalcula el tema y deja constancia. Sin commit: quien llama
    lo da y, si `cambio`, llama a `puertos.propagar(f"entrada:{id}")` después (el aviso pasa al tema nuevo).
    → {recibido_impreso, tema_antes, tema_chat, motivo, cambio}."""
    from punku import eventos

    e.ficha_extra = {**(e.ficha_extra or {}), "recibido_impreso": bool(impreso), "recibido_impreso_por": usuario_id}
    antes, ahora, t, _ = await asentar(e)
    if antes != ahora:
        eventos.bitacora(sesion, usuario_id, "entradas",
                         f"Recibido {e.id}: {'llegó impreso' if impreso else 'no llegó impreso'}; tema {antes} → {ahora}")
    return {"recibido_impreso": bool(impreso), "tema_antes": antes, "tema_chat": ahora, "motivo": t.motivo, "cambio": antes != ahora}


_CAMPOS_REGLA = ("remitente", "remitente_cargo", "via", "departamento", "categoria", "pedido", "responde_a_documento_id",
                 "texto", "documento")


def de_la_regla(e) -> rem.Tema:
    """El tema que le daría la regla si nadie lo hubiera elegido a mano (puro; lo demás de la ficha, tal cual)."""
    from types import SimpleNamespace

    extra = {k: v for k, v in (getattr(e, "ficha_extra", None) or {}).items() if k != "tema_chat"}
    return rem.decidir(SimpleNamespace(**{k: getattr(e, k, None) for k in _CAMPOS_REGLA}, ficha_extra=extra), _despacho())


def del_selector(e) -> dict:
    """Lo que la ficha necesita para elegir el tema (puro): {tema_elegido, tema_nombre, tema_regla, tema_regla_nombre,
    temas_chat: [{clave, nombre}]}. `tema_elegido`: lo eligió una persona (manda sobre la regla)."""
    dep = _despacho()
    elegido = str((getattr(e, "ficha_extra", None) or {}).get("tema_chat") or "")
    regla = de_la_regla(e).tema
    actual = elegido if elegido in rem.TEMAS_CHAT else regla
    return {"tema_elegido": elegido in rem.TEMAS_CHAT, "tema_nombre": rem.nombre_tema(actual, dep),
            "tema_regla": regla, "tema_regla_nombre": rem.nombre_tema(regla, dep),
            "temas_chat": [{"clave": c, "nombre": rem.nombre_tema(c, dep)} for c in rem.TEMAS_CHAT]}


async def elegir(sesion, e, tema: str | None, usuario_id: int | None) -> dict:
    """Lo que elige una persona en la ficha (2026-11-13): un tema de lo recibido manda sobre la regla
    (`ficha_extra.tema_chat`); vacío o None lo devuelve a la regla. ValueError si la clave no es un tema de lo recibido.
    Sin commit, como `confirmar_impreso`: si `cambio`, quien llama propaga `entrada:N` tras el commit (el aviso pasa al
    tema nuevo). → {tema_antes, tema_chat, motivo, cambio, elegido}."""
    from punku import eventos

    tema = (tema or "").strip()
    if tema and tema not in rem.TEMAS_CHAT:
        raise ValueError(f"«{tema}» no es un tema de lo recibido.")
    # Dónde está hoy su aviso, ANTES de anotar la elección: en un recibido sin `tema_aviso`, la regla vieja lee
    # `tema_chat` y daría ya el tema nuevo (el aviso no se movería).
    antes = tema_publicado(e, _despacho())
    extra = dict(e.ficha_extra or {})
    previo = str(extra.get("tema_chat") or "")
    if tema:
        extra["tema_chat"] = tema
    else:
        extra.pop("tema_chat", None)
    e.ficha_extra = extra
    _antes, ahora, t, _ = await asentar(e)
    if previo != tema or antes != ahora:
        dep = _despacho()
        que = f"tema elegido a mano: {rem.nombre_tema(tema, dep)}" if tema else "el tema vuelve a la regla"
        eventos.bitacora(sesion, usuario_id, "entradas", f"Recibido {e.id}: {que}"
                         + (f" ({rem.nombre_tema(antes, dep)} → {rem.nombre_tema(ahora, dep)})" if antes != ahora else ""))
    return {"tema_antes": antes, "tema_chat": ahora, "motivo": t.motivo, "cambio": antes != ahora, "elegido": bool(tema)}


async def reclasificar(sesion, aplicar: bool = False, usuario_id: int | None = None) -> dict:
    """Lo registrado (sin lo unido a otro) con la regla nueva: {total, cambian, filas: [{id, codigo, remitente, tema_actual,
    tema_nuevo, tipo_remitente, tipo_origen, sede, motivo, requiere_revision, cambia}]}. Por omisión SIMULA (no escribe nada);
    con `aplicar`, escribe solo los que cambian de tema o de remitente deducido, deja constancia en la bitácora y → los ids
    cuyo aviso hay que mover (`mover`: quien llama, tras el commit, `puertos.propagar` de cada uno). Lo que una persona eligió
    a mano (`ficha_extra.tema_chat`) no se toca."""
    from sqlalchemy import select

    from punku import archivo as arch
    from punku import etiquetas as etq
    from punku import eventos
    from punku.modelos import Entrada

    insts = await rem.instituciones_del_directorio()
    entradas = (await sesion.execute(select(Entrada).where(Entrada.unida_a.is_(None)).order_by(Entrada.id))).scalars().all()
    filas, mover = [], []
    for e in entradas:
        antes, ahora, t, deducido = await asentar(e, insts, simular=True)
        extra = {**(e.ficha_extra or {}), **deducido}
        cambia = antes != ahora
        fila = {"id": e.id, "codigo": arch.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else f"n.º {e.id}",
                "remitente": e.remitente or "", "tema_actual": antes, "tema_nuevo": ahora,
                "tipo_remitente": rem.tipo_valido(extra.get("remitente_tipo")),
                "tipo_origen": str(extra.get("remitente_tipo_origen") or ""),
                "sede": rem.departamento_valido(extra.get("remitente_departamento")), "motivo": t.motivo,
                "requiere_revision": t.revision, "cambia": cambia}
        filas.append(fila)
        if aplicar and (cambia or deducido or (e.ficha_extra or {}).get("tema_aviso") != ahora
                        or (t.revision and not e.requiere_revision)):
            await asentar(e, insts)
            await etq.poner_tipo_remitente(sesion, e)
            if cambia:
                mover.append(e.id)
    if aplicar:
        eventos.bitacora(sesion, usuario_id, "entradas",
                         f"Temas de lo recibido reclasificados con la regla del 2026-11-11: {len(mover)} cambian de tema"
                         + (f" ({', '.join(str(i) for i in mover[:60])})" if mover else ""))
    return {"total": len(filas), "cambian": sum(1 for f in filas if f["cambia"]), "aplicado": aplicar, "filas": filas,
            "mover": mover}
