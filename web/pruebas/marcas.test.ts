// Pruebas de las marcas de lo que el recibido ya tiene (2026-12-07). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { marcasDe } from '../src/componentes/entradas/marcas.ts'

const textos = (f: Parameters<typeof marcasDe>[0]) => marcasDe(f).map((m) => m.texto)

test('lo que no se pudo saber no deja marca', () => {
  assert.deepEqual(textos({ estado: 'nueva', atencion: 'agendar', vinculado: { agenda: null, tareas: null } }), [])
  assert.deepEqual(textos({ estado: 'nueva' }), [])
})

test('la agenda solo se nombra si la pide o ya la tiene', () => {
  const sin = { agenda: {}, tareas: null }
  assert.deepEqual(textos({ estado: 'nueva', atencion: 'responder', vinculado: sin }), [])
  assert.deepEqual(textos({ estado: 'nueva', atencion: 'agendar', vinculado: sin }), ['Falta agendar'])
  assert.deepEqual(textos({ estado: 'archivada', atencion: 'agendar', vinculado: sin }), [])
  assert.deepEqual(textos({ estado: 'nueva', atencion: 'responder', vinculado: { agenda: { fecha: '2026-12-12', confirmado: true }, tareas: null } }),
    ['En la agenda el 12/12/2026'])
})

test('falta agendar es un pendiente; estar en la agenda, no', () => {
  assert.equal(marcasDe({ estado: 'nueva', atencion: 'agendar', vinculado: { agenda: {}, tareas: null } })[0].falta, true)
  assert.equal(marcasDe({ estado: 'nueva', atencion: 'agendar', vinculado: { agenda: { confirmado: true }, tareas: null } })[0].falta, undefined)
})

test('las tareas dicen cuántas quedan, y «sin tarea» solo mientras está abierta', () => {
  const t = (tareas: { abiertas: number; hechas: number }, estado: 'nueva' | 'archivada' = 'nueva') =>
    textos({ estado, vinculado: { agenda: null, tareas } })
  assert.deepEqual(t({ abiertas: 1, hechas: 2 }), ['1 tarea pendiente'])
  assert.deepEqual(t({ abiertas: 3, hechas: 0 }), ['3 tareas pendientes'])
  assert.deepEqual(t({ abiertas: 0, hechas: 1 }), ['Tarea hecha'])
  assert.deepEqual(t({ abiertas: 0, hechas: 0 }), ['Sin tarea'])
  assert.deepEqual(t({ abiertas: 0, hechas: 0 }, 'archivada'), [])
})

test('el aviso del chat dice si sigue publicado y desde cuándo', () => {
  assert.deepEqual(textos({ estado: 'nueva', avisos_chat: [{ creado_en: '2026-12-05T10:00:00' }, { creado_en: '2026-12-01' }] }),
    ['Avisado el 05/12/2026'])
  assert.deepEqual(textos({ estado: 'nueva', avisos_chat: [] }), ['Sin aviso en el chat'])
  assert.equal(marcasDe({ estado: 'nueva', avisos_chat: [] })[0].falta, true)
  // Lo cerrado ya no se avisa: se dice, pero no como pendiente.
  assert.equal(marcasDe({ estado: 'archivada', avisos_chat: [] })[0].falta, false)
})
