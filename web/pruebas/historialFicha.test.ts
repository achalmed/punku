// Qué apila y qué reemplaza la ficha de un recibido (2026-12-09, src/componentes/entradas/historialFicha.ts).
// Correr desde la copia principal de punku:  npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { apilaEntrada } from '../src/componentes/entradas/historialFicha.ts'

test('abrir una ficha apila: Atrás la cierra y vuelve a la lista', () => {
  assert.equal(apilaEntrada({ ver: '32', archivo: '' }), true)
})

test('cerrarla reemplaza: Atrás no la vuelve a abrir', () => {
  // El caso del enlace directo: /recibidos?ver=32 es la primera pantalla y, cerrada la ficha, Atrás tiene que salir.
  assert.equal(apilaEntrada({ ver: '' }), false)
})

test('un filtro nunca apila', () => {
  assert.equal(apilaEntrada({ universo: '1' }), false)
  assert.equal(apilaEntrada({ etq: '3,5' }), false)
})
