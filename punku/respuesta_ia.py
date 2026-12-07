"""RESPONDER CON IA UN DOCUMENTO RECIBIDO (2026-11-16; `GET /api/entradas/{id}/respuesta-ia`, prompt 35).

Edison: «Responder» abría en Gestión documental un borrador con relaciones y referencias, pero sin asunto ni contenido
adecuados; la respuesta se redacta con ayuda de la IA que cada uno prefiera, con un prompt que lleve el contexto incluido o,
si el texto no está, pidiendo adjuntar los PDF.

Qillqa no llama a ningún modelo (la decisión del 2026-10-11 sigue): la web copia el `prompt_35_respuesta_a_documento_recibido`
(variante `respuesta` del formato `documento-administrativo`) y, debajo, este CONTEXTO; la persona trae el bloque y lo pega
en el borrador, que lo lee con el lector de siempre (PegarDocumento de Qillqasqa) y prellena el asunto y el cuerpo.

El contexto lleva lo que el borrador ya trae (el BLOQUE ACTUAL, con las claves del formato, para que la IA devuelva el mismo
destinatario y la misma referencia), la ficha del recibido, lo que pide y sus plazos, el oficio propio al que responde, los
casos y códigos, los archivos del envío con su texto, lo ya actuado y el texto leído del documento, con topes de largo para
que el prompt no se vuelva inmanejable. Las actuaciones (Qillqasqa) las suma la web, que las lee de su API.

Puro: lo prueba tests/test_respuesta_ia.py.
"""
from __future__ import annotations

import yaml

TEXTO_MAXIMO = 30_000      # el texto del documento principal
POR_ANEXO = 5_000          # el de cada archivo del envío
ANEXOS_EN_TOTAL = 15_000   # el de todos los archivos del envío juntos
SIN_TEXTO = ("Qillqa no pudo leer el texto de este documento (un escaneo sin OCR o una imagen). Adjunte el PDF del documento "
             "recibido, y sus anexos si importan, en este chat antes de pedir la respuesta.")


class _Literal(str):
    """Un texto que se vuelca en bloque (`cuerpo: |`)."""


class _Volcador(yaml.SafeDumper):
    pass


_Volcador.add_representer(_Literal, lambda d, v: d.represent_scalar("tag:yaml.org,2002:str", str(v), style="|"))


def bloque_actual(campos: dict) -> str:
    """El bloque `documento-administrativo` con lo que el borrador de respuesta trae (o traerá) desde la ficha: el tipo, el
    destinatario, el asunto provisional y la referencia. Un campo vacío no viaja, salvo el asunto. Puro."""
    datos: dict = {"tipo": "documento-administrativo", "version": 1, "tipo_documental": "oficio"}
    for clave in ("destinatario_tratamiento", "destinatario_nombre", "destinatario_cargo", "destinatario_institucion", "asunto",
                  "referencia"):
        valor = str((campos or {}).get(clave) or "").strip()
        if not valor and clave != "asunto":
            continue
        datos[clave] = [x.strip() for x in valor.splitlines() if x.strip()] if clave in ("destinatario_nombre", "referencia") else valor
    return yaml.dump(datos, Dumper=_Volcador, allow_unicode=True, sort_keys=False, width=1000)


def _fila(etiqueta: str, valor) -> str:
    v = str(valor or "").strip()
    return f"- {etiqueta}: {v}" if v else ""


def _fecha(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if len(iso or "") >= 10 and iso[4] == "-" else str(iso or "")


def _recorte(texto: str, tope: int) -> tuple[str, bool]:
    t = (texto or "").strip()
    return (t[:tope], len(t) > tope)


def lineas_pide(ficha: dict, extraccion: dict | None) -> list[str]:
    """Lo que pide el recibido y sus plazos, con lo que Qillqa ya sabe (la atención que se le dio, el plazo de atención, el
    tipo de respuesta si contesta un pedido nuestro y los plazos y montos que leyó la extracción). Puro."""
    salida = [x for x in (
        _fila("Atención que requiere", ficha.get("atencion_etiqueta")),
        _fila("Plazo de atención registrado", _fecha(ficha.get("plazo") or "")),
        _fila("Si contesta un pedido nuestro, cómo lo atiende", ficha.get("pedido_etiqueta")),
        _fila("Señal de lo que pide", ficha.get("pedido_senal")),
    ) if x]
    for a in ficha.get("ampliaciones") or []:
        salida.append(f"- Ya se pidió más plazo: {a.get('dias')} días hábiles, del {_fecha(a.get('antes') or '')} al {_fecha(a.get('plazo') or '')}")
    ext = extraccion or {}
    for p in (ext.get("plazos") or [])[:15]:
        cuando = _fecha(p.get("fecha") or "") or (f"{p['dias']} días {'hábiles' if p.get('tipo_dias') == 'habiles' else 'calendario' if p.get('tipo_dias') else ''}".strip()
                                                  if p.get("dias") else "")
        salida.append(f"- Plazo que fija el documento: {p.get('que') or 'sin decir para qué'}" + (f" ({cuando})" if cuando else "")
                      + (f". Cita: «{p['cita']}»" if p.get("cita") else ""))
    for m in (ext.get("montos") or [])[:15]:
        salida.append(f"- Monto que menciona: {m.get('concepto') or 'sin concepto'}: {m.get('texto') or m.get('monto')}"
                      + (f" (CUI {m['cui']})" if m.get("cui") else ""))
    return salida


def contexto(*, campos: dict, ficha: dict, extraccion: dict | None = None, pedido: dict | None = None,
             casos: list[dict] | None = None, codigos: list[dict] | None = None, anexos: list[dict] | None = None,
             vinculos: list[dict] | None = None, texto: str = "", hoy: str = "") -> dict:
    """El texto que va debajo del prompt 35 → {texto, con_texto}. `campos`: los del borrador (destinatario, asunto y
    referencia); `ficha`: la del recibido ya en palabras (remitente, cargo, entidad, asunto literal, resumen, fechas,
    atención, plazo); `pedido`: el oficio propio al que responde ({numero, asunto, fecha, estado, puntos, texto});
    `casos`: [{tipo_etiqueta, clave, titulo, situacion, resumen}]; `codigos`: [{etiqueta, valor}]; `anexos`: [{nombre,
    descripcion, documento, resumen, texto}]; `vinculos`: los documentos propios ya vinculados ({numero, asunto, estado,
    rol}); `texto`: el del documento principal leído por Qillqa. Puro."""
    l = ["", "---", "", "# Respuesta a un documento recibido (copiado desde Qillqa)", "",
         "## Bloque actual del borrador de respuesta (devuélvalo con estas mismas claves, con el asunto y el cuerpo nuevos)", "",
         "```yaml", bloque_actual(campos).rstrip(), "```",
         "", "## El documento recibido", ""]
    l += [x for x in (
        _fila("Registro en la Mesa de partes", ficha.get("registro")),
        _fila("Documento", ficha.get("documento")),
        _fila("Clase", ficha.get("clase_etiqueta")),
        _fila("Remitente", ficha.get("remitente")),
        _fila("Cargo del remitente", ficha.get("remitente_cargo")),
        _fila("Persona en el Directorio", ficha.get("persona")),
        _fila("Entidad", ficha.get("entidad")),
        _fila("Fecha del documento", _fecha(ficha.get("fecha_documento") or "")),
        _fila("Recibido el", _fecha(ficha.get("fecha_recepcion") or "")),
        _fila("Asunto (literal)", ficha.get("asunto")),
        _fila("Referencia que cita", ficha.get("referencia")),
        _fila("Resumen registrado", ficha.get("resumen")),
        _fila("Ubicación", ficha.get("ubicacion")),
    ) if x]
    pide = lineas_pide(ficha, extraccion)
    if pide:
        l += ["", "## Lo que pide y sus plazos", "", *pide]
    if pedido:
        l += ["", f"## El oficio nuestro al que responde: {pedido.get('numero') or 'documento propio'}", ""]
        l += [x for x in (_fila("Asunto", pedido.get("asunto")), _fila("Fecha", _fecha(pedido.get("fecha") or "")),
                          _fila("Estado", pedido.get("estado"))) if x]
        if pedido.get("puntos"):
            l += ["", "Lo que pedimos, punto por punto:", *[f"- {x}" for x in pedido["puntos"][:30]]]
        cuerpo, cortado = _recorte(pedido.get("texto") or "", 8_000)
        if cuerpo:
            l += ["", "<<<", cuerpo + ("\n[…texto recortado]" if cortado else ""), ">>>"]
    if casos:
        l += ["", "## Casos en que está (lo que el despacho ya sigue sobre el mismo asunto)", ""]
        for c in casos[:10]:
            l.append(f"- {c.get('tipo_etiqueta') or c.get('tipo') or 'Caso'}{' ' + c['clave'] if c.get('clave') else ''}: {c.get('titulo') or ''}"
                     + (f". Situación: {c['situacion']}" if c.get("situacion") else "")
                     + (f". {str(c['resumen'])[:300]}" if c.get("resumen") else ""))
    if codigos:
        vistos = list(dict.fromkeys(f"{c.get('etiqueta') or c.get('tipo')} {c.get('valor')}" for c in codigos))
        l += ["", "## Códigos que trae (CUI, proyectos de ley, expedientes)", "", "- " + ", ".join(vistos[:40])]
    if vinculos:
        l += ["", "## Lo ya actuado con documentos nuestros", ""]
        rol = {"respuesta": "respuesta", "traslado": "traslado a otra entidad", "consulta": "consulta antes de responder"}
        for v in vinculos[:15]:
            l.append(f"- {v.get('numero') or 'borrador sin número'} ({rol.get(v.get('rol') or 'respuesta', v.get('rol'))}, "
                     f"{str(v.get('estado') or '').lower()}): {v.get('asunto') or ''}")
    if anexos:
        l += ["", f"## Los archivos del mismo envío ({len(anexos)})", ""]
        usado = 0
        for a in anexos[:20]:
            cabeza = " · ".join(x for x in (a.get("documento"), a.get("descripcion"), str(a.get("resumen") or "")[:200]) if x)
            l.append(f"### {a.get('nombre') or 'archivo'}" + (f": {cabeza}" if cabeza else ""))
            resto = ANEXOS_EN_TOTAL - usado
            t, cortado = _recorte(a.get("texto") or "", min(POR_ANEXO, max(resto, 0)))
            if t:
                usado += len(t)
                l += ["<<<", t + ("\n[…texto recortado]" if cortado else ""), ">>>"]
            elif (a.get("texto") or "").strip():
                l.append("(se omite su texto: el prompt ya es largo; si importa, adjunte el archivo)")
            else:
                l.append("(sin texto legible: si importa, adjunte el archivo)")
    principal, cortado = _recorte(texto, TEXTO_MAXIMO)
    if principal:
        l += ["", "## Texto del documento leído por Qillqa (puede traer errores de OCR; si tiene el PDF, adjúntelo)", "",
              "<<<", principal + (f"\n[…se recortó: el documento sigue por {len((texto or '').strip()) - TEXTO_MAXIMO} caracteres más]" if cortado else ""),
              ">>>"]
    else:
        l += ["", "## Texto del documento", "", SIN_TEXTO]
    if hoy:
        l += ["", f"Fecha de hoy: {_fecha(hoy)}"]
    return {"texto": "\n".join(l).rstrip() + "\n", "con_texto": bool(principal)}
