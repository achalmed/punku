/** El plazo de un recibido, en palabras (puro: sin importaciones, para probarlo solo; `pruebas/plazos.test.ts`). */

/** Cómo se dice el plazo: «vence hoy», «venció hace 3 días», «vence en 2 días». */
export function textoPlazo(plazo: string, hoy: string): string {
  if (!plazo) return ''
  const dias = Math.round((Date.parse(plazo) - Date.parse(hoy)) / 86_400_000)
  if (dias === 0) return 'vence hoy'
  if (dias === 1) return 'vence mañana'
  if (dias > 1) return `vence en ${dias} días`
  if (dias === -1) return 'venció ayer'
  return `venció hace ${-dias} días`
}

/** El plazo que cuenta, en palabras (2026-11-25): el del evento por su día; el que puso la regla, si pasó, es una demora (nadie
 *  lo fijó) y no un vencimiento; lo demás, como siempre. */
export function textoLimite(e: { plazo: string; plazo_limite?: string; plazo_origen?: string; demorada?: boolean }, hoy: string): string {
  const fecha = e.plazo_limite || e.plazo
  if (!fecha) return ''
  const dias = Math.round((Date.parse(fecha) - Date.parse(hoy)) / 86_400_000)
  if (e.plazo_origen === 'evento') {
    if (dias === 0) return 'evento hoy'
    if (dias === 1) return 'evento mañana'
    return dias > 1 ? `evento en ${dias} días` : dias === -1 ? 'evento ayer' : `evento hace ${-dias} días`
  }
  if (e.demorada) return dias === -1 ? 'demora 1 día' : `demora ${-dias} días`
  return textoPlazo(fecha, hoy)
}

/** En qué tramo está un plazo: lo único que lleva color es lo vencido y lo que vence pronto. */
export type TramoPlazo = 'vencido' | 'pronto' | 'demora' | 'al_dia'

/** El plazo de un recibido, listo para leerse de un vistazo (2026-12-13): el texto («vence en 3 días»), el tramo que decide
 *  el color y cuánto del plazo ya se consumió, de la recepción a la fecha que cuenta (0 a 1; null si no se sabe desde cuándo). */
export interface LecturaPlazo {
  texto: string
  tramo: TramoPlazo
  /** La fecha que cuenta (AAAA-MM-DD). */
  fecha: string
  consumido: number | null
  /** Días corridos del plazo entero y los ya pasados (para «12 de 15 días»); null con `consumido`. */
  dias_total: number | null
  dias_pasados: number | null
}

const DIA = 86_400_000
const dia = (iso: string): number => Date.parse(iso.slice(0, 10))

/** La lectura del plazo de un recibido; null si no tiene fecha. El tramo es el que dice el servidor (`vencida`,
 *  `por_vencer`, `demorada`: él sabe de eventos, de reglas y de lo que no requiere atención); sin esas marcas (una API
 *  anterior), lo pasado es vencido y lo demás va al día. Pura: la usan la lista, el tablero y la ficha. */
export function lecturaPlazo(e: {
  plazo: string; plazo_limite?: string; plazo_origen?: string; demorada?: boolean; vencida?: boolean; por_vencer?: boolean; fecha_recepcion?: string
}, hoy: string): LecturaPlazo | null {
  const fecha = e.plazo_limite || e.plazo
  if (!fecha || Number.isNaN(dia(fecha)) || Number.isNaN(dia(hoy))) return null
  const sinMarcas = e.vencida === undefined && e.por_vencer === undefined && e.demorada === undefined
  const tramo: TramoPlazo = e.demorada ? 'demora' : e.vencida ? 'vencido' : e.por_vencer ? 'pronto'
    : sinMarcas && dia(fecha) < dia(hoy) ? 'vencido' : 'al_dia'
  let consumido: number | null = null, dias_total: number | null = null, dias_pasados: number | null = null
  const inicio = e.fecha_recepcion ? dia(e.fecha_recepcion) : NaN
  if (!Number.isNaN(inicio)) {
    const total = Math.round((dia(fecha) - inicio) / DIA)
    const pasados = Math.max(0, Math.round((dia(hoy) - inicio) / DIA))
    // Un plazo que nació vencido (la fecha es anterior a la recepción) no tiene tramo que medir: lleno si ya pasó.
    consumido = total <= 0 ? (dia(hoy) >= dia(fecha) ? 1 : 0) : Math.min(1, pasados / total)
    if (total > 0) { dias_total = total; dias_pasados = Math.min(pasados, total) }
  }
  return { texto: textoLimite(e, hoy), tramo, fecha, consumido, dias_total, dias_pasados }
}
