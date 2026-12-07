// EL TAMAÑO DE UN ARCHIVO, EN TEXTO (2026-11-30). Puro, sin dependencias: lo prueba web/pruebas/peso.test.ts.
// Un solo formateador en toda la web, el mismo que el del backend (punku/almacenamiento.py `peso`), para que el cargo
// de la mesa virtual, la ficha de un recibido y el resumen de almacenamiento digan el tamaño con el mismo texto.

/** «1.2 MB», «840 KB», «0 KB». El 0 se dice como 0: un archivo que la ficha nombra y no está en disco no debe parecer
 *  que pesa 1 KB. */
export const peso = (n: number): string =>
  n <= 0 ? '0 KB'
    : n >= 1024 * 1024 ? `${(n / (1024 * 1024)).toFixed(1)} MB`
      : `${Math.max(1, Math.round(n / 1024))} KB`

/** El tamaño de un archivo de un recibido para la línea tenue de su fila: vacío si no se sabe, y lo dice cuando la
 *  ficha lo nombra y no está en disco (no muestra «0 KB», que parecería un archivo vacío). */
export const pesoDeArchivo = (x: { bytes?: number; falta?: boolean }): string =>
  x.falta ? 'falta en disco' : x.bytes ? peso(x.bytes) : ''

/** Lo que ocupan juntos (para la cabecera de la lista de archivos de un recibido). No cuenta lo enlazado: un enlace
 *  duro a la biblioteca Calibre son los mismos bytes del libro, no espacio propio. */
export const pesoDeTodos = (xs: { bytes?: number; enlazado?: boolean }[]): number =>
  xs.reduce((t, x) => t + (x.enlazado ? 0 : x.bytes ?? 0), 0)
