"""EL MOTOR DE ANÁLISIS DOCUMENTAL (2026-11-07; el segundo nivel de la IA; api_analisis.py, prompt 26).

Edison: «un sistema general de análisis documental que reconozca el tipo de información y aplique el procedimiento
especializado correspondiente»; «la IA debe utilizar el contexto de la ficha y los documentos relacionados: no debe
analizar cada documento como si fuera un archivo aislado».

Cómo funciona, sin que Qillqa llame a ningún modelo (la decisión del 2026-10-11 sigue: la persona usa la IA que prefiera):

1. El PERFIL sale de la tipología (`tipologia.perfil_de`: el del tipo documental, o el de su categoría); la persona lo
   cambia si quiere.
2. Qillqa arma el CONTEXTO (`contexto`): el perfil y lo que debe establecer, los campos del caso que puede proponer
   actualizar, la ficha del documento y sus códigos, el caso al que pertenece con su situación oficial, sus documentos,
   sus acciones pendientes y los análisis anteriores, y el texto leído del documento. El prompt 26 + el contexto se
   copian juntos.
3. Lo que devuelve la IA (bloque `analisis-documental`) se pega, se lee por «pegado.v1» y se GUARDA como análisis con su
   texto íntegro (trazabilidad); `propuesta` lo compara con el caso: qué cambia, con qué certeza y de dónde.
4. Una persona acepta, fila por fila, lo que va a la ficha del caso, a sus acciones o a sus códigos (`aplicar`): cada
   cambio queda en el historial del caso con la fuente `analisis:N`. La situación OFICIAL nunca la toca un análisis.

Puras: `contexto`, `propuesta` y `campos_del_caso` (tests/test_analisis.py).
"""
from __future__ import annotations

from punku import tipologia

FORMATO = "analisis-documental"
# Lo que el análisis puede proponer de los campos comunes del caso (además de los de su tipo). Nunca `situacion`.
COMUNES = {"titulo": "Título", "entidad": "Entidad", "departamento": "Departamento", "provincia": "Provincia",
           "distrito": "Distrito", "resumen": "Resumen"}
# Cuánto texto del documento viaja en el contexto (el resto lo lee la IA del PDF que se le adjunta).
TEXTO_MAXIMO = 45_000


def campos_del_caso(tipo_caso: str) -> dict[str, str]:
    """{clave: etiqueta} de lo que un análisis puede proponer actualizar en un caso de ese tipo."""
    return {**COMUNES, **((tipologia.casos().get(tipo_caso) or {}).get("campos") or {})}


def _linea(etiqueta: str, valor) -> str:
    v = valor if isinstance(valor, str) else ("; ".join(map(str, valor)) if isinstance(valor, (list, tuple)) else str(valor or ""))
    return f"- {etiqueta}: {v.strip()}" if v and v.strip() else ""


def contexto(perfil: str, documento: dict, codigos: list[dict], caso: dict | None, documentos_caso: list[dict],
             acciones: list[dict], anteriores: list[dict], texto: str, tipo_caso_sugerido: str = "",
             anexos: list[dict] | None = None, pedido: dict | None = None, inteligencia: dict | None = None) -> str:
    """El bloque de contexto que va debajo del prompt del perfil (puro). `documento`: la ficha del archivo que se
    analiza; `caso`: el caso al que pertenece (o None); los demás, ya resumidos por quien llama. Desde el 2026-11-07 (la
    colección de prompts especializados) el contexto lleva, según lo que el perfil `necesita`: los `anexos` del envío con
    su ficha ({nombre, descripcion, tipo_documental, documento, resumen}), el `pedido` original de la entidad al que
    responde ({numero, asunto, fecha, puntos}) y lo que sabe `inteligencia` Legislativa del documento ({normas: [{legible,
    vigencia, titulo}], proyectos: [{numero, titulo, estado}], clase_nombre})."""
    p = tipologia.perfiles().get(perfil) or tipologia.perfiles().get("general") or {}
    tipo_caso = (caso or {}).get("tipo") or tipo_caso_sugerido
    l = ["", "---", "", "## CONTEXTO DE QILLQA (datos del sistema; no los cambies, úsalos)", "",
         f"**Perfil del análisis:** `{perfil}`: {p.get('etiqueta', perfil)}.",
         "Este perfil debe establecer: " + "; ".join(p.get("establece") or []) + "."]
    if tipo_caso:
        campos = campos_del_caso(tipo_caso)
        l += ["", f"**Campos del caso que puedes proponer en `actualizar`** (tipo `{tipo_caso}`): "
              + ", ".join(f"`{k}` ({v})" for k, v in campos.items()) + ". Nunca la situación oficial."]
    l += ["", "### El documento que se analiza", ""]
    l += [x for x in (_linea(k, documento.get(c)) for k, c in (
        ("Registro", "registro"), ("Archivo", "archivo"), ("Documento", "documento"), ("Materia", "tipo_documental"),
        ("Remitente", "remitente"), ("Cargo", "remitente_cargo"), ("Fecha del documento", "fecha_documento"),
        ("Fecha de recepción", "fecha_recepcion"), ("Asunto", "asunto"), ("Referencia", "referencia"),
        ("Resumen registrado", "resumen"), ("Responde a nuestro documento", "responde_a"), ("Ubicación", "ubicacion"))) if x]
    if codigos:
        l.append("- Códigos que leyó Qillqa: " + ", ".join(f"{c.get('etiqueta') or c['tipo']} {c['valor']}" for c in codigos))
    if caso:
        l += ["", f"### El caso al que pertenece: {caso.get('tipo_etiqueta', caso.get('tipo'))}"
              + (f" {caso['clave']}" if caso.get("clave") else ""), ""]
        l += [x for x in (_linea("Título", caso.get("titulo")), _linea("Entidad", caso.get("entidad")),
                          _linea("Situación OFICIAL registrada", (f"{caso['situacion']} (fuente: {caso.get('situacion_fuente') or 'sin fuente'})"
                                                                  if caso.get("situacion") else "")),
                          _linea("Resumen del caso", caso.get("resumen"))) if x]
        for k, v in (caso.get("datos") or {}).items():
            etiqueta = campos_del_caso(caso.get("tipo", "")).get(k, k)
            if v:
                l.append(f"- {etiqueta} (`{k}`): {v}")
        if documentos_caso:
            l += ["", "Documentos del caso, del más reciente al más antiguo:"]
            for d in documentos_caso[:25]:
                l.append(f"- {d.get('fecha') or 's/f'} · {d.get('titulo') or ''}" + (f" ({d['detalle']})" if d.get("detalle") else "")
                         + (f". {str(d['resumen'])[:300]}" if d.get("resumen") else ""))
        if acciones:
            l += ["", "Acciones pendientes del caso:"]
            l += [f"- {a.get('tipo_etiqueta', a.get('tipo'))}: {a.get('descripcion')}" + (f" (plazo {a['plazo']})" if a.get("plazo") else "")
                  for a in acciones[:20]]
        if anteriores:
            l += ["", "Análisis anteriores (para no repetir y para decir qué cambia):"]
            l += [f"- {a.get('creado_en', '')[:10]} · {a.get('perfil')}: {str(a.get('resumen') or '')[:400]}" for a in anteriores[:8]]
    else:
        l += ["", "### Caso", "", "Este documento aún no está en ningún caso de Qillqa. Si trae la clave de uno (un CUI, un proyecto "
              "de ley), dila en `caso_tipo` y `caso_clave`; Qillqa buscará la ficha antes de proponer crear otra."]
    necesita = set(p.get("necesita") or [])
    if anexos and ("anexos" in necesita or "paquete" in necesita or len(anexos) > 0 and perfil == "paquete_documental"):
        l += ["", f"### Los archivos del mismo envío ({len(anexos)} anexos; cada uno con la ficha que ya tiene)", ""]
        for a in anexos[:40]:
            partes = [a.get("documento") or "", a.get("tipo_documental") or "", a.get("descripcion") or "", (a.get("resumen") or "")[:200]]
            l.append(f"- {a.get('nombre') or 'archivo'}: " + " · ".join(x for x in partes if x))
    if pedido and "pedido_original" in necesita:
        l += ["", f"### El pedido original de la entidad al que responde: {pedido.get('numero') or 'documento propio'}", ""]
        l += [x for x in (_linea("Asunto", pedido.get("asunto")), _linea("Fecha", pedido.get("fecha")), _linea("Estado", pedido.get("estado"))) if x]
        if pedido.get("puntos"):
            l += ["Lo que se pidió, punto por punto:"] + [f"- {x}" for x in pedido["puntos"][:30]]
        if pedido.get("texto"):
            l += ["", "<<<", str(pedido["texto"])[:8000], ">>>"]
    if inteligencia and ("inteligencia" in necesita or inteligencia.get("proyectos") or perfil in ("legislativo", "fiscalizacion", "caso_juridico")):
        l += ["", "### Lo que sabe Yachay de este documento (datos del sistema, no del documento)", ""]
        if inteligencia.get("clase_nombre"):
            l.append(f"- Clase del documento según sus señales: {inteligencia['clase_nombre']}")
        for pr in inteligencia.get("proyectos") or []:
            l.append(f"- Proyecto de ley {pr.get('numero')}: {pr.get('titulo') or ''} · estado según el Congreso: {pr.get('estado') or 'sin dato'}"
                     + (f" ({pr.get('fecha')})" if pr.get("fecha") else ""))
        for n in (inteligencia.get("normas") or [])[:25]:
            l.append(f"- Cita la {n.get('legible')}" + (f", {n['titulo'][:120]}" if n.get("titulo") else "") + f" · vigencia según el acervo: {n.get('vigencia') or 'sin dato'}")
        if not (inteligencia.get("proyectos") or inteligencia.get("normas")):
            l.append("- Sin normas ni proyectos de ley reconocidos en este documento.")
    t = (texto or "").strip()
    if t:
        recorte = t[:TEXTO_MAXIMO]
        l += ["", "### Texto del documento leído por Qillqa (puede traer errores de OCR; si tienes el archivo, manda el archivo)", "",
              "<<<", recorte, ">>>" + (f"\n(Se recortó: el documento sigue por {len(t) - TEXTO_MAXIMO} caracteres más.)" if len(t) > TEXTO_MAXIMO else "")]
    else:
        l += ["", "### Texto del documento", "", "Qillqa no pudo leer texto (un escaneo sin OCR o una imagen): analiza el archivo adjunto."]
    return "\n".join(l) + "\n"


def propuesta(valores: dict, caso: dict | None) -> dict:
    """Lo que el análisis propone frente al caso (puro): cada actualización con su valor actual, su etiqueta, su certeza
    y su fuente; si el campo no es del caso, queda aparte (no se aplica); las acciones y los códigos, numerados."""
    tipo_caso = (caso or {}).get("tipo") or valores.get("caso_tipo") or ""
    campos = campos_del_caso(tipo_caso) if tipo_caso and tipo_caso != "ninguno" else dict(COMUNES)
    filas, ajenas = [], []
    for i, a in enumerate(valores.get("actualizar") or []):
        campo = str(a.get("campo") or "").strip()
        if campo not in campos:
            ajenas.append({**a, "indice": i})
            continue
        actual = (caso or {}).get(campo) if campo in COMUNES else ((caso or {}).get("datos") or {}).get(campo)
        propuesto = str(a.get("valor") or "").strip()
        filas.append({"indice": i, "campo": campo, "etiqueta": campos[campo], "actual": actual or "", "propuesto": propuesto,
                      "certeza": a.get("certeza") or "inferido", "fuente": a.get("fuente") or "",
                      "estado": "igual" if str(actual or "").strip() == propuesto else ("nuevo" if not actual else "distinto")})
    return {
        "perfil": valores.get("perfil", "general"),
        "naturaleza": valores.get("naturaleza", ""),
        "caso_tipo": valores.get("caso_tipo") or "",
        "caso_clave": str(valores.get("caso_clave") or "").strip(),
        "actualizaciones": filas,
        "ajenas": ajenas,
        "acciones": [{**a, "indice": i} for i, a in enumerate(valores.get("acciones") or [])],
        "identificadores": valores.get("identificadores") or [],
        "decision_formal": valores.get("naturaleza") == "decide",
    }
