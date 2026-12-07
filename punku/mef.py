"""LA CONSULTA PÚBLICA DE INVERSIONES DEL MEF (2026-11-07; el SSI, «Seguimiento de Inversiones»).

El audio del equipo: «que estén haciendo una lista de los CUI, qué CUI están en verde, que están actualizados sus
presupuestos». Lo que dice el Estado de un CUI está en la consulta pública del MEF (la misma que abre el enlace de la
ficha): su nombre, su estado en el Banco de Inversiones (activo, desactivado, cerrado), su situación (viable, aprobado),
su costo actualizado, el PIM y el devengado del año, el devengado acumulado, si tiene expediente técnico y su avance. Aquí
se lee esa consulta y se traduce a los campos de la ficha del caso; QUÉ se guarda lo decide `api_casos` (solo los campos
que son del MEF por definición, con su fuente y su fecha en el historial).

La conexión se verifica (nunca `verify=False`): a los certificados del sistema se suma el intermedio público que el MEF
no envía (`certificados/`). Un solo servidor fijo, el CUI como dígitos y un tiempo límite: no hay entrada del usuario que
cambie adónde se conecta. `traducir` es pura (tests/test_mef.py).
"""
from __future__ import annotations

from punku.texto import sin_gritos

import re
import ssl
from datetime import datetime, timezone
from pathlib import Path

URL = "https://ofi5.mef.gob.pe/invierteWS/Ssi/traeDetInvSSI"
# La ejecución financiera por año (PIA, PIM, certificado, comprometido, devengado, girado): otra consulta pública del
# mismo SSI (2026-11-07; la ficha de inversiones no trae el PIM del año, que es lo que el asesor pregunta primero).
URL_EJECUCION = "https://ofi5.mef.gob.pe/invierteWS/Ssi/traeDevengSSIBI"
FICHA = "https://ofi5.mef.gob.pe/ssi/Ssi/Index?codigo={cui}&tipo=2"
AUTOR = "Ministerio de Economía y Finanzas"


def referencia_mef(cui: str, consulta: str) -> str:
    """La consulta del MEF de un CUI como referencia APA 7 (2026-11-16, Edison: «las fuentes deben ser estrictamente en
    sistema APA, en todo el sistema Qillqa»; qillqa/docs/decisiones.md §Toda fuente, en APA 7): una página que cambia y no
    tiene fecha, con el día de la consulta y la URL entera: «Ministerio de Economía y Finanzas. (s. f.). Sistema de
    Seguimiento de Inversiones (SSI): CUI 2483904. Recuperado el 7 de noviembre de 2026, de https://…». Texto llano (se
    guarda como la fuente de la situación, hasta 300 caracteres). Pura."""
    from tiqsi.apa import fecha_larga, referencia_pagina

    base = referencia_pagina(f"Sistema de Seguimiento de Inversiones (SSI): CUI {cui}" if cui else "Sistema de Seguimiento de Inversiones (SSI)", AUTOR)
    url = FICHA.format(cui=cui) if cui else "https://ofi5.mef.gob.pe/ssi/"
    dia = fecha_larga(consulta)
    return f"{base} Recuperado el {dia}, de {url}" if dia else f"{base} {url}"
INTERMEDIOS = Path(__file__).with_name("certificados")

# Los campos de la ficha del proyecto de inversión que SON del MEF: se ponen al día con cada consulta. Los demás (el
# nombre, las unidades) solo se llenan si están vacíos: el equipo pudo escribirlos de otro documento.
DEL_MEF = ("situacion_invierte", "monto_inversion", "pim", "pia", "devengado", "avance_financiero", "avance_fisico", "estado_expediente", "fase",
           # Los mismos datos SEPARADOS y con su tipo (2026-11-10; `separados`), para filtrar y contar sin mezclar.
           *("estado_inversion", "situacion_viabilidad", "paralizada", "fase_ciclo", "expediente_tecnico", "fecha_aprobacion_et",
             "fecha_viabilidad", "nivel_gobierno", "sector", "funcion", "programa", "marco", "programacion_multianual",
             "cartera_priorizada", "cierre_registrado", "formato_12b", "monto_viable", "anio_fiscal", "pia_anio", "pim_anio",
             "devengado_anio", "devengado_acumulado", "avance_financiero_pct", "avance_fisico_pct", "fecha_inicio", "fecha_fin"),
           # El catálogo de filtros de la inversión (2026-11-11, Edison: «el catálogo maestro de filtros… las opciones de cada
           # desplegable deben proceder de los registros reales»): lo que la consulta trae lleno, y lo que Qillqa calcula.
           *("tipo_inversion", "fecha_registro", "subprograma", "opmi", "uf", "uei", "costo_actualizado", "costo_total_actualizado", "beneficiarios_num",
             # Los costos de la ficha del SSI que se ignoraban (2026-11-12): (a+b) de formulación, (b), (c) y (d) de ejecución, SNIP.
             "codigo_snip", "decreto_emergencia", "avance_acumulado_pct", "saldo_acumulado", "primer_devengado", "ultimo_devengado",
             "alerta_viabilidad", "aviso_cierre", "costo_total_viable", "control_concurrente_viable", "control_concurrente", "costo_controversias", "carta_fianza",
             "formato_08", "fecha_ultimo_12b", "convocatoria_seace", "emergencia", "certificado_anio", "comprometido_anio",
             "saldo_por_devengar", "pim_sin_devengado", "costo_sobre_viable", "variacion_costo_pct",
             # Del detalle (punku/mef_detalle.py `para_filtros`).
             "contratos_seace", "monto_contratado", "contratistas", "obra_infobras", "informes_control",
             # Las secciones de la ficha del SSI que faltaban (2026-11-12).
             "objeto_contratacion", "obras_por_impuestos", "especificas_gasto", "unidad_ejecutora_presupuestal",
             "fuente_financiamiento", "brecha_indicador", "brecha_etapa", "foniprel", "foniprel_ganador"),
           "plazo_ejecucion", "modalidad_ejecucion", "beneficiarios")
SI_VACIO = ("nombre_proyecto", "unidad_ejecutora", "unidad_formuladora")


class ErrorMef(Exception):
    """La consulta no respondió o no trajo el CUI; el mensaje es para la persona."""


def _contexto_tls() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    for pem in sorted(INTERMEDIOS.glob("*.pem")):
        ctx.load_verify_locations(cafile=str(pem))
    return ctx


def _soles(v) -> str:
    try:
        n = float(v or 0)
    except (TypeError, ValueError):
        return ""
    return f"S/ {n:,.2f}" if n else ""


def costo_total_actualizado(d: dict) -> float:
    """El «Costo total de la inversión actualizado (S/) (a+b+c+d)» como lo calcula la ficha del SSI (script_ssi01.js:
    `costo_inv_tot = MTO_F8_C + MTO_LAUDO + MTO_CartFza`, redondeado al céntimo). MTO_F8_C ya es (a)+(b): el costo actualizado
    más el control concurrente; MTO_LAUDO, las controversias (c); MTO_CartFza, la carta fianza (d). Sin formato 8, 0."""
    return round((_numero(d.get("MTO_F8_C")) or 0) + (_numero(d.get("MTO_LAUDO")) or 0) + (_numero(d.get("MTO_CartFza")) or 0), 2)


def avance_acumulado(d: dict) -> dict:
    """El avance financiero acumulado (%) y el saldo por ejecutar acumulado, con las fórmulas de la ficha del SSI
    (script_ssi01.js: `dev_acum_inv / costo_inv_tot` y `costo_inv_tot - dev_acum_inv`). Sin costo total, nada."""
    total = costo_total_actualizado(d)
    if not total:
        return {}
    acumulado = _numero(d.get("DEV_ACUMULADO")) or 0
    return {"avance_acumulado_pct": f"{acumulado / total * 100:.1f}", "saldo_acumulado": f"S/ {round(total - acumulado, 2):,.2f}"}


def _soles_ssi(v) -> str:
    """Un monto que la ficha del SSI muestra siempre, también en cero («0.00»): el cero es un dato, no la falta de él. Sin el
    campo en la consulta, vacío."""
    if v is None or v == "":
        return ""
    n = _numero(v)
    return "" if n is None else f"S/ {n:,.2f}"


def _fecha(v) -> str:
    """«/Date(1586827163000)/» → «2020-04-14»."""
    m = re.search(r"\d{10,13}", str(v or ""))
    if not m:
        return ""
    ms = int(m.group())
    return datetime.fromtimestamp(ms / 1000 if ms > 10**11 else ms, tz=timezone.utc).date().isoformat()


def fase_de(d: dict) -> str:
    """La fase del ciclo de inversión que se desprende de los registros (puro): cierre, ejecución o formulación."""
    if str(d.get("CIERRE_REGISTRADO") or "").upper() == "SI":
        return "Funcionamiento (cierre registrado)"
    if str(d.get("TIENE_F8") or "").upper() == "SI" or float(d.get("DEV_ACUMULADO") or 0) > 0 or str(d.get("ET_REGISTRADO") or "").upper() == "SI":
        return "Ejecución"
    if d.get("SITUACION"):
        return f"Formulación y evaluación ({str(d['SITUACION']).lower()})"
    return ""


FASES_CICLO = ("Programación multianual", "Formulación y evaluación", "Ejecución", "Funcionamiento")
_NIVELES = {"GN": "Gobierno nacional", "GR": "Gobierno regional", "GL": "Gobierno local"}


def _si_no(v) -> str:
    """«SI»/1 → «Sí»; «NO»/0 → «No»; lo que no vino → «» (sin dato, que no es «No»)."""
    t = str(v if v is not None else "").strip().upper()
    if t in ("SI", "SÍ", "S", "1", "TRUE"):
        return "Sí"
    if t in ("NO", "N", "0", "FALSE"):
        return "No"
    return ""


def _fecha_corta(v) -> str:
    """«01/08/23» o «/Date(…)/» → «2023-08-01»; si no se entiende, «»."""
    t = str(v or "").strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})", t)
    if m:
        dia, mes, anio = int(m.group(1)), int(m.group(2)), int(m.group(3))
        anio = anio + 2000 if anio < 100 else anio
        return f"{anio:04d}-{mes:02d}-{dia:02d}" if 1 <= mes <= 12 and 1 <= dia <= 31 else ""
    return _fecha(t) if "Date" in t else ""


def _numero(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def avance_fisico(d: dict) -> float | None:
    """El avance físico en porcentaje (puro): el que muestra la consulta (`AVAN_FISICO`; -1 = no lo sabe); sin él, el
    `PORC_AVANCE_FIS` si es mayor que cero (2026-11-10: venía en 0 aunque la consulta dijera 7.55 %). None = sin dato."""
    a = _numero(d.get("AVAN_FISICO"))
    if a is not None:
        return a if a >= 0 else None
    p = _numero(d.get("PORC_AVANCE_FIS"))
    return p if p else None


def fase_ciclo(d: dict) -> str:
    """La fase del ciclo de inversión SOLA, una de `FASES_CICLO` (puro): la que dicen los registros, sin la situación."""
    return fase_de(d).split(" (")[0]


# Las tildes que el MEF no escribe en sus clasificadores (sector, función, programa, unidades): solo palabras frecuentes
# y sin duda; lo demás queda como viene.
_TILDES = {w.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u"): w for w in """
educación región regional producción administración construcción inversión inversiones economía energía minería protección
previsión gestión comunicación comunicaciones información planificación promoción participación organización operación
población atención innovación tecnología orientación integración infraestructura básica pública públicas público públicos
técnica técnico ciencia ingeniería vehículo vehículos aérea fluvial marítima interés nación técnicos agrícola agrícolas
hidráulica hidráulico eléctrica eléctrico electrificación ejecución formulación evaluación programación supervisión
regalías compensación consultoría elaboración adquisición ampliación recuperación instalación rehabilitación reconstrucción
contratación licitación adjudicación selección construcción reparación habilitación creación prevención transitabilidad
""".split() if w != w.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u")}


def con_tildes(texto: str) -> str:
    """Las tildes de las palabras de `_TILDES` (puro), conservando la mayúscula inicial: «Educacion» → «Educación»."""
    def una(m: re.Match) -> str:
        w = m.group(0)
        bien = _TILDES.get(w.lower())
        if not bien:
            return w
        return bien.upper() if w.isupper() and len(w) > 1 else (bien[:1].upper() + bien[1:] if w[:1].isupper() else bien)
    return re.sub(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]+", una, texto or "")


def modalidades(d: dict) -> str:
    """La modalidad de ejecución como la registra el MEF (puro), cada una aparte y sin repetir, separadas por «; »: el MEF
    junta varias con coma («ADMINISTRACIÓN DIRECTA,ADMINISTRACIÓN INDIRECTA - POR CONTRATA») y su orden cambia."""
    partes = {sin_gritos(x.strip()) for x in str(d.get("MODAL_EJEC") or "").split(",") if x.strip()}
    return "; ".join(sorted(partes))


_TIPOS = {"PROYECTO DE INVERSION": "Proyecto de inversión", "PROGRAMA DE INVERSION": "Programa de inversión", "IOARR": "IOARR"}


def tipo_inversion(d: dict) -> str:
    """El tipo de inversión como lo dice el MEF, con sus tildes (puro): proyecto, programa o IOARR."""
    t = str(d.get("DES_TIPO_INVERSION") or d.get("TIPO_FORMATO") or "").strip().upper()
    if not t:
        return ""
    return next((v for k, v in _TIPOS.items() if t.startswith(k)), con_tildes(sin_gritos(t)))


def separados(d: dict, anio: dict) -> dict:
    """LOS DATOS DEL MEF SEPARADOS Y CON SU TIPO (2026-11-10, Edison aprobó el plan de los filtros: «fase, estado y situación
    no se mezclan»; «el cero y la falta de dato son distintos»; «PIM y devengado del mismo año fiscal»). Puro. Cada campo
    es una sola cosa: el estado (activo, desactivado, cerrado), la situación (viable, aprobado), si está paralizada, la
    fase del ciclo, si tiene expediente técnico y sus fechas, el nivel de gobierno, el sector, la función y el programa, si
    está en la programación multianual o en la cartera priorizada, el cierre y el formato 12-B, los montos del año fiscal
    (todos del mismo año), el acumulado, los avances como número y el plazo como fechas. Lo que el MEF no dice queda
    vacío: «No» solo si el MEF dice NO; «S/ 0.00» solo si el año existe y el monto es cero."""
    fisico = avance_fisico(d)
    salida = {
        "estado_inversion": sin_gritos(str(d.get("ESTADO") or "").strip()),
        "situacion_viabilidad": sin_gritos(str(d.get("SITUACION") or "").strip()),
        "paralizada": _si_no(d.get("IND_PARALIZADA")),
        "fase_ciclo": fase_ciclo(d),
        "expediente_tecnico": _si_no(d.get("ET_REGISTRADO")),
        "fecha_aprobacion_et": _fecha(d.get("FEC_APROB_ET")),
        "fecha_viabilidad": _fecha(d.get("FEC_VIABLE")),
        "nivel_gobierno": _NIVELES.get(str(d.get("NIVEL") or "").strip().upper(), ""),
        "sector": con_tildes(sin_gritos(str(d.get("SECTOR") or "").strip(), "titulo")),
        "funcion": con_tildes(sin_gritos(str(d.get("FUNCION") or d.get("DES_FUNCION") or "").strip())),
        "programa": con_tildes(sin_gritos(str(d.get("DES_PROGRAMA") or "").strip())),
        "marco": "Invierte.pe" if str(d.get("MARCO") or "").upper() == "INVIERTE" else ("SNIP" if str(d.get("MARCO") or "").upper() == "SNIP" else ""),
        "programacion_multianual": _si_no(d.get("IND_REG_PMI")),
        "cartera_priorizada": _si_no(d.get("ES_CARTERA_PRIORIZADA")),
        "cierre_registrado": _si_no(d.get("CIERRE_REGISTRADO")),
        "formato_12b": _si_no(d.get("TIENE_F12B")),
        "monto_viable": _soles(d.get("MTO_VIABLE")),
        "devengado_acumulado": _soles(d.get("DEV_ACUMULADO")) or ("S/ 0.00" if _numero(d.get("DEV_ACUMULADO")) == 0 else ""),
        # El avance físico: el MEF da -1 cuando no lo sabe (no es cero).
        "avance_fisico_pct": f"{fisico:.2f}" if fisico is not None else "",
        "fecha_inicio": _fecha_corta(d.get("FEC_INI_EJ")),
        "fecha_fin": _fecha_corta(d.get("FEC_FIN_EJ")),
        # El catálogo de filtros (2026-11-11): identificación, institucionalidad, clasificación funcional, formulación,
        # ejecución, seguimiento y contrataciones, solo lo que la consulta trae lleno. Un monto en 0 que el MEF usa como
        # «no hay» (los del PMI, la variación) no se toma.
        "tipo_inversion": tipo_inversion(d),
        "fecha_registro": _fecha(d.get("FEC_REGISTRO")),
        "subprograma": con_tildes(sin_gritos(str(d.get("DES_SUB_PROGRAMA") or "").strip())),
        "opmi": con_tildes(sin_gritos(str(d.get("NOMBRE_OPMI") or "").strip(), "titulo")),
        "uf": con_tildes(sin_gritos(str(d.get("DES_UNIDAD_UF") or "").strip(), "titulo")),
        "uei": con_tildes(sin_gritos(str(d.get("DES_UNIDAD_UEI") or "").strip(), "titulo")),
        "costo_actualizado": _soles(d.get("COSTO_ACTUALIZADO")),
        # III. DATOS DE LA FASE EJECUCIÓN del SSI: «Costo total de la inversión actualizado (S/) (a+b+c+d)» (2026-11-12, Edison: «los
        # montos que estamos usando en documentos son estos»), con la regla de la propia página (`costo_total_actualizado`).
        "costo_total_actualizado": _soles(costo_total_actualizado(d)),
        # Lo que la consulta traía y Qillqa ignoraba (2026-11-12, Edison: «no puede ser que esos datos se estén ignorando»), con
        # el nombre de la ficha del SSI. II. DATOS DE LA FASE DE FORMULACIÓN Y EVALUACIÓN: costo de control concurrente (b) y
        # costo total de inversión viable / aprobado (a+b). III. DATOS DE LA FASE EJECUCIÓN: costo de control concurrente (b),
        # costo de controversias (c) y monto de carta fianza (d), en cero cuando la ficha dice 0.00 (solo con formato 8).
        "costo_total_viable": _soles(d.get("MTO_TOT_VIAB")),
        "control_concurrente_viable": _soles_ssi(d.get("MTO_CCONCURR_FYE")) if _soles(d.get("MTO_VIABLE")) else "",
        **({"control_concurrente": _soles_ssi(d.get("MTO_CCONCURR_EJE")), "costo_controversias": _soles_ssi(d.get("MTO_LAUDO")),
            "carta_fianza": _soles_ssi(d.get("MTO_CartFza"))} if costo_total_actualizado(d) else {}),
        # La cabecera de la ficha: el código SNIP (el de los proyectos del SNIP; en los de Invierte.pe repite el CUI).
        "codigo_snip": str(d.get("COD_SNIP") or "").strip() if str(d.get("COD_SNIP") or "").strip() not in ("", "0") else "",
        "beneficiarios_num": str(int(float(d["BENEFICIARIO"]))) if (_numero(d.get("BENEFICIARIO")) or 0) > 0 else "",
        "formato_08": _si_no(d.get("TIENE_F8")),
        "fecha_ultimo_12b": _fecha(d.get("FECHA_ULT_ACT_F12B")),
        "convocatoria_seace": _si_no(d.get("CON_CONVOCATORIA_SEACE") or d.get("DES_CONVOCATORIA")),
        # «La inversión corresponde a un decreto de emergencia»: la ficha del SSI lo lee de DES_EXCEPCION («SI, <decreto>» o «NO»;
        # 2026-11-12: antes se leía DS_EMERGENCIA, que el SSI no usa). Con datos de la consulta, nunca vacío.
        "emergencia": "Sí" if str(d.get("DES_EXCEPCION") or "").strip() or _si_no(d.get("DS_EMERGENCIA")) == "Sí" else ("No" if d.get("CODIGO_UNICO") else ""),
        "decreto_emergencia": str(d.get("DES_EXCEPCION") or "").strip(),
        # El avance y el saldo ACUMULADOS como los calcula la ficha del SSI (sobre el costo total (a+b+c+d)): devengado acumulado
        # entre el costo total, y el costo total menos el devengado acumulado.
        **avance_acumulado(d),
    }
    # Lo que CALCULA Qillqa (no es un dato oficial; su rótulo lo dice): el costo frente al viable.
    viable, actual = _numero(d.get("MTO_VIABLE")) or 0, _numero(d.get("COSTO_ACTUALIZADO")) or 0
    if viable > 0 and actual > 0:
        salida["costo_sobre_viable"] = "Sí" if actual > viable else "No"
        salida["variacion_costo_pct"] = f"{(actual - viable) / viable * 100:.2f}"
    if anio:
        salida.update({
            "anio_fiscal": str(anio["anio"]),
            "pia_anio": _soles(anio["pia"]) or "S/ 0.00",
            "pim_anio": _soles(anio["pim"]) or "S/ 0.00",
            "devengado_anio": _soles(anio["devengado"]) or "S/ 0.00",
            # Sin PIM no hay avance que medir (no es 0 %).
            "avance_financiero_pct": f"{anio['devengado'] / anio['pim'] * 100:.2f}" if anio["pim"] else "",
            "certificado_anio": _soles(anio.get("certificado")) or "S/ 0.00",
            "comprometido_anio": _soles(anio.get("comprometido")) or "S/ 0.00",
            # Calculados por Qillqa, del mismo año fiscal: lo que falta devengar y si hay PIM sin un sol devengado.
            "saldo_por_devengar": _soles(max(anio["pim"] - anio["devengado"], 0)) or "S/ 0.00" if anio["pim"] else "",
            "pim_sin_devengado": ("Sí" if anio["devengado"] == 0 else "No") if anio["pim"] > 0 else "",
        })
    return {k: v for k, v in salida.items() if v}


def anio_vigente(ejecucion: list[dict] | None) -> dict:
    """La fila del año más reciente de la ejecución por años (puro): {anio, pia, pim, certificado, comprometido, devengado,
    girado} como números, o {} si no hay filas."""
    filas = [f for f in (ejecucion or []) if str(f.get("NUM_ANIO") or "").isdigit()]
    if not filas:
        return {}
    f = max(filas, key=lambda x: int(x["NUM_ANIO"]))
    num = lambda k: float(f.get(k) or 0)  # noqa: E731
    return {"anio": int(f["NUM_ANIO"]), "pia": num("MTO_PIA"), "pim": num("MTO_PIM"), "certificado": num("MTO_CERT"),
            "comprometido": num("MTO_COMPROM"), "devengado": num("MTO_DEVEN"), "girado": num("MTO_GIRADO")}


def traducir(d: dict, hoy: str, ejecucion: list[dict] | None = None) -> dict:
    """Lo que dice el MEF, en los campos de la ficha (puro): {campos: {clave: valor}, entidad, titulo, enlace, fuente,
    resumen (una línea para la persona), crudo (lo que se usó)}. `ejecucion`: las filas por año de `URL_EJECUCION`; sin
    ellas, el PIM y el devengado del año salen de la ficha si los trae (`PIM_ANO_VIGENTE`, `DEV_ANO_VIGENTE`) y, si no,
    se omiten (nunca un «S/ 0.00» inventado)."""
    cui = str(d.get("CODIGO_UNICO") or "")
    anio = anio_vigente(ejecucion)
    estado, situacion = (d.get("ESTADO") or "").strip(), (d.get("SITUACION") or "").strip()
    et = "Expediente técnico registrado" if str(d.get("ET_REGISTRADO") or "").upper() == "SI" else "Sin expediente técnico registrado"
    if _fecha(d.get("FEC_APROB_ET")):
        et += f" (aprobado el {_fecha(d.get('FEC_APROB_ET'))})"
    if anio:
        pim_txt = f"{_soles(anio['pim']) or 'S/ 0.00'} ({anio['anio']})"
        devengado = f"{_soles(anio['devengado']) or 'S/ 0.00'} en {anio['anio']}"
        pia_txt = f"{_soles(anio['pia']) or 'S/ 0.00'} ({anio['anio']})"
        avance_fin = f"{anio['devengado'] / anio['pim'] * 100:.1f} % del PIM {anio['anio']}" if anio["pim"] else ""
    else:
        pim_txt = _soles(d.get("PIM_ANO_VIGENTE"))
        devengado = f"{_soles(d.get('DEV_ANO_VIGENTE'))} en el año" if _soles(d.get("DEV_ANO_VIGENTE")) else ""
        pia_txt, avance_fin = "", ""
    acumulado = _soles(d.get("DEV_ACUMULADO"))
    plazo = " – ".join(x for x in (str(d.get("FEC_INI_EJ") or "").strip(), str(d.get("FEC_FIN_EJ") or "").strip()) if x)
    campos = {
        # Sin gritar (2026-11-08): el MEF escribe todo en mayúsculas; aquí, mayúscula inicial (nombre) o de título (unidades).
        "nombre_proyecto": sin_gritos((d.get("NOMBRE_INVERSION") or "").strip()),
        "unidad_ejecutora": sin_gritos((d.get("DES_UNIDAD_UEI") or "").strip(), "titulo"),
        "unidad_formuladora": sin_gritos((d.get("DES_UNIDAD_UF") or "").strip(), "titulo"),
        "situacion_invierte": " · ".join(x for x in (estado, situacion) if x),
        "monto_inversion": _soles(d.get("COSTO_ACTUALIZADO")) or _soles(d.get("MTO_VIABLE")),
        "pim": pim_txt,
        "pia": pia_txt,
        "devengado": " · ".join(x for x in (devengado, (f"{acumulado} acumulado" if acumulado else "")) if x),
        "avance_financiero": avance_fin,
        "plazo_ejecucion": plazo,
        "modalidad_ejecucion": modalidades(d),
        "beneficiarios": f"{int(float(d['BENEFICIARIO'])):,}".replace(",", " ") if str(d.get("BENEFICIARIO") or "").replace(".", "").isdigit() and float(d["BENEFICIARIO"]) > 0 else "",
        # AVAN_FISICO es el avance que muestra la consulta (-1: no lo sabe); PORC_AVANCE_FIS venía siempre en 0 (2026-11-10).
        "avance_fisico": f"{avance_fisico(d):.1f} %" if avance_fisico(d) is not None else "",
        "estado_expediente": et,
        "fase": fase_de(d),
    }
    campos = {k: v for k, v in campos.items() if v}
    campos.update(separados(d, anio))
    if str(d.get("IND_PARALIZADA") or "").upper() in ("SI", "S", "1"):
        campos["situacion_invierte"] = (campos.get("situacion_invierte", "") + " · PARALIZADA").strip(" ·")
    return {
        "cui": cui, "campos": campos, "entidad": sin_gritos((d.get("ENTIDAD") or "").strip(), "titulo"), "titulo": campos.get("nombre_proyecto", ""),
        "enlace": FICHA.format(cui=cui), "fuente": referencia_mef(cui, hoy),
        "resumen": f"{estado or 'sin estado'}, {situacion or 'sin situación'}; PIM {campos.get('pim', 'sin dato')}; devengado {campos.get('devengado', 'sin dato')}",
        "ejecucion": [{"anio": int(f["NUM_ANIO"]), "pia": f.get("MTO_PIA"), "pim": f.get("MTO_PIM"), "devengado": f.get("MTO_DEVEN"), "girado": f.get("MTO_GIRADO")}
                      for f in sorted((x for x in (ejecucion or []) if str(x.get("NUM_ANIO") or "").isdigit()), key=lambda x: int(x["NUM_ANIO"]))],
        "crudo": {k: d.get(k) for k in ("CODIGO_UNICO", "NOMBRE_INVERSION", "ESTADO", "SITUACION", "ENTIDAD", "COSTO_ACTUALIZADO",
                                         "MTO_VIABLE", "PIM_ANO_VIGENTE", "DEV_ANO_VIGENTE", "DEV_ACUMULADO", "ET_REGISTRADO",
                                         "PORC_AVANCE_FIS", "TIENE_F8", "CIERRE_REGISTRADO", "MARCO", "FEC_INI_EJ", "FEC_FIN_EJ", "MODAL_EJEC", "BENEFICIARIO",
                                         "AVAN_FISICO", "NIVEL", "SECTOR", "FUNCION", "DES_PROGRAMA", "IND_REG_PMI", "ES_CARTERA_PRIORIZADA",
                                         "TIENE_F12B", "IND_PARALIZADA", "FEC_VIABLE", "FEC_APROB_ET")},
    }


async def consultar(cui: str, hoy: str) -> dict:
    """La consulta del MEF de un CUI, traducida. ErrorMef si no responde o no lo conoce."""
    import httpx

    cui = re.sub(r"\D", "", cui or "")
    if len(cui) != 7:
        raise ErrorMef("Un CUI tiene siete dígitos.")
    try:
        async with httpx.AsyncClient(timeout=25, verify=_contexto_tls(), follow_redirects=False) as c:
            r = await c.post(URL, data={"id": cui, "tipo": "2"}, headers={"X-Requested-With": "XMLHttpRequest",
                                                                           "User-Agent": "Qillqa (consulta publica de inversiones)"})
    except httpx.HTTPError as e:
        raise ErrorMef(f"La consulta del MEF no respondió ({type(e).__name__}). Inténtelo más tarde o ábrala en el enlace.") from e
    if r.status_code != 200:
        raise ErrorMef(f"La consulta del MEF respondió {r.status_code}.")
    try:
        lista = r.json()
    except ValueError as e:
        raise ErrorMef("La consulta del MEF no devolvió datos legibles.") from e
    if not lista or not lista[0].get("CODIGO_UNICO") or str(lista[0].get("DES_VERIF")) not in ("0", "None", ""):
        raise ErrorMef(f"El MEF no tiene el CUI {cui}.")
    if not lista[0].get("NOMBRE_INVERSION") and not lista[0].get("ESTADO"):
        raise ErrorMef(f"El MEF no tiene datos del CUI {cui}.")
    from punku import mef_detalle

    ejecucion: list[dict] = []
    crudos: dict = {"sin_respuesta": list(mef_detalle.SERVICIOS)}
    try:
        async with httpx.AsyncClient(timeout=25, verify=_contexto_tls(), follow_redirects=False) as c:
            r2 = await c.post(URL_EJECUCION, data={"id": cui}, headers={"X-Requested-With": "XMLHttpRequest",
                                                                      "User-Agent": "Qillqa (consulta publica de inversiones)"})
            if r2.status_code == 200:
                ejecucion = [x for x in r2.json() if isinstance(x, dict)]
            # El detalle del laboratorio de la inversión (2026-11-11, punku/mef_detalle.py): en paralelo; lo que no
            # responde queda fuera sin detener la consulta.
            crudos = await mef_detalle.traer(cui, c, str(lista[0].get("COD_TIPO_INVERSION") or "1"))
    except (httpx.HTTPError, ValueError):
        pass                 # sin la ejecución por años, la ficha sale igual, sin PIM del año
    salida = traducir(lista[0], hoy, ejecucion)
    salida["detalle"] = mef_detalle.normalizar(crudos, ejecucion, hoy)
    salida["campos"].update(mef_detalle.para_filtros(salida["detalle"]))
    return salida


def cambios_mef(datos_actuales: dict, mef_campos: dict) -> dict:
    """Qué cambia en la ficha con lo del MEF (puro): los campos del MEF siempre que difieran; los de `SI_VACIO`, solo si
    están vacíos. → {campo: (antes, después)}."""
    salida = {}
    for k, v in mef_campos.items():
        antes = str((datos_actuales or {}).get(k) or "")
        if k in DEL_MEF and v != antes:
            salida[k] = (antes, v)
        elif k in SI_VACIO and not antes:
            salida[k] = (antes, v)
    return salida


def separados_de_resumen(datos: dict) -> dict:
    """Para la ficha que aún no se actualizó con el MEF desde que se separan los datos (2026-11-10): el estado, la situación,
    si está paralizada, la fase y si tiene expediente técnico, leídos de su resumen en texto (puro). Solo lo que se lee con
    certeza; lo demás, vacío hasta «Actualizar del MEF»."""
    salida = {}
    partes = [x.strip() for x in str(datos.get("situacion_invierte") or "").split("·") if x.strip()]
    if partes:
        salida["estado_inversion"] = sin_gritos(partes[0])
    if len(partes) > 1 and partes[1].upper() != "PARALIZADA":
        salida["situacion_viabilidad"] = sin_gritos(partes[1])
    if any(x.upper() == "PARALIZADA" for x in partes):
        salida["paralizada"] = "Sí"
    fase = str(datos.get("fase") or "").split(" (")[0].strip()
    if fase in FASES_CICLO:
        salida["fase_ciclo"] = fase
    et = str(datos.get("estado_expediente") or "").strip().lower()
    if et.startswith("expediente técnico registrado"):
        salida["expediente_tecnico"] = "Sí"
    elif et.startswith("sin expediente técnico"):
        salida["expediente_tecnico"] = "No"
    return salida
