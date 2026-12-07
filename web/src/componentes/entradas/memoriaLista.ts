/**
 * La lista de lo recibido recuerda dónde se quedó (2026-11-13, un día solo con el celular: al volver de una ficha o de
 * otro módulo, la búsqueda, los filtros y el desplazamiento se perdían). Lo buscado y lo filtrado viven en la dirección
 * (`?q=`, `?etq=`, `?universo=1`, con replace); el desplazamiento, en `sessionStorage` por ruta. Lo puro, aquí.
 */
import type { ElegidaFiltro } from './etiquetas'

/** Las etiquetas del filtro en la dirección: los ids de las puestas a mano y las claves de las automáticas, separados
 *  por comas (cada una codificada, por si su valor trae una coma). */
export function etiquetasAUrl(elegidas: readonly ElegidaFiltro[]): string {
  return elegidas.map((e) => encodeURIComponent(String(e))).join(',')
}

/** Lo contrario de `etiquetasAUrl`: un número es una etiqueta puesta a mano; «auto:…», una automática; lo demás se ignora. */
export function etiquetasDeUrl(texto: string | null | undefined): ElegidaFiltro[] {
  const salida: ElegidaFiltro[] = []
  for (const bruto of (texto ?? '').split(',')) {
    let v = ''
    try { v = decodeURIComponent(bruto).trim() } catch { continue }
    const e: ElegidaFiltro | null = /^\d+$/.test(v) ? Number(v) : v.startsWith('auto:') ? v : null
    if (e !== null && !salida.includes(e)) salida.push(e)
  }
  return salida
}

/** Dónde se quedó la lista: lo desplazado dentro de ella (en la PC), lo desplazado de la ventana (en el celular, donde
 *  se desplaza la página) y cuántas filas había cargadas (para traerlas de nuevo antes de volver ahí). */
export interface Desplazamiento { lista: number; ventana: number; filas: number }

export const claveDesplazamiento = (ruta: string): string => `punku_desplazamiento:${ruta}`

/** Lee lo guardado; sin almacenamiento o con algo ilegible, null. */
export function leerDesplazamiento(almacen: Pick<Storage, 'getItem'> | null | undefined, ruta: string): Desplazamiento | null {
  try {
    const d = JSON.parse(almacen?.getItem(claveDesplazamiento(ruta)) ?? 'null') as Partial<Desplazamiento> | null
    if (!d || typeof d !== 'object') return null
    const n = (x: unknown) => (typeof x === 'number' && Number.isFinite(x) && x > 0 ? Math.round(x) : 0)
    return { lista: n(d.lista), ventana: n(d.ventana), filas: n(d.filas) }
  } catch {
    return null
  }
}

export function guardarDesplazamiento(almacen: Pick<Storage, 'setItem'> | null | undefined, ruta: string, d: Desplazamiento): void {
  try { almacen?.setItem(claveDesplazamiento(ruta), JSON.stringify(d)) } catch { /* sin almacenamiento: no se recuerda */ }
}

/** Cuántas filas pedir en la primera carga para volver adonde se quedó: las que había (hasta el tope del servidor). */
export function filasAlVolver(porPagina: number, guardado: Desplazamiento | null, tope = 500): number {
  return Math.min(Math.max(porPagina, guardado?.filas ?? 0), tope)
}
