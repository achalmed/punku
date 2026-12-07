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
// en el grupo» de «se quitó el <fecha>» y de «nunca salió». Este módulo solo habla de la agenda y las tareas.
test('lo que no sabe no lo inventa: ni rastro del aviso del chat', () => {
  const f: ParaMarcas = { estado: 'nueva', vinculado: { agenda: null, tareas: { abiertas: 0, hechas: 0 } } }
  assert.equal(deLasTareas(f).senal, 'calla')
  assert.equal(deLaAgenda(f).senal, 'calla')
})
