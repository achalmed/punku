"""punku/laboratorio_cui.py — EL LABORATORIO DE UNA INVERSIÓN (2026-11-11; etapa 1 del plan que aprobó Edison: «convertir la
ficha de caso de los proyectos de inversión en un verdadero laboratorio de análisis, exploración y seguimiento… qué está
ocurriendo realmente con cada inversión»). No confundir con punku/laboratorio.py (el laboratorio documental de los
recibidos). Puro: con los datos de la ficha (`datos`, de punku/mef.py `separados`) y el detalle del MEF
(`datos["mef_detalle"]`, de punku/mef_detalle.py) arma lo que la pantalla muestra:

- los INDICADORES clave con su fuente (costo, presupuesto y ejecución del año, avances, saldo, lo contratado);
- las ALERTAS: las del MEF tal cual y las reglas de Qillqa, cada una con su motivo (Qillqa no dice nada que no se pueda
  verificar con los datos que muestra);
- la LÍNEA DE TIEMPO: del registro en el Banco de Inversiones al último seguimiento, con los contratos, las obras y los
  documentos de la entidad;
- los GRUPOS a los que pertenece (misma provincia, función, fase, estado, nivel de gobierno), para ir al consolidado.

Las mismas claves y reglas que los filtros (filtrosCui.ts) y el Generador: lo individual y lo agregado no se contradicen.
Lo prueba tests/test_laboratorio_cui.py.
"""
from __future__ import annotations

from datetime import date

from tiqsi.consolidados import numero_de

MEF = "consulta de inversiones del MEF (SSI)"
QILLQA = "regla de Qillqa con los datos del MEF"


def fuentes(cui: str, consultado: str) -> tuple[str, str]:
    """Las dos fuentes del laboratorio en APA 7 (2026-11-16, qillqa/docs/decisiones.md §Toda fuente, en APA 7): la consulta
    del MEF de este CUI y lo que calcula Qillqa con ella («Elaboración propia con datos de …»). Puro."""
    from punku.mef import referencia_mef

    ref = referencia_mef(cui, consultado)
    return ref, f"Elaboración propia (regla de Qillqa) con datos de {ref}"
# Los umbrales de las reglas de Qillqa (a la vista en cada alerta; se discuten y se cambian aquí).
UMBRAL_SOBRECOSTO_PCT = 20.0
UMBRAL_BRECHA_AVANCES_PTS = 20.0
DIAS_SIN_12B = 90


def _n(v) -> float | None:
    return numero_de(v)


def _dias(desde: str, hasta: str) -> int | None:
    try:
        return (date.fromisoformat(hasta[:10]) - date.fromisoformat(desde[:10])).days
    except (TypeError, ValueError):
        return None


def indicadores(datos: dict, fuente_mef: str = MEF, fuente_qillqa: str = QILLQA) -> list[dict]:
    """Los números clave de la inversión, cada uno con su etiqueta, su formato (monto, porcentaje), un detalle corto y su
    fuente. Lo que no hay no aparece (nunca un 0 inventado)."""
    d = datos or {}
    anio = str(d.get("anio_fiscal") or "")
    costo, viable = _n(d.get("costo_actualizado")) or _n(d.get("monto_inversion")), _n(d.get("monto_viable"))
    pim, dev, acum = _n(d.get("pim_anio")), _n(d.get("devengado_anio")), _n(d.get("devengado_acumulado"))
    salida = []

    def poner(clave, etiqueta, valor, formato, detalle="", fuente=fuente_mef):
        if valor is not None:
            salida.append({"clave": clave, "etiqueta": etiqueta, "valor": round(valor, 2), "formato": formato, "detalle": detalle, "fuente": fuente})

    var = _n(d.get("variacion_costo_pct"))
    poner("costo_actualizado", "Costo actualizado", costo, "monto",
          f"{'+' if var and var > 0 else ''}{var:.1f} % frente al viable" if var is not None else (f"viable: S/ {viable:,.0f}" if viable else ""))
    poner("pim_anio", f"PIM {anio}".strip(), pim, "monto")
    poner("devengado_anio", f"Devengado {anio}".strip(), dev, "monto")
    poner("avance_financiero_pct", f"Avance financiero {anio}".strip(), _n(d.get("avance_financiero_pct")), "porcentaje", "devengado / PIM del año")
    poner("devengado_acumulado", "Devengado acumulado", acum, "monto")
    if acum is not None and costo:
        poner("avance_financiero_acumulado", "Avance financiero acumulado", acum / costo * 100, "porcentaje", "devengado acumulado / costo actualizado", fuente_qillqa)
    poner("avance_fisico_pct", "Avance físico", _n(d.get("avance_fisico_pct")), "porcentaje")
    poner("saldo_por_devengar", f"Saldo por devengar {anio}".strip(), _n(d.get("saldo_por_devengar")), "monto", "PIM menos devengado del año", fuente_qillqa)
    poner("monto_contratado", "Contratado (SEACE)", _n(d.get("monto_contratado")), "monto", "contratos del SEACE, en la consulta del MEF",
          fuente_mef)
    return salida


def alertas(datos: dict, hoy: str, fuente_mef: str = MEF, fuente_qillqa: str = QILLQA) -> list[dict]:
    """Las alertas de la inversión: {clave, nivel: alta|media|informativa, texto, motivo, fuente} (la `clave` es estable, para
    contarlas entre muchos CUI en el tablero). Primero las del MEF (tal cual);
    después las reglas de Qillqa, cada una con el dato que la dispara."""
    d = datos or {}
    det = d.get("mef_detalle") or {}
    salida = [{"clave": "mef", "nivel": "alta", "texto": a, "motivo": "la registra el MEF", "fuente": fuente_mef} for a in det.get("alertas") or []]

    def poner(clave, nivel, texto, motivo):
        salida.append({"clave": clave, "nivel": nivel, "texto": texto, "motivo": motivo, "fuente": fuente_qillqa})

    if d.get("paralizada") == "Sí":
        poner("paralizada", "alta", "Obra paralizada", "el MEF la registra como paralizada")
    if det.get("paralizaciones"):
        poner("paralizacion", "alta", "Con registro de paralización", f"{len(det['paralizaciones'])} registro(s) en el MEF")
    if d.get("pim_sin_devengado") == "Sí":
        poner("pim_sin_devengado", "alta", f"PIM sin devengado en {d.get('anio_fiscal') or 'el año'}", f"PIM {d.get('pim_anio')}, devengado {d.get('devengado_anio')}")
    fin = str(d.get("fecha_fin") or "")
    fisico = _n(d.get("avance_fisico_pct"))
    if fin and fin < hoy and (fisico is None or fisico < 100) and d.get("cierre_registrado") != "Sí":
        poner("plazo_vencido", "alta", "Plazo de ejecución vencido", f"el fin registrado era el {fin}" + (f"; avance físico {fisico:.1f} %" if fisico is not None else ""))
    var = _n(d.get("variacion_costo_pct"))
    if var is not None and var > UMBRAL_SOBRECOSTO_PCT:
        poner("sobrecosto", "media", f"El costo subió {var:.1f} % frente al viable", f"costo actualizado {d.get('costo_actualizado')} y viable {d.get('monto_viable')}; umbral {UMBRAL_SOBRECOSTO_PCT:.0f} %")
    acum, costo = _n(d.get("devengado_acumulado")), _n(d.get("costo_actualizado"))
    if fisico is not None and acum is not None and costo:
        fin_acum = acum / costo * 100
        if fin_acum - fisico > UMBRAL_BRECHA_AVANCES_PTS:
            poner("fisico_rezagado", "media", "El avance físico va muy por detrás del financiero",
                  f"físico {fisico:.1f} % y financiero acumulado {fin_acum:.1f} %; umbral {UMBRAL_BRECHA_AVANCES_PTS:.0f} puntos")
    if d.get("fase_ciclo") == "Ejecución" and d.get("formato_12b") == "No":
        poner("sin_12b", "media", "En ejecución sin seguimiento 12-B", "el MEF no registra el formato 12-B")
    ultimo = str(d.get("fecha_ultimo_12b") or "")
    dias = _dias(ultimo, hoy) if ultimo else None
    if dias is not None and dias > DIAS_SIN_12B and d.get("cierre_registrado") != "Sí":
        poner("12b_desactualizado", "media", f"El seguimiento 12-B no se actualiza hace {dias} días", f"última actualización el {ultimo}; umbral {DIAS_SIN_12B} días")
    if d.get("informes_control") == "Sí":
        poner("control", "informativa", "Tiene informes de control de la Contraloría", f"{len(det.get('control') or [])} informe(s)")
    return salida


def linea_de_tiempo(datos: dict, documentos: list[dict] | None = None) -> list[dict]:
    """Los hitos con fecha, en orden: {fecha, que, tipo (mef|contrato|obra|seguimiento|documento), detalle, enlace}."""
    d = datos or {}
    det = d.get("mef_detalle") or {}
    hitos = []

    def poner(fecha, que, tipo, detalle="", enlace=""):
        if fecha:
            hitos.append({"fecha": str(fecha)[:10], "que": que, "tipo": tipo, "detalle": detalle, "enlace": enlace})

    poner(d.get("fecha_registro"), "Registro en el Banco de Inversiones", "mef")
    poner(d.get("fecha_viabilidad"), f"Declarado {str(d.get('situacion_viabilidad') or 'viable').lower()}", "mef")
    poner(d.get("fecha_aprobacion_et"), "Expediente técnico aprobado", "mef")
    for c in det.get("contratos") or []:
        poner(c.get("fecha_convocatoria"), f"Convocatoria: {c.get('objeto') or 'contratación'}", "contrato", c.get("nomenclatura", ""))
        poner(c.get("fecha_contrato"), f"Contrato firmado: {c.get('objeto') or 'contratación'}", "contrato",
              " · ".join(x for x in (c.get("contratista", ""), f"S/ {c['monto_contratado']:,.2f}" if c.get("monto_contratado") else "") if x), c.get("enlace", ""))
    for o in det.get("obras") or []:
        poner(o.get("fecha_inicio"), "Inicio de obra (INFOBRAS)", "obra", o.get("modalidad", ""), o.get("enlace", ""))
    poner(d.get("fecha_inicio"), "Inicio de la ejecución registrado", "mef")
    poner(d.get("fecha_ultimo_12b"), "Última actualización del seguimiento 12-B", "seguimiento")
    poner(d.get("fecha_fin"), "Fin de la ejecución registrado", "mef")
    for doc in documentos or []:
        poner(doc.get("fecha"), doc.get("titulo") or "Documento", "documento", doc.get("detalle", ""))
    return sorted(hitos, key=lambda h: h["fecha"])


GRUPOS = (("provincia", "Misma provincia"), ("distrito", "Mismo distrito"), ("funcion", "Misma función"), ("fase_ciclo", "Misma fase"),
          ("estado_inversion", "Mismo estado"), ("nivel_gobierno", "Mismo nivel de gobierno"), ("sector", "Mismo sector"),
          ("uei", "Misma unidad ejecutora (UEI)"))


def grupos(caso: dict, datos: dict, otros: list[dict]) -> list[dict]:
    """A qué grupos pertenece la inversión y cuántos CUI tiene cada uno (puro): {campo, etiqueta, valor, cuantos}. `otros`:
    las demás fichas de proyecto de inversión como {provincia, distrito, datos}. Solo los grupos con más de uno."""
    def de(c: dict, d: dict, campo: str) -> str:
        return str((c.get(campo) if campo in ("provincia", "distrito") else (d or {}).get(campo)) or "")

    salida = []
    for campo, etiqueta in GRUPOS:
        valor = de(caso, datos, campo)
        if not valor:
            continue
        cuantos = 1 + sum(1 for o in otros if de(o, o.get("datos") or {}, campo) == valor)
        if cuantos > 1:
            salida.append({"campo": campo, "etiqueta": etiqueta, "valor": valor, "cuantos": cuantos})
    return salida


# --- el tablero de varios CUI (etapa 2 del laboratorio) ---------------------------------------------------------------

# Las alertas en plural, para el tablero (la misma regla que en la ficha, con su clave).
ALERTAS_TABLERO = {"paralizada": ("alta", "Obras paralizadas"), "paralizacion": ("alta", "Con registro de paralización"),
                   "pim_sin_devengado": ("alta", "PIM sin devengado en el año"), "plazo_vencido": ("alta", "Plazo de ejecución vencido"),
                   "mef": ("alta", "Con alertas del MEF"), "sobrecosto": ("media", f"Costo más de {UMBRAL_SOBRECOSTO_PCT:.0f} % sobre el viable"),
                   "fisico_rezagado": ("media", "Avance físico muy por detrás del financiero"), "sin_12b": ("media", "En ejecución sin 12-B"),
                   "12b_desactualizado": ("media", f"12-B sin actualizar más de {DIAS_SIN_12B} días"),
                   "control": ("informativa", "Con informes de control")}
def _del_anio(datos: dict, anio: int | None) -> tuple[float | None, float | None]:
    """El PIM y el devengado de un CUI en el año `anio` (puro): de su ejecución anual del MEF; si no la tiene, de sus
    montos del año si son de ese año; si no, (None, None): ese CUI no tiene dato de ese año (no es 0)."""
    if anio is None:
        return None, None
    for a in (datos.get("mef_detalle") or {}).get("anual") or []:
        if int(a.get("anio") or 0) == anio:
            return float(a.get("pim") or 0.0), float(a.get("devengado") or 0.0)
    if str(datos.get("anio_fiscal") or "") == str(anio):
        return _n(datos.get("pim_anio")), _n(datos.get("devengado_anio")) or 0.0
    return None, None


DIMENSIONES = (("provincia", "Provincia"), ("funcion", "Función"), ("fase_ciclo", "Fase del ciclo"), ("estado_inversion", "Estado"),
               ("nivel_gobierno", "Nivel de gobierno"), ("sector", "Sector"), ("uei", "Unidad ejecutora (UEI)"), ("tipo_inversion", "Tipo de inversión"),
               # Varios por CUI (2026-11-11, etapa 3): un CUI cuenta en cada contratista que tiene.
               ("contratistas", "Contratista (SEACE)"))


def _valores(f: dict, campo: str) -> list[str]:
    """Los valores de una ficha en una dimensión (puro): uno, o varios en los contratistas (de la ficha o, si aún no se
    guardaron, de su detalle del SEACE)."""
    d = f.get("datos") or {}
    if campo == "contratistas":
        from punku.mef_detalle import contratistas_de

        texto = d.get("contratistas") or contratistas_de(d.get("mef_detalle") or {})
        return [x.strip() for x in str(texto or "").split(";") if x.strip()] or ["(sin dato)"]
    return [str((f.get(campo) if campo in ("provincia", "distrito") else d.get(campo)) or "") or "(sin dato)"]


def tablero(fichas: list[dict], hoy: str) -> dict:
    """EL LABORATORIO DE VARIOS CUI (puro; 2026-11-11, Edison: «generar automáticamente consolidados, indicadores,
    estadísticas, gráficos, tablas comparativas… al seleccionar un gráfico… profundizar en las inversiones que lo componen
    y acceder directamente a sus fichas»). `fichas`: [{id, clave, titulo, provincia, distrito, datos}]. Con las MISMAS
    reglas que la ficha (`indicadores`, `alertas`): lo agregado cuadra con lo individual. → {total, totales, alertas,
    dimensiones, anual, ranking, fichas}. Un CUI sin un dato no suma 0: se cuenta cuántos lo tienen. El PIM, el devengado,
    el saldo, las distribuciones y el ranking son del MISMO año fiscal (el más reciente con datos)."""
    def suma(clave: str) -> dict:
        vals = [n for n in (_n((f.get("datos") or {}).get(clave)) for f in fichas) if n is not None]
        return {"suma": round(sum(vals), 2), "con_dato": len(vals)}

    # UN SOLO AÑO FISCAL para el PIM y el devengado (el más reciente que tenga alguno): sumar el PIM de 2017 con el de
    # 2026 no dice nada. De cada CUI, su fila de ese año en la ejecución anual del MEF (o sus montos si son de ese año).
    anios_todos = {int(a["anio"]) for f in fichas for a in ((f.get("datos") or {}).get("mef_detalle") or {}).get("anual") or [] if a.get("pim")}
    anios_todos |= {int(x) for x in ((f.get("datos") or {}).get("anio_fiscal") for f in fichas) if str(x or "").isdigit()}
    anio = max(anios_todos) if anios_todos else None
    del_anio = {f["id"]: _del_anio(f.get("datos") or {}, anio) for f in fichas}
    tot = {k: suma(k) for k in ("costo_actualizado", "monto_viable", "devengado_acumulado", "monto_contratado", "beneficiarios_num")}
    con = [v for v in del_anio.values() if v[0] is not None]
    tot["pim_anio"] = {"suma": round(sum(p for p, _ in con), 2), "con_dato": len(con)}
    tot["devengado_anio"] = {"suma": round(sum(d for _, d in con), 2), "con_dato": len(con)}
    tot["saldo_por_devengar"] = {"suma": round(sum(max(p - d, 0) for p, d in con), 2), "con_dato": len(con)}
    pim, dev = tot["pim_anio"]["suma"], tot["devengado_anio"]["suma"]
    tot["avance_financiero_pct"] = {"valor": round(dev / pim * 100, 2) if pim else None, "detalle": f"devengado / PIM {anio}" if anio else ""}
    anios = [str(anio)] if anio else []
    # Las alertas: cuántos CUI tienen cada una y cuáles (para abrirlas).
    por_alerta: dict[str, list[int]] = {}
    for f in fichas:
        for a in alertas({**(f.get("datos") or {})}, hoy):
            if f["id"] not in por_alerta.setdefault(a["clave"], []):
                por_alerta[a["clave"]].append(f["id"])
    al = [{"clave": k, "nivel": ALERTAS_TABLERO.get(k, ("media", k))[0], "texto": ALERTAS_TABLERO.get(k, ("media", k))[1], "cuantos": len(v), "ids": v}
          for k, v in por_alerta.items()]
    orden_nivel = {"alta": 0, "media": 1, "informativa": 2}
    al.sort(key=lambda x: (orden_nivel[x["nivel"]], -x["cuantos"]))
    # Las distribuciones: por cada dimensión, cuántos CUI, su PIM, su devengado y su costo.
    dims = []
    for campo, etiqueta in DIMENSIONES:
        grupos: dict[str, dict] = {}
        for f in fichas:
            d = f.get("datos") or {}
            for valor in _valores(f, campo):
                g = grupos.setdefault(valor, {"valor": valor, "cuantos": 0, "pim": 0.0, "devengado": 0.0, "costo": 0.0, "ids": []})
                g["cuantos"] += 1
                g["ids"].append(f["id"])
                p, v = del_anio[f["id"]]
                g["pim"] += p or 0.0
                g["devengado"] += v or 0.0
                g["costo"] += _n(d.get("costo_actualizado")) or 0.0
        items = sorted(grupos.values(), key=lambda g: (g["valor"] == "(sin dato)", -g["pim"], -g["cuantos"]))
        for g in items:
            g["avance"] = round(g["devengado"] / g["pim"] * 100, 2) if g["pim"] else None
            for k in ("pim", "devengado", "costo"):
                g[k] = round(g[k], 2)
        if len([g for g in items if g["valor"] != "(sin dato)"]) >= 1:
            dims.append({"campo": campo, "etiqueta": etiqueta, "items": items})
    # La ejecución por año de todos (del detalle del MEF de cada uno).
    por_anio: dict[int, dict] = {}
    for f in fichas:
        for a in ((f.get("datos") or {}).get("mef_detalle") or {}).get("anual") or []:
            t = por_anio.setdefault(a["anio"], {"anio": a["anio"], "pim": 0.0, "devengado": 0.0, "cuantos": 0})
            t["pim"] += a.get("pim") or 0.0
            t["devengado"] += a.get("devengado") or 0.0
            t["cuantos"] += 1
    anual = [{**t, "pim": round(t["pim"], 2), "devengado": round(t["devengado"], 2)} for _, t in sorted(por_anio.items())]
    # Los que más piden atención: el menor avance financiero del año entre los que tienen PIM.
    con_pim = []
    for f in fichas:
        p, v = del_anio[f["id"]]
        if p:
            con_pim.append({"id": f["id"], "cui": f.get("clave", ""), "titulo": f.get("titulo", ""), "pim": p, "devengado": v or 0.0,
                            "avance": round((v or 0.0) / p * 100, 2), "saldo": round(p - (v or 0.0), 2)})
    ranking = sorted(con_pim, key=lambda x: (x["avance"], -x["pim"]))[:10]
    return {"total": len(fichas), "anios": anios, "totales": tot, "alertas": al, "dimensiones": dims, "anual": anual, "ranking": ranking,
            # Para nombrar los CUI de una alerta o de un grupo al abrirlos.
            "fichas": [{"id": f["id"], "cui": f.get("clave", ""), "titulo": f.get("titulo", "")} for f in fichas]}
