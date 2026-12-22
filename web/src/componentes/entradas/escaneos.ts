/** Lo puro de los escaneos del teléfono por revisar (EscaneosPorRevisar.tsx). */

export interface Escaneo {
  id: number
  nombre: string
  bytes: number
  paginas: number | null
  creado_en: string | null
}

/** «Escaneo por revisar · 3 páginas» o, con más de uno, «4 escaneos por revisar · el último, de 3 páginas». */
export function lineaEscaneo(lista: Escaneo[]): string {
  const n = lista[0]?.paginas ?? 0
  const paginas = n ? `${n} ${n === 1 ? 'página' : 'páginas'}` : ''
  if (lista.length > 1) return [`${lista.length} escaneos por revisar`, paginas && `el último, de ${paginas}`].filter(Boolean).join(' · ')
  return ['Escaneo por revisar', paginas].filter(Boolean).join(' · ')
}

/** El escaneo que nombra la dirección (`?subir=1&escaneo=12`, la vuelta de la app) o null si no es un número entero. */
export function escaneoDe(consulta: URLSearchParams): number | null {
  const v = consulta.get('escaneo') ?? ''
  return /^[1-9]\d{0,9}$/.test(v) ? Number(v) : null
}
