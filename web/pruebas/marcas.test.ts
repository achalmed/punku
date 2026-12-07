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

// El aviso del chat NO se marca aquí desde el 2026-12-07: lo dice `EstadoTelegram` en la ficha, que distingue «sigue
// en el grupo» de «se quitó el <fecha>» y de «nunca salió». Esta línea solo habla de la agenda y las tareas.
test('lo que no sabe no lo inventa: ni rastro del aviso del chat', () => {
  // Con las tareas sabidas se dice lo de las tareas y NADA del chat: ni «Avisado», ni «Sin aviso».
  assert.deepEqual(textos({ estado: 'nueva', vinculado: { agenda: null, tareas: { abiertas: 0, hechas: 0 } } }), ['Sin tarea'])
  // Y sin nada que decir, la línea no aparece: no hay marca de relleno.
  assert.deepEqual(textos({ estado: 'nueva' }), [])
})
