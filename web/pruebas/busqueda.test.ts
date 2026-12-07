// Pruebas de la nota que explica cómo le fue a lo buscado en la lista de recibidos (2026-12-03). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { notaDeBusqueda, tonoDeBusqueda } from '../src/componentes/entradas/busqueda.ts'

test('sin búsqueda, o con una exacta y limpia, no se dice nada', () => {
  assert.equal(notaDeBusqueda(null, 12), '')
  assert.equal(notaDeBusqueda({ modo: 'exacta', palabras: ['agua'], ignoradas: [] }, 3), '')
})

test('lo que no se exigió se dice', () => {
  const b = { modo: 'exacta' as const, palabras: ['frente', 'defensa', 'agua'], ignoradas: ['de', 'del'] }
  assert.equal(notaDeBusqueda(b, 2), 'No se exigió «de», «del».')
})

test('aproximada: la lista no cumple todo y se avisa', () => {
  const b = { modo: 'aproximada' as const, palabras: ['frente', 'defensa', 'agua'], ignoradas: ['de', 'del'] }
  assert.equal(notaDeBusqueda(b, 5), 'Ninguno tiene todo lo buscado: primero los que más se acercan. No se exigió «de», «del».')
  assert.equal(notaDeBusqueda(b, 0), 'Nada coincide con «frente», «defensa», «agua». No se exigió «de», «del».')
  assert.equal(tonoDeBusqueda(b), 'warning.main')
})

test('exacta sin resultados: se dice qué faltó', () => {
  assert.equal(notaDeBusqueda({ modo: 'exacta', palabras: ['agua'], ignoradas: [] }, 0), 'Nada tiene «agua».')
  assert.equal(tonoDeBusqueda({ modo: 'exacta', palabras: ['agua'], ignoradas: [] }), 'text.secondary')
})
