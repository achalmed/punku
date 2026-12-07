"""CASOS: las fichas que reúnen los documentos de un mismo asunto (2026-11-07; modelos.Caso, api_casos.py).

Edison: «la secretaria debe poder ingresar el CUI, abrir la ficha del proyecto y encontrar toda la información que Qillqa
haya sistematizado»; «no quiero que la IA cree registros duplicados innecesariamente: debe buscar primero si existen».

- Un caso tiene un TIPO de la tipología (`tipologia.yml`, `casos:`) y, si el tipo la tiene, una CLAVE: el identificador
  que lo localiza (el CUI de un proyecto de inversión, el número de un proyecto de ley). Hay a lo sumo un caso por (tipo,
  clave): buscar la ficha por su clave nunca crea otra.
- La ficha por clave existe aunque nadie la haya creado: `por_clave` junta los recibidos que traen ese identificador y
  propone crearla; crearla la hace una persona.
- La REGLA solo vincula un recibido a un caso que ya existe y por un identificador VERIFICABLE (el mismo CUI, el mismo
  proyecto de ley), nunca por un texto parecido (`vinculos_por_regla`); el prompt y la persona proponen lo demás.
- Lo que cambia en un caso queda en su historial con su fuente (`persona`, `analisis:N`, `regla`). La situación OFICIAL
  solo la pone una persona con su fuente: un documento que pide archivar, modificar o continuar se registra como acción
  (`solicitud_archivo`…), no como situación.

Las funciones puras (lo que se vincula, lo que se propone, el historial de un cambio) las prueba tests/test_casos.py.
"""
from __future__ import annotations

import re

from datetime import datetime, timezone

from punku import identificadores as idents
from punku import tipologia

ESTADOS = ("abierto", "en_seguimiento", "cerrado")
SEMAFOROS = ("", "verde", "ambar", "rojo")
TIPOS_ACCION = ("accion", "compromiso", "pedido", "verificacion", "solicitud_modificacion", "solicitud_archivo",
                "solicitud_continuidad", "observacion", "reiterar", "oficiar")
ETIQUETA_ACCION = {
    "accion": "Acción de la entidad", "compromiso": "Compromiso", "pedido": "Pedido recibido", "verificacion": "Por verificar",
    "solicitud_modificacion": "Solicitud de modificación", "solicitud_archivo": "Solicitud de archivo",
    "solicitud_continuidad": "Solicitud de continuidad", "observacion": "Observación", "reiterar": "Reiterar el pedido",
    "oficiar": "Oficio por emitir",
}
ESTADOS_ACCION = ("pendiente", "hecha", "descartada")
ROLES = ("documento", "antecedente", "respuesta", "anexo", "informe_tecnico", "expediente_tecnico", "oficio_enviado",
         "solicitud", "actividad", "otro")
# Los campos comunes de un caso que se editan (los demás son `datos`, según su tipo).
CAMPOS = ("titulo", "entidad", "institucion_id", "departamento", "provincia", "distrito", "estado", "semaforo",
          "situacion", "situacion_fuente", "resumen", "nota")


def tipo_valido(tipo: str) -> bool:
    return tipo in tipologia.casos()


def clave_de_tipo(tipo: str) -> str:
    """El tipo de identificador que es la clave de un tipo de caso ('' si no tiene)."""
    return str((tipologia.casos().get(tipo) or {}).get("clave") or "")


def tipos_por_identificador() -> dict[str, str]:
    """{tipo de identificador: tipo de caso} para los casos cuya clave basta para proponerlos y vincular solos (cui →
    proyecto_inversion…). Los de `por_codigo: false` no: una norma se cita en casi todo (2026-11-14)."""
    return {c["clave"]: t for t, c in tipologia.casos().items() if c.get("clave") and c.get("por_codigo", True) is not False}


# --- LA REGLA QUE PROPONE EL CASO (2026-11-14, Edison: «todos los tipos que le sirvan al despacho los próximos cinco años»;
# qillqa docs/plataforma/propuesta-tipos-de-caso.md) ------------------------------------------------------------------
# Pesa, por cada tipo de caso, lo que dicen el registro (el prompt 13 propone `tipo_caso`), la materia del recibido
# (`tipologia.caso_de`) y las señales del tipo en el asunto (el doble) y en el resumen o el texto. Los tipos con clave
# necesitan su código (el CUI, el número del proyecto de ley, el oficio del pedido, la ley de la que trata); sin él ceden al
# tipo que los reemplaza (`sin_clave`), y un tipo sin clave cede al que la tiene si el recibido trae su código (`cede_a`).
# Propone; nunca crea: crear o sumar lo hace una persona (o la reclasificación, con el «sí» de Edison).
UMBRAL_CASO = 2          # puntos mínimos para proponer un tipo (una señal en el asunto, la materia o el prompt)
_PESO_PROMPT, _PESO_MATERIA, _PESO_PEDIDO = 6, 2, 6
# Lo que es agenda o cortesía no abre un caso por su materia (sí por una señal propia: «Invitación… a la conmemoración de las
# víctimas» es derechos humanos).
_AGENDA = re.compile(r"^(invitacion|invita|citacion|convocatoria|agradecimiento|saludo|felicita)")


def _senales_de(senales, asunto_p: str, cuerpo_p: str) -> tuple[int, str]:
    """(puntos, la señal más larga) de una lista de señales: tres por cada una en el asunto, una en el resumen o el texto.
    Con `cuerpo_p` vacío solo cuenta el asunto."""
    puntos, primera = 0, ""
    for s in senales or ():
        s = tipologia._plano(s)
        if not s:
            continue
        patron = re.compile(rf"\b{re.escape(s)}\b")
        if patron.search(asunto_p):
            puntos, primera = puntos + 3, max(primera, s, key=len)
        elif cuerpo_p and patron.search(cuerpo_p):
            puntos, primera = puntos + 1, max(primera, s, key=len)
    return puntos, primera


def _nombra(ident: str, valor: str, texto_p: str) -> bool:
    """¿El texto (plano) nombra ese código? Un proyecto de ley por su número y su año en cualquier forma («3883-22»,
    «00012-2026-2031-CD», «N.° 12/2026»); un CUI o una norma, por sus cifras (puro)."""
    if not texto_p or not valor:
        return False
    if ident == "pl":
        num, _, anio = valor.partition("-")
        if not num.isdigit() or not re.search(rf"(?<!\d)0*{int(num)}(?!\d)", texto_p):
            return False
        return not anio or anio in texto_p or bool(re.search(rf"(?<!\d)0*{int(num)}\s+{anio[2:]}(?!\d)", texto_p))
    cifras = re.sub(r"\D", "", valor)
    return bool(cifras) and bool(re.search(rf"(?<!\d){cifras}(?!\d)", texto_p))


def _claves_del_asunto(ident: str, asunto: str, resumen: str, codigos: dict[str, list[str]]) -> list[str]:
    """Los códigos de tipo `ident` de los que TRATA el recibido (puro): los que nombra el asunto o, si no, el resumen. Los
    demás que trae el texto son antecedentes (un proyecto de ley archivado que cita un pedido de moción): esos los propone
    la regla de los códigos, no esta. Un pedido es el oficio propio al que responde; un CUI único, el del documento."""
    if ident == "pedido":
        return codigos.get("pedido", [])
    todos = codigos.get(ident, [])
    for texto in (asunto, resumen):
        texto_p = tipologia._plano(texto)
        hallados = [v for v in todos if _nombra(ident, v, texto_p)]
        if not hallados and ident == "norma":   # la ley del asunto aunque el registro no la guardara como código
            hallados = [x["valor"] for x in idents.extraer(texto or "") if x.get("tipo") == "norma" and x.get("valor")]
        if hallados:
            return list(dict.fromkeys(hallados))
    return todos if ident == "cui" and len(todos) == 1 else []


def _menciona(palabras, asunto_p: str, cuerpo_p: str) -> bool:
    """¿El asunto o el resumen dicen alguna de `palabras` (comienzo de palabra)? Sin lista, sí (puro)."""
    if not palabras:
        return True
    patron = re.compile(r"\b(" + "|".join(re.escape(tipologia._plano(x)) for x in palabras) + ")")
    return bool(patron.search(asunto_p) or patron.search(cuerpo_p[:1500]))


def proponer_casos(*, asunto: str = "", resumen: str = "", texto: str = "", tipo_documental: str = "", clase: str = "",
                   categoria: str = "", pedido: str = "", identificadores=(), propuesto: str = "", clave_pedido: str = "",
                   ya_en: frozenset | set = frozenset(), cuantos: int = 3) -> list[dict]:
    """Los tipos de caso que se proponen para un recibido, del más probable al menos: [{tipo, etiqueta, clave, motivo,
    fuente, puntos, principal}] (puro salvo la lectura de la tipología). `propuesto`: el `tipo_caso` del prompt 13;
    `clave_pedido`: el número del oficio propio al que responde (si responde a un pedido); `ya_en`: los tipos de caso en
    que ya está (no se vuelven a proponer). Sin puntos suficientes, []."""
    defs = tipologia.casos()
    asunto_p = tipologia._plano(asunto)
    cuerpo_p = tipologia._plano(f"{resumen}\n{(texto or '')[:4000]}")
    codigos: dict[str, list[str]] = {}
    for x in identificadores or ():
        if x.get("valor"):
            codigos.setdefault(str(x.get("tipo") or ""), [])
            if x["valor"] not in codigos[x.get("tipo")]:
                codigos[x.get("tipo")].append(x["valor"])
    if clave_pedido:
        codigos["pedido"] = [clave_pedido, *[v for v in codigos.get("pedido", []) if v != clave_pedido]]
    puntos: dict[str, int] = {}
    motivos: dict[str, list[tuple[int, str, str]]] = {}

    def sumar(t: str, n: int, motivo: str, fuente: str) -> None:
        if t not in defs or t == "general" or n <= 0:
            return
        puntos[t] = puntos.get(t, 0) + n
        motivos.setdefault(t, []).append((n, motivo, fuente))

    if propuesto:
        sumar(propuesto, _PESO_PROMPT, "lo propuso el registro", "prompt")
    if pedido and clave_pedido:
        sumar("pedido_informacion", _PESO_PEDIDO, f"responde al pedido {clave_pedido}", "codigo")
    por_materia = tipologia.caso_de(tipo_documental, categoria, clase, pedido)
    if por_materia and not _AGENDA.match(asunto_p):
        de_que = tipologia.etiqueta_tipo(tipo_documental) if tipo_documental else (clase or categoria)
        sumar(por_materia, _PESO_MATERIA, f"su materia es «{de_que}»", "materia")
    por_senal: dict[str, tuple[int, int]] = {}
    agenda = bool(_AGENDA.match(asunto_p))     # una invitación abre caso solo por lo que dice su asunto
    for t, d in defs.items():
        n, senal = _senales_de(d.get("senales"), asunto_p, "" if agenda else cuerpo_p)
        if n:
            por_senal[t] = (n, len(senal))
            sumar(t, n, f"dice «{senal}»", "senal")
    orden = list(defs)
    # A igual puntaje gana el que más dice el documento (sus señales, la más específica) sobre el que solo da la materia.
    candidatos = sorted(puntos, key=lambda t: (-puntos[t], *(-x for x in por_senal.get(t, (0, 0))), orden.index(t)))
    salida: list[dict] = []
    vistos: set[tuple[str, str]] = set()

    def poner(t: str, clave: str, motivo: str, fuente: str, n: int) -> None:
        if (t, clave) in vistos or t in ya_en:
            return
        vistos.add((t, clave))
        salida.append({"tipo": t, "etiqueta": defs[t].get("etiqueta", t), "clave": clave, "motivo": motivo, "fuente": fuente,
                       "puntos": n, "principal": not salida})

    for t in candidatos:
        n = puntos[t]
        if n < UMBRAL_CASO:
            break
        d = defs[t]
        lista = sorted(motivos[t], key=lambda m: -m[0])
        motivo = "; ".join(dict.fromkeys(m[1] for m in lista[:2]))
        fuente = lista[0][2]
        # Un tipo sin clave cede al que la tiene si el recibido trae su código (con CUI es el proyecto de inversión).
        cedido = [(c, v) for c in d.get("cede_a") or () for v in _claves_del_asunto(clave_de_tipo(c), asunto, resumen, codigos)]
        if cedido:
            for c, v in cedido:
                poner(c, v, f"trae el {idents.etiqueta(clave_de_tipo(c))} {v} ({motivo})", "codigo", n)
            continue
        ident = clave_de_tipo(t)
        if not ident:
            poner(t, "", motivo, fuente, n)
            continue
        valores = _claves_del_asunto(ident, asunto, resumen, codigos)
        if valores:
            for v in valores[:1 if ident == "norma" else 2]:
                poner(t, v, f"{motivo}; trata del {idents.etiqueta(ident).lower()} {v}", fuente, n)
        elif d.get("sin_clave") in defs and _menciona(d.get("sin_clave_si"), asunto_p, cuerpo_p):
            poner(d["sin_clave"], "", f"{motivo}; sin {idents.etiqueta(ident).lower()} en el asunto", fuente, n)
        if len(salida) >= cuantos:
            break
    return salida[:cuantos]


def normalizar_clave(tipo: str, clave: str) -> str:
    ident = clave_de_tipo(tipo)
    return idents.normalizar(ident, clave) if ident else (clave or "").strip()[:120]


def vinculos_por_regla(identificadores: list[dict], casos_existentes: dict[tuple[str, str], int]) -> list[dict]:
    """Los vínculos que la REGLA hace sola: cada identificador del recibido que es la clave de un caso que YA existe
    (`casos_existentes`: {(tipo de caso, clave): id}). → [{caso_id, motivo}] sin repetir (puro)."""
    por_ident = tipos_por_identificador()
    salida, vistos = [], set()
    for x in identificadores:
        tipo_caso = por_ident.get(x.get("tipo", ""))
        if not tipo_caso:
            continue
        cid = casos_existentes.get((tipo_caso, x.get("valor", "")))
        if cid and cid not in vistos:
            vistos.add(cid)
            salida.append({"caso_id": cid, "motivo": f"el mismo {idents.etiqueta(x['tipo'])}: {x['valor']}"})
    return salida


def propuestas_de_caso(identificadores: list[dict], casos_existentes: dict[tuple[str, str], int]) -> list[dict]:
    """Los casos que se PROPONE crear: cada identificador que sería clave de un caso que aún no existe (puro)."""
    por_ident = tipos_por_identificador()
    salida, vistos = [], set()
    for x in identificadores:
        tipo_caso = por_ident.get(x.get("tipo", ""))
        if not tipo_caso or (tipo_caso, x.get("valor", "")) in casos_existentes or (tipo_caso, x["valor"]) in vistos:
            continue
        vistos.add((tipo_caso, x["valor"]))
        salida.append({"tipo": tipo_caso, "clave": x["valor"], "etiqueta": tipologia.casos()[tipo_caso].get("etiqueta", tipo_caso),
                       "motivo": f"trae el {idents.etiqueta(x['tipo'])} {x['valor']}"})
    return salida


def cambios(caso, nuevos: dict, datos_nuevos: dict | None = None) -> list[tuple[str, str, str]]:
    """[(campo, antes, después)] de lo que cambia en un caso (puro): los campos comunes y los de `datos`."""
    salida = []
    for campo in CAMPOS:
        if campo in nuevos and nuevos[campo] is not None and str(nuevos[campo]) != str(getattr(caso, campo, "") or ""):
            salida.append((campo, str(getattr(caso, campo, "") or ""), str(nuevos[campo])))
    for campo, valor in (datos_nuevos or {}).items():
        antes = (getattr(caso, "datos", None) or {}).get(campo)
        if str(valor if valor is not None else "") != str(antes if antes is not None else ""):
            salida.append((f"datos.{campo}", "" if antes is None else str(antes), "" if valor is None else str(valor)))
    return salida


def titulo_sugerido(tipo: str, clave: str, entradas: list[dict]) -> str:
    """Un título para crear la ficha: lo que dicen sus documentos (el nombre del proyecto o el asunto más repetido)."""
    etiqueta = (tipologia.casos().get(tipo) or {}).get("etiqueta", "Caso")
    asuntos = [e.get("asunto") or "" for e in entradas if e.get("asunto")]
    base = min(asuntos, key=len) if asuntos else ""
    return f"{etiqueta} {clave}".strip() + (f": {base[:160]}" if base else "")


def numero_separado(texto: str) -> str:
    """«Oficio N°0011-…» → «Oficio N° 0011-…» (puro): la cita (`entradas.referencia_citada`) no lee el número pegado."""
    return re.sub(r"\bN\s*[°º.]+\s*", "N° ", texto or "")


def citas_del_pedido(titulo: str, clave: str) -> tuple[str, list[str]]:
    """Dónde buscar el oficio de un pedido de información (puro; 2026-11-11): el título, que lo nombra con su serie
    («Pedido Oficio Múltiple N°0011-2026-2027-XXXX-CD/CRP: …»), y, si no lo nombra, el número de la clave en las dos series
    de oficio. Quien llama exige que la cita sea segura (serie, número, año y siglas) y que el documento hallado tenga
    exactamente ese número."""
    cabeza = numero_separado((titulo or "").split(":", 1)[0])
    del_titulo = cabeza if clave and clave.split("-", 1)[0] in cabeza else ""
    return del_titulo, ([f"Oficio N° {clave}", f"Oficio Múltiple N° {clave}"] if clave else [])


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def como_dict(c, n_documentos: int = 0, n_pendientes: int = 0) -> dict:
    defin = tipologia.casos().get(c.tipo) or {}
    return {
        "id": c.id, "tipo": c.tipo, "tipo_etiqueta": defin.get("etiqueta", c.tipo), "clave": c.clave,
        "clave_tipo": defin.get("clave", ""), "titulo": c.titulo, "entidad": c.entidad, "institucion_id": c.institucion_id,
        "departamento": c.departamento, "provincia": c.provincia, "distrito": c.distrito, "estado": c.estado,
        "semaforo": getattr(c, "semaforo", "") or "", "situacion": c.situacion, "situacion_fuente": c.situacion_fuente,
        "datos": c.datos or {}, "campos": defin.get("campos") or {}, "grupos": defin.get("grupos") or [], "resumen": c.resumen, "nota": c.nota,
        "creado_en": c.creado_en.isoformat() if c.creado_en else None,
        "actualizado_en": c.actualizado_en.isoformat() if c.actualizado_en else None,
        "n_documentos": n_documentos, "n_pendientes": n_pendientes,
    }


def accion_dict(a) -> dict:
    return {"id": a.id, "caso_id": a.caso_id, "tipo": a.tipo, "tipo_etiqueta": ETIQUETA_ACCION.get(a.tipo, a.tipo),
            "descripcion": a.descripcion, "quien": a.quien, "fuente_ref": a.fuente_ref, "responsable_id": a.responsable_id,
            "plazo": a.plazo, "estado": a.estado, "origen": a.origen,
            "creado_en": a.creado_en.isoformat() if a.creado_en else None,
            "cerrada_en": a.cerrada_en.isoformat() if a.cerrada_en else None}
