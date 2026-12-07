"""punku/mef_detalle.py — EL DETALLE DE UNA INVERSIÓN en las consultas públicas del MEF (2026-11-11; etapa 1 del laboratorio
de inversiones que aprobó Edison: «obtener y organizar automáticamente toda la información disponible… programación y
ejecución financiera, contrataciones y contratos, ejecución física, seguimiento, riesgos y alertas, cierre de brechas»).

Son los mismos servicios que usa la ficha pública del Sistema de Seguimiento de Inversiones (SSI, `script_ssi01_ws.js`):
la ejecución por mes y por fuente de financiamiento, los contratos del SEACE, las obras de INFOBRAS, los informes de
control, el indicador de brecha, las paralizaciones y las alertas. `traer` los pide en paralelo (lo que no responde queda
fuera, con su nombre en `sin_respuesta`); `normalizar` (puro) los deja en una forma estable con sus tildes, sus fechas ISO
y sus montos como número. Nada se inventa: lo que el MEF no trae no aparece. Lo prueba tests/test_mef_detalle.py.
"""
from __future__ import annotations

import asyncio
from typing import Any

from punku.texto import sin_gritos

BASE = "https://ofi5.mef.gob.pe"
# Cada sección: (ruta, datos del POST). `{cui}` se reemplaza.
SERVICIOS: dict[str, tuple[str, dict[str, Any]]] = {
    "mensual": ("/invierteWS/Dashboard/traeDevengSSI", {"id": "{cui}", "tipo": "MES"}),
    "fuentes": ("/invierteWS/Dashboard/traeDevengSSI", {"id": "{cui}", "tipo": "FTE"}),
    "contratos": ("/invierteWS/Ssi/traeContratoSeaceDWH", {"id": "{cui}", "codsnip": "{cui}", "vers": "v2"}),
    "obras": ("/ssi/Ssi/traeDatosObraDWH", {"id": "{cui}"}),
    "control": ("/ssi/Ssi/traeInfControlDWH", {"id": "{cui}"}),
    "brechas": ("/invierteWS/Ssi/traeCierreBrecha", {"id": "{cui}", "tipo": "BRE"}),
    "paralizaciones": ("/invierte/paraliza/traeListaParalizaPublico", {"id": "{cui}"}),
    "alertas_riesgo": ("/invierteWS/Ssi/traeAlertaRiesgoSSI", {"id": "{cui}", "tip": 3}),
    "alertas_seguimiento": ("/invierteWS/Ssi/traeAlertaRiesgoSSI", {"id": "{cui}", "tip": 4}),
    # La alerta de pérdida de vigencia o de viabilidad que la ficha del SSI muestra arriba (2026-11-12; `most_perd_vig`): se
    # llamaba nunca aunque `normalizar` ya leía su DES_ALERTA_VIAB. El tipo de inversión va en `tipo` (1, 2, 3).
    "alertas_viabilidad": ("/invierteWS/Ssi/traeAlertaPerdViab", {"id": "{cui}", "tipo": "{tipo}"}),
    # Las secciones que faltaban para los filtros (2026-11-12; la ficha del SSI las arma con estos mismos servicios):
    # III. HISTÓRICO DE DEVENGADO POR ESPECÍFICA, IV. DETALLE POR UNIDAD EJECUTORA PRESUPUESTAL, V. CONVOCATORIAS FONIPREL
    # y V. CONVENIOS DE OBRAS POR IMPUESTOS.
    "especificas": ("/invierteWS/Dashboard/traeDevEspecifica", {"id": "{cui}", "tipo": "ESPECIF"}),
    "unidades": ("/invierteWS/Dashboard/traeDevengSSI", {"id": "{cui}", "tipo": "UEP"}),
    "foniprel": ("/invierteWS/Dashboard/traeFoniprelSSI", {"id": "{cui}", "tipo": "FONI"}),
    "oxi": ("/invierteWS/Ssi/traeListaConvOXI", {"id": "{cui}"}),
}
ENCABEZADOS = {"X-Requested-With": "XMLHttpRequest", "User-Agent": "Qillqa (consulta publica de inversiones)"}


async def traer(cui: str, cliente, tipo: str = "1") -> dict:
    """Las respuestas crudas de cada servicio (en paralelo, con el cliente httpx que se le pasa): {seccion: lista} y
    `sin_respuesta` con las secciones que fallaron. Nunca lanza: el detalle es un añadido de la consulta."""
    async def una(seccion: str, ruta: str, datos: dict) -> tuple[str, list | None]:
        try:
            r = await cliente.post(BASE + ruta, data={k: (str(v).format(cui=cui, tipo=tipo) if isinstance(v, str) else v) for k, v in datos.items()},
                                   headers=ENCABEZADOS)
            if r.status_code != 200:
                return seccion, None
            j = r.json()
            return seccion, [x for x in j if isinstance(x, dict)] if isinstance(j, list) else None
        except Exception:  # noqa: BLE001 (red, JSON, tiempo: lo que no responde queda fuera)
            return seccion, None

    resultados = await asyncio.gather(*(una(s, ruta, d) for s, (ruta, d) in SERVICIOS.items()))
    crudos = {s: v for s, v in resultados if v is not None}
    crudos["sin_respuesta"] = [s for s, v in resultados if v is None]
    return crudos


# --- lo puro ------------------------------------------------------------------------------------------------------------


def _num(v) -> float | None:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n


def _texto(v, modo: str = "oracion") -> str:
    from punku.mef import con_tildes
    from punku.texto import SIGLAS

    t = str(v or "").strip()
    if not t:
        return ""
    # Una palabra sola en mayúsculas («OBRA») también grita; una sigla («SEACE») no.
    if " " not in t and t.isupper() and t not in SIGLAS and len(t) > 3:
        return con_tildes(t[:1] + t[1:].lower())
    return con_tildes(sin_gritos(t, modo))


def _fecha(v) -> str:
    from punku.mef import _fecha as fecha_ms
    from punku.mef import _fecha_corta

    t = str(v or "").strip()
    if not t:
        return ""
    return fecha_ms(t) if "Date" in t else _fecha_corta(t)


def _primero(d: dict, *claves):
    """El primer valor con contenido entre varias claves (los servicios no siempre llenan la misma)."""
    for k in claves:
        v = d.get(k)
        if v not in (None, "", 0, "0", 0.0):
            return v
    return None


def anual(ejecucion: list[dict] | None) -> list[dict]:
    """La ejecución por año (de `mef.URL_EJECUCION`), en orden: {anio, pia, pim, certificado, comprometido, devengado,
    girado} como números."""
    filas = [f for f in (ejecucion or []) if str(f.get("NUM_ANIO") or "").isdigit()]
    return [{"anio": int(f["NUM_ANIO"]), "pia": _num(f.get("MTO_PIA")) or 0.0, "pim": _num(f.get("MTO_PIM")) or 0.0,
             "certificado": _num(f.get("MTO_CERT")) or 0.0, "comprometido": _num(f.get("MTO_COMPROM")) or 0.0,
             "devengado": _num(f.get("MTO_DEVEN")) or 0.0, "girado": _num(f.get("MTO_GIRADO")) or 0.0}
            for f in sorted(filas, key=lambda x: int(x["NUM_ANIO"]))]


def normalizar(crudos: dict, ejecucion: list[dict] | None = None, hoy: str = "") -> dict:
    """El detalle en forma estable (puro): anual, mensual, fuentes, contratos, obras, control, brechas, paralizaciones,
    alertas, `consultado` y `sin_respuesta`."""
    mensual = sorted(({"anio": int(f["NUM_ANIO"]), "mes": int(f.get("COD_MES") or 0), "devengado": _num(f.get("MTO_DEVEN")) or 0.0}
                      for f in crudos.get("mensual") or [] if str(f.get("NUM_ANIO") or "").isdigit() and int(f.get("COD_MES") or 0) > 0),
                     key=lambda x: (x["anio"], x["mes"]))
    fuentes = [{"anio": int(f["NUM_ANIO"]) if str(f.get("NUM_ANIO") or "").isdigit() else None,
                "fuente": _texto(f.get("DES_FUENTE_FINANC")), "unidad_ejecutora": _texto(f.get("DES_UEP"), "titulo"),
                "pim": _num(f.get("MTO_PIM")) or 0.0, "devengado": _num(f.get("MTO_DEVEN")) or 0.0}
               for f in crudos.get("fuentes") or [] if f.get("DES_FUENTE_FINANC")]
    contratos = []
    for f in crudos.get("contratos") or []:
        contratos.append({
            "objeto": _texto(_primero(f, "OBJETO_CONTRATAC", "DES_OBJ_CONT", "OBJ_CONTRACTUAL")),
            "nomenclatura": str(_primero(f, "NOMENCLATURA", "CONVOCATORIA") or ""),
            "descripcion": _texto(_primero(f, "DES_ITEM", "DES_PROCESO")),
            "procedimiento": _texto(_primero(f, "PROCEDIM_SELEC", "TIPO_PROCESO")),
            "contratista": _texto(_primero(f, "NOM_CONTRATISTA", "NOM_GANADOR", "GANADOR"), "titulo"),
            "ruc": str(_primero(f, "RUC_CONTRATISTA", "NUM_RUC_POSTOR") or ""),
            "contrato": str(_primero(f, "NUM_CONTRATO", "DES_CONTRATO") or ""),
            "fecha_convocatoria": _fecha(_primero(f, "FEC_CONVOCATORIA", "FECHA_CONVOCATORIA", "FEC_CONVOC")),
            "fecha_buena_pro": _fecha(_primero(f, "FEC_BUENA_PRO")),
            "fecha_contrato": _fecha(_primero(f, "FEC_SUSCRIPCION_CONTR", "FEC_SUSCRIPCION")),
            "monto_referencial": _num(_primero(f, "MTO_REFERENCIAL_ITEM", "VALOR_REFER")),
            "monto_contratado": _num(_primero(f, "MTO_CONTRATADO_TOTAL", "MTO_CONTRATADO", "MTO_TOTAL", "MTO_ITEM")),
            "estado": _texto(_primero(f, "EST_ITEM", "ESTADO", "SITUACION")),
            "plazo_dias": _num(_primero(f, "DIAS_PLAZO", "PLAZO")),
            "enlace": str(_primero(f, "URL_CONTRATO", "DOC_URL") or ""),
        })
    obras = []
    for f in crudos.get("obras") or []:
        codigo = str(_primero(f, "COD_INFOBRAS", "NOBR_CODIGO") or "")
        obras.append({
            "codigo_infobras": codigo, "nombre": _texto(f.get("COBR_NOMOBRA")),
            "entidad": _texto(f.get("COBR_ENTIDADPUB"), "titulo"), "modalidad": _texto(_primero(f, "MODALIDAD_EJECUCION", "DES_MODALIDAD")),
            "naturaleza": _texto(f.get("NATURALEZA_OBRA")), "fecha_inicio": _fecha(_primero(f, "DSOB_FECHINI", "FECHA_INICIO")),
            "monto": _num(_primero(f, "NCNS_MONTOSOLES", "MTO_CONTRATADO_TOTAL", "MTO_CONTRATADO")),
            "supervision": _num(f.get("NSUP_VALORCONTRATOSOLES")),
            "lugar": ", ".join(x for x in (_texto(f.get("CUBI_DISTRITO"), "titulo"), _texto(f.get("CUBI_PROVINCIA"), "titulo")) if x),
            "enlace": f"https://infobras.contraloria.gob.pe/InfobrasWeb/Mapa/DetalleObra?ObraId={codigo}" if codigo.isdigit() else "",
        })
    control = [{"tipo": _texto(_primero(f, "TIPO_INFORME", "DES_TIPO", "TIPO")), "numero": str(_primero(f, "NUM_INFORME", "NUMERO") or ""),
                "asunto": _texto(_primero(f, "ASUNTO", "DES_ASUNTO")), "fecha": _fecha(_primero(f, "FEC_EMISION", "FECHA_EMISION")),
                "enlace": str(_primero(f, "URL_INFORME", "URL") or "")} for f in crudos.get("control") or []]
    brechas = [{"indicador": _texto(f.get("DES_BRECHA")), "unidad": _texto(f.get("DES_UM")), "contribucion": _num(f.get("VAL_CIERRE_BRECHA_F9")),
                "etapa": _texto(f.get("IND_CIE_BRE")), "estado": _texto(f.get("EST_CIE_BRE")), "fecha": _fecha(f.get("FEC_CREA"))}
               for f in crudos.get("brechas") or [] if f.get("DES_BRECHA")]
    # El «Aviso de Cierre» de la ficha del SSI (2026-11-12; `most_cie_bre`): sale del mismo servicio de brechas, con los días
    # pendientes y su glosa; se ignoraba.
    aviso_cierre = next((f"{_texto(f.get('DES_GLOSA_PEND'))}" + (f" ({int(_num(f.get('NUM_DIAS_PEND')) or 0)} días)" if _num(f.get("NUM_DIAS_PEND")) else "")
                         for f in crudos.get("brechas") or [] if _texto(f.get("DES_GLOSA_PEND"))), "")
    paralizaciones = [{k: v for k, v in ((k.lower(), (_fecha(v) if "FEC" in k else v)) for k, v in f.items()) if v not in (None, "", 0)}
                      for f in crudos.get("paralizaciones") or []]
    alertas = []
    viabilidad = [_texto(f.get("DES_ALERTA_VIAB")) for f in crudos.get("alertas_viabilidad") or [] if _texto(f.get("DES_ALERTA_VIAB"))]
    for f in (crudos.get("alertas_riesgo") or []) + (crudos.get("alertas_seguimiento") or []) + (crudos.get("alertas_viabilidad") or []):
        for k in ("DES_ALERTA_RIE", "DES_ALERTA_SEG", "DES_ALERTA_VIAB", "DES_ALERTA"):
            t = _texto(f.get(k))
            if t and t not in alertas:
                alertas.append(t)
    # La específica de gasto: el MEF a veces no trae su nombre (la ficha del SSI escribe entonces solo el código).
    especificas = [{"anio": int(f["NUM_ANIO"]) if str(f.get("NUM_ANIO") or "").isdigit() else None,
                    "codigo": str(f.get("COD_ESPECIFICA") or "").strip(), "nombre": _texto(f.get("DES_ESPECIFICA")),
                    "pim": _num(f.get("MTO_PIM")) or 0.0, "devengado": _num(f.get("MTO_DEVEN")) or 0.0}
                   for f in crudos.get("especificas") or [] if str(f.get("COD_ESPECIFICA") or "").strip()]
    unidades = [{"unidad": _texto(f.get("DES_UEP"), "titulo"), "pia": _num(f.get("MTO_PIA")) or 0.0, "pim": _num(f.get("MTO_PIM")) or 0.0,
                 "devengado": _num(f.get("MTO_DEVEN")) or 0.0} for f in crudos.get("unidades") or [] if f.get("DES_UEP")]
    # FONIPREL: el servicio devuelve una fila vacía cuando no hay convocatoria; ganador si trae producto (como la ficha del SSI).
    foniprel = [{"convocatoria": _texto(f.get("DES_CONVOCATORIA")), "expediente": str(f.get("DES_EXPEDIENTE") or ""),
                 "presentacion": _fecha(f.get("FEC_PRESENTACION")), "prioridad": _texto(f.get("DES_PRIORIDAD")),
                 "evaluacion": _texto(f.get("DES_EVALUACION")), "ganador": "Sí" if (_num(f.get("ID_PRODUCTO")) or 0) > 0 else "No",
                 "costo_viable": _num(f.get("MONTO_PM_TOT")), "cofinanciamiento": _num(f.get("MTO_COFINANCMTO"))}
                for f in crudos.get("foniprel") or [] if f.get("DES_CONVOCATORIA")]
    oxi = [{k.lower(): v for k, v in f.items() if v not in (None, "", 0)} for f in crudos.get("oxi") or []]
    return {"consultado": hoy, "anual": anual(ejecucion), "mensual": mensual, "fuentes": fuentes, "contratos": contratos, "obras": obras,
            "control": control, "brechas": brechas, "paralizaciones": paralizaciones, "alertas": alertas,
            "alerta_viabilidad": "; ".join(dict.fromkeys(viabilidad)), "aviso_cierre": aviso_cierre,
            "especificas": especificas, "unidades": unidades, "foniprel": foniprel, "oxi": oxi,
            "sin_respuesta": list(crudos.get("sin_respuesta") or [])}


def contratistas_de(detalle: dict) -> str:
    """Los contratistas de los contratos del SEACE, una vez cada uno y separados por «; » (puro; 2026-11-11, etapa 3: «SEACE
    para contratos y proveedores»). El mismo RUC con nombres escritos distinto cuenta una vez, con el primer nombre."""
    vistos: dict[str, str] = {}
    for c in detalle.get("contratos") or []:
        nombre = str(c.get("contratista") or "").strip()
        if nombre:
            vistos.setdefault(str(c.get("ruc") or "").strip() or nombre.lower(), nombre)
    return "; ".join(vistos.values())


def para_filtros(detalle: dict) -> dict:
    """Lo del detalle que sirve para filtrar y contar (puro), con las claves de la ficha: si tiene contratos en el SEACE y
    cuánto suman, si tiene obra en INFOBRAS y si tiene informes de control. Solo de las secciones que respondieron (una
    que no respondió no dice «No»)."""
    sin = set(detalle.get("sin_respuesta") or [])
    salida = {}
    if "contratos" not in sin:
        salida["contratos_seace"] = "Sí" if detalle.get("contratos") else "No"
        montos = [c["monto_contratado"] for c in detalle.get("contratos") or [] if c.get("monto_contratado")]
        if montos:
            salida["monto_contratado"] = f"S/ {sum(montos):,.2f}"
        if contratistas_de(detalle):
            salida["contratistas"] = contratistas_de(detalle)
    if "obras" not in sin:
        salida["obra_infobras"] = "Sí" if detalle.get("obras") else "No"
    if "control" not in sin:
        salida["informes_control"] = "Sí" if detalle.get("control") else "No"
    # Las secciones que faltaban (2026-11-12): cada una, una lista separada por «; » (cada valor cuenta aparte al filtrar).
    if "contratos" not in sin:
        objetos = _unicos(OBJETO_CONTRATACION.get(str(c.get("objeto") or "").upper(), str(c.get("objeto") or "")) for c in detalle.get("contratos") or [])
        if objetos:
            salida["objeto_contratacion"] = objetos
    if "oxi" not in sin and "oxi" in detalle:
        salida["obras_por_impuestos"] = "Sí" if detalle.get("oxi") else "No"
    if "especificas" not in sin and detalle.get("especificas"):
        salida["especificas_gasto"] = _unicos(" ".join(x for x in (e["codigo"], e.get("nombre") or "") if x) for e in detalle["especificas"])
    if "unidades" not in sin and detalle.get("unidades"):
        salida["unidad_ejecutora_presupuestal"] = _unicos(u["unidad"] for u in detalle["unidades"])
    if "fuentes" not in sin and detalle.get("fuentes"):
        salida["fuente_financiamiento"] = _unicos(f.get("fuente") or "" for f in detalle["fuentes"])
    if "brechas" not in sin:
        if detalle.get("brechas"):
            salida["brecha_indicador"] = _unicos(b.get("indicador") or "" for b in detalle["brechas"])
            salida["brecha_etapa"] = _unicos(b.get("etapa") or "" for b in detalle["brechas"])
    # El primer y el último devengado de la inversión (2026-11-12; la ficha del SSI los muestra en Ejecución Financiera), del
    # devengado por mes: «AAAA-MM».
    if "mensual" not in sin and detalle.get("mensual"):
        con = [m for m in detalle["mensual"] if (m.get("devengado") or 0) > 0]
        if con:
            salida["primer_devengado"] = f"{con[0]['anio']}-{con[0]['mes']:02d}"
            salida["ultimo_devengado"] = f"{con[-1]['anio']}-{con[-1]['mes']:02d}"
    if "alertas_viabilidad" not in sin and "alerta_viabilidad" in detalle:
        salida["alerta_viabilidad"] = detalle.get("alerta_viabilidad") or ""
    if "brechas" not in sin and detalle.get("aviso_cierre"):
        salida["aviso_cierre"] = detalle["aviso_cierre"]
    if "foniprel" not in sin and "foniprel" in detalle:
        salida["foniprel"] = "Sí" if detalle.get("foniprel") else "No"
        if detalle.get("foniprel"):
            salida["foniprel_ganador"] = "Sí" if any(f.get("ganador") == "Sí" for f in detalle["foniprel"]) else "No"
    return salida


# El objeto de la contratación con el nombre de su sección en la ficha del SSI (I. OBRA, II. SERVICIO, III. BIENES, IV.
# CONSULTORÍA DE OBRA), en letra normal.
OBJETO_CONTRATACION = {"OBRA": "Obra", "SERVICIO": "Servicio", "BIEN": "Bienes", "BIENES": "Bienes", "CONSULTORÍA DE OBRA": "Consultoría de obra",
                       "CONSULTORIA DE OBRA": "Consultoría de obra"}


def _unicos(valores) -> str:
    vistos: list[str] = []
    for v in valores:
        v = str(v or "").strip()
        if v and v not in vistos:
            vistos.append(v)
    return "; ".join(vistos)
