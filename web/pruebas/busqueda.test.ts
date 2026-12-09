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

test('parecida: no había esa palabra y salen las que se le parecen', () => {
  const b = { modo: 'parecida' as const, palabras: ['manrrique'], ignoradas: [] }
  assert.equal(notaDeBusqueda(b, 2), 'Nada decía «manrrique»: esto se le parece.')
  assert.equal(tonoDeBusqueda(b), 'warning.main')
  const dos = { modo: 'parecida' as const, palabras: ['rivas', 'lombardy'], ignoradas: [] }
  assert.equal(notaDeBusqueda(dos, 1), 'Nada decía todo eso: esto se le parece.')
})

test('las otras formas con que se buscó se dicen cuando sirvieron', () => {
  const b = { modo: 'exacta' as const, palabras: ['minedu'], ignoradas: [], tambien: ['ministerio de educacion'] }
  assert.equal(notaDeBusqueda(b, 4), 'También se buscó «ministerio de educacion».')
  assert.equal(notaDeBusqueda(b, 0), 'Nada tiene «minedu».', 'con la lista vacía, decir cómo se buscó estorba')
  assert.equal(tonoDeBusqueda(b), 'text.secondary')
})

test('texto: la ficha no lo decía y lo dice el PDF', () => {
  const b = { modo: 'texto' as const, palabras: ['agua'], ignoradas: [] }
  assert.equal(notaDeBusqueda(b, 9), 'Ninguna ficha dice «agua»: esto lo dice el texto del documento.')
  assert.equal(tonoDeBusqueda(b), 'warning.main')
  const dos = { modo: 'texto' as const, palabras: ['agua', 'mina'], ignoradas: [] }
  assert.equal(notaDeBusqueda(dos, 2), 'Ninguna ficha dice todo eso: esto lo dice el texto del documento.')
  assert.equal(notaDeBusqueda(dos, 0), 'Nada coincide con «agua», «mina».')
})
