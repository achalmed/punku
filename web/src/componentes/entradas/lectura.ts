/**
 * ¿Lo pegado es el resultado de un prompt que la Mesa de Partes lee? (2026-11-03, Edison: «yo pego los resultados de la IA
 * pero no se reflejan en los formularios»: se pegaban en un campo de la ficha y no en la caja del resultado, y nada llegaba
 * al servidor). Con esto, pegarlo en CUALQUIER parte de la subida o de la ficha lo lee y lo aplica. Puro: lo prueba
 * `web/pruebas/lectura.test.ts`.
 */
export type FormatoPegado = 'documento-recibido' | 'proyecto-ley-recibido' | 'seguimiento-recibido'

const TIPO = /^[\s`>*_-]*tipo\s*:\s*["']?(documento-recibido|proyecto-ley-recibido|seguimiento-recibido)["']?\s*$/im
const ROTULOS = /📌\s*\*?\s*NUEVO DOCUMENTO RECIBIDO|🗓️?\s*\*?\s*AGENDA\s*[—–-]\s*NUEVA ACTIVIDAD/i

/** El formato del resultado pegado, o `null` si es texto cualquiera (que se pega como siempre). */
export function formatoPegado(texto: string): FormatoPegado | null {
  const t = texto ?? ''
  const m = TIPO.exec(t)
  if (m) return m[1].toLowerCase() as FormatoPegado
  return ROTULOS.test(t) ? 'documento-recibido' : null
}

/** Una actuación ya registrada, como la lista la API de actuaciones. */
export interface ActuacionBreve { fecha: string; clase: string; texto: string; destino?: string; retirada?: boolean }

/** La ficha del recibido que va debajo del prompt de seguimiento (`prompt_29`), para que el modelo sepa de qué recibido se
 *  trata y no repita lo ya registrado (2026-11-13). Puro. */
export function contextoSeguimiento(r: { registro?: string; documento?: string; remitente?: string; asunto?: string; fecha_recepcion?: string },
  actuaciones: ActuacionBreve[], etiquetas: Record<string, string>, hoy: string): string {
  const fila = (etiqueta: string, valor?: string) => (valor ? `- ${etiqueta}: ${valor}` : '')
  return [
    '', '---', '', '## Ficha del recibido (copiada desde Qillqa)', '',
    fila('Registro', r.registro), fila('Documento', r.documento), fila('Envía', r.remitente), fila('Asunto', r.asunto),
    fila('Recibido el', r.fecha_recepcion),
    '', '### Actuaciones ya registradas', '',
    ...lineasActuaciones(actuaciones, etiquetas),
    '', `Fecha de hoy: ${hoy}`, '',
  ].filter((x, i, todo) => x !== '' || todo[i - 1] !== '').join('\n')
}

/** Las actuaciones vivas del recibido, una por línea («- ninguna» si no hay): las usan el prompt de seguimiento y el de
 *  respuesta (2026-11-16). Puro. */
export function lineasActuaciones(actuaciones: ActuacionBreve[], etiquetas: Record<string, string>): string[] {
  const vivas = actuaciones.filter((a) => !a.retirada)
  return vivas.length
    ? vivas.map((a) => `- ${a.fecha} · ${etiquetas[a.clase] ?? a.clase}${a.destino ? ` · ${a.destino}` : ''}: ${a.texto}`)
    : ['- ninguna']
}

/** El prompt de respuesta (prompt 35) con su contexto (`GET /api/entradas/{id}/respuesta-ia`) y, al final, lo ya actuado
 *  en el seguimiento del recibido, que vive en Gestión documental (2026-11-16). Puro. */
export function promptDeRespuesta(prompt: string, contexto: string, actuaciones: ActuacionBreve[] | null, etiquetas: Record<string, string>): string {
  const actuado = actuaciones === null ? [] : ['', '## Actuaciones ya registradas en el seguimiento del recibido', '', ...lineasActuaciones(actuaciones, etiquetas)]
  return [prompt.trimEnd(), contexto.trimEnd(), ...actuado].join('\n') + '\n'
}
