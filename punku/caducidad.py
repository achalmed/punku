"""LA CADUCIDAD DE LO RECIBIDO (2026-12-03, Edison: «las invitaciones, que se eliminen automáticamente; archivos de
agendas y otros que no tiene relevancia mantener en Qillqa… sube una agenda con sus documentos, eso podemos mantener un
tiempo prudente y luego que se elimine automáticamente… para no llenar de información nuestro Qillqa, para no ocupar
espacio por gusto y solo mantener la información realmente importante»).

Lo que entra a la Mesa de Partes no vale todo lo mismo ni para siempre. Una invitación a un acto que ya ocurrió, la
agenda del Pleno de un martes que ya pasó o una distribución masiva que nadie tomó dejan de servir el día siguiente;
un pedido de inversión, una denuncia o una respuesta a un pedido de la entidad no caducan nunca. Aquí, y solo aquí, se
decide QUÉ caduca, CUÁNDO y por qué.

**Caducar no es borrar.** Lo caduco va a la PAPELERA (`punku/papelera.py`), donde se queda otros 30 días y se restaura
con su número, su huella y sus archivos; pasados esos días la papelera lo descarta sola. Son dos puertas y ~45 días de
margen desde que el acto pasó, y la pantalla avisa `AVISO_DIAS` antes de cada una. Nada se borra el mismo día.

Cómo se decide, en este orden (todo puro salvo `revisar` y `pasar`):

1. ANCLAS (`conservar`): lo que NUNCA caduca, aunque la regla diga que sí. Lo que llegó por la mesa virtual (su
   expediente es la constancia del remitente), lo que tiene respuesta o responde a un documento propio, lo que está en
   atención o respondido, lo que tiene responsable, lo que una persona tocó (`origen_campos` con 'persona',
   «Requiere atención» fijado a mano), lo que alimenta un caso, un análisis, una agenda de pedidos, un proyecto de ley
   o un enlace público, lo que se unió a otro recibido y lo que lleva la etiqueta «Conservar» (la puerta de salida a
   mano: una etiqueta y ese recibido se queda). `papelera.por_que_no` se respeta siempre: lo que no se puede eliminar
   no caduca.
2. REGLA (`POLITICA`): la primera que alcanza al recibido, con la fecha DESDE la que se cuentan sus días:
   - «evento»: una invitación o una citación a un acto que ya pasó (`plazos.evento_pasado`, la regla del 2026-11-25).
     Cuenta desde el día del acto (`plazos.fecha_evento`), no desde que llegó.
   - «agenda»: la agenda, el programa o el orden del día de una sesión. Cuenta desde el día de la sesión.
   - «masivo»: una distribución masiva (`dirigido='masivo'`) de una familia sin asunto que seguir (agenda, anexo,
     comunicación u otro), que sigue en «nueva». Cuenta desde la recepción. Una masiva de control, inversión,
     presupuesto o legislativo no entra: esas se siguen.
3. CUÁNDO (`veredicto`): `caduca_el` = la fecha base + los días de la regla. Antes, «vigente»; en los últimos
   `AVISO_DIAS`, «por caducar» (la pantalla lo muestra para que una persona lo conserve); pasada, «caducado».

Los días los fija el despacho en su `.env` (`CADUCIDAD_EVENTO_DIAS`, `CADUCIDAD_AGENDA_DIAS`,
`CADUCIDAD_MASIVO_DIAS`); `CADUCIDAD_AUTOMATICA=false` apaga la pasada diaria y deja solo el aviso y el botón. La
pasada nunca manda más de `TOPE_POR_VUELTA` a la papelera: si una regla se equivoca, se equivoca en veinticinco, no
en trescientos.

    python -m punku.caducidad                # qué caducaría hoy y por qué (SIMULA)
    python -m punku.caducidad --aplicar      # lo manda a la papelera (recuperable 30 días)

Lo puro lo prueba tests/test_caducidad.py.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta

log = logging.getLogger("qillqa.entradas")

# Cuántos días antes lo avisa la pantalla, como MÁXIMO: nunca más que el plazo de su propia regla (con un plazo de 7
# días, avisar con 15 de antelación sería avisar siempre, desde antes de que el acto ocurra).
AVISO_DIAS = 15
# Lo más que una pasada automática manda a la papelera de una vez (un seguro contra una regla equivocada).
TOPE_POR_VUELTA = 25
# La etiqueta con que una persona dice «esto se queda» (del catálogo de `punku/etiquetas.py`).
ETIQUETA_CONSERVAR = "Conservar"
# Las familias de la tipología que no siguen ningún asunto: una masiva de estas no deja nada que seguir.
FAMILIAS_SIN_ASUNTO = ("agenda", "anexo", "comunicacion", "otro")
# Cada vuelta de la pasada diaria (una vez al día basta: la caducidad se mide en días).
INTERVALO = 24 * 3600


@dataclass(frozen=True)
class Regla:
    """Una regla de la política: a qué alcanza, desde cuándo se cuentan sus días y qué se le dice a la persona."""

    clave: str
    etiqueta: str
    dias: int
    texto: str


def politica() -> tuple[Regla, ...]:
    """La política vigente, con los días del `.env` (el orden es el de la decisión: la primera que alcanza, manda)."""
    from punku.config import config

    return (
        Regla("evento", "Invitación o citación a un acto que ya pasó", config.caducidad_evento_dias,
              "Una invitación o una citación a un acto que ya ocurrió no deja nada que hacer. Se cuenta desde el día "
              "del acto, no desde que llegó."),
        Regla("agenda", "Agenda, programa u orden del día de una sesión", config.caducidad_agenda_dias,
              "La agenda o el orden del día de una sesión sirve hasta la sesión. Se cuenta desde el día de la sesión."),
        Regla("masivo", "Distribución masiva que nadie tomó", config.caducidad_masivo_dias,
              "Una distribución masiva que no sigue ningún asunto (agenda, anexo, comunicación) y que nadie tomó. Se "
              "cuenta desde la recepción."),
    )


# --- qué nunca caduca -------------------------------------------------------------------------------------------------


def _extra(e) -> dict:
    return getattr(e, "ficha_extra", None) or {}


def _campos_de_persona(e) -> bool:
    """¿Una persona escribió algún campo de la ficha? (`origen_campos`: 'persona')."""
    return any(v == "persona" for v in (getattr(e, "origen_campos", None) or {}).values())


def conservar(e, vinculos: dict | None = None) -> str:
    """Por qué este recibido NUNCA caduca, o '' si la política puede alcanzarlo (pura).

    `vinculos` es lo que la fila no sabe de sí misma y `revisar` consulta de una vez: {caso, analisis, agenda_pedido,
    compartido, unidas, conservar} (verdadero = lo tiene)."""
    from punku import papelera

    v = vinculos or {}
    motivo = papelera.por_que_no(e, None)
    if motivo:
        return motivo
    if v.get("conservar"):
        return f"Lleva la etiqueta «{ETIQUETA_CONSERVAR}»: se queda."
    if (getattr(e, "estado", "") or "") in ("en_atencion", "respondida"):
        return "Está en atención o ya se respondió."
    if getattr(e, "responde_a_documento_id", None):
        return "Responde a un documento de la entidad."
    if getattr(e, "responsable_id", None):
        return "Tiene un responsable encargado."
    if getattr(e, "requiere_atencion_fijada", False):
        return "Una persona fijó a mano si requiere atención."
    if _campos_de_persona(e):
        return "Una persona escribió su ficha."
    if getattr(e, "unida_a", None) or v.get("unidas"):
        return "Se unió a otro recibido (o hay otros unidos a él)."
    if getattr(e, "proyecto_ley", None):
        return "Trae la ficha de un proyecto de ley."
    if v.get("caso"):
        return "Alimenta una ficha de caso."
    if v.get("analisis"):
        return "Tiene un análisis guardado."
    if v.get("agenda_pedido"):
        return "Es un pedido de una agenda de la entidad."
    if v.get("compartido"):
        return "Se compartió por un enlace público."
    return ""


# --- a qué regla toca -------------------------------------------------------------------------------------------------

# La agenda, el programa o el orden del día de una sesión: su tipo documental, o el asunto que empieza así.
_AGENDA_TIPOS = ("agenda",)
_AGENDA_EMPIEZA = ("agenda del pleno", "agenda de la sesion", "agenda de sesion", "orden del dia de la sesion",
                   "agenda del dia", "programa de actividades", "agenda de la semana", "agenda legislativa")


def es_agenda(e) -> bool:
    """¿Es la agenda, el programa o el orden del día de una sesión? (pura) Un pedido de agendar algo NO lo es."""
    from punku.entradas import normalizar

    if (getattr(e, "tipo_documental", "") or "") in _AGENDA_TIPOS:
        return True
    asunto = normalizar(getattr(e, "asunto", "") or "")
    return any(asunto.startswith(x) for x in _AGENDA_EMPIEZA)


def familia_de(e) -> str:
    """La familia de la tipología del recibido ('' si no consta)."""
    from punku import tipologia

    tipo = getattr(e, "tipo_documental", "") or ""
    return str((tipologia.tipos().get(tipo) or {}).get("familia") or "")


def _base_del_evento(e) -> str:
    """El día desde el que se cuenta un evento: el del acto; si no consta, el plazo que fijó la invitación."""
    from punku import plazos

    return plazos.fecha_evento(e) or (getattr(e, "plazo", "") or "")


def _base_de_agenda(e) -> str:
    """El día de la SESIÓN que la agenda convoca: la PRIMERA fecha de su asunto; si no dice ninguna, el día en que llegó.

    No sirve `plazos.fecha_evento`, que toma la MAYOR de las fechas del asunto y del resumen: el resumen de una agenda
    enumera los proyectos de ley de la sesión y arrastra las fechas de todos (REC-2026-00306, «Agenda del Pleno —
    Martes 1 de diciembre de 2026», daba 2027-11-26 por un «26 de noviembre» sin año de su resumen, que `fechas_en`
    manda al futuro ante la duda). La fecha de una agenda está en su título, y es la primera."""
    from punku import plazos

    desde = (getattr(e, "fecha_documento", "") or "") or (getattr(e, "fecha_recepcion", "") or "")
    if desde:
        try:
            fechas = plazos.fechas_en(getattr(e, "asunto", "") or "", date.fromisoformat(desde[:10]))
        except ValueError:
            fechas = []
        if fechas:
            return fechas[0].isoformat()
    return getattr(e, "fecha_recepcion", "") or ""


def regla_de(e, hoy: str, reglas: tuple[Regla, ...] | None = None) -> tuple[Regla | None, str, str]:
    """La primera regla que alcanza al recibido → (regla, fecha base AAAA-MM-DD, razón); (None, '', '') si ninguna (pura).

    No mira las anclas: eso es de `conservar`. `hoy` sirve para saber si el acto ya pasó."""
    from punku import plazos

    for r in reglas or politica():
        if r.clave == "evento":
            razon = plazos.evento_pasado(e, hoy)
            if razon and not es_agenda(e):
                base = _base_del_evento(e)
                if base:
                    return (r, base, razon)
        elif r.clave == "agenda":
            if es_agenda(e):
                base = _base_de_agenda(e)
                if base and base < hoy:
                    return (r, base, f"Agenda u orden del día de una sesión del {base}: ya pasó")
        elif r.clave == "masivo":
            if ((getattr(e, "dirigido", "") or "") == "masivo" and (getattr(e, "estado", "") or "") == "nueva"
                    and familia_de(e) in FAMILIAS_SIN_ASUNTO):
                base = getattr(e, "fecha_recepcion", "") or ""
                if base:
                    return (r, base, "Distribución masiva que sigue en «nueva» y no sigue ningún asunto")
    return (None, "", "")


# --- cuándo ----------------------------------------------------------------------------------------------------------

SITUACIONES = ("caducado", "por_caducar", "vigente", "conservado")


@dataclass(frozen=True)
class Veredicto:
    """Lo que la política dice de UN recibido, para la pantalla y para la pasada."""

    entrada_id: int
    etiqueta: str          # su número de registro («REC-2026-00246») o «n.º <id>»
    situacion: str         # SITUACIONES
    regla: str             # la clave de la regla ('' si ninguna o si está conservado)
    etiqueta_regla: str
    razon: str             # por qué (la de la regla, o la del ancla si está conservado)
    desde: str             # la fecha base (AAAA-MM-DD)
    caduca_el: str         # cuándo caduca (AAAA-MM-DD)
    dias: int              # los que faltan (negativo: los que lleva caducado)
    asunto: str = ""
    tipo: str = ""
    fecha_recepcion: str = ""
    bytes: int = 0

    @property
    def caducado(self) -> bool:
        return self.situacion == "caducado"


def _etiqueta(e) -> str:
    from punku import archivo as arch

    if getattr(e, "registro_numero", None):
        return arch.texto_registro(e.registro_anio, e.registro_numero)
    return f"n.º {getattr(e, 'id', 0)}"


def veredicto(e, hoy: str, vinculos: dict | None = None, reglas: tuple[Regla, ...] | None = None) -> Veredicto | None:
    """Lo que la política dice de un recibido, o None si ninguna regla lo alcanza (pura).

    Un recibido alcanzado por una regla PERO anclado devuelve «conservado» con el motivo: la pantalla explica por qué
    esa invitación no se va, en vez de callarlo."""
    regla, desde, razon = regla_de(e, hoy, reglas)
    if regla is None:
        return None
    quieto = conservar(e, vinculos)
    limite = (date.fromisoformat(desde) + timedelta(days=regla.dias)).isoformat()
    faltan = (date.fromisoformat(limite) - date.fromisoformat(hoy)).days
    if quieto:
        situacion = "conservado"
    elif faltan <= 0:
        situacion = "caducado"
    elif faltan <= min(AVISO_DIAS, regla.dias):
        situacion = "por_caducar"
    else:
        situacion = "vigente"
    return Veredicto(
        entrada_id=getattr(e, "id", 0), etiqueta=_etiqueta(e), situacion=situacion,
        regla="" if quieto else regla.clave, etiqueta_regla=regla.etiqueta, razon=quieto or razon,
        desde=desde, caduca_el=limite, dias=faltan, asunto=(getattr(e, "asunto", "") or "")[:300],
        tipo=getattr(e, "tipo_documental", "") or getattr(e, "clase", "") or "",
        fecha_recepcion=getattr(e, "fecha_recepcion", "") or "", bytes=int(getattr(e, "bytes", 0) or 0))


def como_dict(v: Veredicto) -> dict:
    from punku import almacenamiento as alm

    return {"entrada_id": v.entrada_id, "etiqueta": v.etiqueta, "situacion": v.situacion, "regla": v.regla,
            "etiqueta_regla": v.etiqueta_regla, "razon": v.razon, "desde": v.desde, "caduca_el": v.caduca_el,
            "dias": v.dias, "asunto": v.asunto, "tipo": v.tipo, "fecha_recepcion": v.fecha_recepcion,
            "bytes": v.bytes, "peso": alm.peso(v.bytes)}


def resumen(veredictos: list[Veredicto]) -> dict:
    """El resumen de la pantalla (puro): cuántos hay en cada situación, cuánto ocupan y el detalle por regla."""
    from punku import almacenamiento as alm

    por_situacion = {s: [v for v in veredictos if v.situacion == s] for s in SITUACIONES}
    reglas = []
    for r in politica():
        suyos = [v for v in veredictos if v.etiqueta_regla == r.etiqueta]
        caducos = [v for v in suyos if v.caducado]
        reglas.append({"clave": r.clave, "etiqueta": r.etiqueta, "dias": r.dias, "texto": r.texto,
                       "alcanza": len(suyos), "caducados": len(caducos),
                       "bytes": sum(v.bytes for v in caducos), "peso": alm.peso(sum(v.bytes for v in caducos))})
    return {
        "aviso_dias": AVISO_DIAS, "papelera_dias": _papelera_dias(), "tope": TOPE_POR_VUELTA,
        "cuenta": {s: len(x) for s, x in por_situacion.items()},
        "bytes": sum(v.bytes for v in por_situacion["caducado"]),
        "peso": alm.peso(sum(v.bytes for v in por_situacion["caducado"])),
        "reglas": reglas,
        "caducados": [como_dict(v) for v in sorted(por_situacion["caducado"], key=lambda v: v.caduca_el)],
        "por_caducar": [como_dict(v) for v in sorted(por_situacion["por_caducar"], key=lambda v: v.caduca_el)],
        "conservados": [como_dict(v) for v in sorted(por_situacion["conservado"], key=lambda v: v.etiqueta)],
    }


def _papelera_dias() -> int:
    from punku import papelera

    return papelera.DIAS


# --- lo que lee la base -----------------------------------------------------------------------------------------------


async def _vinculos(sesion, ids: list[int]) -> dict[int, dict]:
    """Lo que cada recibido tiene FUERA de su fila y lo anclaría, en una consulta por tabla (no una por recibido)."""
    from sqlalchemy import select

    from punku import etiquetas as etq
    from punku.modelos import AgendaPedido, Analisis, CasoVinculo, EnlaceCompartido, Entrada

    salida: dict[int, dict] = {i: {} for i in ids}
    if not ids:
        return salida

    async def marcar(consulta, clave: str, saca=lambda x: x) -> None:
        for fila in (await sesion.execute(consulta)).all():
            eid = saca(fila[0])
            if eid in salida:
                salida[eid][clave] = True

    await marcar(select(Analisis.entrada_id).where(Analisis.entrada_id.in_(ids)).distinct(), "analisis")
    await marcar(select(EnlaceCompartido.entrada_id).where(EnlaceCompartido.entrada_id.in_(ids)).distinct(), "compartido")
    await marcar(select(Entrada.unida_a).where(Entrada.unida_a.in_(ids)).distinct(), "unidas")
    await marcar(select(AgendaPedido.entrada_id).where(AgendaPedido.entrada_id.in_(ids)).distinct(), "agenda_pedido")
    # Los casos nombran al recibido por su referencia de Tiqsi («entrada:12»), no por su número.
    refs = {f"entrada:{i}": i for i in ids}
    await marcar(select(CasoVinculo.ref).where(CasoVinculo.ref.in_(list(refs))).distinct(), "caso",
                 saca=lambda r: refs.get(str(r), 0))
    # La etiqueta «Conservar», si el catálogo la tiene (es la puerta de salida a mano).
    conservar_ids = etq.ids_por_nombre([ETIQUETA_CONSERVAR], await etq.catalogo(sesion, todas=True))
    if conservar_ids:
        filas = (await sesion.execute(select(Entrada.id, Entrada.etiquetas).where(Entrada.id.in_(ids)))).all()
        for eid, puestas in filas:
            if set(conservar_ids) & {x for x in (puestas or []) if isinstance(x, int)}:
                salida[eid]["conservar"] = True
    return salida


async def revisar(sesion, hoy: str = "") -> tuple[list[Veredicto], dict]:
    """Qué dice la política hoy de todo lo recibido → (los veredictos, el resumen). SOLO LEE."""
    from sqlalchemy import select

    from punku.modelos import Entrada

    hoy = hoy or date.today().isoformat()
    filas = (await sesion.execute(select(Entrada).order_by(Entrada.id))).scalars().all()
    reglas = politica()
    # Primero la regla (pura y barata) y solo después las anclas de los alcanzados: no se consulta por los 300.
    alcanzados = [e for e in filas if regla_de(e, hoy, reglas)[0] is not None]
    vinculos = await _vinculos(sesion, [e.id for e in alcanzados])
    veredictos = [v for e in alcanzados if (v := veredicto(e, hoy, vinculos.get(e.id), reglas)) is not None]
    return (veredictos, {"hoy": hoy, "revisados": len(filas), **resumen(veredictos)})


async def pasar(sesion, hoy: str = "", aplicar: bool = False, usuario_id: int | None = None,
                tope: int = TOPE_POR_VUELTA) -> dict:
    """LA PASADA: lo caduco, a la papelera. SIMULA por omisión; con `aplicar` escribe (sin commit: lo hace quien llama).

    Nunca manda más de `tope` de una vez. Devuelve el resumen con lo que mandó (`idos`) y lo que dejó (`restan`)."""
    from punku import eventos as punku_eventos
    from punku import papelera
    from punku.modelos import Entrada

    veredictos, cuadro = await revisar(sesion, hoy)
    caducos = sorted((v for v in veredictos if v.caducado), key=lambda v: v.caduca_el)
    idos, fallos = [], []
    for v in caducos[:tope] if aplicar else []:
        e = await sesion.get(Entrada, v.entrada_id)
        if e is None:
            continue
        # La regla se vuelve a comprobar con la fila en la mano: si algo cambió entre la lectura y ahora, no se toca.
        if conservar(e):
            continue
        try:
            fila = await papelera.eliminar(sesion, e, usuario_id)
        except Exception as error:  # noqa: BLE001 - un archivo que no se puede mover no detiene a los demás
            log.exception("Caducidad: no se pudo mandar %s a la papelera", v.etiqueta)
            fallos.append({"etiqueta": v.etiqueta, "error": str(error)})
            continue
        idos.append(como_dict(v))
        punku_eventos.bitacora(sesion, usuario_id, "entradas",
                               f"Recibido {v.etiqueta} caducó ({v.etiqueta_regla}: {v.razon}) y pasó a la papelera "
                               f"por {papelera.DIAS} días")
        punku_eventos.emitir(sesion, "entrada.caducada", f"entrada:{v.entrada_id}",
                             {"etiqueta": v.etiqueta, "regla": v.regla, "razon": v.razon, "papelera_id": fila.id},
                             clave=f"entrada:{v.entrada_id}:caducada", usuario_id=usuario_id)
    return {"aplicado": aplicar, **cuadro, "idos": idos, "fallos": fallos,
            "restan": max(0, len(caducos) - len(idos)) if aplicar else len(caducos)}


# --- lo que corre solo ------------------------------------------------------------------------------------------------


async def una_vuelta() -> dict:
    """Una vuelta de la pasada diaria, en su propia transacción: lo caduco a la papelera y lo viejo de la papelera,
    descartado (`papelera.vaciar_viejos`, que hasta hoy solo corría cuando alguien ABRÍA la papelera)."""
    from punku import papelera
    from punku.config import config
    from punku.db import SesionPunku

    async with SesionPunku() as sesion:
        hecho = await pasar(sesion, aplicar=config.caducidad_automatica)
        descartados = await papelera.vaciar_viejos(sesion)
        if config.caducidad_automatica and (hecho["idos"] or descartados):
            await sesion.commit()
        else:
            await sesion.rollback()
    return {**hecho, "descartados_de_papelera": descartados}


async def bucle() -> None:
    """LA CADUCIDAD SOLA (la lanza el manifiesto): una vez al día, lo caduco a la papelera y lo viejo de la papelera,
    descartado. Se apaga con CADUCIDAD_AUTOMATICA=false (entonces solo mira y avisa). Un fallo se anota y se reintenta
    en la vuelta siguiente: la API no se detiene."""
    import asyncio

    await asyncio.sleep(600)
    while True:
        try:
            hecho = await una_vuelta()
            if hecho["idos"] or hecho["descartados_de_papelera"]:
                log.info("Caducidad: %s a la papelera, %s descartados de la papelera",
                         len(hecho["idos"]), hecho["descartados_de_papelera"])
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("Caducidad de lo recibido")
        await asyncio.sleep(INTERVALO)


# --- a mano -----------------------------------------------------------------------------------------------------------


def _main() -> None:
    import argparse
    import asyncio

    from punku.db import SesionPunku

    p = argparse.ArgumentParser(description="Lo que caducó de lo recibido, a la papelera (simula por omisión).")
    p.add_argument("--aplicar", action="store_true", help="lo manda a la papelera (recuperable 30 días)")
    p.add_argument("--hoy", default="", help="la fecha con que se mide (AAAA-MM-DD); por omisión, hoy")
    p.add_argument("--tope", type=int, default=TOPE_POR_VUELTA, help=f"lo más que manda de una vez ({TOPE_POR_VUELTA})")
    a = p.parse_args()

    async def correr() -> dict:
        async with SesionPunku() as sesion:
            hecho = await pasar(sesion, a.hoy, a.aplicar, None, a.tope)
            if a.aplicar and hecho["idos"]:
                await sesion.commit()
            else:
                await sesion.rollback()
            return hecho

    r = asyncio.run(correr())
    print(f"{'Aplicado' if r['aplicado'] else 'Simulación'} al {r['hoy']}: {r['revisados']} revisados, "
          f"{r['cuenta']['caducado']} caducados ({r['peso']}), {r['cuenta']['por_caducar']} por caducar, "
          f"{r['cuenta']['conservado']} conservados por una ancla.")
    for regla in r["reglas"]:
        print(f"  · {regla['etiqueta']} ({regla['dias']} días): alcanza {regla['alcanza']}, "
              f"caducados {regla['caducados']} ({regla['peso']})")
    for v in r["caducados"]:
        print(f"  {v['etiqueta']:>16}  {v['peso']:>8}  {v['regla']:8} caducó el {v['caduca_el']} "
              f"({-v['dias']} días)  {v['razon']}  · {v['asunto'][:60]}")
    if r["por_caducar"]:
        print(f"  Por caducar en {AVISO_DIAS} días o menos:")
        for v in r["por_caducar"]:
            print(f"  {v['etiqueta']:>16}  {v['peso']:>8}  caduca el {v['caduca_el']} (en {v['dias']} días)  · {v['asunto'][:60]}")
    if r["conservados"]:
        print("  Alcanzados por una regla pero conservados:")
        for v in r["conservados"]:
            print(f"  {v['etiqueta']:>16}  {v['razon']}")
    if r["fallos"]:
        print(f"  Fallos: {len(r['fallos'])}")
    if r["aplicado"]:
        print(f"  A la papelera: {len(r['idos'])} (quedan {r['restan']} para la vuelta siguiente; "
              f"se descartan solos a los {r['papelera_dias']} días).")


if __name__ == "__main__":
    _main()
