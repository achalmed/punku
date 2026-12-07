"""punku/catalogo_mef.py — EL CATÁLOGO DE FILTROS DE UN CUI, con la jerarquía y los nombres oficiales (2026-11-12).

Edison: «los filtros de CUI… deben fusionarse por completo con el panel de filtros de la izquierda (uno solo, no dos
lugares), y agruparse jerárquicamente según los lineamientos oficiales… con los nombres oficiales estrictos». La fuente
es la ficha pública del Sistema de Seguimiento de Inversiones del MEF (SSI, «Aplicativo Informático del SSI»,
ofi5.mef.gob.pe/ssi, leída el 2026-11-12), que ordena así lo que dice el Banco de Inversiones de Invierte.pe:

  Datos Generales     (cabecera; I. INSTITUCIONALIDAD; II. DATOS DE LA FASE DE FORMULACIÓN Y EVALUACIÓN;
                       III. DATOS DE LA FASE EJECUCIÓN; IV. CONTRIBUCION AL CIERRE DE BRECHAS; V. CONVOCATORIAS FONIPREL;
                       VI. REGISTRO DE OBRAS PARALIZADAS (LEY N° 31589 Y SUS MODIFICATORIAS); VII. INFORMES DE CONTROL)
  Ejecución Financiera (I. INFORMACIÓN FINANCIERA (S/); II. HISTÓRICO DE DEVENGADO DE LA INVERSIÓN (S/);
                       III. HISTÓRICO DE DEVENGADO POR ESPECÍFICA (S/); IV. DETALLE POR UNIDAD EJECUTORA PRESUPUESTAL (S/))
  Contrataciones      (por tipo: I. OBRA, II. SERVICIO, III. BIENES, IV. CONSULTORÍA DE OBRA, V. CONVENIOS DE OBRAS POR
                       IMPUESTOS, VI. CONTRATOS DE SUPERVISION OXI, VII. OTROS DOCUMENTOS OXI)
  INFObras

Los grupos y las secciones van TAL CUAL los escribe el MEF (con sus mayúsculas y su «CONTRIBUCION» sin tilde); los
nombres de cada filtro, con las palabras del MEF en letra normal. Las secciones que la ficha no separaba (específicas,
unidades ejecutoras, cierre de brechas, FONIPREL, objeto de la contratación, Obras por Impuestos) salen del detalle que
trae la consulta (punku/mef_detalle.py `para_filtros`, desde el 2026-11-12). Lo que el MEF no trae no aparece. Después de lo del MEF, lo que calcula Qillqa (con su rótulo), lo de la entidad y el lugar.

Lo usan la fuente «casos» del Generador de consolidados (punku/consolidados.py: el panel de la izquierda) y, con las
mismas palabras, la lista de casos (web/src/componentes/casos/filtrosCui.ts `FACETAS_CUI`; lo comprueba
tests/test_catalogo_mef.py). Puro y sin dependencias.
"""
from __future__ import annotations

from typing import NamedTuple

DG = "Datos Generales"
EF = "Ejecución Financiera"
CONTRATACIONES = "Contrataciones"
INFOBRAS = "INFObras"
QILLQA = "Indicadores calculados por Qillqa"
DESPACHO = "Del despacho"
LUGAR = "Lugar"

INSTITUCIONALIDAD = "I. INSTITUCIONALIDAD"
FORMULACION = "II. DATOS DE LA FASE DE FORMULACIÓN Y EVALUACIÓN"
EJECUCION = "III. DATOS DE LA FASE EJECUCIÓN"
CIERRE_BRECHAS = "IV. CONTRIBUCION AL CIERRE DE BRECHAS"
FONIPREL = "V. CONVOCATORIAS FONIPREL"
PARALIZADAS = "VI. REGISTRO DE OBRAS PARALIZADAS (LEY N° 31589 Y SUS MODIFICATORIAS)"
CONTROL = "VII. INFORMES DE CONTROL"
INFORMACION_FINANCIERA = "I. INFORMACIÓN FINANCIERA (S/)"
HISTORICO_DEVENGADO = "II. HISTÓRICO DE DEVENGADO DE LA INVERSIÓN (S/)"
HISTORICO_ESPECIFICA = "III. HISTÓRICO DE DEVENGADO POR ESPECÍFICA (S/)"
DETALLE_UE = "IV. DETALLE POR UNIDAD EJECUTORA PRESUPUESTAL (S/)"

# El orden de los grupos y de las secciones de cada uno (el de la ficha del SSI; lo de Qillqa, de la entidad y el lugar, al final).
GRUPOS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (DG, ("", INSTITUCIONALIDAD, FORMULACION, EJECUCION, CIERRE_BRECHAS, FONIPREL, PARALIZADAS, CONTROL)),
    (EF, (INFORMACION_FINANCIERA, HISTORICO_DEVENGADO, HISTORICO_ESPECIFICA, DETALLE_UE)),
    (CONTRATACIONES, ("",)),
    (INFOBRAS, ("",)),
    (QILLQA, ("",)),
    (DESPACHO, ("",)),
    (LUGAR, ("",)),
)

SI_NO = ("Sí", "No")


class Filtro(NamedTuple):
    """Un filtro del catálogo: la clave del dato en la ficha (`datos.<clave>`; las de la ficha misma, sin prefijo: `clave`,
    `departamento`…), su nombre, su grupo y su sección, el orden de sus valores y el padre en cascada."""
    clave: str
    etiqueta: str
    grupo: str
    seccion: str = ""
    orden: tuple[str, ...] = ()
    padre: str = ""
    # True: es un dato de la ficha misma (no de `datos`).
    de_la_ficha: bool = False


CATALOGO: tuple[Filtro, ...] = (
    # --- Datos Generales: la cabecera de la ficha del SSI ------------------------------------------------------------------
    Filtro("clave", "Código único de inversión (CUI)", DG, de_la_ficha=True),
    Filtro("tipo_inversion", "Tipo de inversión", DG, orden=("Proyecto de inversión", "Programa de inversión", "IOARR")),
    Filtro("estado_inversion", "Estado de la inversión", DG, orden=("Activo", "Desactivado temporal", "Desactivado permanente", "Cerrado")),
    Filtro("fase_ciclo", "Fase del ciclo de inversión", DG, orden=("Programación multianual", "Formulación y evaluación", "Ejecución", "Funcionamiento")),
    Filtro("programacion_multianual", "¿Se encuentra programado en el PMI?", DG, orden=SI_NO),
    Filtro("cartera_priorizada", "En la cartera priorizada del PMI", DG, orden=SI_NO),
    Filtro("marco", "Marco (Invierte.pe o SNIP)", DG, orden=("Invierte.pe", "SNIP")),
    Filtro("fecha_registro", "Fecha de registro", DG),
    Filtro("codigo_snip", "Código SNIP", DG),
    # I. INSTITUCIONALIDAD
    Filtro("nivel_gobierno", "Nivel de gobierno", DG, INSTITUCIONALIDAD, ("Gobierno nacional", "Gobierno regional", "Gobierno local")),
    Filtro("sector", "Sector", DG, INSTITUCIONALIDAD),
    Filtro("opmi", "OPMI", DG, INSTITUCIONALIDAD),
    Filtro("uf", "Unidad formuladora (UF)", DG, INSTITUCIONALIDAD),
    Filtro("uei", "Unidad ejecutora de inversiones (UEI)", DG, INSTITUCIONALIDAD),
    # II. DATOS DE LA FASE DE FORMULACIÓN Y EVALUACIÓN
    Filtro("situacion_viabilidad", "Situación", DG, FORMULACION, ("Viable", "Aprobado", "En formulación", "No viable")),
    Filtro("fecha_viabilidad", "Fecha de viabilidad/aprobación", DG, FORMULACION),
    Filtro("monto_viable", "Costo de inversión viable / aprobado (S/) (a)", DG, FORMULACION),
    Filtro("control_concurrente_viable", "Costo de control concurrente (S/) (b), formulación y evaluación", DG, FORMULACION),
    Filtro("costo_total_viable", "Costo total de inversión viable / aprobado (S/) (a+b)", DG, FORMULACION),
    Filtro("decreto_emergencia", "Decreto de emergencia", DG, FORMULACION),
    Filtro("alerta_viabilidad", "Alerta de pérdida de vigencia o de viabilidad", DG, FORMULACION),
    Filtro("emergencia", "La inversión corresponde a un decreto de emergencia", DG, FORMULACION, SI_NO),
    Filtro("funcion", "Cadena funcional: función", DG, FORMULACION),
    Filtro("programa", "Cadena funcional: división funcional", DG, FORMULACION),
    Filtro("subprograma", "Cadena funcional: grupo funcional", DG, FORMULACION),
    Filtro("beneficiarios_num", "Beneficiarios (habitantes)", DG, FORMULACION),
    # III. DATOS DE LA FASE EJECUCIÓN
    Filtro("expediente_tecnico", "¿Tiene expediente técnico o documento equivalente?", DG, EJECUCION, SI_NO),
    Filtro("fecha_aprobacion_et", "Fecha de aprobación del expediente técnico", DG, EJECUCION),
    Filtro("formato_08", "Registro de la fase de ejecución (formato 8)", DG, EJECUCION, SI_NO),
    Filtro("modalidad_ejecucion", "Modalidad de ejecución", DG, EJECUCION),
    Filtro("formato_12b", "¿Tiene registro de seguimiento?", DG, EJECUCION, SI_NO),
    Filtro("fecha_ultimo_12b", "Última actualización del seguimiento (formato 12-B)", DG, EJECUCION),
    Filtro("cierre_registrado", "Registro de cierre", DG, EJECUCION, SI_NO),
    Filtro("fecha_inicio", "Fecha de inicio de ejecución", DG, EJECUCION),
    Filtro("fecha_fin", "Fecha de fin de ejecución", DG, EJECUCION),
    Filtro("costo_actualizado", "Costo de inversión actualizado (S/) (a)", DG, EJECUCION),
    Filtro("control_concurrente", "Costo de control concurrente (S/) (b), ejecución", DG, EJECUCION),
    Filtro("costo_controversias", "Costo de controversias (S/) (c)", DG, EJECUCION),
    Filtro("carta_fianza", "Monto de carta fianza (S/) (d)", DG, EJECUCION),
    Filtro("costo_total_actualizado", "Costo total de la inversión actualizado (S/) (a+b+c+d)", DG, EJECUCION),
    Filtro("avance_fisico_pct", "Avance físico (%)", DG, EJECUCION),
    # IV. CONTRIBUCION AL CIERRE DE BRECHAS
    Filtro("brecha_indicador", "Nombre del indicador", DG, CIERRE_BRECHAS),
    Filtro("brecha_etapa", "Etapa de verificación", DG, CIERRE_BRECHAS),
    # V. CONVOCATORIAS FONIPREL
    Filtro("foniprel", "En convocatorias de FONIPREL", DG, FONIPREL, SI_NO),
    Filtro("foniprel_ganador", "Ganador de FONIPREL", DG, FONIPREL, SI_NO),
    # VI y VII
    Filtro("paralizada", "Paralizada", DG, PARALIZADAS, SI_NO),
    Filtro("informes_control", "Con informes de control", DG, CONTROL, SI_NO),
    # --- Ejecución Financiera -------------------------------------------------------------------------------------------
    Filtro("anio_fiscal", "Año fiscal", EF, INFORMACION_FINANCIERA),
    Filtro("pim_anio", "PIM del año", EF, INFORMACION_FINANCIERA),
    Filtro("devengado_anio", "Devengado del año", EF, INFORMACION_FINANCIERA),
    Filtro("avance_acumulado_pct", "Avance financiero acumulado (%)", EF, INFORMACION_FINANCIERA),
    Filtro("avance_financiero_pct", "Avance financiero del año (%)", EF, INFORMACION_FINANCIERA),
    Filtro("saldo_por_devengar", "Saldo por devengar del año", EF, INFORMACION_FINANCIERA),
    Filtro("devengado_acumulado", "Devengado acumulado", EF, INFORMACION_FINANCIERA),
    Filtro("fuente_financiamiento", "Fuente de financiamiento", EF, INFORMACION_FINANCIERA),
    Filtro("pia_anio", "PIA del año", EF, HISTORICO_DEVENGADO),
    Filtro("certificado_anio", "Certificación del año", EF, HISTORICO_DEVENGADO),
    Filtro("comprometido_anio", "Compromiso anual", EF, HISTORICO_DEVENGADO),
    Filtro("especificas_gasto", "Específica de gasto", EF, HISTORICO_ESPECIFICA),
    Filtro("unidad_ejecutora_presupuestal", "Unidades ejecutoras", EF, DETALLE_UE),
    # --- Contrataciones e INFObras --------------------------------------------------------------------------------------
    Filtro("convocatoria_seace", "Con convocatoria en el SEACE", CONTRATACIONES, orden=SI_NO),
    Filtro("contratos_seace", "Con contratos en el SEACE", CONTRATACIONES, orden=SI_NO),
    Filtro("objeto_contratacion", "Objeto de la contratación", CONTRATACIONES, orden=("Obra", "Servicio", "Bienes", "Consultoría de obra")),
    Filtro("monto_contratado", "Monto contratado total (S/)", CONTRATACIONES),
    Filtro("contratistas", "Contratista", CONTRATACIONES),
    Filtro("obras_por_impuestos", "Con convenio de Obras por Impuestos", CONTRATACIONES, orden=SI_NO),
    Filtro("obra_infobras", "Con obra en INFObras", INFOBRAS, orden=SI_NO),
    # --- Lo que calcula Qillqa con los datos del MEF (no son datos oficiales) -------------------------------------------
    Filtro("pim_sin_devengado", "PIM sin devengado en el año", QILLQA, orden=SI_NO),
    Filtro("costo_sobre_viable", "Costo actualizado mayor que el viable", QILLQA, orden=SI_NO),
    Filtro("variacion_costo_pct", "Variación del costo frente al viable (%)", QILLQA),
    # --- Del despacho y el lugar --------------------------------------------------------------------------------------
    Filtro("monto_despacho", "Monto de la relación de la entidad (S/)", DESPACHO),
    Filtro("interes", "De interés de la entidad", DESPACHO, de_la_ficha=True),
    Filtro("bloque", "Región de la entidad u otras", DESPACHO, de_la_ficha=True),
    Filtro("departamento", "Departamento", LUGAR, de_la_ficha=True),
    Filtro("provincia", "Provincia", LUGAR, padre="departamento", de_la_ficha=True),
    Filtro("distrito", "Distrito", LUGAR, padre="provincia", de_la_ficha=True),
)


def clave_en_la_fuente(f: Filtro) -> str:
    """La clave del filtro en la fuente «casos» del motor de consolidados: `datos_<clave>` o la de la ficha misma."""
    return f.clave if f.de_la_ficha else f"datos_{f.clave}"


def errores() -> list[str]:
    """Lo que está mal en el catálogo (puro): claves repetidas, grupos o secciones que no están en `GRUPOS`, el orden de
    las secciones roto (el catálogo va en el orden de la ficha) o un padre que no está antes."""
    e: list[str] = []
    rango = {(g, s): (i, j) for i, (g, ss) in enumerate(GRUPOS) for j, s in enumerate(ss)}
    vistos: set[str] = set()
    anterior = (-1, -1)
    for f in CATALOGO:
        if f.clave in vistos:
            e.append(f"«{f.clave}» repetido")
        if (f.grupo, f.seccion) not in rango:
            e.append(f"«{f.clave}»: el grupo «{f.grupo}» o la sección «{f.seccion}» no está en GRUPOS")
        elif rango[(f.grupo, f.seccion)] < anterior:
            e.append(f"«{f.clave}»: fuera del orden de la ficha del SSI")
        else:
            anterior = rango[(f.grupo, f.seccion)]
        if f.padre and f.padre not in vistos:
            e.append(f"«{f.clave}»: su padre «{f.padre}» no va antes")
        vistos.add(f.clave)
    return e
