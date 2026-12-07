import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ordenDeLlegada } from '../src/componentes/entradas/envio.ts'

test('el oficio que remite va primero aunque llegue último (2026-11-18)', () => {
  const llegados = [
    { nombre: 'MATRIZ DE CONSOLIDACIÓN.pdf', principal_puntaje: -3 },
    { nombre: 'Resolución Ministerial.pdf', principal_puntaje: -6 },
    { nombre: 'LEY 32568 -EL PERUANO.PDF', principal_puntaje: -6 },
    { nombre: 'OFICIO 031-2026.pdf', principal_puntaje: 7 },
  ]
  assert.deepEqual(ordenDeLlegada(llegados).map((x) => x.nombre),
    ['OFICIO 031-2026.pdf', 'MATRIZ DE CONSOLIDACIÓN.pdf', 'Resolución Ministerial.pdf', 'LEY 32568 -EL PERUANO.PDF'])
})

test('a igual puntaje (o sin él), el orden en que llegaron', () => {
  const llegados = [{ n: 'b' }, { n: 'a', principal_puntaje: 0 }, { n: 'c' }]
  assert.deepEqual(ordenDeLlegada(llegados).map((x) => x.n), ['b', 'a', 'c'])
})
