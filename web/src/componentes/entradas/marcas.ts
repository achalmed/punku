/**
 * Lo que el recibido YA TIENE, en marcas cortas (2026-12-07, Edison: «que haya un indicativo que me haga entender que ya
 * están en la agenda o en la tarea, para saber si ya está en agenda o todavía falta» y «la misma lógica, un indicativo
 * que me permita saber si ya está en telegram o fue removido»). Puro: la pantalla solo lo dibuja.
 *
 * Tres reglas de lectura, y de ellas sale todo lo demás:
 *  - «no se pudo saber» no se dice. Cuando Tareas y Agenda no está montada o falló, la API manda `null` y aquí no sale
 *    marca: callar es mejor que afirmar que falta algo que quizá está.
 *  - solo se nombra lo que viene al caso. La Agenda se nombra si el recibido pide fecha o ya la tiene; nunca en un
 *    recibido que solo había que responder.
 *  - el «·» separa marcas y nada más: dentro de una se dice «el <fecha>», para que la línea no se lea doble.
 *  - lo que falta va marcado (`falta`) y lo hecho va tenue: el ojo busca lo pendiente, no el inventario.
 */

/** Una marca: su clave (para la lista de React), lo que se lee, si es un pendiente y por qué está ahí. */
export interface Marca {
  clave: string
  texto: string
  falta?: boolean
  porque: string
}

/** Lo mínimo que una marca necesita saber del recibido. */
export interface ParaMarcas {
  /** `EstadoEntrada` de `modelo.ts`; aquí suelto para que el módulo no importe nada y se pruebe solo. */
  estado?: string
  atencion?: string
  vinculado?: { agenda: { fecha?: string; confirmado?: boolean } | null; tareas: { abiertas: number; hechas: number } | null }
}

const ABIERTA = ['nueva', 'en_atencion']

/** «03/10/2026» de «2026-10-03» (igual que `fechaCorta` de modelo.ts, repetido para no importar nada). */
const dia = (iso?: string | null) =>
  /^\d{4}-\d{2}-\d{2}/.test(iso ?? '') ? `${iso!.slice(8, 10)}/${iso!.slice(5, 7)}/${iso!.slice(0, 4)}` : ''

export const marcasDe = (f: ParaMarcas): Marca[] => {
  const salida: Marca[] = []
  const abierta = ABIERTA.includes(f.estado ?? 'nueva')
  const agenda = f.vinculado?.agenda
  // La Agenda: si ya tiene actividad se dice cuándo; si la pide y no la tiene, falta. Lo cerrado ya no se agenda.
  if (agenda && (agenda.fecha || agenda.confirmado)) {
    const cuando = dia(agenda.fecha)
    salida.push({ clave: 'agenda', texto: cuando ? `En la agenda el ${cuando}` : 'En la agenda',
      porque: agenda.confirmado ? 'la actividad está confirmada en la Agenda' : 'la fecha está propuesta, sin confirmar' })
  } else if (agenda && abierta && f.atencion === 'agendar') {
    salida.push({ clave: 'agenda', texto: 'Falta agendar', falta: true, porque: 'pide una fecha y no tiene ninguna actividad en la Agenda' })
  }
  // Las tareas: cuántas quedan por hacer. Si todas están hechas se dice, para no leerlo como «sin tarea».
  const t = f.vinculado?.tareas
  if (t && t.abiertas > 0) {
    salida.push({ clave: 'tareas', texto: t.abiertas === 1 ? '1 tarea pendiente' : `${t.abiertas} tareas pendientes`,
      porque: 'tareas vinculadas al recibido que siguen abiertas' })
  } else if (t && t.hechas > 0) {
    salida.push({ clave: 'tareas', texto: t.hechas === 1 ? 'Tarea hecha' : `${t.hechas} tareas hechas`, porque: 'no queda ninguna tarea abierta' })
  } else if (t && abierta) {
    salida.push({ clave: 'tareas', texto: 'Sin tarea', porque: 'nadie creó una tarea para este recibido' })
  }
  // El aviso del chat NO se marca aquí (2026-12-07): lo dice `EstadoTelegram`, justo debajo de esta línea en la ficha,
  // que sí distingue «sigue en el grupo» de «lo tuvo y se quitó, el <fecha>» y de «nunca salió» —el chat guarda esa
  // constancia desde que `quitar_de_telegram` sella `quitado_en`—. Una marca que dijera «no se envió, o lo borraron»
  // contradiría a la de al lado, que lo sabe.
  return salida
}
