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
