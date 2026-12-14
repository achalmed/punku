/** El tablero por estado de lo recibido: a qué columna puede pasar cada recibido (puro: `pruebas/tablero.test.ts`).
 *
 *  El estado se cambia con `PUT /api/entradas/{id}` (`estado`), que admite los cuatro; aquí solo se cierran los pasos que
 *  dejarían el recibido diciendo algo falso:
 *    · «Nueva» con responsable o con respuesta en curso: ya está en atención (lo mismo que decide «Reabrir»).
 *    · «Respondida» en un trámite de la mesa virtual: su respuesta se da en su pestaña, que es la que lee el remitente. */

export type EstadoTablero = 'nueva' | 'en_atencion' | 'respondida' | 'archivada'
export const COLUMNAS_TABLERO: EstadoTablero[] = ['nueva', 'en_atencion', 'respondida', 'archivada']

interface Movible { estado: string; via?: string; responsable_id?: number | null; respuesta?: unknown }

/** Por qué no puede pasar a esa columna; '' si puede. */
export function motivoDeNoMover(e: Movible, destino: EstadoTablero): string {
  if (e.estado === destino) return 'Ya está en esa columna.'
  if (destino === 'nueva' && (e.responsable_id || e.respuesta)) return 'Ya tiene responsable o respuesta en curso: está en atención.'
  if (destino === 'respondida' && e.via === 'mesa_virtual') return 'Llegó por la mesa virtual: se responde desde su ficha, para que el remitente lo lea.'
  return ''
}

/** Las columnas a las que puede pasar. */
export const destinosDe = (e: Movible): EstadoTablero[] => COLUMNAS_TABLERO.filter((c) => !motivoDeNoMover(e, c))

/** Lo que dice el aviso al mover: «Pasó a En atención». */
export const TEXTO_MOVIDO: Record<EstadoTablero, string> = {
  nueva: 'Volvió a Nuevas', en_atencion: 'Pasó a En atención', respondida: 'Marcado como respondido', archivada: 'Archivado',
}
