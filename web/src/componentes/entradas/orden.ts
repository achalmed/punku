// El orden de la lista de recibidos y la fecha que muestra cada ficha (2026-11-10). Puro, sin dependencias: lo prueba
// web/pruebas/ordenRecibidos.test.ts.
/** CÓMO SE ORDENA la lista de recibidos (2026-11-10, Edison: «de forma predeterminada ordenarse con la fecha del documento
 *  principal y el usuario puede ordenar por la fecha de subido recientemente… y esas fechas que aparecen en cada ficha
 *  deben cambiar de acuerdo al modo»): la clave que entiende `GET /api/entradas?orden=`, su nombre y qué fecha muestra. */
export const ORDENES: { clave: OrdenRecibidos; nombre: string; fecha: string }[] = [
  // Solo al buscar, y entonces es el orden de partida (2026-12-09): primero lo que más se acerca a lo escrito.
  { clave: 'relevancia', nombre: 'Lo más parecido a lo buscado', fecha: 'la fecha del documento' },
  { clave: 'documento', nombre: 'Fecha del documento', fecha: 'la fecha del documento' },
  { clave: 'subido', nombre: 'Subido recientemente', fecha: 'cuándo se subió' },
  { clave: 'plazo', nombre: 'Por atender y plazo', fecha: 'la fecha de recepción' },
  { clave: 'remitente', nombre: 'Remitente (A a Z)', fecha: 'la fecha del documento' },
]
export type OrdenRecibidos = 'relevancia' | 'documento' | 'subido' | 'plazo' | 'remitente'

/** La fecha que muestra una ficha según el orden: la del documento (o, si no la tiene, la de recepción), la de subida o
 *  la de recepción. */
export function fechaSegunOrden(e: { fecha_documento?: string; fecha_recepcion?: string; subido_en?: string }, orden: OrdenRecibidos): string {
  if (orden === 'subido') return (e.subido_en ?? '').slice(0, 10) || e.fecha_recepcion || ''
  if (orden === 'plazo') return e.fecha_recepcion || ''
  return e.fecha_documento || e.fecha_recepcion || ''
}


/** El nombre que encabeza la tarjeta de un recibido (2026-11-10, Edison: «está saliendo S/N»): el remitente; si no lo hay,
 *  la institución; si tampoco, el número del documento, salvo «S/N» (sin número no dice nada); y si no queda nada,
 *  «Sin remitente». Pasó con dos borradores en Word sin remitente, que mostraban «S/N». */
export function quienDe(e: { remitente?: string; remitente_institucion_nombre?: string; remitente_institucion?: string; documento?: string }): string {
  const documento = (e.documento ?? '').trim()
  const sinNumero = /^s\.?\s*\/?\s*n\.?º?$|^sin\s+n[uú]mero$/i.test(documento)
  return (e.remitente ?? '').trim() || (e.remitente_institucion_nombre ?? '').trim() || (e.remitente_institucion ?? '').trim()
    || (sinNumero ? '' : documento) || 'Sin remitente'
}
