"""EL CASO COMPLETO Y COMPARTIR UNA RESPUESTA (2026-11-14; api_hilo.py, modelos.EnvioRecibido y EnlaceCompartido).

Edison: tras una Semana de representación, una institución pidió ayuda; el despacho ofició a las entidades competentes y
estas respondieron. Al volver a la institución, desde el celular, costó encontrar la respuesta y compartirla (descargar,
buscar el número de la encargada, escribir el mensaje). Diseño: qillqa/docs/plataforma/propuesta-compartir-respuestas.md.

- El CASO COMPLETO es una lectura de lo que ya existe: el recibido que pidió (el pedido), los oficios nuestros que se
  vinculan a él (relaciones.v1, con su rol), las respuestas que les llegaron (`responde_a_documento_id`), los compromisos
  que se sacaron de cada una (acciones del caso con `fuente_ref = entrada:N`), los casos y la Semana que lo reúnen, y a
  quién se le devuelve (el remitente del pedido, con sus datos del Directorio).
- COMPARTIR arma el mensaje (editable) y, si se pide, un ENLACE TEMPORAL al PDF; cada salida (WhatsApp, el PDF por el
  menú del celular, correo, la mesa de partes de su institución, el enlace copiado) queda registrada.

Todo lo de este archivo es puro: lo prueba tests/test_compartir.py.
"""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo

VIAS = ("whatsapp", "pdf", "correo", "mesa_partes", "enlace", "tramite")   # «tramite»: en nuestra mesa virtual (C4)
ETIQUETA_VIA = {"whatsapp": "por WhatsApp", "pdf": "el PDF desde el celular", "correo": "por correo",
                "mesa_partes": "por su mesa de partes", "enlace": "con el enlace copiado"}
DIAS_ENLACE = (1, 7, 30)
LIMA = ZoneInfo("America/Lima")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
         "diciembre")


# --- el enlace temporal ----------------------------------------------------------------------------------------------

def token_nuevo() -> str:
    """32 bytes aleatorios en base64 para URL (43 caracteres)."""
    return secrets.token_urlsafe(32)


def huella(token: str) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


def token_valido(token: str) -> bool:
    """Forma de un token nuestro: lo demás ni se busca."""
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{40,64}", token or ""))


def vence(dias: int, ahora: datetime | None = None) -> datetime:
    """El vencimiento: a las 23:59 de Lima del último día (un enlace de 1 día dura hasta esta noche… de mañana)."""
    ahora = ahora or datetime.now(timezone.utc)
    dia = (ahora.astimezone(LIMA) + timedelta(days=max(1, int(dias)))).date()
    return datetime(dia.year, dia.month, dia.day, 23, 59, tzinfo=LIMA).astimezone(timezone.utc)


def vigente(vence_en: datetime | None, retirado_en: datetime | None, ahora: datetime | None = None) -> bool:
    ahora = ahora or datetime.now(timezone.utc)
    return retirado_en is None and vence_en is not None and vence_en > ahora


def fecha_larga(momento: datetime) -> str:
    """«21 de noviembre» (en Lima)."""
    d = momento.astimezone(LIMA)
    return f"{d.day} de {MESES[d.month - 1]}"


def ruta_publica(token: str) -> str:
    return f"/api/publico/compartido/{token}"


# --- el mensaje ------------------------------------------------------------------------------------------------------

def saludo(hora: int) -> str:
    return "Buenos días" if 5 <= hora < 12 else "Buenas tardes" if 12 <= hora < 19 else "Buenas noches"


def primer_nombre(nombre: str) -> str:
    """El trato del saludo: «Sra. Ana» no, «Ana» sí; sin nombre, nada (el saludo queda solo)."""
    palabras = [p for p in re.split(r"\s+", (nombre or "").strip()) if p and not p.endswith(".")]
    return palabras[0].capitalize() if palabras else ""


def mensaje(*, destinatario: str, remitente: str, documento: str, pedido: str, enlace: str, vence_texto: str,
            trabajador: str, hora: int, que_es: str = "respuesta") -> str:
    """El texto que se comparte, para editar antes de enviar (puro). Dice qué es (la respuesta de quién, su número), a qué
    pedido responde, dónde verla y hasta cuándo, y quién la manda."""
    nombre = primer_nombre(destinatario)
    lineas = [f"{saludo(hora)}{', ' + nombre if nombre else ''}."]
    # «Compartir» desde la cabecera de cualquier recibido (2026-11-15): un documento, no siempre una respuesta.
    que = "Le comparto el documento recibido" if que_es == "documento" else "Le comparto la respuesta recibida"
    if pedido:
        que += f" a su pedido «{pedido}»"
    datos = "; ".join(x for x in (documento, f"remite: {remitente}" if remitente else "") if x)
    if datos:
        que += f" ({datos})"
    lineas.append(que + ".")
    if enlace:
        lineas.append(f"Puede {'verlo' if que_es == 'documento' else 'verla'} aquí: {enlace}" + (f" (disponible hasta el {vence_texto})." if vence_texto else ""))
    lineas.append("Quedo atento a cualquier consulta. Saludos cordiales," + (f"\n{trabajador}" if trabajador else ""))
    return "\n\n".join(lineas)


def numero_whatsapp(texto: str) -> str:
    """Los dígitos para wa.me: un celular peruano (9 dígitos que empiezan en 9) va con 51; uno con + y código, tal cual
    (la misma regla que Gestión documental, mensajes_envio.numero_whatsapp)."""
    t = (texto or "").strip()
    d = re.sub(r"\D", "", t)
    if len(d) == 9 and d.startswith("9"):
        return "51" + d
    if len(d) == 11 and d.startswith("519"):
        return d
    if t.startswith("+") and 8 <= len(d) <= 15:
        return d
    return ""


def es_correo(texto: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", (texto or "").strip()))


def url_whatsapp(numero: str, texto: str) -> str:
    n = numero_whatsapp(numero)
    return f"https://wa.me/{n}?text={quote(texto)}" if n else f"https://wa.me/?text={quote(texto)}"


def url_correo(correo: str, asunto: str, texto: str) -> str:
    return f"mailto:{quote((correo or '').strip(), safe='@.+')}?subject={quote(asunto)}&body={quote(texto)}"


# --- a quién se le devuelve ------------------------------------------------------------------------------------------

def contactos(persona: dict | None, institucion: dict | None, mesa: dict | None) -> list[dict]:
    """Por dónde se le puede escribir al beneficiario, del dato más directo al más formal (puro): el celular y el correo
    de la persona (Directorio), el contacto que dejó en nuestra mesa virtual, y de su institución el correo y la mesa de
    partes virtual. → [{via, valor, etiqueta}] sin repetir."""
    salida, vistos = [], set()

    def poner(via: str, valor: str, etiqueta: str) -> None:
        v = (valor or "").strip()
        if v and (via, v.lower()) not in vistos:
            vistos.add((via, v.lower()))
            salida.append({"via": via, "valor": v, "etiqueta": etiqueta})

    p = persona or {}
    for campo in ("celular", "celular2"):
        if numero_whatsapp(p.get(campo) or ""):
            poner("whatsapp", p[campo], "Celular")
    for campo in ("email", "email_alterno"):
        if es_correo(p.get(campo) or ""):
            poner("correo", p[campo], "Correo")
    m = mesa or {}
    if numero_whatsapp(m.get("telefono") or ""):
        poner("whatsapp", m["telefono"], "Celular que dejó en la mesa virtual")
    if es_correo(m.get("correo") or ""):
        poner("correo", m["correo"], "Correo que dejó en la mesa virtual")
    i = institucion or {}
    if es_correo(i.get("email_mesa_partes") or ""):
        poner("mesa_partes", i["email_mesa_partes"], "Correo de su mesa de partes")
    if (i.get("url_mesa_partes") or "").startswith(("http://", "https://")):
        poner("mesa_partes", i["url_mesa_partes"], "Su mesa de partes virtual")
    if es_correo(i.get("email") or ""):
        poner("correo", i["email"], "Correo de la institución")
    if numero_whatsapp(i.get("telefono") or ""):
        poner("whatsapp", i["telefono"], "Celular de la institución")
    return salida


# --- el caso completo ------------------------------------------------------------------------------------------------

def pedidos_de_relaciones(relaciones: list[dict], doc_id: int) -> list[int]:
    """Los recibidos que motivaron un oficio nuestro: los `entrada:N` relacionados con `doc:{doc_id}`, salvo los que lo
    RESPONDEN (`entrada:N → doc:D`, tipo «responde»). Puro."""
    salida = []
    yo = f"doc:{doc_id}"
    for r in relaciones:
        if r.get("origen", "").startswith("entrada:") and r.get("destino") == yo and r.get("tipo") == "responde":
            continue
        otro = r.get("destino") if r.get("origen") == yo else r.get("origen") if r.get("destino") == yo else ""
        if otro and otro.startswith("entrada:") and otro[8:].isdigit() and int(otro[8:]) not in salida:
            salida.append(int(otro[8:]))
    return salida


def semanas_de(relaciones: list[dict], refs_de_casos: list[str]) -> list[int]:
    """Las Semanas de representación (`sr:N`) que tocan el pedido, por sus relaciones o por sus casos. Puro."""
    salida = []
    for ref in [*(r.get("origen", "") for r in relaciones), *(r.get("destino", "") for r in relaciones), *refs_de_casos]:
        if ref.startswith("sr:") and ref[3:].isdigit() and int(ref[3:]) not in salida:
            salida.append(int(ref[3:]))
    return salida


def resumen_respuestas(oficios: list[dict]) -> dict:
    """{respondieron, faltan, respuestas} del caso entero (puro)."""
    respondieron = sum(o.get("respondieron", 0) for o in oficios)
    faltan = sum(o.get("faltan", 0) for o in oficios)
    n = len({r["id"] for o in oficios for d in (o.get("destinatarios") or []) + (o.get("copias") or [])
             for r in d.get("respuestas") or []} | {r["id"] for o in oficios for r in o.get("sin_asignar") or []})
    return {"respondieron": respondieron, "faltan": faltan, "respuestas": n}
