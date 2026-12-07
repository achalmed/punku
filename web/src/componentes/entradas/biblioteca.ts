/**
 * La norma que llega como anexo y ya está en la biblioteca Calibre (2026-11-18, punku/normas.py). Lo puro: qué libro se
 * ofrece, qué se elige solo y la línea que lo dice. La fila del anexo lo muestra en `SubirEntradas.tsx`.
 *
 * - El MISMO archivo (la misma huella) se enlaza solo: cero espacio, los mismos bytes; la persona puede guardar la copia.
 * - La misma norma con OTRO archivo: la persona elige (por omisión, la copia recibida, que es lo que llegó).
 * - Si no se puede enlazar (la biblioteca en otro disco), se dice por qué y se guarda la copia.
 */
import type { Analizado, LibroDeBiblioteca } from './modelo'

/** El libro que se ofrece: el primero que se puede enlazar (el idéntico va primero) o, si ninguno, el primero. */
export const libroOfrecido = (a: Pick<Analizado, 'biblioteca'>): LibroDeBiblioteca | null =>
  a.biblioteca?.find((l) => l.enlazable) ?? a.biblioteca?.[0] ?? null

/** Lo que se elige solo al analizar: enlazar el archivo idéntico; lo demás, guardar la copia (null). */
export const calibrePorOmision = (a: Pick<Analizado, 'biblioteca'>): number | null => {
  const l = libroOfrecido(a)
  return l && l.identico && l.enlazable ? l.calibre_id : null
}

/** «Ley N.° 32568 (Calibre #10)». */
export const nombreDelLibro = (l: LibroDeBiblioteca): string => `${l.titulo || 'Sin título'} (Calibre #${l.calibre_id})`

/** La línea de la fila: qué hay en la biblioteca y qué pasa con el archivo según lo elegido (`calibre`). */
export const lineaBiblioteca = (l: LibroDeBiblioteca, calibre: number | null | undefined): string => {
  const cual = nombreDelLibro(l)
  if (!l.enlazable) return `Ya está en la biblioteca: ${cual}. No se enlaza: ${l.motivo || 'no se puede.'}`
  if (calibre === l.calibre_id) {
    return l.identico
      ? `Ya está en la biblioteca: ${cual}. Se enlaza: el mismo archivo, sin otra copia.`
      : `La biblioteca tiene esta norma: ${cual}. Se guarda la versión de la biblioteca, sin otra copia.`
  }
  return l.identico
    ? `Ya está en la biblioteca: ${cual}. Se guarda una copia aparte.`
    : `La biblioteca tiene esta norma con otro archivo: ${cual}. Se guarda la copia recibida.`
}
