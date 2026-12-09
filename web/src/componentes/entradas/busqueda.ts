/**
 * CÓMO LE FUE A LO BUSCADO en la lista de recibidos (2026-12-03, Edison: «este buscador no me parece eficiente, no
 * encuentra lo que quiero»). El servidor (`GET /api/entradas`) dice con qué términos buscó, con qué otras formas los
 * buscó también (la sigla, el nombre entero, el sinónimo, la raíz), cuáles no exigió por no decidir nada («de»,
 * «del»…) y si tuvo que aflojar: aquí solo se convierte eso en la línea que lee la secretaria.
 */

/** Lo que `GET /api/entradas` cuenta de la búsqueda; falta cuando no se buscó nada. */
export type Busqueda = {
  /**
   * Con cuál de los cuatro intentos se halló lo que se ve. «exacta»: cada término está en la FICHA (asunto, remitente,
   * número, resumen, lugar…). «texto»: ninguna ficha los tenía todos y alguno lo dice solo el texto del PDF.
   * «aproximada»: ninguno los cumplía todos; salen los que más. «parecida»: no había nada con esas palabras y salen
   * los que tienen una PARECIDA (2026-12-09, «Manrrique»).
   */
  modo: 'exacta' | 'texto' | 'aproximada' | 'parecida'
  /** Los términos como los comparó la base (minúsculas, sin tildes); lo entrecomillado viaja entero. */
  palabras: string[]
  /** Las palabras que no se exigieron por no decidir nada. */
  ignoradas: string[]
  /** Las otras formas con que se buscó: «MINEDU» → «ministerio de educacion». Falta en respuestas viejas. */
  tambien?: string[]
}

const entre = (xs: string[]): string => xs.map((x) => `«${x}»`).join(', ')

/**
 * La nota que acompaña al conteo, o '' cuando no hay nada que explicar (pura).
 * Exacta, sin formas añadidas y sin palabras descartadas, la lista habla sola y no se dice nada.
 */
export const notaDeBusqueda = (b: Busqueda | null, total: number): string => {
  if (!b) return ''
  const sobra = b.ignoradas.length ? ` No se exigió ${entre(b.ignoradas)}.` : ''
  // Lo que se buscó además solo se dice si sirvió de algo (hay resultados); con la lista vacía estorba.
  const mas = total && b.tambien?.length ? ` También se buscó ${entre(b.tambien.slice(0, 3))}.` : ''
  if (b.modo === 'texto') {
    return total
      ? `Ninguna ficha dice ${b.palabras.length === 1 ? entre(b.palabras) : 'todo eso'}: esto lo dice el texto del documento.${sobra}${mas}`
      : `Nada coincide con ${entre(b.palabras)}.${sobra}`
  }
  if (b.modo === 'parecida') {
    return `Nada decía ${b.palabras.length === 1 ? entre(b.palabras) : 'todo eso'}: esto se le parece.${sobra}`
  }
  if (b.modo === 'aproximada') {
    return total
      ? `Ninguno tiene todo lo buscado: primero los que más se acercan.${sobra}${mas}`
      : `Nada coincide con ${entre(b.palabras)}.${sobra}`
  }
  if (!total) return `Nada tiene ${b.palabras.length === 1 ? entre(b.palabras) : 'todo lo buscado'}.${sobra}`
  return `${sobra}${mas}`.trim()
}

/** El color de la nota: lo que no fue exacto avisa; lo demás es dato. */
export const tonoDeBusqueda = (b: Busqueda | null): 'warning.main' | 'text.secondary' =>
  b && b.modo !== 'exacta' ? 'warning.main' : 'text.secondary'
