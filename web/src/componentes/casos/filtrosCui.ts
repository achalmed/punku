/**
 * LOS FILTROS DE UN CUI (2026-11-10; con la jerarquía oficial desde el 2026-11-12). Edison: «los filtros de CUI… deben
 * fusionarse por completo con el panel de filtros de la izquierda (uno solo, no dos lugares), y agruparse jerárquicamente
 * según los lineamientos oficiales… con los nombres oficiales estrictos».
 *
 * El oficio con varios CUI ya no filtra por su cuenta: van los CUI que deja el panel de la izquierda del Generador (la
 * fuente «casos», que declara el mismo catálogo en el servidor: punku/catalogo_mef.py) y se desmarcan a mano los que no
 * van (`conAccion`). `FACETAS_CUI` es ese mismo catálogo para la lista de casos (que filtra en el navegador): los grupos y
 * las secciones de la ficha del Sistema de Seguimiento de Inversiones del MEF, tal cual, y cada filtro con las palabras
 * del MEF. Que digan lo mismo que el servidor lo comprueba tests/test_catalogo_mef.py.
 * Pruebas: web/pruebas/filtrosCui.test.ts.
 */
import type { Faceta } from '@qillqa/tiqsi'

/** La selección después de una acción sobre los CUI que se ven: «solo» deja elegidos exactamente esos; «sumar» los añade a
 *  los ya elegidos; «quitar» los saca. Nunca toca lo que no se ve salvo con «solo». */
export function conAccion(elegidos: Set<number>, visibles: number[], accion: 'solo' | 'sumar' | 'quitar'): Set<number> {
  if (accion === 'solo') return new Set(visibles)
  const n = new Set(elegidos)
  for (const id of visibles) {
    if (accion === 'sumar') n.add(id)
    else n.delete(id)
  }
  return n
}

// Los grupos y las secciones, TAL CUAL los escribe la ficha del SSI (punku/catalogo_mef.py; «CONTRIBUCION» va sin tilde allí).
const DG = 'Datos Generales'
const EF = 'Ejecución Financiera'
const CONTRATACIONES = 'Contrataciones'
const INFOBRAS = 'INFObras'
const QILLQA = 'Indicadores calculados por Qillqa'
const DESPACHO = 'Del despacho'
const LUGAR = 'Lugar'
const INSTITUCIONALIDAD = 'I. INSTITUCIONALIDAD'
const FORMULACION = 'II. DATOS DE LA FASE DE FORMULACIÓN Y EVALUACIÓN'
const EJECUCION = 'III. DATOS DE LA FASE EJECUCIÓN'
const CIERRE_BRECHAS = 'IV. CONTRIBUCION AL CIERRE DE BRECHAS'
const FONIPREL = 'V. CONVOCATORIAS FONIPREL'
const PARALIZADAS = 'VI. REGISTRO DE OBRAS PARALIZADAS (LEY N° 31589 Y SUS MODIFICATORIAS)'
const CONTROL = 'VII. INFORMES DE CONTROL'
const INFORMACION_FINANCIERA = 'I. INFORMACIÓN FINANCIERA (S/)'
const HISTORICO_DEVENGADO = 'II. HISTÓRICO DE DEVENGADO DE LA INVERSIÓN (S/)'
const HISTORICO_ESPECIFICA = 'III. HISTÓRICO DE DEVENGADO POR ESPECÍFICA (S/)'
const DETALLE_UE = 'IV. DETALLE POR UNIDAD EJECUTORA PRESUPUESTAL (S/)'
const SI_NO = ['Sí', 'No']

/** Las facetas de un CUI, en el orden de la ficha del SSI. Las claves son las de la ficha (`datos.<clave>`), salvo las que
 *  la lista de casos arma aparte (facetasCasos.ts `registroDeFicha`): `cui`, `estado`, `situacion`, `fase`, `expediente`,
 *  `pim`, `devengado` y `avance_financiero`. */
export const FACETAS_CUI: Faceta[] = [
  { clave: 'cui', etiqueta: 'Código único de inversión (CUI)', tipo: 'codigos', grupo: DG },
  { clave: 'tipo_inversion', etiqueta: 'Tipo de inversión', tipo: 'categoria', grupo: DG, orden: ['Proyecto de inversión', 'Programa de inversión', 'IOARR'] },
  { clave: 'estado', etiqueta: 'Estado de la inversión', tipo: 'categoria', grupo: DG, orden: ['Activo', 'Desactivado temporal', 'Desactivado permanente', 'Cerrado'] },
  { clave: 'fase', etiqueta: 'Fase del ciclo de inversión', tipo: 'categoria', grupo: DG, orden: ['Programación multianual', 'Formulación y evaluación', 'Ejecución', 'Funcionamiento'] },
  { clave: 'programacion_multianual', etiqueta: '¿Se encuentra programado en el PMI?', tipo: 'categoria', grupo: DG, orden: SI_NO },
  { clave: 'cartera_priorizada', etiqueta: 'En la cartera priorizada del PMI', tipo: 'categoria', grupo: DG, orden: SI_NO },
  { clave: 'marco', etiqueta: 'Marco (Invierte.pe o SNIP)', tipo: 'categoria', grupo: DG, orden: ['Invierte.pe', 'SNIP'] },
  { clave: 'fecha_registro', etiqueta: 'Fecha de registro', tipo: 'fecha', grupo: DG },
  { clave: 'codigo_snip', etiqueta: 'Código SNIP', tipo: 'codigos', grupo: DG },
  { clave: 'nivel_gobierno', etiqueta: 'Nivel de gobierno', tipo: 'categoria', grupo: DG, seccion: INSTITUCIONALIDAD, orden: ['Gobierno nacional', 'Gobierno regional', 'Gobierno local'] },
  { clave: 'sector', etiqueta: 'Sector', tipo: 'categoria', grupo: DG, seccion: INSTITUCIONALIDAD },
  { clave: 'opmi', etiqueta: 'OPMI', tipo: 'categoria', grupo: DG, seccion: INSTITUCIONALIDAD },
  { clave: 'uf', etiqueta: 'Unidad formuladora (UF)', tipo: 'categoria', grupo: DG, seccion: INSTITUCIONALIDAD },
  { clave: 'uei', etiqueta: 'Unidad ejecutora de inversiones (UEI)', tipo: 'categoria', grupo: DG, seccion: INSTITUCIONALIDAD },
  { clave: 'situacion', etiqueta: 'Situación', tipo: 'categoria', grupo: DG, seccion: FORMULACION, orden: ['Viable', 'Aprobado', 'En formulación', 'No viable'] },
  { clave: 'fecha_viabilidad', etiqueta: 'Fecha de viabilidad/aprobación', tipo: 'fecha', grupo: DG, seccion: FORMULACION },
  { clave: 'monto_viable', etiqueta: 'Costo de inversión viable / aprobado (S/) (a)', tipo: 'rango', grupo: DG, seccion: FORMULACION, formato: 'monto' },
  { clave: 'control_concurrente_viable', etiqueta: 'Costo de control concurrente (S/) (b), formulación y evaluación', tipo: 'rango', grupo: DG, seccion: FORMULACION, formato: 'monto' },
  { clave: 'costo_total_viable', etiqueta: 'Costo total de inversión viable / aprobado (S/) (a+b)', tipo: 'rango', grupo: DG, seccion: FORMULACION, formato: 'monto' },
  { clave: 'decreto_emergencia', etiqueta: 'Decreto de emergencia', tipo: 'categoria', grupo: DG, seccion: FORMULACION },
  { clave: 'alerta_viabilidad', etiqueta: 'Alerta de pérdida de vigencia o de viabilidad', tipo: 'categoria', grupo: DG, seccion: FORMULACION },
  { clave: 'emergencia', etiqueta: 'La inversión corresponde a un decreto de emergencia', tipo: 'categoria', grupo: DG, seccion: FORMULACION, orden: SI_NO },
  { clave: 'funcion', etiqueta: 'Cadena funcional: función', tipo: 'categoria', grupo: DG, seccion: FORMULACION },
  { clave: 'programa', etiqueta: 'Cadena funcional: división funcional', tipo: 'categoria', grupo: DG, seccion: FORMULACION },
  { clave: 'subprograma', etiqueta: 'Cadena funcional: grupo funcional', tipo: 'categoria', grupo: DG, seccion: FORMULACION },
  { clave: 'beneficiarios_num', etiqueta: 'Beneficiarios (habitantes)', tipo: 'rango', grupo: DG, seccion: FORMULACION, formato: 'numero' },
  { clave: 'expediente', etiqueta: '¿Tiene expediente técnico o documento equivalente?', tipo: 'categoria', grupo: DG, seccion: EJECUCION, orden: SI_NO },
  { clave: 'fecha_aprobacion_et', etiqueta: 'Fecha de aprobación del expediente técnico', tipo: 'fecha', grupo: DG, seccion: EJECUCION },
  { clave: 'formato_08', etiqueta: 'Registro de la fase de ejecución (formato 8)', tipo: 'categoria', grupo: DG, seccion: EJECUCION, orden: SI_NO },
  { clave: 'modalidad_ejecucion', etiqueta: 'Modalidad de ejecución', tipo: 'categoria', grupo: DG, seccion: EJECUCION },
  { clave: 'formato_12b', etiqueta: '¿Tiene registro de seguimiento?', tipo: 'categoria', grupo: DG, seccion: EJECUCION, orden: SI_NO },
  { clave: 'fecha_ultimo_12b', etiqueta: 'Última actualización del seguimiento (formato 12-B)', tipo: 'fecha', grupo: DG, seccion: EJECUCION },
  { clave: 'cierre_registrado', etiqueta: 'Registro de cierre', tipo: 'categoria', grupo: DG, seccion: EJECUCION, orden: SI_NO },
  { clave: 'fecha_inicio', etiqueta: 'Fecha de inicio de ejecución', tipo: 'fecha', grupo: DG, seccion: EJECUCION },
  { clave: 'fecha_fin', etiqueta: 'Fecha de fin de ejecución', tipo: 'fecha', grupo: DG, seccion: EJECUCION },
  { clave: 'costo_actualizado', etiqueta: 'Costo de inversión actualizado (S/) (a)', tipo: 'rango', grupo: DG, seccion: EJECUCION, formato: 'monto' },
  { clave: 'control_concurrente', etiqueta: 'Costo de control concurrente (S/) (b), ejecución', tipo: 'rango', grupo: DG, seccion: EJECUCION, formato: 'monto' },
  { clave: 'costo_controversias', etiqueta: 'Costo de controversias (S/) (c)', tipo: 'rango', grupo: DG, seccion: EJECUCION, formato: 'monto' },
  { clave: 'carta_fianza', etiqueta: 'Monto de carta fianza (S/) (d)', tipo: 'rango', grupo: DG, seccion: EJECUCION, formato: 'monto' },
  { clave: 'costo_total_actualizado', etiqueta: 'Costo total de la inversión actualizado (S/) (a+b+c+d)', tipo: 'rango', grupo: DG, seccion: EJECUCION, formato: 'monto' },
  { clave: 'avance_fisico_pct', etiqueta: 'Avance físico (%)', tipo: 'rango', grupo: DG, seccion: EJECUCION, formato: 'porcentaje' },
  { clave: 'brecha_indicador', etiqueta: 'Nombre del indicador', tipo: 'categoria', grupo: DG, seccion: CIERRE_BRECHAS },
  { clave: 'brecha_etapa', etiqueta: 'Etapa de verificación', tipo: 'categoria', grupo: DG, seccion: CIERRE_BRECHAS },
  { clave: 'foniprel', etiqueta: 'En convocatorias de FONIPREL', tipo: 'categoria', grupo: DG, seccion: FONIPREL, orden: SI_NO },
  { clave: 'foniprel_ganador', etiqueta: 'Ganador de FONIPREL', tipo: 'categoria', grupo: DG, seccion: FONIPREL, orden: SI_NO },
  { clave: 'paralizada', etiqueta: 'Paralizada', tipo: 'categoria', grupo: DG, seccion: PARALIZADAS, orden: SI_NO },
  { clave: 'informes_control', etiqueta: 'Con informes de control', tipo: 'categoria', grupo: DG, seccion: CONTROL, orden: SI_NO },
  { clave: 'anio_fiscal', etiqueta: 'Año fiscal', tipo: 'rango', grupo: EF, seccion: INFORMACION_FINANCIERA, formato: 'numero' },
  { clave: 'pim', etiqueta: 'PIM del año', tipo: 'rango', grupo: EF, seccion: INFORMACION_FINANCIERA, formato: 'monto' },
  { clave: 'devengado', etiqueta: 'Devengado del año', tipo: 'rango', grupo: EF, seccion: INFORMACION_FINANCIERA, formato: 'monto' },
  { clave: 'avance_acumulado_pct', etiqueta: 'Avance financiero acumulado (%)', tipo: 'rango', grupo: EF, seccion: INFORMACION_FINANCIERA, formato: 'porcentaje' },
  { clave: 'avance_financiero', etiqueta: 'Avance financiero del año (%)', tipo: 'rango', grupo: EF, seccion: INFORMACION_FINANCIERA, formato: 'porcentaje' },
  { clave: 'saldo_por_devengar', etiqueta: 'Saldo por devengar del año', tipo: 'rango', grupo: EF, seccion: INFORMACION_FINANCIERA, formato: 'monto' },
  { clave: 'devengado_acumulado', etiqueta: 'Devengado acumulado', tipo: 'rango', grupo: EF, seccion: INFORMACION_FINANCIERA, formato: 'monto' },
  { clave: 'fuente_financiamiento', etiqueta: 'Fuente de financiamiento', tipo: 'categoria', grupo: EF, seccion: INFORMACION_FINANCIERA },
  { clave: 'pia_anio', etiqueta: 'PIA del año', tipo: 'rango', grupo: EF, seccion: HISTORICO_DEVENGADO, formato: 'monto' },
  { clave: 'certificado_anio', etiqueta: 'Certificación del año', tipo: 'rango', grupo: EF, seccion: HISTORICO_DEVENGADO, formato: 'monto' },
  { clave: 'comprometido_anio', etiqueta: 'Compromiso anual', tipo: 'rango', grupo: EF, seccion: HISTORICO_DEVENGADO, formato: 'monto' },
  { clave: 'especificas_gasto', etiqueta: 'Específica de gasto', tipo: 'categoria', grupo: EF, seccion: HISTORICO_ESPECIFICA },
  { clave: 'unidad_ejecutora_presupuestal', etiqueta: 'Unidades ejecutoras', tipo: 'categoria', grupo: EF, seccion: DETALLE_UE },
  { clave: 'convocatoria_seace', etiqueta: 'Con convocatoria en el SEACE', tipo: 'categoria', grupo: CONTRATACIONES, orden: SI_NO },
  { clave: 'contratos_seace', etiqueta: 'Con contratos en el SEACE', tipo: 'categoria', grupo: CONTRATACIONES, orden: SI_NO },
  { clave: 'objeto_contratacion', etiqueta: 'Objeto de la contratación', tipo: 'categoria', grupo: CONTRATACIONES, orden: ['Obra', 'Servicio', 'Bienes', 'Consultoría de obra'] },
  { clave: 'monto_contratado', etiqueta: 'Monto contratado total (S/)', tipo: 'rango', grupo: CONTRATACIONES, formato: 'monto' },
  { clave: 'contratistas', etiqueta: 'Contratista', tipo: 'categoria', grupo: CONTRATACIONES },
  { clave: 'obras_por_impuestos', etiqueta: 'Con convenio de Obras por Impuestos', tipo: 'categoria', grupo: CONTRATACIONES, orden: SI_NO },
  { clave: 'obra_infobras', etiqueta: 'Con obra en INFObras', tipo: 'categoria', grupo: INFOBRAS, orden: SI_NO },
  { clave: 'pim_sin_devengado', etiqueta: 'PIM sin devengado en el año', tipo: 'categoria', grupo: QILLQA, orden: SI_NO },
  { clave: 'costo_sobre_viable', etiqueta: 'Costo actualizado mayor que el viable', tipo: 'categoria', grupo: QILLQA, orden: SI_NO },
  { clave: 'variacion_costo_pct', etiqueta: 'Variación del costo frente al viable (%)', tipo: 'rango', grupo: QILLQA, formato: 'porcentaje' },
  { clave: 'monto_despacho', etiqueta: 'Monto de la relación de la entidad (S/)', tipo: 'rango', grupo: DESPACHO, formato: 'monto' },
  { clave: 'bloque', etiqueta: 'Región de la entidad u otras', tipo: 'categoria', grupo: DESPACHO },
  { clave: 'departamento', etiqueta: 'Departamento', tipo: 'categoria', grupo: LUGAR },
  { clave: 'provincia', etiqueta: 'Provincia', tipo: 'categoria', grupo: LUGAR, padre: 'departamento' },
  { clave: 'distrito', etiqueta: 'Distrito', tipo: 'categoria', grupo: LUGAR, padre: 'provincia' },
]
