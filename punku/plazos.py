"""¿QUÉ VENCIÓ DE VERDAD? (2026-11-25, Edison: «tenemos 99 vencidos; algunos deben considerarse cerrados porque ya pasó y no
se puede hacer más, por ejemplo un evento o una invitación; las reuniones o audiencias no, hasta que se marque a mano que no
se van a atender; hay que identificar bien cuáles son realmente los vencidos»).

De los 99, siete tenían un plazo que fija el documento; a los demás se lo puso la regla al registrarlos
(`entradas.PLAZO_DIAS_HABILES`). Aquí, y solo aquí, se decide, para la pantalla, la campana, el chat y los cuadros:

- EVENTO (`es_evento`): una invitación, una ceremonia, una citación a una sesión. Su fecha (`fecha_evento`) es la de su
  actividad en la Agenda o la última que dice el documento. Al día siguiente ya no hay qué hacer: deja de requerir atención
  (`evento_pasado`, que usa `atencion.de_entrada`) sin cambiar su estado ni avisar a nadie. Sin la fecha del evento cuenta
  el plazo que fija el documento; sin ninguna de las dos no se cierra.
- REUNIÓN (`es_reunion`): alguien pide reunirse, una audiencia, una entrevista. No se cierra sola: vence y sigue vencida hasta
  que una persona la atiende, la archiva o marca «Requiere atención: No».
- PLAZO FIJADO (`plazo_sugerido` = no): lo dice el documento, lo puso una persona o se amplió. Pasado, VENCIÓ.
- PLAZO SUGERIDO: lo puso la regla. Pasado, el documento está DEMORADO: espera respuesta, pero nadie fijó esa fecha.

Una persona manda siempre: «Requiere atención: Sí» reabre lo que la regla cerró y lo deja así. Todo aquí es puro salvo
`al_dia`, que apunta lo que dice la Agenda. Lo prueba tests/test_plazos.py.
"""
from __future__ import annotations

import logging
import re
import time
from datetime import date, timedelta
from typing import Any

log = logging.getLogger("qillqa.entradas")

SITUACIONES = ("vencida", "demorada", "por_vencer")
MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "setiembre": 9, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}
_MES = "|".join(MESES)

# --- qué es -----------------------------------------------------------------------------------------------------------

_EMPIEZA_EVENTO = re.compile(r"^\W*(?:(?:oficio|carta)\W+)?(?:(?:cordial|atenta|formal)\s+)?(?:invitacion|invita\b|invitamos|citacion|convocatoria a)")
_ENTREVISTA = re.compile(r"\bentrevista\b")
_CANCELA = re.compile(r"^\W*(?:cancelacion|se cancela|suspension|se suspende)\b.*\b(?:invitacion|evento|mesa tecnica|sesion|reunion|ceremonia|foro|actividad)")
# Pide reunirse: el verbo y, cerca, la reunión; o el asunto que empieza por ella.
_PIDE_REUNION = re.compile(
    r"\b(?:solicit\w*|pid\w*|pedimos|conced\w*|agend\w*|coordin\w*|confirm\w*|program\w*)\b[^.;]{0,60}"
    r"\b(?:reunion|audiencia|cita de trabajo|entrevista|mesa de trabajo)\b")
_NATURALEZA_EVENTO = ("invitacion_evento", "invitacion_actividad", "invitacion_ceremonia")
# Faltar a una diligencia o a una denuncia tiene consecuencias: no se da por cerrado solo.
_NUNCA_SOLO = ("documento_judicial", "denuncia", "fiscalizacion")


def _n(texto: Any) -> str:
    from punku.entradas import normalizar

    return normalizar(str(texto or ""))


def _extra(e) -> dict:
    return getattr(e, "ficha_extra", None) or {}


def _asunto(e) -> str:
    return _n(getattr(e, "asunto", ""))


def es_reunion(e) -> bool:
    """¿Alguien PIDE reunirse (una reunión, una audiencia, una entrevista)? Espera una decisión de la entidad: no se cierra sola."""
    asunto = _asunto(e)
    if _EMPIEZA_EVENTO.match(asunto) and not _ENTREVISTA.search(asunto):
        return False
    if _extra(e).get("naturaleza") == "solicitud_reunion" or _ENTREVISTA.search(asunto):
        return True
    if es_evento(e):
        return False
    return bool(_PIDE_REUNION.search(asunto)) or (getattr(e, "atencion", "") or "") == "agendar"


def es_evento(e) -> bool:
    """¿Es una invitación o una citación a algo que ocurre un día (evento, ceremonia, sesión)? Lo que además pide reunirse,
    una entrevista por concertar o una diligencia judicial no lo es."""
    if (getattr(e, "tipo_documental", "") or "") in _NUNCA_SOLO:
        return False
    asunto = _asunto(e)
    if _ENTREVISTA.search(asunto):
        return False
    if _EMPIEZA_EVENTO.match(asunto):
        return True
    naturaleza = _extra(e).get("naturaleza") or ""
    if naturaleza == "solicitud_reunion" or _PIDE_REUNION.search(asunto):
        return False
    if naturaleza in _NATURALEZA_EVENTO or naturaleza == "citacion":
        return True
    return ((getattr(e, "clase", "") or "") in ("invitacion", "citacion")
            or (getattr(e, "tipo_documental", "") or "") in ("invitacion", "citacion", "agenda"))


# --- cuándo es --------------------------------------------------------------------------------------------------------

_LARGA = re.compile(rf"\b(\d{{1,2}})\s*(?:de\s+)?({_MES})\b(?:\s+(?:del?\s+)?(?:ano\s+)?(\d{{4}}))?")
_CORTA = re.compile(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b")
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
# «el miércoles 18 y el jueves 19», sin el mes: el primer día con ese número que cae en ese día de la semana.
_DIAS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
_DIA_SUELTO = re.compile(rf"\b({'|'.join(_DIAS)})\s+(\d{{1,2}})\b(?!\s*(?:de\s+)?(?:{_MES})\b)")


def _dia(a: int, m: int, d: int) -> date | None:
    try:
        return date(a, m, d) if 2000 <= a <= 2100 else None
    except ValueError:
        return None


def _iso(valor: Any) -> date | None:
    try:
        return date.fromisoformat(str(valor or "")[:10])
    except ValueError:
        return None


def fechas_en(texto: str, desde: date) -> list[date]:
    """Las fechas que dice el texto de `desde` en adelante, en orden (pura). «6 de noviembre», sin año, es la primera que
    llega a partir de `desde`: ante la duda cae en el futuro, y lo que tiene una fecha por venir no se cierra."""
    n = _n(texto)
    salida: set[date] = set()
    for m in _LARGA.finditer(n):
        mes, dia = MESES[m.group(2)], int(m.group(1))
        if m.group(3):
            d = _dia(int(m.group(3)), mes, dia)
        else:
            d = _dia(desde.year, mes, dia)
            if d is not None and d < desde:
                d = _dia(desde.year + 1, mes, dia)
        salida.add(d) if d else None
    for m in _CORTA.finditer(str(texto or "")):
        d = _dia(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        salida.add(d) if d else None
    for m in _ISO.finditer(str(texto or "")):
        d = _dia(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        salida.add(d) if d else None
    for m in _DIA_SUELTO.finditer(n):
        d = next((x for i in range(60) if (x := desde + timedelta(days=i)).day == int(m.group(2))
                  and x.weekday() == _DIAS.index(m.group(1))), None)
        salida.add(d) if d else None
    return sorted(d for d in salida if d >= desde)


def de_la_agenda(e) -> dict:
    """Lo que la Agenda dice del recibido, apuntado por `al_dia`: {fecha, confirmado}; {} = nada."""
    v = _extra(e).get("agenda_evento")
    return v if isinstance(v, dict) else {}


def fecha_evento(e) -> str:
    """El último día del evento (AAAA-MM-DD) o '' si no consta: la mayor entre la de la Agenda y las del asunto y el resumen
    (lo que una persona revisó); si ahí no hay ninguna, las del principio del documento."""
    desde = _iso(getattr(e, "fecha_documento", "")) or _iso(getattr(e, "fecha_recepcion", ""))
    agenda = _iso(de_la_agenda(e).get("fecha"))
    fechas = [agenda] if agenda else []
    if desde is not None:
        propias = fechas_en(f"{getattr(e, 'asunto', '') or ''}\n{getattr(e, 'resumen', '') or ''}", desde)
        if not propias and not agenda:
            # La del encabezado es la del documento: no es la del evento.
            propias = [d for d in fechas_en((getattr(e, "texto", "") or "")[:6000], desde) if d > desde]
        fechas += propias
    return max(fechas).isoformat() if fechas else ""


def _larga(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} de {next(k for k, v in MESES.items() if v == d.month and k != 'setiembre')} de {d.year}"


def evento_pasado(e, hoy: str) -> str:
    """La razón por la que ya no hay qué hacer («El evento fue el 18 de noviembre de 2026»), o '' si aún la hay."""
    if not es_evento(e):
        return ""
    if _CANCELA.match(_asunto(e)):
        return "Comunica que el evento se canceló"
    fecha = fecha_evento(e)
    if fecha:
        return f"El evento fue el {_larga(fecha)}: ya pasó" if fecha < hoy else ""
    # Sin la fecha del evento, la que el propio documento puso para responder o confirmar.
    plazo = getattr(e, "plazo", "") or ""
    return f"El plazo de la invitación venció el {_larga(plazo)}" if _iso(plazo) and plazo < hoy and not plazo_sugerido(e) else ""


# --- si venció --------------------------------------------------------------------------------------------------------


def plazo_sugerido(e) -> bool:
    """¿El plazo lo puso la regla al registrar, y no el documento ni una persona? Un plazo ampliado es fijado."""
    from punku import entradas as svc

    if not getattr(e, "plazo", "") or getattr(e, "ampliaciones", None):
        return False
    origen = str((getattr(e, "origen_campos", None) or {}).get("plazo") or "")
    if origen:
        return origen == "documento"
    try:
        return e.plazo == svc.plazo_sugerido(getattr(e, "atencion", "") or "", getattr(e, "fecha_recepcion", "") or "")
    except RuntimeError:   # fuera de un anfitrión no hay calendario
        return False


def _por_atender(e) -> bool:
    """Abierto, requiere atención y pide algo: lo que es para conocimiento o el análisis anota sin acción no vence."""
    from punku import atencion as at
    from punku import entradas as svc

    if e.estado not in svc.ESTADOS_ABIERTOS:
        return False
    return at.vence_sin_respuesta(requiere=bool(e.requiere_atencion), atencion=getattr(e, "atencion", "") or "",
                                  accion_requerida=_extra(e).get("accion_requerida"),
                                  agendada=bool(de_la_agenda(e).get("confirmado")))[0]


def limite(e) -> tuple[str, str]:
    """(la fecha que cuenta, de dónde sale): «fijado» (el documento o una persona), «evento» (el día del evento) o
    «sugerido» (la regla). ('', '') sin fecha."""
    plazo = getattr(e, "plazo", "") or ""
    if plazo and not plazo_sugerido(e):
        return plazo, "fijado"
    if es_evento(e):
        fecha = fecha_evento(e)
        if fecha:
            return fecha, "evento"
    return (plazo, "sugerido") if plazo else ("", "")


def situacion(e, hoy: str) -> str:
    """«vencida», «demorada», «por_vencer» o '' (al día, sin plazo o no hay qué responder)."""
    from punku.entradas import DIAS_POR_VENCER

    if not _por_atender(e):
        return ""
    # El evento que ya pasó no vence: ya no hay qué hacer (2026-12-16, Edison: «esa evento iba a ser el 14 y 15, ahora
    # ya estamos 16 […] y sigue mandando mensajes a Telegram»). Antes, el día siguiente al evento la pasada lo daba por
    # vencido —su límite era el propio día del evento— y avisaba antes de que `al_dia` (que corre cada `CADA` segundos
    # como mucho) lo cerrara: siete avisos inútiles del 2026-12-01 al 16. Solo si una persona no lo reabrió a mano.
    if getattr(e, "requiere_atencion_fijada", None) is None and evento_pasado(e, hoy):
        return ""
    fecha, origen = limite(e)
    if not fecha:
        return ""
    if fecha < hoy:
        # La reunión pedida vence aunque la fecha la haya puesto la regla: espera que el despacho decida.
        return "demorada" if origen == "sugerido" and not es_reunion(e) else "vencida"
    d, h = _iso(fecha), _iso(hoy)
    return "por_vencer" if d and h and (d - h).days <= DIAS_POR_VENCER else ""


def de_ficha(e, hoy: str) -> dict:
    """Lo que la ficha y la lista dicen del plazo: vencida, demorada, por_vencer, plazo_limite y plazo_origen; y
    `evento_pasado` si la regla la cerró por eso."""
    fecha, origen = limite(e)
    s = situacion(e, hoy)
    cerrado = not e.requiere_atencion and getattr(e, "requiere_atencion_fijada", None) is None and bool(evento_pasado(e, hoy))
    return {"vencida": s == "vencida", "demorada": s == "demorada", "por_vencer": s == "por_vencer",
            "plazo_limite": fecha, "plazo_origen": origen, "evento_pasado": cerrado}


def falta_agendar(e) -> bool:
    """¿Este recibido pide una fecha en la Agenda y todavía no la tiene? (2026-12-07, Edison: «agregar una sección que
    diga por agendar, para ver las que faltan agendar»). Lo pide si su atención es «agendar» —lo que decidió la persona
    o propuso el prompt, no una adivinanza sobre el texto—; lo tiene si `al_dia` apuntó una actividad viva de la Agenda
    (`ficha_extra.agenda_evento`). Lo cerrado no falta: ya no se agenda (pura)."""
    from punku import entradas as svc

    if getattr(e, "estado", "") not in svc.ESTADOS_ABIERTOS:
        return False
    return getattr(e, "atencion", "") == "agendar" and not de_la_agenda(e)


async def ids_en(sesion, situaciones, hoy: str) -> set[int]:
    """Los recibidos abiertos en esas situaciones (para filtrar una lista en la base)."""
    from sqlalchemy import select

    from punku import entradas as svc
    from punku.modelos import Entrada

    filas = (await sesion.execute(select(Entrada).where(
        Entrada.estado.in_(svc.ESTADOS_ABIERTOS), Entrada.requiere_atencion.is_(True)))).scalars().all()
    return {e.id for e in filas if situacion(e, hoy) in situaciones}


# --- al día con la Agenda y con la fecha ------------------------------------------------------------------------------

CADA = 600
_ULTIMA = [0.0]
# Lo que se cerró hace más de esto ya no se vuelve a preguntar a la Agenda.
DIAS_ATRAS = 60


async def _origenes(entrada_id: int) -> list[str] | None:
    """Los nodos que apuntan al recibido en el grafo de Tareas y Agenda («vinculos.v1»): «evento:N», «tarea:N»…; None si
    no se pudo saber (el módulo no está montado o falló)."""
    from tiqsi.modulo import opcional

    vinculos = opcional("vinculos.v1")
    if vinculos is None:
        return None
    try:
        return [str(f.get("origen") or "") for f in await vinculos.de_nodo(f"entrada:{entrada_id}") or []]
    except Exception:  # noqa: BLE001
        log.warning("No se pudo saber a qué está vinculado el recibido %s.", entrada_id, exc_info=True)
        return None


def _ids_de(origenes: list[str], clase: str) -> list[str]:
    """Los identificadores de una clase de nodo («evento», «tarea») entre los `origenes`, sin repetir y en orden (pura)."""
    marca = f"{clase}:"
    return sorted({o.split(":", 1)[1] for o in origenes if o.startswith(marca)})


async def en_la_agenda(entrada_id: int) -> dict | None:
    """{fecha (el último día), confirmado} de las actividades vivas de la Agenda vinculadas al recibido («vinculos.v1» y
    «agenda.v1»); {} si no tiene; None si no se pudo saber (no se toca lo apuntado). Lo propuesto da la fecha, no cuenta
    como atendido; una serie que se repite no da fecha."""
    return await _agenda_de(await _origenes(entrada_id))


async def _agenda_de(origenes: list[str] | None) -> dict | None:
    """Lo de `en_la_agenda` con los vínculos ya leídos, para no preguntarlos dos veces."""
    from tiqsi.modulo import opcional

    agenda = opcional("agenda.v1")
    if agenda is None or origenes is None:
        return None
    try:
        fechas, confirmado, cual = [], False, 0
        for ident in _ids_de(origenes, "evento"):
            ev = await agenda.evento(int(ident)) if ident.isdigit() else None
            if not ev or ev.get("estado") in ("cancelado", "descartado", "suspendido"):
                continue
            cual = cual or int(ident)   # el primero que sigue en pie: es al que lleva el icono de la ficha
            confirmado = confirmado or ev.get("estado") in ("confirmado", "realizado")
            fin = ev.get("fin") or ev.get("inicio")
            if fin is not None and not ev.get("recurrencia"):
                fechas.append(_local(fin))
    except Exception:  # noqa: BLE001
        log.warning("No se pudo saber qué dice la Agenda de los vínculos %s.", origenes, exc_info=True)
        return None
    # Lo que manda es que HAYA un evento en pie, no que se le haya podido sacar la fecha (2026-12-07): uno que se
    # repite, o uno sin fin, no da fecha aquí y antes salía como si no existiera —el icono decía «Falta agendar» de un
    # recibido ya agendado—. Sin fecha, la ficha dice «En la agenda» a secas y lleva igual al evento.
    if not cual:
        return {}
    return {"fecha": max(fechas) if fechas else "", "confirmado": confirmado, "id": cual}


async def en_tareas(entrada_id: int) -> dict | None:
    """Cuántas tareas de Tareas y Agenda cuelgan del recibido («vinculos.v1» y «tareas.v1»): {abiertas, hechas}; None si no
    se pudo saber. Una tarea descartada no cuenta: para la pantalla es como si no existiera."""
    return await _tareas_de(await _origenes(entrada_id))


async def _tareas_de(origenes: list[str] | None) -> dict | None:
    """Lo de `en_tareas` con los vínculos ya leídos, para no preguntarlos dos veces."""
    from tiqsi.modulo import opcional

    tareas = opcional("tareas.v1")
    if tareas is None or origenes is None:
        return None
    abiertas = hechas = 0
    pendiente = cualquiera = 0   # a cuál lleva el icono de la ficha: la primera pendiente manda sobre la primera hecha
    try:
        for ident in _ids_de(origenes, "tarea"):
            t = await tareas.tarea(int(ident)) if ident.isdigit() else None
            estado = str((t or {}).get("estado") or "")
            if not t or estado in ("descartada", "cancelada", "eliminada"):
                continue
            cualquiera = cualquiera or int(ident)
            if estado in ("hecha", "completada", "cerrada"):
                hechas += 1
            else:
                abiertas += 1
                pendiente = pendiente or int(ident)
    except Exception:  # noqa: BLE001
        log.warning("No se pudo saber qué dicen las Tareas de los vínculos %s.", origenes, exc_info=True)
        return None
    return {"abiertas": abiertas, "hechas": hechas, "id": pendiente or cualquiera}


async def lo_vinculado(entrada_id: int) -> dict:
    """Qué tiene el recibido AHORA MISMO en Tareas y Agenda, para el indicativo de la ficha (2026-12-07, Edison: «un
    indicativo que me haga entender que ya están en la agenda o en la tarea, para saber si ya está en agenda o todavía
    falta»): {agenda, tareas}, cada uno None cuando no se pudo saber —que la pantalla calla, en vez de decir «falta».
    Se pregunta en vivo porque lo apuntado se refresca cada `CADA` segundos y quien acaba de agendar mira ahora."""
    origenes = await _origenes(entrada_id)
    return {"agenda": await _agenda_de(origenes), "tareas": await _tareas_de(origenes)}


def _local(momento) -> str:
    from zoneinfo import ZoneInfo

    if isinstance(momento, str):
        return momento[:10]
    return (momento.astimezone(ZoneInfo("America/Lima")) if momento.tzinfo else momento).date().isoformat()


async def al_dia(sesion, forzar: bool = False) -> int:
    """Apunta lo que dice la Agenda de las invitaciones y los pedidos de reunión abiertos y vuelve a decidir si requieren
    atención (un evento que pasó deja de requerirla; si se reprograma, vuelve). Cada `CADA` segundos como mucho. Devuelve
    cuántos cambiaron de atención. No hace commit: quien llama lo hace si `sesion.dirty`."""
    if not forzar and _ULTIMA[0] and time.monotonic() - _ULTIMA[0] < CADA:
        return 0
    _ULTIMA[0] = time.monotonic()
    from sqlalchemy import select

    from punku import atencion
    from punku import entradas as svc
    from punku.modelos import Entrada

    hoy = svc.hoy_lima()
    viejo = (date.fromisoformat(hoy) - timedelta(days=DIAS_ATRAS)).isoformat()
    filas = (await sesion.execute(select(Entrada).where(Entrada.estado.in_(svc.ESTADOS_ABIERTOS)))).scalars().all()
    cambios = 0
    for e in filas:
        if not (es_evento(e) or es_reunion(e)):
            continue
        fecha = fecha_evento(e)
        if e.requiere_atencion or not fecha or fecha >= viejo:
            dice = await en_la_agenda(e.id)
            if dice is not None and dice != de_la_agenda(e):
                extra = {k: v for k, v in _extra(e).items() if k != "agenda_evento"}
                e.ficha_extra = {**extra, **({"agenda_evento": dice} if dice else {})}
        antes = bool(e.requiere_atencion)
        atencion.recalcular(e)
        cambios += antes != bool(e.requiere_atencion)
    if cambios:
        log.info("Recibidos: %s cambiaron de atención por la fecha de su evento.", cambios)
    return cambios
