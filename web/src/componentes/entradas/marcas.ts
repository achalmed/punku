/**
 * Lo que el recibido YA TIENE en la Agenda y en Tareas, para pintarlo EN SU ICONO (2026-12-07, Edison: «esa información
 * debe ser como una notificación en el icono, no aparte en el cuadro, porque nadie va a leer; por eso debemos aprovechar
 * solo el icono, que cuando pase con el puntero muestre esa información y cuando haga clic lleve a esa agenda si ya está
 * en agenda y, si no existe, permitir crear uno nuevo»). Antes era una línea de texto bajo los botones; la línea se leía
 * poco y el icono de al lado seguía creando uno nuevo aunque ya hubiera. Puro: la pantalla solo lo dibuja.
 *
 * Cuatro reglas de lectura, y de ellas sale todo lo demás:
 *  - «no se pudo saber» no se dice. Cuando Tareas y Agenda no está montada o falló, la API manda `null` y el icono queda
 *    como siempre: callar es mejor que afirmar que falta algo que quizá está.
 *  - solo se nombra lo que viene al caso. La Agenda avisa que falta si el recibido PIDE fecha; nunca en uno que solo
 *    había que responder.
 *  - lo que falta se marca y lo hecho va tenue: el ojo busca lo pendiente, no el inventario.
 *  - el globo dice el estado Y a dónde lleva tocarlo, porque la misma tecla hace dos cosas distintas según lo que haya.
 */

/** Qué enseña un icono. `calla`: nada que decir, se comporta como siempre (crear). */
export type Senal = 'calla' | 'tiene' | 'falta' | 'hecho'

/** El indicativo de un icono: qué enseña, qué dice al pasar el puntero, cuántos son y a cuál lleva (0 = no hay: crea). */
export interface Indicativo {
  senal: Senal
  texto: string
  cuantos: number
  id: number
}

/** Lo mínimo que un indicativo necesita saber del recibido. */
export interface ParaMarcas {
  /** `EstadoEntrada` de `modelo.ts`; aquí suelto para que el módulo no importe nada y se pruebe solo. */
  estado?: string
  atencion?: string
  vinculado?: {
    agenda: { fecha?: string; confirmado?: boolean; id?: number } | null
    tareas: { abiertas: number; hechas: number; id?: number } | null
  }
}

const ABIERTA = ['nueva', 'en_atencion']

/** «03/10/2026» de «2026-10-03» (igual que `fechaCorta` de modelo.ts, repetido para no importar nada). */
const dia = (iso?: string | null) =>
  /^\d{4}-\d{2}-\d{2}/.test(iso ?? '') ? `${iso!.slice(8, 10)}/${iso!.slice(5, 7)}/${iso!.slice(0, 4)}` : ''

const CALLA_AGENDA: Indicativo = { senal: 'calla', texto: 'Agendar', cuantos: 0, id: 0 }
const CALLA_TAREA: Indicativo = { senal: 'calla', texto: 'Crear tarea', cuantos: 0, id: 0 }

/** El icono de la Agenda: si ya tiene actividad dice cuándo y lleva a ella; si la pide y no la tiene, avisa. */
export const deLaAgenda = (f: ParaMarcas): Indicativo => {
  const a = f.vinculado?.agenda
  if (!a) return CALLA_AGENDA
  if (a.fecha || a.confirmado || a.id) {
    const cuando = dia(a.fecha)
    const que = cuando ? `En la agenda el ${cuando}` : 'En la agenda'
    const como = a.confirmado ? 'confirmada' : 'con la fecha propuesta, sin confirmar'
    return { senal: 'tiene', texto: `${que}, ${como}. Tóquelo para abrirla.`, cuantos: 1, id: a.id ?? 0 }
  }
  if (ABIERTA.includes(f.estado ?? 'nueva') && f.atencion === 'agendar') {
    return { senal: 'falta', texto: 'Falta agendar: pide una fecha y no tiene ninguna actividad. Tóquelo para agendarla.', cuantos: 0, id: 0 }
  }
  return CALLA_AGENDA
}

/** El icono de Tareas: cuántas quedan por hacer y a cuál lleva; si todas están hechas se dice, para no leerlo como «sin tarea». */
export const deLasTareas = (f: ParaMarcas): Indicativo => {
  const t = f.vinculado?.tareas
  if (!t) return CALLA_TAREA
  if (t.abiertas > 0) {
    const que = t.abiertas === 1 ? '1 tarea pendiente' : `${t.abiertas} tareas pendientes`
    return { senal: 'falta', texto: `${que}. Tóquelo para abrirla.`, cuantos: t.abiertas, id: t.id ?? 0 }
  }
  if (t.hechas > 0) {
    const que = t.hechas === 1 ? 'Tarea hecha' : `Las ${t.hechas} tareas están hechas`
    return { senal: 'hecho', texto: `${que}. Tóquelo para abrirla.`, cuantos: 0, id: t.id ?? 0 }
  }
  return CALLA_TAREA
}
