/**
 * EL SELECTOR DE TIPO DE CASO (2026-11-14, Edison: los tipos de caso para los próximos cinco años). Con dieciocho tipos la
 * barra de pestañas no escala: se elige en una lista ordenada (`ListaCatalogo` de Tiqsi), cada tipo con cuántas fichas
 * tiene; primero «Todas», luego los que tienen fichas, de más a menos, y al final, en su grupo, los que aún no tienen.
 * Puro (lo prueba web/pruebas/tiposCaso.test.ts).
 */

export interface DefTipoCaso { etiqueta: string; clave?: string }

export interface OpcionTipo {
  clave: string
  titulo: string
  cuenta: number
  descripcion?: string
  grupo?: string
}

export const GRUPO_VACIOS = 'Sin fichas todavía'

/** Cómo se busca cada tipo con clave (lo que se escribe en el buscador). */
const POR_CLAVE: Record<string, string> = { cui: 'su CUI', pl: 'el número del proyecto de ley', pedido: 'el número del oficio', norma: 'la ley', actividad: 'la actividad' }

/** Las opciones del selector: «Todas» con el total, los tipos con fichas (de más a menos; a igual cuenta, en el orden de
 * la tipología) y, en su grupo, los vacíos. El caso «general» solo si tiene fichas. El tipo elegido nunca se oculta. */
export function opcionesDeTipo(casos: Record<string, DefTipoCaso>, porTipo: Record<string, number>,
  identificadores: Record<string, string> = {}, elegido = ''): OpcionTipo[] {
  const orden = Object.keys(casos)
  const total = Object.values(porTipo).reduce((a, b) => a + b, 0)
  const describir = (d: DefTipoCaso) => {
    if (!d.clave) return undefined
    const como = POR_CLAVE[d.clave] ?? (identificadores[d.clave] ? identificadores[d.clave].replace(/\s*\(.*\)$/, '') : '')
    return como ? `Se busca por ${como}` : undefined
  }
  const con = orden.filter((k) => (porTipo[k] ?? 0) > 0)
    .sort((a, b) => (porTipo[b] ?? 0) - (porTipo[a] ?? 0) || orden.indexOf(a) - orden.indexOf(b))
  const sin = orden.filter((k) => !(porTipo[k] ?? 0) && (k !== 'general' || k === elegido))
  return [
    { clave: '', titulo: 'Todas las fichas', cuenta: total },
    ...con.map((k) => ({ clave: k, titulo: casos[k].etiqueta, cuenta: porTipo[k] ?? 0, descripcion: describir(casos[k]) })),
    ...sin.map((k) => ({ clave: k, titulo: casos[k].etiqueta, cuenta: 0, descripcion: describir(casos[k]), grupo: GRUPO_VACIOS })),
  ]
}

/** Lo que dice el botón del selector: el tipo elegido (o «Todas las fichas») y su cuenta. */
export function rotuloDeTipo(opciones: OpcionTipo[], elegido: string): { titulo: string; cuenta: number } {
  const o = opciones.find((x) => x.clave === elegido) ?? opciones[0]
  return { titulo: o?.titulo ?? 'Todas las fichas', cuenta: o?.cuenta ?? 0 }
}
