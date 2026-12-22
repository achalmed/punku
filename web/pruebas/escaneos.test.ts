import assert from 'node:assert/strict'
import { test } from 'node:test'
import { escaneoDe, lineaEscaneo, type Escaneo } from '../src/componentes/entradas/escaneos.ts'

const e = (paginas: number | null): Escaneo => ({ id: 1, nombre: 'Escaneo.pdf', bytes: 9, paginas, creado_en: null })

test('la línea dice cuántos esperan y las páginas del último', () => {
  assert.equal(lineaEscaneo([e(3)]), 'Escaneo por revisar · 3 páginas')
  assert.equal(lineaEscaneo([e(null)]), 'Escaneo por revisar')
  assert.equal(lineaEscaneo([e(1), e(5)]), '2 escaneos por revisar · el último, de 1 página')
})

test('la dirección solo nombra un escaneo por su número', () => {
  assert.equal(escaneoDe(new URLSearchParams('subir=1&escaneo=12')), 12)
  for (const mala of ['', 'escaneo=', 'escaneo=0', 'escaneo=-3', 'escaneo=1/../2', 'escaneo=1e3']) assert.equal(escaneoDe(new URLSearchParams(mala)), null)
})
