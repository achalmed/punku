// Pruebas de la pregunta «¿Este documento se recibió impreso?» de la subida (2026-11-11). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { campoImpreso, porQuePreguntarImpreso } from '../src/componentes/entradas/impreso.ts'

test('se pregunta con un escaneo, la pista del prompt o la vía en papel', () => {
  assert.equal(porQuePreguntarImpreso({ parece_escaneo: true, via: 'std' }), 'parece un escaneo')
  assert.equal(porQuePreguntarImpreso({ via: 'mesa_partes' }), 'llegó por mesa de partes o a mano')
  assert.equal(porQuePreguntarImpreso({ via: 'std', preguntar_impreso: 'el prompt lo dice' }), 'el prompt lo dice')
  assert.equal(porQuePreguntarImpreso({ via: 'std' }), '')
})

test('sin elegir es no; sin preguntar no viaja', () => {
  assert.deepEqual(campoImpreso(true, undefined), { recibido_impreso: false })
  assert.deepEqual(campoImpreso(true, true), { recibido_impreso: true })
  assert.deepEqual(campoImpreso(false, true), {})
})
