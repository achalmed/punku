"""punku/laboratorio_registros.py — EL MISMO LABORATORIO PARA LO QUE NO ES UN CUI (2026-11-11; etapa 4 del laboratorio que
aprobó Edison: «el mismo patrón en otros casos: proyectos de ley, pedidos de información y recibidos por entidad»).

El tablero de los CUI (punku/laboratorio_cui.py) suma lo que dice el MEF; aquí se suma lo que dice el propio sistema:
los OFICIOS ENVIADOS que esperan respuesta (Gestión documental y las respuestas que llegaron a la Mesa de Partes) y los
DOCUMENTOS RECIBIDOS (por entidad, tipo, estado, responsable). Las funciones son puras y reciben las MISMAS filas que el
Generador de consolidados (punku/consolidados.py `_filas_enviados`, `_filas_recibidos`): lo agregado cuadra con la tabla.

La forma es una sola para la pantalla (`TableroRegistros.tsx`): {total, objeto, resumen, tarjetas, alertas, dimensiones,
ranking, registros}. Una tarjeta trae su valor ya escrito y, si es parte del total, su proporción; una dimensión cuenta
cuántos registros hay por valor y, de ellos, cuántos cumplen la «parte» (respondidos, atendidos); cada alerta, cada barra
y cada fila del ranking lleva los id de sus registros, que `registros` describe (título, detalle, enlace).
"""
from __future__ import annotations

from statistics import median

SIN_DATO = "(sin dato)"


def _valores(f: dict, campo: str) -> list[str]:
    v = f.get(campo)
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()] or [SIN_DATO]
    if isinstance(v, bool):
        return ["Sí" if v else "No"]
    return [str(v).strip()] if v not in (None, "") and str(v).strip() else [SIN_DATO]


def dimension(filas: list[dict], campo: str, etiqueta: str, parte, limite: int = 30) -> dict | None:
    """Cuántos registros hay por cada valor del campo (uno con varios valores cuenta en cada uno) y cuántos de ellos cumplen
    `parte` (puro). De mayor a menor; «(sin dato)» al final. None si no hay ningún valor."""
    grupos: dict[str, dict] = {}
    for f in filas:
        for v in _valores(f, campo):
            g = grupos.setdefault(v, {"valor": v, "cuantos": 0, "parte": 0, "ids": []})
            g["cuantos"] += 1
            g["parte"] += 1 if parte(f) else 0
            g["ids"].append(str(f.get("_id")))
    items = sorted(grupos.values(), key=lambda g: (g["valor"] == SIN_DATO, -g["cuantos"], g["valor"]))
    if not any(g["valor"] != SIN_DATO for g in items):
        return None
    return {"campo": campo, "etiqueta": etiqueta, "items": items[:limite], "mas": max(0, len(items) - limite)}


def _tarjeta(etiqueta: str, valor, total: int | None = None, detalle: str = "") -> dict:
    n = valor if isinstance(valor, int) else None
    return {"etiqueta": etiqueta, "valor": f"{valor:,}" if isinstance(valor, int) else str(valor), "detalle": detalle,
            "proporcion": round(n / total, 4) if n is not None and total else None}


def _alerta(clave: str, nivel: str, texto: str, filas: list[dict]) -> dict | None:
    return {"clave": clave, "nivel": nivel, "texto": texto, "cuantos": len(filas), "ids": [str(f.get("_id")) for f in filas]} if filas else None


def _dias(n: float | None) -> str:
    return "" if n is None else (f"{n:.0f} día" if round(n) == 1 else f"{n:.0f} días")


# --- los oficios enviados ------------------------------------------------------------------------------------------------


def _respondido(f: dict) -> bool:
    return bool(f.get("con_respuesta")) or f.get("situacion") == "respondido"


def tablero_oficios(filas: list[dict]) -> dict:
    """Los oficios enviados que esperan respuesta (puro): cuántos se respondieron, cuántos vencieron sin respuesta y hace
    cuánto, por entidad, por situación y por caso; los vencidos hace más tiempo primero. La situación es la que calcula el
    seguimiento (respondido, vencido, por vencer, en plazo); nada se estima."""
    total = len(filas)
    respondidos = [f for f in filas if _respondido(f)]
    vencidos = [f for f in filas if f.get("situacion") == "vencido" and not _respondido(f)]
    por_vencer = [f for f in filas if f.get("situacion") == "por_vencer" and not _respondido(f)]
    sin_seguimiento = [f for f in filas if f.get("situacion") == "sin_seguimiento" and not _respondido(f)]
    atraso = [-(f["dias_para_vencer"]) for f in vencidos if isinstance(f.get("dias_para_vencer"), (int, float))]
    entidades = {e for f in filas for e in _valores(f, "entidad") if e != SIN_DATO}
    tarjetas = [
        _tarjeta("Oficios", total, detalle=f"a {len(entidades)} entidad{'es' if len(entidades) != 1 else ''}"),
        _tarjeta("Respondidos", len(respondidos), total),
        _tarjeta("Vencidos sin respuesta", len(vencidos), total, f"mediana {_dias(median(atraso))}" if atraso else ""),
        _tarjeta("Por vencer", len(por_vencer), total),
    ]
    alertas = [a for a in (
        _alerta("vencido", "alta", "Plazo vencido sin respuesta", vencidos),
        _alerta("por_vencer", "media", "Por vencer sin respuesta", por_vencer),
        # Un oficio vinculado que Gestión documental no sigue (sin plazo ni «espera respuesta»): se ve y se dice.
        _alerta("sin_seguimiento", "informativa", "Sin seguimiento de respuesta en Gestión documental", sin_seguimiento),
    ) if a]
    dims = [d for d in (
        dimension(filas, "entidad", "Entidad", _respondido),
        dimension(filas, "situacion_etiqueta", "Situación", _respondido),
        dimension(filas, "casos", "Caso", _respondido),
        dimension(filas, "estado", "Estado del documento", _respondido),
    ) if d]
    ranking = sorted(vencidos, key=lambda f: f.get("dias_para_vencer") if isinstance(f.get("dias_para_vencer"), (int, float)) else 0)[:10]
    return {
        "total": total, "objeto": "oficios", "parte": "Respondidos",
        "resumen": f"{total:,} oficio{'s' if total != 1 else ''} enviado{'s' if total != 1 else ''} que esperan respuesta",
        "tarjetas": tarjetas, "alertas": alertas, "dimensiones": dims,
        "ranking": {"titulo": "Vencidos hace más tiempo", "ids": [str(f.get("_id")) for f in ranking]},
        "registros": {str(f.get("_id")): {
            "titulo": " · ".join(x for x in (str(f.get("numero") or ""), str(f.get("asunto") or "")) if x),
            "detalle": " · ".join(x for x in (str(f.get("entidad") or ""), _detalle_plazo(f)) if x),
            "enlace": str(f.get("_enlace") or "")} for f in filas},
    }


def _detalle_plazo(f: dict) -> str:
    if _respondido(f):
        return f"respondido el {f['primera_respuesta']}" if f.get("primera_respuesta") else "respondido"
    if f.get("situacion") == "sin_seguimiento":
        return f"{str(f.get('estado') or '').lower() or 'sin estado'}, sin seguimiento de respuesta"
    d = f.get("dias_para_vencer")
    if not isinstance(d, (int, float)):
        return "sin plazo registrado"
    return f"venció hace {_dias(-d)}" if d < 0 else ("vence hoy" if d == 0 else f"vence en {_dias(d)}")


# --- los recibidos -------------------------------------------------------------------------------------------------------


def _atendido(f: dict) -> bool:
    return not f.get("abierta")


def tablero_recibidos(filas: list[dict]) -> dict:
    """Los documentos recibidos (puro): cuántos están por atender, cuántos con el plazo vencido y cuánto tardó la atención,
    por entidad que envía, tipo, estado, responsable, mes y caso; los abiertos hace más tiempo primero. «Por atender» y
    «vencido» son los de la Mesa de Partes (punku/atencion.py)."""
    total = len(filas)
    abiertos = [f for f in filas if f.get("abierta")]
    vencidos = [f for f in abiertos if f.get("vencida")]
    sin_responsable = [f for f in abiertos if not f.get("responsable")]
    antiguos = [f for f in abiertos if (f.get("dias_abierta") or 0) > 30]
    dias = [f["dias_atencion"] for f in filas if isinstance(f.get("dias_atencion"), (int, float))]
    entidades = {e for f in filas for e in _valores(f, "entidad") if e != SIN_DATO}
    con_cui = [f for f in filas if f.get("con_cui") in ("si", "Con CUI", "Sí", True)]
    tarjetas = [
        _tarjeta("Recibidos", total, detalle=f"de {len(entidades)} remitente{'s' if len(entidades) != 1 else ''}"),
        _tarjeta("Por atender", len(abiertos), total),
        _tarjeta("Plazo vencido", len(vencidos), total),
        _tarjeta("Días hasta atender", _dias(median(dias)) if dias else "sin dato", detalle=(f"mediana de {len(dias)} atendidos" if len(dias) > 1 else "de 1 atendido") if dias else ""),
        _tarjeta("Con CUI", len(con_cui), total),
    ]
    alertas = [a for a in (
        _alerta("vencido", "alta", "Plazo vencido sin atender", vencidos),
        _alerta("antiguo", "media", "Por atender hace más de 30 días", antiguos),
        _alerta("sin_responsable", "media", "Por atender sin responsable", sin_responsable),
    ) if a]
    dims = [d for d in (
        dimension(filas, "entidad", "Entidad que envía", _atendido),
        dimension(filas, "tipo_documental_etiqueta", "Tipo documental", _atendido),
        dimension(filas, "estado_etiqueta", "Estado", _atendido),
        dimension(filas, "responsable", "Responsable", _atendido),
        dimension(filas, "mes", "Mes de recepción", _atendido),
        dimension(filas, "via_etiqueta", "Vía de ingreso", _atendido),
        dimension(filas, "casos", "Caso", _atendido),
    ) if d]
    ranking = sorted(abiertos, key=lambda f: -(f.get("dias_abierta") or 0))[:10]
    return {
        "total": total, "objeto": "recibidos", "parte": "Atendidos",
        "resumen": f"{total:,} documento{'s' if total != 1 else ''} recibido{'s' if total != 1 else ''}",
        "tarjetas": tarjetas, "alertas": alertas, "dimensiones": dims,
        "ranking": {"titulo": "Por atender hace más tiempo", "ids": [str(f.get("_id")) for f in ranking]},
        "registros": {str(f.get("_id")): {
            "titulo": " · ".join(x for x in (str(f.get("registro") or ""), str(f.get("documento") or f.get("asunto") or "")) if x),
            "detalle": " · ".join(x for x in (str(f.get("entidad") or ""), (f"{_dias(f['dias_abierta'])} por atender" if f.get("abierta") and f.get("dias_abierta") is not None else
                                                                            ("atendido" if not f.get("abierta") else "por atender"))) if x),
            "enlace": str(f.get("_enlace") or "")} for f in filas},
    }


TABLEROS = {"enviados_seguimiento": tablero_oficios, "recibidos": tablero_recibidos}


# --- el laboratorio de una ficha que no es un CUI ------------------------------------------------------------------------


def acciones_del_caso(acciones: list[dict], hoy: str) -> dict:
    """Las acciones y compromisos de un caso (puro): cuántas pendientes, cuántas con el plazo pasado y cuántas hechas, con
    las vencidas para la alerta. `acciones`: las de `casos.accion_dict`."""
    pendientes = [a for a in acciones if a.get("estado") == "pendiente"]
    vencidas = [a for a in pendientes if a.get("plazo") and str(a["plazo"])[:10] < hoy]
    return {"total": len(acciones), "pendientes": len(pendientes), "vencidas": len(vencidas),
            "hechas": sum(1 for a in acciones if a.get("estado") == "hecha"),
            "vencidas_detalle": [{"id": a.get("id"), "texto": str(a.get("descripcion") or a.get("tipo_etiqueta") or ""), "plazo": a.get("plazo")}
                                 for a in sorted(vencidas, key=lambda a: str(a.get("plazo")))]}


def oficio_sin_seguimiento(doc: dict, respuestas: list[str]) -> dict:
    """La fila de un oficio vinculado a la ficha que no está en el seguimiento de lo enviado (puro): su número, asunto y
    estado (de Gestión documental) y las respuestas que llegaron a la Mesa de Partes (`respuestas`: sus fechas), con las
    mismas claves que `consolidados._filas_enviados`."""
    fechas = sorted(x for x in respuestas if x)
    return {"_id": doc.get("id"), "id": doc.get("id"), "numero": doc.get("numero", ""), "asunto": doc.get("asunto", ""),
            "estado": doc.get("estado", ""), "entidad": None, "situacion": "sin_seguimiento",
            "situacion_etiqueta": "Sin seguimiento de respuesta", "dias_para_vencer": None, "n_respuestas": len(respuestas),
            "con_respuesta": bool(respuestas), "primera_respuesta": fechas[0] if fechas else None, "casos": [],
            "_enlace": f"/documentos/{doc.get('id')}"}
