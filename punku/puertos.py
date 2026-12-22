"""Lo que la Mesa de Partes (proyecto Punku) pide a la plataforma, en un solo lugar (fase 10.2b, P1a, 2026-10-20).

Punku ya no lee las tablas de cuentas, personas ni instituciones, ni los ajustes, el registro de módulos, los
feriados ni el pegado de Qillqa: los pide por el contrato de Tiqsi. Aquí está cada pedido con lo que se hace cuando
la capacidad no está (Punku solo, con el anfitrión mínimo):

- «identidad.v1» (la necesita): los nombres de las cuentas, el responsable válido y quiénes administran;
- «directorio.v1» (la aprovecha): las fichas del remitente, el cruce del membrete, la institución por RUC, las
  coincidencias y «Llevar al directorio»; sin él, el remitente se ve como se registró y no se cruza nada;
- «etiquetas.v1»: el nombre del recibido en los mensajes del chat, al día tras guardar;
- «calendario.v1»: los feriados (sin él, solo sábados y domingos no son hábiles);
- «modulos.v1»: si la mesa virtual está encendida (sin el registro, apagada);
- «pegado.v1»: la lectura de un prompt pegado (sin él, «Pegar» responde que no está disponible).
- «documentos.v1» (P1b): el documento PROPIO (su número y asunto, el que cita una referencia, el que se entrega al
  remitente, el borrador de respuesta); sin él, el recibido no se cruza con documentos propios;
- «relaciones.v1» (P1b): el grafo de Qillqa (lo que responde a qué); se escribe DESPUÉS del commit de Punku, y un fallo
  allí se anota sin deshacer lo de Punku (la conciliación lo vuelve a intentar).
- «biblioteca.v1» (la aprovecha, 2026-11-18): la norma que llega como anexo, ¿ya está en la biblioteca Calibre? y la ruta
  de su PDF para enlazarla (punku/normas.py, `archivo.enlazar_a`); sin ella, la norma se guarda como cualquier anexo.
- «conversaciones.v1» (la aprovecha, 2026-12-07): de cada recibido, si su aviso sigue en el grupo de Telegram, si lo
  tuvo y se quitó, o si nunca salió (`copias_telegram`); sin ella, la bandeja no pinta esa marca (no dice «sin copia»).

La campana y los eventos de las reglas no se piden: salen por su bandeja (servicios/punku_eventos.py).
"""
from __future__ import annotations

import logging
from datetime import date, timedelta

from fastapi import HTTPException
from tiqsi.modulo import Perezosa, opcional

identidad = Perezosa("identidad.v1")
log = logging.getLogger("qillqa.entradas")


# --- las cuentas ------------------------------------------------------------------------------------------------


async def nombres_de(ids) -> dict[int, str]:
    """{id: nombre completo} de las cuentas pedidas (las que existen)."""
    ids = {int(x) for x in ids or () if x}
    if not ids:
        return {}
    return {c["id"]: c["nombre_completo"] for c in await identidad.cuentas() if c["id"] in ids}


async def cuenta_activa(uid: int) -> bool:
    c = await identidad.cuenta(int(uid))
    return bool(c and c["activo"])


async def administradores() -> list[int]:
    """Los ids de las cuentas activas que administran (a quienes se avisa de lo que llega por la mesa virtual)."""
    return [c["id"] for c in await identidad.cuentas() if c["activo"] and c["rol"] == "administrador"]


# --- el directorio ---------------------------------------------------------------------------------------------


async def fichas(personas=(), instituciones=()) -> dict:
    """{"personas": {id: ficha}, "instituciones": {id: ficha}}; sin directorio, vacías."""
    directorio = opcional("directorio.v1")
    if directorio is None:
        return {"personas": {}, "instituciones": {}}
    return await directorio.fichas(personas, instituciones)


async def para_cruzar() -> tuple[list, list]:
    """(instituciones, personas) activas para cruzar el membrete y la firma; sin directorio, nada que cruzar."""
    directorio = opcional("directorio.v1")
    return await directorio.para_cruzar() if directorio is not None else ([], [])


async def en_el_directorio(palabra: str, limite: int = 200) -> tuple[set[int], set[int]]:
    """(instituciones, personas) activas cuyo nombre o siglas contiene la palabra ya normalizada (minúsculas, sin
    tildes), para hallar lo recibido por la institución o la persona vinculadas (2026-11-13); sin directorio, nada."""
    directorio = opcional("directorio.v1")
    if directorio is None or not palabra:
        return set(), set()
    try:
        hallado = await directorio.buscar(palabra, limite)
    except Exception:   # la búsqueda de la lista no cae porque el directorio falle: busca en lo propio
        log.warning("El directorio no respondió a la búsqueda de «%s».", palabra, exc_info=True)
        return set(), set()
    return ({int(i["id"]) for i in hallado.get("instituciones") or ()},
            {int(p["id"]) for p in hallado.get("personas") or ()})


async def institucion_por_ruc(ruc: str) -> int | None:
    directorio = opcional("directorio.v1")
    return await directorio.institucion_por_ruc(ruc) if directorio is not None and ruc else None


def directorio():
    """El directorio para «Llevar al directorio» (503 si no está: esa acción no tiene otro camino)."""
    d = opcional("directorio.v1")
    if d is None:
        raise HTTPException(503, "El directorio no está disponible.")
    return d


async def actualizar_persona(persona_id: int, cambios: dict, usuario_id: int, motivo: str) -> dict:
    """La ficha de la persona del directorio, al día con lo que dice un recibido (2026-11-08): solo cargo, celular, correo
    y área; lo que dicta una cuenta no se toca. 503 sin directorio; 404 si la persona no existe; 409 si el directorio no
    lo admite (el cargo ya lo ocupa otra persona), con su motivo."""
    try:
        return await directorio().actualizar_persona(persona_id, cambios, usuario_id, motivo)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


def remitente_vigente(texto: str, cargo: str, persona: tuple[str, str] | None = None,
                      institucion: str | None = None) -> tuple[str, str]:
    """Remitente de un recibido con el valor VIGENTE del directorio: vinculado a una persona, su nombre y su cargo de
    hoy; solo a una institución, su nombre de hoy; sin vínculo, lo registrado. `persona` = (nombre, cargo). Pura (la
    misma regla que `etiquetas.remitente_vigente` de Qillqa; la prueba de fronteras comprueba que coinciden)."""
    if persona and persona[0]:
        return persona[0], persona[1] or cargo or ""
    if institucion:
        return institucion, cargo or ""
    return texto or "", cargo or ""


# --- etiquetas, calendario, módulos, pegado ---------------------------------------------------------------------


async def propagar(entidad: str) -> None:
    """Lo que muestra el nombre de `entidad` (los mensajes del chat), al día; después del commit de Punku."""
    etiquetas = opcional("etiquetas.v1")
    if etiquetas is not None:
        await etiquetas.propagar(entidad)


def dias_habiles(desde: date, dias: int) -> date:
    calendario = opcional("calendario.v1")
    if calendario is not None:
        return calendario.dias_habiles(desde, dias)
    d, n = desde, 0
    while n < dias:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return d


def feriados_entre(desde: date, hasta: date) -> list[dict]:
    calendario = opcional("calendario.v1")
    return calendario.entre(desde, hasta) if calendario is not None else []


APAGADA = "La mesa de partes virtual no está disponible por el momento."


async def modulo(mid: str) -> dict:
    """{activo, mensaje} de un módulo encendible (la mesa virtual). Sin el registro (Punku sola), APAGADO: la página
    pública no se abre sin que alguien la encienda (Edison 2026-10-18: «debe quedar desactivada»)."""
    modulos = opcional("modulos.v1")
    return await modulos.estado(mid) if modulos is not None else {"activo": False, "mensaje": APAGADA}


def pegado():
    """El lector de prompts pegados (503 si no está)."""
    p = opcional("pegado.v1")
    if p is None:
        raise HTTPException(503, "La lectura de lo pegado no está disponible.")
    return p


# --- el documento propio y las relaciones (P1b) ------------------------------------------------------------------


def _documentos():
    return opcional("documentos.v1")


def documentos():
    """«documentos.v1» para lo que no tiene otro camino (entregar un documento propio, crear el borrador): 503 sin él."""
    d = _documentos()
    if d is None:
        raise HTTPException(503, "Los documentos propios no están disponibles.")
    return d


async def breves(ids) -> dict[int, dict]:
    """{id: {id, numero, estado, asunto}} de los documentos propios; sin el módulo, vacío."""
    d = _documentos()
    return await d.breves(ids) if d is not None and ids else {}


async def documento_texto(doc_id: int) -> dict | None:
    """El documento propio con su cuerpo en texto llano ({numero, asunto, fecha, estado, parrafos, texto}), para el pedido
    original del análisis (2026-11-07); un Qillqasqa anterior sin `texto` da su breve."""
    d = _documentos()
    if d is None:
        return None
    try:
        return await d.texto(doc_id)
    except AttributeError:
        return (await d.breves([doc_id])).get(doc_id)


async def documento_citado(cita: dict) -> dict | None:
    d = _documentos()
    return await d.citado(cita) if d is not None else None


async def documento_por_expediente(expediente: str) -> dict | None:
    d = _documentos()
    return await d.por_expediente(expediente) if d is not None else None


async def documento_por_numero(numero: int) -> dict | None:
    d = _documentos()
    return await d.por_numero(numero) if d is not None else None


async def referencias_de_documentos() -> list[dict]:
    d = _documentos()
    return await d.referencias() if d is not None else []


async def respuesta_recibida(entrada_id: int, doc_id: int, fecha: str, texto: str, usuario_id: int | None) -> None:
    """El recibido contesta un oficio propio: relación y actuación en el seguimiento del oficio (después del commit;
    nunca hace fallar el registro)."""
    d = _documentos()
    if d is None:
        return
    try:
        await d.respuesta_recibida(entrada_id, doc_id, fecha, texto, usuario_id)
    except Exception:  # noqa: BLE001
        log.exception("No se pudo vincular el recibido %s con el oficio %s", entrada_id, doc_id)


async def relaciones_de(entidad: str) -> list[dict]:
    r = opcional("relaciones.v1")
    return await r.de(entidad) if r is not None else []


async def respuesta_retirada(entrada_id: int, doc_id: int) -> None:
    """Deshace `respuesta_recibida` (2026-10-28): la relación y la actuación salen del seguimiento del oficio (después
    del commit; un fallo se anota y no deshace nada)."""
    d = _documentos()
    if d is None or not hasattr(d, "respuesta_retirada"):
        return
    try:
        await d.respuesta_retirada(entrada_id, doc_id)
    except Exception:  # noqa: BLE001
        log.exception("respuesta_retirada falló (entrada %s, documento %s)", entrada_id, doc_id)


async def destinatarios_de(doc_id: int) -> dict | None:
    """Los destinatarios del documento propio, para llevar quién respondió y quién falta (2026-10-28)."""
    d = _documentos()
    return await d.destinatarios_de(doc_id) if d is not None and hasattr(d, "destinatarios_de") else None


async def esperan_respuesta() -> list[dict]:
    """Los documentos enviados que llevan plazo de respuesta, con sus destinatarios (2026-10-28); sin el módulo, ninguno."""
    d = _documentos()
    return await d.esperan_respuesta() if d is not None and hasattr(d, "esperan_respuesta") else []


async def registrar_relaciones(lista: list[dict]) -> None:
    """Registra en el grafo de Qillqa las relaciones de `lista` (las de `entradas.relacion_respuesta`), después del
    commit de Punku; un fallo se anota y no deshace nada."""
    r = opcional("relaciones.v1")
    if r is None:
        return
    for kw in lista:
        try:
            await r.registrar(**kw)
        except Exception:  # noqa: BLE001
            log.exception("No se pudo registrar la relación %s → %s", kw.get("origen"), kw.get("destino"))


async def quitar_relacion(origen: str, destino: str, tipo: str, contexto: str | None = None, fuente: str | None = None) -> None:
    r = opcional("relaciones.v1")
    if r is not None:
        await r.quitar(origen, destino, tipo, contexto=contexto, fuente=fuente)


# --- la biblioteca: la norma que llega como anexo (2026-11-18) ---------------------------------------------------


def norma_en_biblioteca(clave: str, sha256: str = "", tamano: int = 0) -> list[dict]:
    """Los libros de la biblioteca Calibre que son la norma `clave` o el mismo archivo: [{calibre_id, titulo, ruta,
    identico, por}], el idéntico primero; sin «biblioteca.v1» (o si falla), ninguno. Lee disco: llamarla fuera del bucle."""
    b = opcional("biblioteca.v1")
    if b is None:
        return []
    try:
        return list(b.norma(clave, sha256, tamano) or [])
    except Exception:  # noqa: BLE001 — sin biblioteca, la norma se guarda como cualquier anexo
        log.warning("La biblioteca no respondió por la norma «%s».", clave, exc_info=True)
        return []


def pdf_de_biblioteca(calibre_id: int) -> dict | None:
    """{calibre_id, titulo, ruta} del PDF de un libro de la biblioteca; None sin «biblioteca.v1» o si no lo tiene."""
    b = opcional("biblioteca.v1")
    if b is None:
        return None
    try:
        return b.pdf(int(calibre_id))
    except Exception:  # noqa: BLE001
        log.warning("La biblioteca no dio el PDF del libro %s.", calibre_id, exc_info=True)
        return None


# --- el chat: ¿el aviso de este recibido sigue en el grupo de Telegram? (2026-12-07) ------------------------------


async def copias_telegram(entidades) -> dict[str, list[dict]] | None:
    """{entidad: [copia]} de lo que el chat publicó en el grupo de Telegram, en UNA sola lectura para toda la página.

    El 2026-12-07 una secretaria marcó en Telegram Desktop la casilla de moderación que borra TODOS los mensajes del
    bot, y nadie supo de qué recibidos se había ido el aviso. El dato estaba anotado desde noviembre; esto es lo que lo
    trae a la bandeja. Cada copia: {mensaje_id, canal_id, tema, copia_id, enviado_en, quitado_en}.

    `None` (no `{}`) cuando el chat no puede contestar: sin «conversaciones.v1», sin esa operación todavía o si falla.
    La lista lo distingue a propósito: un `{}` significa «ninguno de estos salió al grupo», y `None`, «no se sabe», que
    se pinta sin marca y sin hueco en la fila."""
    claves = [str(e) for e in entidades or () if e]
    if not claves:
        return {}
    chat = opcional("conversaciones.v1")
    if chat is None:
        return None
    try:
        filas = await chat.copias_telegram(claves)
    except AttributeError:
        # El chat está, pero su versión todavía no ofrece esta operación: la marca no se pinta.
        return None
    except Exception:  # noqa: BLE001 — la bandeja se abre igual, sin la marca
        log.warning("El chat no respondió por las copias en el grupo de %s recibidos.", len(claves), exc_info=True)
        return None
    salida: dict[str, list[dict]] = {c: [] for c in claves}
    for fila in filas or ():
        clave = str((fila or {}).get("entidad") or "")
        if clave in salida:
            salida[clave].append(dict(fila))
    return salida
