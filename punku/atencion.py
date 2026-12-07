"""¿REQUIERE ATENCIÓN un recibido? (2026-11-09, Edison: «muchos recibidos son respuestas a documentos nuestros: nos
contestan y con eso el asunto queda cerrado; solo deben contar como por atender cuando piden expresamente que hagamos
algo o que respondamos»).

«Por atender» = abierto (nueva o en atención) Y requiere atención. El criterio, en este orden:

1. Lo que fijó una persona («Requiere atención» sí o no en la ficha) manda.
2. Lo que NO HAY QUE HACER no la requiere, sea respuesta o no (2026-12-07, `nada_que_hacer`): lo marcado «para
   conocimiento», lo que el análisis dice que no pide nada y lo que pide agendar y YA está en la agenda. Son las mismas
   razones por las que su plazo vencido no se avisa.
3. Lo que no es respuesta a un documento nuestro requiere atención, como siempre.
   Salvo la invitación o citación a un EVENTO que ya pasó (2026-11-25, punku/plazos.py): no hay qué hacer.
4. Una RESPUESTA (vinculada a un documento propio, de categoría «respuesta» o con tipo de respuesta a un pedido) por
   omisión NO la requiere, salvo que pida algo al despacho: el análisis pegado anota `pedidos_al_despacho` o una acción
   requerida; una persona marcó qué hacer (agendar, opinar, interceder, responder); o, sin análisis, el texto pide algo en
   primera persona (una reunión, una opinión, información, una gestión, un plazo) quitadas las fórmulas de cortesía.
   Quien pide más plazo, deriva o atiende en parte no pide nada: se sigue en «Seguimiento de enviados».

La base guarda el resultado (`requiere_atencion`, `requiere_atencion_razon`; lo fijado a mano en
`requiere_atencion_fijada`) para que las cifras y el filtro sean una consulta: lo recalcula cada guardado
(`modelos.py`, eventos del mapeo) y, para lo ya registrado, `python -m punku.atencion` (simula; `--aplicar` escribe).
Lo puro (`pide_al_despacho`, `requiere_atencion`) lo prueba tests/test_atencion.py.
"""
from __future__ import annotations

import re
from typing import Any

from punku.entradas import normalizar

# Fórmulas de cortesía de una respuesta que parecen pedidos y no lo son.
_CORTESIA = re.compile(
    r"\b(sirvase encontrar|se sirva encontrar|sirvase hallar|(?:se )?sirva(?:n)? tener (?:presente|en cuenta|por (?:atendid|cumplid|absuelt|informad))\w*"
    r"|(?:solicito|solicitamos|pido) (?:a usted )?(?:tener|dar|considerar) por (?:atendid|cumplid|absuelt|informad)\w*"
    r"|agradecere su (?:atencion|gentil atencion)|agradeciendo (?:de antemano )?su (?:atencion|gentil atencion)"
    r"|para su conocimiento y fines(?: pertinentes)?|para conocimiento y fines)\b")
# El verbo de un pedido en primera persona y en presente.
_PIDE = re.compile(
    r"\b(solicito|solicitamos|solicitarle|requerimos|requiero|pedimos|le pido|exhortamos|exigimos|demandamos|rogamos"
    r"|agradecere|agradeceremos|sirvase|se sirva|tenga a bien|tengan a bien)\b")
# Qué pide, con la frase breve que lo dice.
_OBJETOS = (
    (re.compile(r"\b(reunion|audiencia|entrevista|mesa de trabajo|visita)\b"), "pide una reunión"),
    (re.compile(r"\b(opinion|pronunciamiento|posicion)\b"), "pide una opinión"),
    (re.compile(r"\b(intervencion|interced\w*|interceda\w*|gestion\w*|apoyo)\b"), "pide una gestión de la entidad"),
    (re.compile(r"\b(coordin\w*|participacion|asistencia)\b"), "pide coordinar o asistir"),
    # La información que se NOS pide («nos remita», «informarnos»), no la que el remitente dice remitir o informar.
    (re.compile(r"\b(nos (?:remit|inform|alcanc|hag|envi|precis|confirm)\w*|remitirnos|informarnos|alcanzarnos|enviarnos"
                r"|precis\w*|aclar\w*|confirm\w*|absolv\w*|responder|respuesta)\b"), "pide información o una precisión"),
    (re.compile(r"\b(plazo|ampli\w*)\b"), "pide un plazo o una ampliación"),
)
VENTANA = 140

RAZON_SIN_PEDIDO = "Es una respuesta y no pide nada al despacho"


def pide_al_despacho(texto: str, pedido: str = "") -> str:
    """'' si el texto no pide nada al despacho; si pide, la frase breve («pide una reunión»). Pura. Con `pedido`
    «prorroga», pedir plazo o ampliación es su propia respuesta, no un pedido al despacho."""
    n = _CORTESIA.sub(" ", normalizar((texto or "")[:8000]))
    for m in _PIDE.finditer(n):
        ventana = n[m.end():m.end() + VENTANA]
        mejor: tuple[int, str] | None = None
        for patron, frase in _OBJETOS:
            if pedido == "prorroga" and frase.startswith("pide un plazo"):
                continue
            o = patron.search(ventana)
            if o and (mejor is None or o.start() < mejor[0]):
                mejor = (o.start(), frase)
        if mejor:
            return mejor[1]
    return ""


def es_respuesta(responde_a_documento_id: Any = None, categoria: str = "", pedido: str = "") -> bool:
    return bool(responde_a_documento_id or categoria == "respuesta" or pedido)


def _vacio(v: Any) -> bool:
    return v in (None, "", [], {}) or (isinstance(v, str) and not v.strip())


# NADA QUE HACER (2026-12-07, Edison: «es demasiado que tengamos esa cantidad»; de los 257 «por atender», 55 estaban
# marcados «para conocimiento»). Son las MISMAS tres razones por las que un plazo vencido no se avisa: si no hay nada
# que responder, tampoco hay nada que atender. Hasta hoy solo las miraba el aviso de vencidos, y la cifra contaba como
# «nos toca» documentos que una persona ya había marcado para leer y archivar.
def nada_que_hacer(*, atencion: str = "", accion_requerida: Any = None, agendada: bool = False) -> tuple[bool, str]:
    """(¿no hay nada que atender?, por qué, en una línea) de un recibido abierto. Pura. No mira si es respuesta: vale
    igual para lo que llega por primera vez. Una persona lo reabre con «Requiere atención: Sí», que manda sobre esto."""
    if (atencion or "") == "conocimiento":
        return True, "Es para conocimiento"
    if not _vacio(accion_requerida) and normalizar(str(accion_requerida)).startswith(ACCION_SIN_RESPUESTA):
        return True, "El análisis no anota ninguna acción de la entidad"
    if atencion == "agendar" and agendada:
        return True, "Ya está en la agenda"
    return False, ""


def requiere_atencion(*, fijada: bool | None = None, razon_fijada: str = "", responde_a_documento_id: Any = None,
                      categoria: str = "", pedido: str = "", atencion: str = "", origen_atencion: str = "",
                      ficha_extra: dict | None = None, texto: str = "", agendada: bool = False) -> tuple[bool, str]:
    """(requiere atención, la razón en una línea; '' cuando no hay nada que explicar). Pura."""
    if fijada is not None:
        return bool(fijada), (razon_fijada or "Lo marcó una persona")[:300]
    nada, porque = nada_que_hacer(atencion=atencion, accion_requerida=(ficha_extra or {}).get("accion_requerida"),
                                  agendada=agendada)
    if nada:
        return False, porque
    if not es_respuesta(responde_a_documento_id, categoria, pedido):
        return True, ""
    if origen_atencion == "persona" and atencion and atencion != "conocimiento":
        return True, "Es una respuesta, pero se marcó qué hacer con ella"
    extra = ficha_extra or {}
    pedidos, accion = extra.get("pedidos_al_despacho"), extra.get("accion_requerida")
    if not _vacio(pedidos):
        return True, "Es una respuesta, pero el análisis anota pedidos al despacho"
    if not _vacio(accion):
        if normalizar(str(accion)).startswith(("ninguna", "ninguno", "no requiere", "para conocimiento")):
            return False, RAZON_SIN_PEDIDO
        return True, "Es una respuesta, pero el análisis anota una acción de la entidad"
    frase = pide_al_despacho(texto, pedido)
    return (True, f"Es una respuesta, pero {frase}") if frase else (False, RAZON_SIN_PEDIDO)


# ¿VENCE sin respuesta? (2026-11-23, Edison: «llegan 15 a 25 avisos de vencidos por la noche, incluso de lo ya atendido o
# de lo que no requiere respuesta, y tapan lo importante»). No basta con requerir atención: lo que es para conocimiento, lo
# que el análisis dice que no pide nada y la invitación que ya pasó a la agenda no vencen.
ACCION_SIN_RESPUESTA = ("ninguna", "ninguno", "no requiere", "para conocimiento", "solo conocimiento", "solo para conocimiento")
ATENCION_SIN_RESPUESTA = ("", "conocimiento")


def vence_sin_respuesta(*, requiere: bool, atencion: str = "", accion_requerida: Any = None,
                        agendada: bool = False) -> tuple[bool, str]:
    """(¿se avisa como vencido?, por qué no, en una línea) de un recibido abierto cuyo plazo pasó. Pura.

    - lo que no requiere atención (la regla o una persona: «Requiere atención: No» en la Mesa de Partes) no vence;
    - lo que es para conocimiento, tampoco: se lee y se archiva, no se responde;
    - ni lo que el análisis pegado anota sin acción de la entidad («Ninguna — solo conocimiento»);
    - la invitación o citación que ya está en la agenda («agendar» con su actividad) ya se atendió."""
    if not requiere:
        return False, "No requiere atención"
    if (atencion or "") in ATENCION_SIN_RESPUESTA:
        return False, "Es para conocimiento"   # aquí, a diferencia de `nada_que_hacer`, la atención sin decidir tampoco vence
    nada, porque = nada_que_hacer(atencion=atencion, accion_requerida=accion_requerida, agendada=agendada)
    return (False, porque) if nada else (True, "")


def de_entrada(e) -> tuple[bool, str]:
    """El criterio sobre un recibido (`Entrada`)."""
    from punku import entradas as svc
    from punku import plazos

    if getattr(e, "requiere_atencion_fijada", None) is None:
        # El evento que ya pasó (2026-11-25): nada que responder; una persona lo reabre con «Requiere atención: Sí».
        pasado = plazos.evento_pasado(e, svc.hoy_lima())
        if pasado:
            return False, pasado
    return requiere_atencion(
        fijada=getattr(e, "requiere_atencion_fijada", None),
        razon_fijada=(e.requiere_atencion_razon or "") if getattr(e, "requiere_atencion_fijada", None) is not None else "",
        responde_a_documento_id=e.responde_a_documento_id, categoria=e.categoria or "", pedido=e.pedido or "",
        atencion=e.atencion or "", origen_atencion=str((e.origen_campos or {}).get("atencion") or ""),
        ficha_extra=e.ficha_extra or {}, texto=e.texto or "",
        agendada=bool(plazos.de_la_agenda(e).get("confirmado")))


def recalcular(e) -> bool:
    """Pone al día las dos columnas del criterio en `e`; devuelve si cambiaron (no hace commit)."""
    valor, razon = de_entrada(e)
    cambio = (e.requiere_atencion, e.requiere_atencion_razon or "") != (valor, razon)
    e.requiere_atencion, e.requiere_atencion_razon = valor, razon
    return cambio


async def recalcular_todo(aplicar: bool = False) -> dict:
    """Lo ya registrado (los recibidos de antes del criterio o de una regla anterior): SIMULA por omisión; con `aplicar`
    escribe. Devuelve cuántos revisó y los que cambian (id, de, a, razón): solo números y la razón, nada del texto."""
    from sqlalchemy import select

    from punku.db import SesionPunku
    from punku.modelos import Entrada

    async with SesionPunku() as sesion:
        filas = (await sesion.execute(select(Entrada).order_by(Entrada.id))).scalars().all()
        cambios = []
        for e in filas:
            antes = bool(e.requiere_atencion)
            valor, razon = de_entrada(e)
            if (antes, e.requiere_atencion_razon or "") != (valor, razon):
                cambios.append({"id": e.id, "estado": e.estado, "antes": antes, "despues": valor, "razon": razon})
                if aplicar:
                    e.requiere_atencion, e.requiere_atencion_razon = valor, razon
        if aplicar and cambios:
            await sesion.commit()
    return {"aplicado": aplicar, "revisados": len(filas), "cambios": cambios}


def resumen_de(revisados: int, cambios: list[dict], aplicado: bool = False) -> str:
    """La línea que se lee ANTES de decidir si se aplica. Pura, y por eso probada (tests/test_atencion.py).

    Dejan de estar por atender solo los que ESTABAN en «sí» y pasan a «no». Contar todos los que terminan en «no»
    metía también a los que ya estaban en «no» y solo cambian de razón, y daba casi el doble: el 2026-12-07, sobre los
    327 recibidos, decía «107 dejan de estar por atender» cuando eran 59. Ese número decide un cambio masivo, así que
    dice cada cosa por su nombre y nunca las suma.
    """
    abiertos = [c for c in cambios if c["estado"] in ("nueva", "en_atencion")]
    salen = sum(1 for c in abiertos if c["antes"] and not c["despues"])
    entran = sum(1 for c in abiertos if not c["antes"] and c["despues"])
    solo_razon = sum(1 for c in abiertos if bool(c["antes"]) == bool(c["despues"]))
    partes = [f"{salen} dejan de estar por atender"]
    if entran:
        partes.append(f"{entran} pasan a estarlo")
    if solo_razon:
        partes.append(f"{solo_razon} solo cambian de razón")
    cabeza = "Aplicado" if aplicado else "Simulación"
    return (f"{cabeza}: {revisados} revisados, {len(cambios)} cambian "
            f"({len(abiertos)} abiertos: {'; '.join(partes)}).")


def _main() -> None:
    import argparse
    import asyncio

    p = argparse.ArgumentParser(description="Recalcula «requiere atención» de los recibidos (simula por omisión).")
    p.add_argument("--aplicar", action="store_true", help="escribe el resultado (sin esto, solo lo muestra)")
    a = p.parse_args()
    r = asyncio.run(recalcular_todo(a.aplicar))
    print(resumen_de(r["revisados"], r["cambios"], r["aplicado"]))
    for c in r["cambios"]:
        print(f"  {c['id']:6}  {c['estado']:12} {'sí' if c['antes'] else 'no'} → {'sí' if c['despues'] else 'no'}  {c['razon']}")


if __name__ == "__main__":
    _main()
