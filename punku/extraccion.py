"""LA EXTRACCIÓN ESTRUCTURADA de un documento recibido y su MAPA DE RELACIONES (2026-11-14; esquema 12 del bloque
`documento-recibido`, prompt 13; Qillqa docs/plataforma/propuesta-laboratorio-documental.md §14).

Edison: «un prompt de extracción muy avanzado para cada documento entrante: remitente, entidad, asunto, CUI, montos,
plazos, artículos y citas textuales, leyes y normas relacionadas, personas e instituciones mencionadas, y un mapa de
relaciones guardado de forma estructurada para que lo usen otros módulos».

- `del_pegado(val)`: el bloque `extraccion` del resultado del prompt, validado y normalizado (montos como número, fechas
  AAAA-MM-DD, la clave de cada norma, los CUI de siete cifras); lo que no se entiende se deja fuera, nunca se inventa.
  Se guarda en `entradas.ficha_extra.extraccion`.
- `mapa(entrada_id, extraccion, …)`: las relaciones que el documento prueba, con los ids del Mapa de Qillqa
  (`norma:ley-27444`, `cui:2312187`, `inst:4`, `persona:7`, `pl:123-2026`), para «relaciones.v1» con
  `contexto="extraccion"`. Las deriva Qillqa (no el modelo) y solo nombra lo que existe: una persona o entidad que el
  Directorio no tiene no es un nodo.

Puro (lo prueba tests/test_extraccion.py).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

from punku import identificadores as idents

CONTEXTO = "extraccion"
FUENTE = "auto"
LISTAS = ("montos", "plazos", "normas", "cuis", "instituciones", "documentos_citados")
USOS = ("fundamento", "pide_aplicar", "pide_modificar", "menciona")
ROLES = ("remitente", "destinatario", "competente", "ejecutora", "mencionada")
RELACIONES_DOC = ("responde", "referencia", "anexo", "antecedente")
_MAX = 60          # elementos por lista
_CITA = 600        # caracteres de una cita breve
_CITA_LARGA = 4000  # el texto de un artículo transcrito


def _plano(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def _texto(v, n: int = 300) -> str:
    s = "" if v is None else str(v).strip()
    return "" if s.lower() in ("null", "none", "-") else re.sub(r"[ \t]+", " ", s)[:n]


def monto(v) -> float | None:
    """«S/ 1 234 567,89», «1,234,567.89», «S/. 2 500 000» → número; None si no es un monto. La última coma o punto
    seguido de una o dos cifras es el decimal; lo demás separa miles."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    s = re.sub(r"[^\d.,]", "", _texto(v, 60))
    if not re.search(r"\d", s):
        return None
    m = re.search(r"[.,](\d{1,2})$", s)
    if m:
        entero, decimal = s[:m.start()], m.group(1)
    else:
        entero, decimal = s, "0"
    entero = re.sub(r"[.,]", "", entero)
    try:
        return float(f"{int(entero or 0)}.{decimal}")
    except ValueError:
        return None


def fecha(v) -> str:
    """AAAA-MM-DD válida o «»."""
    s = _texto(v, 20)
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if not m:
        return ""
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    except ValueError:
        return ""


_TIPOS_NORMA = (
    (r"decreto\s+supremo|d\.?\s*s\.?", "ds"),
    (r"decreto\s+legislativo|d\.?\s*leg\.?|d\.?\s*l\.?", "dleg"),
    (r"decreto\s+de\s+urgencia|d\.?\s*u\.?", "du"),
    (r"resoluci[oó]n\s+legislativa", "rleg"),
    (r"resoluci[oó]n\s+ministerial|r\.?\s*m\.?", "rm"),
    (r"ley", "ley"),
)
_RE_NORMA = re.compile(r"\b(" + "|".join(p for p, _ in _TIPOS_NORMA) + r")\s*(?:nro\.?\s*|n\s*\.?\s*[°ºo]?\s*\.?\s*)?(\d[0-9a-z\-]*)", re.I)


def clave_norma(texto: str) -> str:
    """La clave del Mapa de una norma (la misma de Gestión documental, `referencias.clave_norma`, y la que Yachay lee):
    «Ley N.º 27795» → `ley-27795`; «D.S. N° 004-2019-JUS» → `ds-004-2019-jus`. «» si no es una norma con número."""
    t = _plano(texto)
    m = _RE_NORMA.search(t)
    if not m:
        return ""
    tipo = next(pref for patron, pref in _TIPOS_NORMA if re.fullmatch(patron, m.group(1).strip(), re.I))
    numero = m.group(2).strip("-").lower()
    if tipo == "ley":
        numero = numero.split("-")[0]
    return f"{tipo}-{numero}"


def _opcion(v, validas: tuple[str, ...], por_omision: str = "") -> str:
    s = _plano(_texto(v, 40)).replace(" ", "_")
    return s if s in validas else por_omision


def _lista(v) -> list[dict]:
    return [x for x in (v or []) if isinstance(x, dict)][:_MAX] if isinstance(v, list) else []


def del_pegado(val: dict) -> dict | None:
    """El bloque `extraccion` validado → {montos, plazos, normas, cuis, instituciones, documentos_citados}, o None si no
    trae nada que valga."""
    crudo = (val or {}).get("extraccion")
    if not isinstance(crudo, dict):
        return None
    salida: dict[str, list] = {k: [] for k in LISTAS}
    for x in _lista(crudo.get("montos")):
        n = monto(x.get("monto"))
        concepto = _texto(x.get("concepto"), 200)
        if n is None or not concepto:
            continue
        cui = idents.normalizar("cui", _texto(x.get("cui"), 20))
        salida["montos"].append({"concepto": concepto, "monto": n, "texto": _texto(x.get("monto"), 60),
                                 "moneda": (_texto(x.get("moneda"), 10) or "PEN").upper(),
                                 "cui": cui if idents.valido("cui", cui) else "", "cita": _texto(x.get("cita"), _CITA)})
    for x in _lista(crudo.get("plazos")):
        que = _texto(x.get("que"), 200)
        f, dias = fecha(x.get("fecha")), re.sub(r"\D", "", _texto(x.get("dias"), 6))
        if not que or not (f or dias):
            continue
        salida["plazos"].append({"que": que, "fecha": f, "dias": int(dias) if dias else None,
                                 "tipo_dias": _opcion(x.get("tipo_dias"), ("habiles", "calendario")), "cita": _texto(x.get("cita"), _CITA)})
    vistas: dict[str, dict] = {}
    for x in _lista(crudo.get("normas")):
        nombre = _texto(x.get("norma"), 200)
        if not nombre:
            continue
        clave = clave_norma(nombre)
        articulos = [a for a in (_texto(a, 120) for a in (x.get("articulos") or []) if not isinstance(a, (dict, list))) if a][:20]
        if clave and clave in vistas:      # la misma norma dos veces: se juntan sus artículos y sus citas
            n = vistas[clave]
            n["articulos"] += [a for a in articulos if a not in n["articulos"]]
            cita = _texto(x.get("cita"), _CITA_LARGA)
            if cita and cita not in n["cita"]:
                n["cita"] = (n["cita"] + "\n\n" + cita).strip()[:_CITA_LARGA]
            continue
        n = {"norma": nombre, "clave": clave, "articulos": articulos, "cita": _texto(x.get("cita"), _CITA_LARGA),
             "uso": _opcion(x.get("uso"), USOS, "menciona")}
        if clave:
            vistas[clave] = n
        salida["normas"].append(n)
    cuis_vistos: set[str] = set()
    for x in _lista(crudo.get("cuis")):
        cui = idents.normalizar("cui", _texto(x.get("cui"), 20))
        if not idents.valido("cui", cui) or cui in cuis_vistos:
            continue
        cuis_vistos.add(cui)
        salida["cuis"].append({"cui": cui, **{k: _texto(x.get(k), 300) for k in ("nombre", "entidad", "departamento", "provincia", "distrito",
                                                                                   "pide")},
                               "monto": monto(x.get("monto")), "cita": _texto(x.get("cita"), _CITA)})
    for x in _lista(crudo.get("instituciones")):
        nombre = _texto(x.get("nombre"), 300)
        if nombre:
            salida["instituciones"].append({"nombre": nombre, "siglas": _texto(x.get("siglas"), 40),
                                            "rol": _opcion(x.get("rol"), ROLES, "mencionada")})
    for x in _lista(crudo.get("documentos_citados")):
        doc = _texto(x.get("documento"), 300)
        if doc:
            salida["documentos_citados"].append({"documento": doc, "relacion": _opcion(x.get("relacion"), RELACIONES_DOC, "referencia")})
    return salida if any(salida.values()) else None


def identificadores(extraccion: dict | None) -> list[dict]:
    """Los CUI y las normas de la extracción como identificadores del recibido (`origen = pegado`), para que la regla
    los vincule a su ficha y Yachay los vea."""
    if not extraccion:
        return []
    salida = [{"tipo": "cui", "valor": c["cui"], "texto": (c.get("cita") or f"CUI {c['cui']}")[:200]} for c in extraccion.get("cuis") or []]
    salida += [{"tipo": "cui", "valor": m["cui"], "texto": (m.get("cita") or f"CUI {m['cui']}")[:200]}
               for m in extraccion.get("montos") or [] if m.get("cui")]
    salida += [{"tipo": "norma", "valor": idents.normalizar("norma", n["norma"]), "texto": n["norma"][:200]}
               for n in extraccion.get("normas") or [] if n.get("clave")]
    vistos, unicos = set(), []
    for i in salida:
        if (i["tipo"], i["valor"]) not in vistos and i["valor"]:
            vistos.add((i["tipo"], i["valor"]))
            unicos.append(i)
    return unicos


def _clave_nombre(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _plano(t)).strip()


def mapa(entrada_id: int, extraccion: dict | None, codigos: list[dict] | None = None, personas: list[dict] | None = None,
         directorio: dict | None = None) -> list[dict]:
    """Las relaciones de un recibido para el grafo de Qillqa: [{origen, destino, tipo, contexto, fuente, texto}].

    - cada norma con clave → `norma:<clave>` (`referencia_normativa`; la evidencia: sus artículos y su cita);
    - cada CUI (de la extracción y de los códigos del recibido) → `cui:<cui>` (`menciona`);
    - cada proyecto de ley de los códigos → `pl:<número-año>` (`menciona`);
    - las personas e instituciones nombradas que el Directorio YA tiene (`directorio`: {"personas": {nombre normalizado:
      id}, "instituciones": {nombre o siglas normalizados: id}}) → `persona:<id>` / `inst:<id>` (`menciona`).
    """
    origen = f"entrada:{int(entrada_id)}"
    ex = extraccion or {}
    salida: list[dict] = []
    vistos: set[tuple[str, str]] = set()

    def poner(destino: str, tipo: str, texto: str) -> None:
        if (destino, tipo) in vistos:
            return
        vistos.add((destino, tipo))
        salida.append({"origen": origen, "destino": destino, "tipo": tipo, "contexto": CONTEXTO, "fuente": FUENTE, "texto": texto[:500]})

    for n in ex.get("normas") or []:
        if n.get("clave"):
            arts = ", ".join(n.get("articulos") or [])
            poner(f"norma:{n['clave']}", "referencia_normativa",
                  " · ".join(q for q in (n["norma"] + (f" ({arts})" if arts else ""), (n.get("cita") or "")[:300]) if q))
    for c in ex.get("cuis") or []:
        poner(f"cui:{c['cui']}", "menciona", c.get("pide") or c.get("cita") or c.get("nombre") or f"CUI {c['cui']}")
    for i in codigos or []:
        if i.get("tipo") == "cui" and idents.valido("cui", str(i.get("valor") or "")):
            poner(f"cui:{i['valor']}", "menciona", str(i.get("texto") or f"CUI {i['valor']}"))
        elif i.get("tipo") == "pl" and i.get("valor"):
            poner(f"pl:{i['valor']}", "menciona", str(i.get("texto") or ""))
        elif i.get("tipo") == "norma" and i.get("valor"):
            clave = clave_norma(str(i.get("texto") or i["valor"]))
            if clave:
                poner(f"norma:{clave}", "referencia_normativa", str(i.get("texto") or i["valor"]))
    d = directorio or {}
    por_persona, por_inst = d.get("personas") or {}, d.get("instituciones") or {}
    for p in personas or []:
        pid = por_persona.get(_clave_nombre(str(p.get("nombre") or "")))
        if pid:
            poner(f"persona:{pid}", "menciona", " · ".join(q for q in (str(p.get("rol") or ""), str(p.get("cargo") or "")) if q) or "nombrada")
    for inst in ex.get("instituciones") or []:
        iid = por_inst.get(_clave_nombre(inst["nombre"])) or (por_inst.get(_clave_nombre(inst["siglas"])) if inst.get("siglas") else None)
        if iid:
            poner(f"inst:{iid}", "menciona", inst.get("rol") or "mencionada")
    return salida


def nombres_a_buscar(extraccion: dict | None, personas: list[dict] | None) -> tuple[list[str], list[str]]:
    """Los nombres que hay que buscar en el Directorio para el mapa: (personas, instituciones con sus siglas)."""
    ps = [str(p.get("nombre") or "").strip() for p in personas or [] if str(p.get("nombre") or "").strip()]
    insts = []
    for i in (extraccion or {}).get("instituciones") or []:
        insts += [i["nombre"]] + ([i["siglas"]] if i.get("siglas") else [])
    return ps[:40], insts[:60]


def clave_de_nombre(t: str) -> str:
    """La forma con que `mapa` compara un nombre con el Directorio (sin tildes, minúsculas, solo letras y cifras)."""
    return _clave_nombre(t)


def indice_directorio(instituciones: list, personas: list) -> dict:
    """{"personas": {nombre: id}, "instituciones": {nombre o siglas: id}} con lo que da `directorio.para_cruzar()`
    ([(id, nombre, siglas, padre)], [(id, nombre, institución, cargo)]), puro. Un nombre o unas siglas que comparten dos
    fichas (homónimos, «GRA» de dos gobiernos) no entran: el mapa no adivina."""
    def unicos(pares) -> dict:
        cuenta: dict[str, set] = {}
        for clave, i in pares:
            if clave:
                cuenta.setdefault(clave, set()).add(int(i))
        return {k: next(iter(v)) for k, v in cuenta.items() if len(v) == 1}
    return {"personas": unicos((_clave_nombre(p[1]), p[0]) for p in personas or ()),
            "instituciones": unicos([(_clave_nombre(i[1]), i[0]) for i in instituciones or ()]
                                    + [(_clave_nombre(i[2]), i[0]) for i in instituciones or () if len(i) > 2 and i[2]])}


def por_quitar(viejas: list[dict], nuevas: list[dict]) -> list[dict]:
    """Las relaciones de la extracción que ya estaban y el documento ya no prueba (solo las de este contexto y fuente)."""
    quedan = {(r["destino"], r["tipo"]) for r in nuevas}
    return [r for r in viejas if r.get("contexto") == CONTEXTO and r.get("fuente") == FUENTE and (r["destino"], r["tipo"]) not in quedan]


async def registrar_mapa(entrada_id: int, ficha_extra: dict | None, codigos: list[dict] | None) -> int:
    """El mapa del recibido, al grafo de Qillqa (después del commit de Punku, por «relaciones.v1»): registra lo que el
    documento prueba y quita lo que ya no. Nunca hace fallar a quien llama. → cuántas relaciones quedan."""
    import logging

    from punku import puertos

    extra = ficha_extra or {}
    ex, personas = extra.get("extraccion"), [p for p in extra.get("personas") or [] if isinstance(p, dict)]
    try:
        directorio = indice_directorio(*(await puertos.para_cruzar())) if (personas or (ex or {}).get("instituciones")) else {}
        nuevas = mapa(entrada_id, ex, codigos, personas, directorio)
        origen = f"entrada:{int(entrada_id)}"
        viejas = [r for r in await puertos.relaciones_de(origen) if r.get("origen") == origen]
        for r in por_quitar(viejas, nuevas):
            await puertos.quitar_relacion(origen, r["destino"], r["tipo"], contexto=CONTEXTO, fuente=FUENTE)
        await puertos.registrar_relaciones(nuevas)
        return len(nuevas)
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).exception("No se pudo registrar el mapa del recibido %s", entrada_id)
        return 0
