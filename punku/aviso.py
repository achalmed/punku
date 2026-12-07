"""EL AVISO DEL CHAT, VISTO Y AJUSTADO ANTES DE REGISTRAR (2026-11-14, Edison: «una vista previa del aviso que saldrá al chat y a
Telegram, para ajustar antes de enviar: prioridad, acción, la naturaleza real, el tema del chat y el texto»; Qillqa
docs/plataforma/propuesta-registro-recibidos.md §4).

El aviso lo compone el anfitrión (Qillqa, `redaccion_chat.recibido`) con la ficha que da «recibidos.v1». Aquí:

- `claves(...)`: lo que la ficha del contrato suma para el aviso (naturaleza, a quién va dirigido, tipo de respuesta,
  delegación, acción y prioridad confirmadas, el texto escrito a mano); lo usan `contrato._ficha` y la vista previa (pura);
- `vista_previa(ficha)`: la ficha como está en pantalla → el texto que saldrá, por «redaccion.v1».`vista_previa_recibido`,
  y el tema (el que eligió la persona o el de la regla). Sin anfitrión que lo componga, `disponible: False`;
- `reenviar(...)` y lo programado: volver a enviarlo con los datos de hoy (2026-11-15);
- `gobierno_telegram()` y `quitar_de_telegram(...)`: quitar del grupo la copia de un aviso desde la ficha, sin tocar el
  recibido (2026-12-07).
"""
from __future__ import annotations

from types import SimpleNamespace

from punku import entradas as svc
from punku import registro as reg


def claves(extra: dict, dirigido: str = "", destinatarios_total=None, remitente: str = "", cargo: str = "") -> dict:
    """Las claves del aviso que viajan con la ficha del contrato (puras); lo que no consta, vacío."""
    extra = extra or {}
    naturaleza = str(extra.get("naturaleza") or "")
    respuesta = str(extra.get("respuesta_tipo") or "")
    finalidad = str(extra.get("dirigido_finalidad") or "")
    return {
        "naturaleza": naturaleza if naturaleza in svc.NATURALEZAS else "",
        "etiqueta_naturaleza": svc.ETIQUETA_NATURALEZA.get(naturaleza, ""),
        "dirigido": dirigido if dirigido in svc.DIRIGIDOS else "",
        "dirigido_finalidad": finalidad if finalidad in svc.FINALIDADES else "",
        "destinatarios_total": destinatarios_total if isinstance(destinatarios_total, int) else None,
        "respuesta_tipo": respuesta if respuesta in svc.RESPUESTA_TIPOS else "",
        "etiqueta_respuesta_tipo": svc.ETIQUETA_RESPUESTA_TIPO.get(respuesta, ""),
        "delegacion": reg.delegacion(extra, remitente, cargo),
        "accion_requerida": " ".join(str(extra.get("accion_requerida") or "").split())[:300],
        "aviso_prioridad": str(extra.get("aviso_prioridad") or "") if extra.get("aviso_prioridad") in svc.PRIORIDADES_AVISO else "",
        "aviso_accion": " ".join(str(extra.get("aviso_accion") or "").split())[:300],
        "aviso_texto": str(extra.get("aviso_texto") or "").strip()[:4000],
    }


_CAMPOS_TEMA = ("remitente", "remitente_cargo", "via", "departamento", "categoria", "pedido", "responde_a_documento_id",
                "texto", "documento")


def _vista(ficha: dict) -> SimpleNamespace:
    """La ficha de la pantalla con la forma de un recibido, para la regla del tema (pura)."""
    return SimpleNamespace(**{k: ficha.get(k) for k in _CAMPOS_TEMA}, ficha_extra=dict(ficha.get("ficha_extra") or {}))


def de_pantalla(ficha: dict, responsable: str = "") -> dict:
    """La ficha de la pantalla → la forma de `contrato._ficha` que lee el aviso (pura salvo el tema, que lee la config)."""
    from punku import remitente as rem
    from punku import temas

    extra = dict(ficha.get("ficha_extra") or {})
    elegido = str(extra.get("tema_chat") or "")
    tema = elegido if elegido in rem.TEMAS_CHAT else temas.de_la_regla(_vista(ficha)).tema
    pedido = str(ficha.get("pedido") or "")
    tipo = rem.tipo_valido(ficha.get("remitente_tipo") or extra.get("remitente_tipo"))
    t = lambda k: str(ficha.get(k) or "").strip()  # noqa: E731
    return {
        "id": None, "asunto": t("asunto") or t("documento") or "Asunto por completar", "documento": t("documento"),
        "clase": t("clase") or "otro", "via": t("via"), "remitente": t("remitente"), "remitente_cargo": t("remitente_cargo"),
        "remitente_persona_id": ficha.get("remitente_persona_id"), "remitente_institucion_id": ficha.get("remitente_institucion_id"),
        "fecha_documento": t("fecha_documento"), "fecha_recepcion": t("fecha_recepcion") or svc.hoy_lima(), "resumen": t("resumen"),
        "atencion": t("atencion") or "conocimiento", "plazo": ficha.get("plazo") or None, "std_numero": t("std_numero"),
        "responsable_id": ficha.get("responsable_id"), "responsable": responsable, "respuesta_documento_id": None,
        "tema_chat": tema, "responde_a_documento_id": ficha.get("responde_a_documento_id"),
        "pedido": pedido, "etiqueta_pedido": svc.ETIQUETA_PEDIDO.get(pedido, ""),
        "remitente_tipo": tipo, "remitente_departamento": rem.departamento_valido(ficha.get("remitente_departamento") or extra.get("remitente_departamento")),
        "remitente_membrete": " ".join(str(ficha.get("remitente_institucion") or extra.get("remitente_institucion") or "").split())[:300],
        **claves(extra, t("dirigido"), ficha.get("destinatarios_total"), t("remitente"), t("remitente_cargo")),
    }


async def vista_previa(ficha: dict) -> dict:
    """{disponible, texto, tema, tema_nombre, tema_regla, temas_chat}: el aviso tal como saldrá al registrar."""
    from tiqsi.modulo import opcional

    from punku import puertos
    from punku import remitente as rem
    from punku import temas
    from punku.config import config

    responsable = ""
    if ficha.get("responsable_id"):
        responsable = (await puertos.nombres_de([ficha["responsable_id"]])).get(int(ficha["responsable_id"]), "")
    datos = de_pantalla(ficha, responsable)
    dep = config.departamento_despacho
    regla = temas.de_la_regla(_vista(ficha)).tema
    salida = {"disponible": False, "texto": "", "tema": datos["tema_chat"], "tema_nombre": rem.nombre_tema(datos["tema_chat"], dep),
              "tema_regla": regla, "temas_chat": [{"clave": c, "nombre": rem.nombre_tema(c, dep)} for c in rem.TEMAS_CHAT]}
    redaccion = opcional("redaccion.v1")
    if redaccion is None or "vista_previa_recibido" not in dir(redaccion):
        return salida
    try:
        texto = await redaccion.vista_previa_recibido(datos)
    except Exception:  # noqa: BLE001 — una vista previa nunca tumba la ventana de registro
        import logging

        logging.getLogger("qillqa.entradas").exception("Mesa de Partes: no se pudo componer la vista previa del aviso")
        return salida
    # La prioridad AUTOMÁTICA es la de la regla: si la persona eligió otra, se compone también sin ella para nombrarla.
    regla_texto = texto or ""
    if datos.get("aviso_prioridad"):
        try:
            regla_texto = await redaccion.vista_previa_recibido({**datos, "aviso_prioridad": ""})
        except Exception:  # noqa: BLE001
            regla_texto = ""
    return {**salida, "disponible": True, "texto": texto or "", "prioridad_texto": prioridad_del_texto(regla_texto or "")}


def prioridad_del_texto(texto: str) -> str:
    """La prioridad que dice el aviso compuesto («🚦 *PRIORIDAD:* 🟡 MEDIA» → «Media»), para nombrar la automática junto a las
    opciones (2026-11-15, Edison: «Según el plazo» no se relacionaba con el «MEDIA» del texto); "" si no la dice (pura)."""
    import re

    m = re.search(r"PRIORIDAD:\*?\s*\S+\s+([A-ZÁÉÍÓÚÑ]+)", texto or "")
    return m.group(1).capitalize() if m else ""


# --- volver a enviar el aviso de un recibido ya registrado (2026-11-15) -------------------------------------------------------
# Edison: «un botón para volver a mandar a Telegram: abre la ventana de verificación del aviso para revisar y actualizar los datos
# antes de enviar, con opción de programar el envío y de citar o responder a un mensaje anterior». Lo compone y lo publica el
# anfitrión («redaccion.v1».reenviar_recibido); lo programado se guarda en el recibido (`ficha_extra.aviso_programado`) y lo
# manda `bucle_programados` a su hora.

PROGRAMADO = "aviso_programado"


def momento_programado(texto: str, ahora=None):
    """«2026-11-16T08:30» (hora de aquí) → datetime con zona; ValueError si no se entiende, ya pasó o está a más de 60 días."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    from punku.config import config

    zona = ZoneInfo(config.zona_horaria)
    ahora = ahora or datetime.now(zona)
    try:
        m = datetime.fromisoformat(str(texto).strip())
    except ValueError as e:
        raise ValueError("La fecha y hora del envío no se entienden.") from e
    m = m.replace(tzinfo=zona) if m.tzinfo is None else m.astimezone(zona)
    if m <= ahora + timedelta(minutes=1):
        raise ValueError("La hora del envío ya pasó: elija una hora futura o envíelo ahora.")
    if m > ahora + timedelta(days=60):
        raise ValueError("Se programa a lo sumo con 60 días de anticipación.")
    return m


async def reenviar(eid: int, tema: str = "", texto: str = "", responde_a_id: int | None = None) -> dict:
    """Publica de nuevo el aviso del recibido con los datos de hoy (o el texto escrito). LookupError sin anfitrión o sin chat."""
    from tiqsi.modulo import opcional

    from punku import contrato

    redaccion = opcional("redaccion.v1")
    if redaccion is None or "reenviar_recibido" not in dir(redaccion):
        raise LookupError("El aviso lo publica Qillqa: aquí no se puede volver a enviar.")
    ficha = await contrato.ficha(eid)
    if ficha is None:
        raise LookupError("El documento recibido no existe.")
    return await redaccion.reenviar_recibido(ficha, tema, texto, responde_a_id)


async def enviar_programados(ahora=None) -> list[int]:
    """Manda lo programado que ya toca. Cada uno se RECLAMA quitándolo del recibido en la misma sentencia (dos procesos, la
    API y la instancia de prueba, no lo mandan dos veces). Lo que falla queda anotado en la bitácora. → los ids enviados."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from sqlalchemy import select, update

    from punku import eventos
    from punku.config import config
    from punku.db import SesionPunku
    from punku.modelos import Entrada

    ahora = ahora or datetime.now(ZoneInfo(config.zona_horaria))
    enviados: list[int] = []
    async with SesionPunku() as sesion:
        pendientes = (await sesion.execute(select(Entrada.id, Entrada.ficha_extra).where(Entrada.ficha_extra.has_key(PROGRAMADO)))).all()
        for eid, extra in pendientes:
            p = dict((extra or {}).get(PROGRAMADO) or {})
            try:
                if datetime.fromisoformat(str(p.get("para"))) > ahora:
                    continue
            except (TypeError, ValueError):
                pass   # sin fecha válida: se manda ya, para no dejarlo colgado
            reclamado = (await sesion.execute(update(Entrada).where(Entrada.id == eid, Entrada.ficha_extra.has_key(PROGRAMADO))
                                              .values(ficha_extra=Entrada.ficha_extra.op("-")(PROGRAMADO)).returning(Entrada.id))).first()
            await sesion.commit()
            if reclamado is None:
                continue
            try:
                await reenviar(eid, str(p.get("tema") or ""), str(p.get("texto") or ""), p.get("responde_a_id"))
                enviados.append(eid)
                eventos.bitacora(sesion, p.get("por"), "entradas", f"Recibido {eid}: aviso programado enviado")
            except Exception as error:  # noqa: BLE001 — un envío que falla no detiene a los demás
                import logging

                logging.getLogger("qillqa.entradas").exception("Mesa de Partes: no salió el aviso programado del recibido %s", eid)
                eventos.bitacora(sesion, p.get("por"), "entradas", f"Recibido {eid}: el aviso programado no salió ({error})")
            await sesion.commit()
    return enviados


async def bucle_programados(intervalo: int = 60) -> None:
    """Cada minuto, lo programado que ya toca."""
    import asyncio
    import logging

    while True:
        try:
            await enviar_programados()
        except Exception:  # noqa: BLE001
            logging.getLogger("qillqa.entradas").exception("Mesa de Partes: falló la revisión de los avisos programados")
        await asyncio.sleep(intervalo)


# --- quitar del grupo de Telegram la copia de un aviso (2026-12-07) ----------------------------------------------------------
# El 2026-12-07, al querer borrar UN aviso del bot desde Telegram Desktop, se marcó «Delete all from Qillqa»: la casilla de
# moderación de Telegram borró TODOS los mensajes del bot en TODOS los temas. Ese menú no se puede cambiar, así que lo que
# Qillqa manda al grupo se gobierna desde la ficha del recibido (decisión de Edison). Quitar la copia NO TOCA NADA del
# recibido: el aviso sigue en el chat y el documento, igual. Lo hace el anfitrión («redaccion.v1», que a su vez se lo pide al
# chat); mientras el chat no sepa hacerlo, la ficha ofrece la acción apagada con su motivo y nunca da error.


async def _esperar(valor):
    """El resultado de una función del anfitrión, sea sincrónica o asíncrona."""
    import inspect

    return await valor if inspect.isawaitable(valor) else valor


async def gobierno_telegram() -> dict:
    """¿Se puede quitar desde aquí la copia que un aviso tiene en el grupo? → {puede, motivo}, para la línea de la ficha."""
    from tiqsi.modulo import opcional

    redaccion = opcional("redaccion.v1")
    if redaccion is None or "telegram_gobernable" not in dir(redaccion):
        return {"puede": False, "motivo": "El aviso lo publica Qillqa: desde aquí no se puede tocar su copia en Telegram."}
    try:
        r = dict(await _esperar(redaccion.telegram_gobernable()) or {})
    except Exception:  # noqa: BLE001
        import logging

        logging.getLogger("qillqa.entradas").exception("Mesa de Partes: no se pudo preguntar si Telegram se gobierna desde aquí")
        return {"puede": False, "motivo": "No se pudo consultar el estado del chat."}
    return {"puede": bool(r.get("puede")), "motivo": str(r.get("motivo") or "")}


async def quitar_de_telegram(eid: int, mensaje_id: int) -> dict:
    """Saca del grupo la copia del aviso `mensaje_id`, que tiene que ser uno de ESTE recibido. → {quitado, motivo}; nunca
    levanta por lo que el chat no pueda. ValueError si el aviso no es de este recibido."""
    from tiqsi.modulo import opcional

    redaccion = opcional("redaccion.v1")
    if redaccion is None or "quitar_de_telegram" not in dir(redaccion):
        return {"quitado": False, "motivo": "El aviso lo publica Qillqa: desde aquí no se puede tocar su copia en Telegram."}
    avisos = await _esperar(redaccion.avisos_de_recibido(f"entrada:{int(eid)}")) if "avisos_de_recibido" in dir(redaccion) else []
    if int(mensaje_id) not in {int(a["id"]) for a in avisos or []}:
        raise ValueError("Ese aviso no es de este documento recibido.")
    r = dict(await _esperar(redaccion.quitar_de_telegram(int(mensaje_id))) or {})
    return {"quitado": bool(r.get("quitado")), "motivo": str(r.get("motivo") or "")}
