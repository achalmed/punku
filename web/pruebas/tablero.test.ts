import { test } from 'node:test'
import assert from 'node:assert/strict'
import { destinosDe, motivoDeNoMover } from '../src/componentes/entradas/tablero.ts'

test('a qué columnas puede pasar un recibido', () => {
  assert.deepEqual(destinosDe({ estado: 'nueva', via: 'std', responsable_id: null, respuesta: null }), ['en_atencion', 'respondida', 'archivada'])
  // Con responsable o con respuesta en curso no vuelve a «Nueva».
  assert.deepEqual(destinosDe({ estado: 'en_atencion', responsable_id: 7 }), ['respondida', 'archivada'])
  assert.deepEqual(destinosDe({ estado: 'archivada', respuesta: { id: 1 } }), ['en_atencion', 'respondida'])
  assert.deepEqual(destinosDe({ estado: 'en_atencion', responsable_id: null, respuesta: null }), ['nueva', 'respondida', 'archivada'])
  // Lo de la mesa virtual no se da por respondido arrastrando.
  assert.deepEqual(destinosDe({ estado: 'nueva', via: 'mesa_virtual' }), ['en_atencion', 'archivada'])
  assert.match(motivoDeNoMover({ estado: 'nueva', via: 'mesa_virtual' }, 'respondida'), /mesa virtual/)
  assert.notEqual(motivoDeNoMover({ estado: 'nueva' }, 'nueva'), '')
  assert.equal(motivoDeNoMover({ estado: 'nueva' }, 'archivada'), '')
})
