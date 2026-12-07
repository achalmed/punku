"""punku/importar_casos.py — una RELACIÓN de proyectos de inversión (u otros casos con clave) entra a las fichas de caso
(2026-11-08). Edison trajo quince proyectos para el Presupuesto 2027 en una tabla (N.º, distrito, proyecto, CUI, monto):
lo que se repite se implementa en el sistema (CLAUDE.md de Qillqa), así que la tabla entra por aquí, por la API
(`POST /api/entradas/casos/importar`) o por la orden del módulo, siempre simulando primero:

    python -m punku.importar_casos relacion.csv --presupuesto 2027 --fuente "relación de la entidad, 2026-11-08"
    python -m punku.importar_casos relacion.csv --presupuesto 2027 --fuente "…" --aplicar [--mef] [--usuario 1]
    python -m punku.importar_casos relacion.csv --presupuesto 2027 --aplicar --resolver "decisión de Edison, 2026-11-08: manda el MEF"

Reglas (las de los casos, punku/casos.py): una ficha por (tipo, clave), la que existe se REUTILIZA y solo se le llena lo
vacío (distrito, provincia, nombre); el monto de la relación va a su propio campo (`monto_despacho`, procedencia: la
relación), nunca encima del monto del MEF (`monto_inversion`); lo que la relación dice de la condición («desactivado»)
queda en `presupuesto_propuesto` y en `observaciones`, nunca en la situación oficial (la pone una persona con fuente);
cada cambio va al historial con la fuente `lista:<fuente>`. Con `--mef`, cada CUI se consulta en el MEF con la consulta
que ya existe (punku/mef.py) y las discrepancias de nombre o de estado se anotan como observaciones: nada se corrige a
mano. Con `--resolver`, MANDA EL MEF: la situación oficial de cada ficha queda con el estado del Banco de Inversiones y su
fuente (la decisión que se pasa), el nombre oficial es el del MEF y cada discrepancia queda anotada como resuelta
(`resolucion`, pura). La provincia y el departamento del distrito los da el anfitrión (`directorio.v1.ubigeo`) si está; si no, quedan
como faltantes. Lo puro (`leer_tabla`, `plan`, `discrepancias`) lo prueba tests/test_importar_casos.py.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from datetime import datetime

from tiqsi.consolidados import numero_de

from punku import casos as casos_svc
from punku import identificadores as idents

TIPO = "proyecto_inversion"
# Cómo puede venir cada columna en la cabecera de la tabla (sin tildes, en minúsculas).
COLUMNAS = {
    "n": ("n", "n.", "no", "num", "numero", "item", "orden"),
    "distrito": ("distrito",), "provincia": ("provincia",), "departamento": ("departamento", "region"),
    "proyecto": ("proyecto", "proyecto de inversion", "nombre", "nombre del proyecto", "titulo", "denominacion"),
    "cui": ("cui", "codigo unico de inversion", "codigo unico"),
    "monto": ("monto", "monto de inversion", "inversion", "monto s/", "costo"),
    "condicion": ("condicion", "estado", "situacion", "observacion", "observaciones", "nota"),
    "entidad": ("entidad", "unidad ejecutora", "ejecutora"),
}


def _plano(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"[^a-z0-9/ ]+", " ", t).strip()


def _columna(cabecera: str) -> str | None:
    p = re.sub(r"^n\s*o$", "n", _plano(cabecera))   # «N.º», «Nº», «N°» → «n»
    for clave, nombres in COLUMNAS.items():
        if p in nombres or p.rstrip(".") in nombres:
            return clave
    for clave, nombres in COLUMNAS.items():
        if any(p.startswith(n + " ") for n in nombres if len(n) > 3):
            return clave
    return None


def monto_texto(v) -> str | None:
    """«27165634.16», «S/ 27,165,634.16» o 27165634.16 → «S/ 27,165,634.16» (como escribe el MEF); None si no hay número."""
    n = numero_de(v)
    return None if n is None else f"S/ {n:,.2f}"


def leer_tabla(texto: str) -> list[dict]:
    """Una tabla en CSV, TSV o Markdown (con `|`) → filas {n, distrito, provincia, departamento, proyecto, cui, monto,
    condicion, entidad} (las columnas que no vienen, None). Puro."""
    texto = (texto or "").lstrip("﻿")
    lineas = [ln for ln in texto.splitlines() if ln.strip()]
    if not lineas:
        return []
    if lineas[0].lstrip().startswith("|"):
        filas = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lineas if not re.match(r"^\s*\|?\s*:?-{2,}", ln)]
    else:
        delimitador = csv.Sniffer().sniff(lineas[0], delimiters=";,\t").delimiter if any(d in lineas[0] for d in ";,\t") else ","
        filas = list(csv.reader(io.StringIO("\n".join(lineas)), delimiter=delimitador))
    cabecera = [_columna(c) for c in filas[0]]
    if "cui" not in cabecera:
        raise ValueError("La tabla no trae la columna CUI (la cabecera debe nombrarla).")
    salida = []
    for f in filas[1:]:
        fila: dict = {k: None for k in COLUMNAS}
        for i, celda in enumerate(f):
            if i < len(cabecera) and cabecera[i] and str(celda).strip():
                fila[cabecera[i]] = str(celda).strip()
        if not any(v for k, v in fila.items() if k != "n"):
            continue
        fila["cui"] = re.sub(r"\D", "", fila.get("cui") or "")
        fila["monto"] = monto_texto(fila.get("monto")) if fila.get("monto") else None
        salida.append(fila)
    return salida


def _condicion_dice_desactivado(condicion: str | None) -> bool:
    return bool(condicion) and "desactiv" in _plano(condicion)


def plan(filas: list[dict], existentes: dict[str, dict], presupuesto: str, fuente: str, lugares: dict[str, dict] | None = None) -> list[dict]:
    """Qué haría la importación con cada fila (puro): crear la ficha, ampliar la que existe o nada. `existentes`: {cui:
    como_dict(caso)}; `lugares`: {distrito: {departamento, provincia, distrito}} resuelto por el anfitrión."""
    lugares = lugares or {}
    salida = []
    for i, f in enumerate(filas, start=1):
        cui = f.get("cui") or ""
        n = f.get("n") or str(i)
        if not idents.valido("cui", cui):
            salida.append({"n": n, "cui": cui, "accion": "invalido", "aviso": "Un CUI tiene siete dígitos.", "cambios": []})
            continue
        lugar = lugares.get(_plano(f.get("distrito") or ""), {})
        distrito = f.get("distrito") or lugar.get("distrito")
        provincia = f.get("provincia") or lugar.get("provincia")
        departamento = f.get("departamento") or lugar.get("departamento")
        condicion = f.get("condicion")
        propuesto = f"{presupuesto}" + (f" (figura como desactivado en la {fuente})" if _condicion_dice_desactivado(condicion) else "")
        observacion = (f"Según la {fuente}: {condicion}." if condicion else None)
        e = existentes.get(cui)
        if e is None:
            datos = {"monto_despacho": f.get("monto"), "presupuesto_propuesto": propuesto, "observaciones": observacion,
                     "nombre_proyecto": f.get("proyecto")}
            salida.append({"n": n, "cui": cui, "accion": "crear", "titulo": f.get("proyecto") or f"Proyecto de inversión {cui}",
                           "campos": {"distrito": distrito, "provincia": provincia, "departamento": departamento, "entidad": f.get("entidad")},
                           "datos": {k: v for k, v in datos.items() if v}, "cambios": [("creado", "", f.get("proyecto") or cui)]})
            continue
        cambios: list[tuple[str, str, str]] = []
        campos: dict = {}
        for campo, valor in (("distrito", distrito), ("provincia", provincia), ("departamento", departamento), ("entidad", f.get("entidad"))):
            if valor and not (e.get(campo) or ""):
                campos[campo] = valor
                cambios.append((campo, "", valor))
        datos_act = e.get("datos") or {}
        datos: dict = {}
        if f.get("monto") and str(datos_act.get("monto_despacho") or "") != f["monto"]:
            datos["monto_despacho"] = f["monto"]
            cambios.append(("datos.monto_despacho", str(datos_act.get("monto_despacho") or ""), f["monto"]))
        ya = str(datos_act.get("presupuesto_propuesto") or "")
        if propuesto not in ya:
            nuevo = f"{ya} · {propuesto}".strip(" ·") if ya else propuesto
            datos["presupuesto_propuesto"] = nuevo
            cambios.append(("datos.presupuesto_propuesto", ya, nuevo))
        if observacion and observacion not in str(datos_act.get("observaciones") or ""):
            nuevo = "\n".join(x for x in (str(datos_act.get("observaciones") or ""), observacion) if x)
            datos["observaciones"] = nuevo
            cambios.append(("datos.observaciones", str(datos_act.get("observaciones") or ""), nuevo))
        if f.get("proyecto") and not datos_act.get("nombre_proyecto"):
            datos["nombre_proyecto"] = f["proyecto"]
            cambios.append(("datos.nombre_proyecto", "", f["proyecto"]))
        salida.append({"n": n, "cui": cui, "accion": "actualizar" if cambios else "sin_cambios", "caso_id": e.get("id"), "titulo": e.get("titulo"),
                       "campos": campos, "datos": datos, "cambios": cambios})
    return salida


def _palabras(t: str) -> set[str]:
    return {w for w in _plano(t).split() if len(w) > 3 and w not in ("para", "como", "entre", "sobre", "nivel", "niveles")}


def discrepancias(fila: dict, mef: dict) -> list[str]:
    """Qué dice distinto el MEF de lo que trae la relación (puro): el nombre (cuando las palabras coinciden poco), el estado
    (activo o desactivado) y el monto (cuando difieren más de un 1 %). Se anotan, no se corrigen."""
    salida = []
    campos = mef.get("campos") or {}
    nombre_mef = campos.get("nombre_proyecto") or mef.get("titulo") or ""
    if fila.get("proyecto") and nombre_mef:
        a, b = _palabras(fila["proyecto"]), _palabras(nombre_mef)
        if a and b and len(a & b) / len(a | b) < 0.34:
            salida.append(f"El MEF llama al proyecto «{nombre_mef[:200]}»; la relación dice «{fila['proyecto'][:200]}».")
    estado_mef = _plano(campos.get("situacion_invierte") or "")
    dice_desactivado = _condicion_dice_desactivado(fila.get("condicion"))
    if estado_mef:
        if dice_desactivado and "desactiv" not in estado_mef:
            salida.append(f"La relación lo da por desactivado; el MEF dice «{campos.get('situacion_invierte')}».")
        if not dice_desactivado and "desactiv" in estado_mef:
            salida.append(f"El MEF lo tiene como «{campos.get('situacion_invierte')}»; la relación no lo señala.")
    m_lista, m_mef = numero_de(fila.get("monto")), numero_de(campos.get("monto_inversion"))
    if m_lista and m_mef and abs(m_lista - m_mef) / max(m_mef, 1) > 0.01:
        salida.append(f"El monto de la relación ({fila.get('monto')}) difiere del costo que registra el MEF ({campos.get('monto_inversion')}).")
    return salida


# --- con la base ---------------------------------------------------------------------------------------------------


async def existentes_por_cui(sesion, cuis: list[str]) -> dict[str, dict]:
    from sqlalchemy import select

    from punku.modelos import Caso

    if not cuis:
        return {}
    filas = (await sesion.execute(select(Caso).where(Caso.tipo == TIPO, Caso.clave.in_(cuis)))).scalars().all()
    return {c.clave: casos_svc.como_dict(c) for c in filas}


async def lugares_de(distritos: list[str]) -> dict[str, dict]:
    """{distrito (plano): {departamento, provincia, distrito}} que resuelve el anfitrión por «directorio.v1».ubigeo; sin
    anfitrión o sin esa función, vacío (la provincia queda como faltante)."""
    try:
        from tiqsi.modulo import opcional

        d = opcional("directorio.v1")
        fn = getattr(d, "ubigeo") if d is not None else None
    except Exception:  # noqa: BLE001 — fuera de un anfitrión (la orden del módulo sola)
        return {}
    if fn is None:
        return {}
    salida = {}
    for nombre in {x for x in distritos if x}:
        try:
            lugar = await fn(nombre)
        except Exception:  # noqa: BLE001
            lugar = None
        if lugar and lugar.get("distrito"):
            salida[_plano(nombre)] = lugar
    return salida


async def aplicar(sesion, plan_: list[dict], usuario_id: int | None, fuente: str) -> dict:
    """Ejecuta el plan en la sesión (sin commit: lo hace quien llama). → {creados, actualizados, sin_cambios, invalidos, ids}."""
    from punku.modelos import Caso, CasoHistorial

    marca = f"lista:{fuente}"[:60]
    resumen = {"creados": 0, "actualizados": 0, "sin_cambios": 0, "invalidos": 0, "ids": {}}
    for p in plan_:
        if p["accion"] == "invalido":
            resumen["invalidos"] += 1
            continue
        if p["accion"] == "sin_cambios":
            resumen["sin_cambios"] += 1
            resumen["ids"][p["cui"]] = p.get("caso_id")
            continue
        if p["accion"] == "crear":
            campos = {k: v for k, v in (p.get("campos") or {}).items() if v}
            c = Caso(tipo=TIPO, clave=p["cui"], titulo=(p.get("titulo") or "")[:2000], entidad=campos.get("entidad", ""),
                     departamento=campos.get("departamento", ""), provincia=campos.get("provincia", ""), distrito=campos.get("distrito", ""),
                     datos={k: str(v)[:4000] for k, v in (p.get("datos") or {}).items()}, creado_por=usuario_id)
            sesion.add(c)
            await sesion.flush()
            sesion.add(CasoHistorial(caso_id=c.id, campo="creado", despues=c.titulo, fuente=marca, usuario_id=usuario_id))
            for k, v in (p.get("datos") or {}).items():
                sesion.add(CasoHistorial(caso_id=c.id, campo=f"datos.{k}", antes="", despues=str(v)[:4000], fuente=marca, usuario_id=usuario_id))
            resumen["creados"] += 1
            resumen["ids"][p["cui"]] = c.id
            continue
        c = await sesion.get(Caso, int(p["caso_id"]))
        if c is None:
            resumen["invalidos"] += 1
            continue
        for k, v in (p.get("campos") or {}).items():
            if v:
                setattr(c, k, str(v)[:300])
        if p.get("datos"):
            d = dict(c.datos or {})
            d.update({k: str(v)[:4000] for k, v in p["datos"].items()})
            c.datos = d
        for campo, antes, despues in p.get("cambios") or []:
            sesion.add(CasoHistorial(caso_id=c.id, campo=campo, antes=antes[:4000], despues=despues[:4000], fuente=marca, usuario_id=usuario_id))
        c.actualizado_en = casos_svc.ahora()
        resumen["actualizados"] += 1
        resumen["ids"][p["cui"]] = c.id
    return resumen


async def verificar_mef(sesion, filas: list[dict], ids: dict[str, int], usuario_id: int | None, aplicar_: bool) -> list[dict]:
    """Cada CUI contra la consulta del MEF que ya existe: con `aplicar_`, los campos del MEF entran a la ficha por el mismo
    camino de «Actualizar del MEF» (api_casos._aplicar_mef) y las discrepancias se suman a `observaciones` con la fuente
    `mef:<fecha>`. → [{cui, ok, resumen, discrepancias, cambiados, error}]."""
    from punku import mef
    from punku.api_casos import _aplicar_mef, _hoy
    from punku.modelos import Caso, CasoHistorial

    salida = []
    for f in filas:
        cui = f.get("cui") or ""
        if cui not in ids:
            continue
        try:
            r = await mef.consultar(cui, _hoy())
        except mef.ErrorMef as e:
            salida.append({"cui": cui, "ok": False, "error": str(e), "discrepancias": [], "cambiados": []})
            continue
        disc = discrepancias(f, r)
        item = {"cui": cui, "ok": True, "resumen": r["resumen"], "discrepancias": disc, "cambiados": []}
        if aplicar_:
            c = await sesion.get(Caso, int(ids[cui]))
            if c is not None:
                item["cambiados"] = await _aplicar_mef(sesion, c, r, usuario_id)
                if disc:
                    d = dict(c.datos or {})
                    antes = str(d.get("observaciones") or "")
                    nuevas = [x for x in disc if x not in antes]
                    if nuevas:
                        d["observaciones"] = "\n".join(x for x in (antes, *[f"MEF {_hoy()}: {x}" for x in nuevas]) if x)[:4000]
                        c.datos = d
                        sesion.add(CasoHistorial(caso_id=c.id, campo="datos.observaciones", antes=antes[:4000], despues=d["observaciones"],
                                                 fuente=f"mef:{_hoy()}", usuario_id=usuario_id))
        salida.append(item)
    return salida


def resolucion(fila: dict, mef: dict, hoy: str, decision: str) -> dict:
    """Cómo queda la ficha cuando MANDA EL MEF (puro; Edison, 2026-11-08: «esas discrepancias debes solucionar»): la situación
    oficial es el estado y la situación del Banco de Inversiones con su fuente; el nombre oficial es el del MEF (el de la
    relación sigue en el título); el costo del MEF está en `monto_inversion` y el de la relación en `monto_despacho`; lo
    propuesto al Presupuesto lleva la condición que dice el MEF; cada discrepancia queda anotada como resuelta, no borrada.
    → {situacion, situacion_fuente, datos: {...}, resueltas: [...]}."""
    campos = mef.get("campos") or {}
    estado = str(campos.get("situacion_invierte") or "").strip()
    nombre_mef = (campos.get("nombre_proyecto") or mef.get("titulo") or "").strip()
    # La fuente en APA 7 (2026-11-16) y, si cabe en los 300 caracteres, la decisión entre paréntesis.
    from punku.mef import referencia_mef

    fuente = referencia_mef(str(fila.get("cui") or ""), hoy)
    fuente = f"{fuente} ({decision})" if decision and len(fuente) + len(decision) + 3 <= 300 else fuente
    resueltas = [f"Resuelto el {hoy} (manda el MEF): {d}" for d in discrepancias(fila, mef)]
    desactivado = "desactiv" in _plano(estado)
    datos: dict = {}
    if nombre_mef:
        datos["nombre_proyecto"] = nombre_mef
    if fila.get("presupuesto"):
        datos["presupuesto_propuesto"] = f"{fila['presupuesto']}" + (f" ({estado.lower()} según el MEF, {hoy})" if desactivado else "")
    return {"situacion": estado, "situacion_fuente": fuente[:300], "datos": datos, "resueltas": resueltas}


async def resolver_con_mef(sesion, filas: list[dict], ids: dict[str, int], usuario_id: int | None, decision: str, presupuesto: str = "") -> list[dict]:
    """Fija la situación oficial de cada ficha con lo que dice el MEF y marca las discrepancias como resueltas (con su
    sesión abierta; el commit lo hace quien llama). → [{cui, situacion, resueltas, error}]."""
    from punku import mef
    from punku.api_casos import _hoy
    from punku.modelos import Caso, CasoHistorial

    salida = []
    for f in filas:
        cui = f.get("cui") or ""
        if cui not in ids:
            continue
        try:
            r = await mef.consultar(cui, _hoy())
        except mef.ErrorMef as e:
            salida.append({"cui": cui, "error": str(e), "resueltas": []})
            continue
        res = resolucion({**f, "presupuesto": presupuesto}, r, _hoy(), decision)
        c = await sesion.get(Caso, int(ids[cui]))
        if c is None:
            continue
        marca = f"mef:{_hoy()}"
        for campo, nuevo in (("situacion", res["situacion"]), ("situacion_fuente", res["situacion_fuente"])):
            antes = str(getattr(c, campo) or "")
            if nuevo and nuevo != antes:
                setattr(c, campo, nuevo)
                sesion.add(CasoHistorial(caso_id=c.id, campo=campo, antes=antes[:4000], despues=nuevo[:4000], fuente=marca, usuario_id=usuario_id))
        d = dict(c.datos or {})
        for k, v in res["datos"].items():
            if v and str(d.get(k) or "") != v:
                sesion.add(CasoHistorial(caso_id=c.id, campo=f"datos.{k}", antes=str(d.get(k) or "")[:4000], despues=str(v)[:4000], fuente=marca, usuario_id=usuario_id))
                d[k] = str(v)[:4000]
        # Las observaciones abiertas de ese CUI pasan a resueltas; lo que no era una discrepancia se conserva.
        antes_obs = str(d.get("observaciones") or "")
        lineas = [ln for ln in antes_obs.splitlines() if ln.strip() and not ln.startswith("MEF ") and not ln.startswith("Según la relación")]
        nuevas = res["resueltas"] or ([f"Resuelto el {_hoy()} (manda el MEF): sin discrepancias con la relación."] if antes_obs else [])
        obs = "\n".join([*lineas, *nuevas])[:4000]
        if obs != antes_obs:
            d["observaciones"] = obs
            sesion.add(CasoHistorial(caso_id=c.id, campo="datos.observaciones", antes=antes_obs[:4000], despues=obs, fuente=marca, usuario_id=usuario_id))
        c.datos = d
        c.actualizado_en = casos_svc.ahora()
        salida.append({"cui": cui, "situacion": res["situacion"], "resueltas": res["resueltas"]})
    return salida


async def importar(texto: str, presupuesto: str, fuente: str, usuario_id: int | None, aplicar_: bool = False, con_mef: bool = False,
                   resolver: str = "") -> dict:
    """La importación entera, con su sesión: lee, planifica (con la provincia del anfitrión), aplica si se pide y, con
    `con_mef`, verifica cada CUI. → {filas, plan, resumen, mef}."""
    from punku.db import SesionPunku

    filas = leer_tabla(texto)
    lugares = await lugares_de([f.get("distrito") or "" for f in filas])
    async with SesionPunku() as sesion:
        existentes = await existentes_por_cui(sesion, [f["cui"] for f in filas if f.get("cui")])
        plan_ = plan(filas, existentes, presupuesto, fuente, lugares)
        resumen = None
        mef_salida: list[dict] = []
        if aplicar_:
            resumen = await aplicar(sesion, plan_, usuario_id, fuente)
            ids = resumen["ids"]
        else:
            ids = {p["cui"]: p.get("caso_id") or 0 for p in plan_ if p["accion"] != "invalido"}
        if con_mef:
            mef_salida = await verificar_mef(sesion, filas, ids, usuario_id, aplicar_)
        resueltos: list[dict] = []
        if resolver and aplicar_:
            resueltos = await resolver_con_mef(sesion, filas, ids, usuario_id, resolver, presupuesto)
        if aplicar_:
            await sesion.commit()
    return {"filas": filas, "plan": plan_, "resumen": resumen, "mef": mef_salida, "resueltos": resueltos, "lugares_resueltos": len(lugares)}


def _principal(argv: list[str]) -> int:
    import argparse
    import asyncio
    from pathlib import Path

    p = argparse.ArgumentParser(prog="python -m punku.importar_casos", description="Una relación de proyectos (CUI) a las fichas de caso.")
    p.add_argument("archivo", help="CSV, TSV o tabla Markdown con la columna CUI")
    p.add_argument("--presupuesto", default=str(datetime.now().year + 1), help="el año del Presupuesto al que se proponen")
    p.add_argument("--fuente", default="relación de la entidad", help="de dónde sale la relación (va al historial)")
    p.add_argument("--usuario", type=int, default=None)
    p.add_argument("--aplicar", action="store_true")
    p.add_argument("--mef", action="store_true", help="verificar cada CUI en el MEF (con --aplicar, poner al día la ficha)")
    p.add_argument("--resolver", default="", metavar="DECISION", help="con --aplicar: manda el MEF; la situación oficial queda con esa decisión como fuente")
    a = p.parse_args(argv)
    r = asyncio.run(importar(Path(a.archivo).read_text(encoding="utf-8"), a.presupuesto, a.fuente, a.usuario, a.aplicar, a.mef, a.resolver))
    for x in r.get("resueltos") or []:
        print(f"RESUELTO {x['cui']}: {x.get('situacion') or x.get('error')}")
        for d in x["resueltas"]:
            print(f"       {d[:140]}")
    for x in r["plan"]:
        print(f"{x['n']:>3}  {x['cui']}  {x['accion']:<12} {x.get('titulo', x.get('aviso', ''))[:70]}")
        for campo, antes, despues in x.get("cambios") or []:
            if campo != "creado":
                print(f"       {campo}: «{antes[:40]}» → «{despues[:60]}»")
    for m in r["mef"]:
        print(f"MEF {m['cui']}: {'ok' if m['ok'] else m.get('error')}" + (f" · {m.get('resumen')}" if m.get("resumen") else ""))
        for d in m["discrepancias"]:
            print(f"       ! {d}")
    print(f"Provincias resueltas por el anfitrión: {r['lugares_resueltos']}.")
    if r["resumen"]:
        print(f"Aplicado: {r['resumen']['creados']} creados, {r['resumen']['actualizados']} actualizados, {r['resumen']['sin_cambios']} sin cambios, "
              f"{r['resumen']['invalidos']} inválidos.")
    else:
        print("Simulación: nada cambió (--aplicar para hacerlo).")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(_principal(sys.argv[1:]))
