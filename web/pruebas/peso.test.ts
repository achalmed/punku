// El tamaño de un archivo, en texto (2026-11-30; web/src/componentes/peso.ts). El mismo texto que el backend
// (punku/almacenamiento.py `peso`, probado en tests/test_almacenamiento.py).
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { peso, pesoDeArchivo, pesoDeTodos } from '../src/componentes/peso.ts'

test('el peso se dice como en el backend', () => {
  assert.equal(peso(0), '0 KB')
  assert.equal(peso(-1), '0 KB')
  assert.equal(peso(900), '1 KB')
  assert.equal(peso(640 * 1024), '640 KB')
  assert.equal(peso(1024 * 1024), '1.0 MB')
  assert.equal(peso(1.5 * 1024 * 1024), '1.5 MB')
})

test('la fila de un archivo dice su tamaño, y dice cuándo falta en disco', () => {
  assert.equal(pesoDeArchivo({ bytes: 2 * 1024 * 1024 }), '2.0 MB')
  // No se inventa un tamaño ni se muestra «0 KB», que parecería un archivo vacío.
  assert.equal(pesoDeArchivo({ bytes: 0 }), '')
  assert.equal(pesoDeArchivo({}), '')
  assert.equal(pesoDeArchivo({ bytes: 0, falta: true }), 'falta en disco')
})

test('el total del envío no cuenta lo enlazado a la biblioteca', () => {
  // Un enlace duro son los mismos bytes del libro de Calibre: no ocupa espacio propio (2026-11-18).
  assert.equal(pesoDeTodos([{ bytes: 1024 }, { bytes: 9999, enlazado: true }, { bytes: 2048 }]), 3072)
  assert.equal(pesoDeTodos([]), 0)
  assert.equal(pesoDeTodos([{}]), 0)
})
