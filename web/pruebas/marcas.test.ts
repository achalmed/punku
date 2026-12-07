// Pruebas de los indicativos de la Agenda y de Tareas en sus iconos (2026-12-07). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { deLaAgenda, deLasTareas, type ParaMarcas } from '../src/componentes/entradas/marcas.ts'

test('lo que no se pudo saber deja el icono como siempre', () => {
  const sinSaber: ParaMarcas = { estado: 'nueva', atencion: 'agendar', vinculado: { agenda: null, tareas: null } }
  assert.equal(deLaAgenda(sinSaber).senal, 'calla')
  assert.equal(deLasTareas(sinSaber).senal, 'calla')
  assert.equal(deLaAgenda({ estado: 'nueva' }).senal, 'calla')
  // Y «calla» dice lo de siempre: el icono crea.
  assert.equal(deLaAgenda({ estado: 'nueva' }).texto, 'Agendar')
  assert.equal(deLasTareas({ estado: 'nueva' }).texto, 'Crear tarea')
})

test('la agenda solo avisa que falta si el recibido pide fecha', () => {
  const sin = { agenda: {}, tareas: null }
  assert.equal(deLaAgenda({ estado: 'nueva', atencion: 'responder', vinculado: sin }).senal, 'calla')
  assert.equal(deLaAgenda({ estado: 'nueva', atencion: 'agendar', vinculado: sin }).senal, 'falta')
  // Lo cerrado ya no se agenda.
  assert.equal(deLaAgenda({ estado: 'archivada', atencion: 'agendar', vinculado: sin }).senal, 'calla')
})

test('estar en la agenda dice cuándo y a cuál lleva', () => {
  const i = deLaAgenda({ estado: 'nueva', atencion: 'responder',
    vinculado: { agenda: { fecha: '2026-12-12', confirmado: true, id: 9 }, tareas: null } })
  assert.equal(i.senal, 'tiene')
  assert.equal(i.id, 9)
  assert.match(i.texto, /En la agenda el 12\/12\/2026, confirmada/)
  // Sin confirmar se dice, para no prometer lo que la Agenda no asegura.
  assert.match(deLaAgenda({ vinculado: { agenda: { fecha: '2026-12-12' }, tareas: null } }).texto, /sin confirmar/)
})

test('las tareas dicen cuántas quedan, si están hechas y a cuál llevan', () => {
  const t = (tareas: { abiertas: number; hechas: number; id?: number }) => deLasTareas({ estado: 'nueva', vinculado: { agenda: null, tareas } })
  assert.equal(t({ abiertas: 1, hechas: 2, id: 4 }).senal, 'falta')
  assert.equal(t({ abiertas: 1, hechas: 2, id: 4 }).cuantos, 1)
  assert.equal(t({ abiertas: 1, hechas: 2, id: 4 }).id, 4)
  assert.match(t({ abiertas: 3, hechas: 0 }).texto, /3 tareas pendientes/)
  // Hecha no es pendiente y tampoco es «sin tarea»: se ve distinto y lleva a la tarea.
  assert.equal(t({ abiertas: 0, hechas: 1, id: 7 }).senal, 'hecho')
  assert.equal(t({ abiertas: 0, hechas: 1, id: 7 }).id, 7)
  assert.equal(t({ abiertas: 0, hechas: 0 }).senal, 'calla')
})

// El aviso del chat NO se marca aquí desde el 2026-12-07: lo dice `EstadoTelegram` en la ficha, que distingue «sigue
// en el grupo» de «se quitó el <fecha>» y de «nunca salió». Este módulo solo habla de la agenda y las tareas, y una
// marca suya que dijera «no se envió, o lo borraron» contradiría a la de al lado, que sí lo sabe.
//
// Las dos afirmaciones que tienen que seguir mordiendo (2026-12-07, al pasar de marcas de texto a indicativos de
// icono): que lo del chat en la entrada NO sale por la boca de este módulo, y que no hay una tercera puerta por donde
// pudiera salir. Comprobar solo que «calla» con los datos de siempre no protege de nada: también callaría un módulo
// que hubiera ganado un `delChat`.
test('lo del chat no sale por este módulo, con chat o sin él', async () => {
  // Una ficha que SÍ trae lo del chat (como la traía antes de quitarlo de `FichaCompleta`), por si alguien lo devuelve.
  const conChat = {
    estado: 'nueva', atencion: 'agendar',
    avisos_chat: [{ tema: 'Recibidos · Nacional', creado_en: '2026-12-07T12:17:00Z' }],
    vinculado: { agenda: { fecha: '2026-12-11', id: 9 }, tareas: { abiertas: 1, hechas: 0, id: 4 } },
  } as unknown as ParaMarcas
  const DEL_CHAT = /avis|telegram|chat|grupo|mensaje/i
  for (const i of [deLaAgenda(conChat), deLasTareas(conChat)]) {
    assert.equal(DEL_CHAT.test(i.texto), false, `el indicativo habla del chat: «${i.texto}»`)
  }
  // Y no hay por dónde más: las únicas puertas del módulo son las dos de la agenda y las tareas.
  const modulo = await import('../src/componentes/entradas/marcas.ts')
  assert.deepEqual(Object.keys(modulo).sort(), ['deLaAgenda', 'deLasTareas'])
})

test('un evento en pie sin fecha no sale como «falta agendar»', () => {
  // Uno que se repite, o uno sin fin, no da fecha; antes salía como si no hubiera agenda y el icono pedía agendar
  // un recibido YA agendado. Ahora dice «En la agenda» a secas y lleva al evento (2026-12-07).
  const f = { estado: 'nueva', atencion: 'agendar', vinculado: { agenda: { fecha: '', confirmado: false, id: 31 }, tareas: null } } as ParaMarcas
  const i = deLaAgenda(f)
  assert.equal(i.senal, 'tiene')
  assert.equal(i.id, 31)
  assert.match(i.texto, /^En la agenda,/)
  assert.equal(/[Ff]alta/.test(i.texto), false)
})
