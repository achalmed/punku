// La lista de lo recibido recuerda la búsqueda, los filtros y el desplazamiento (2026-11-13). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { etiquetasAUrl, etiquetasDeUrl, filasAlVolver, guardarDesplazamiento, leerDesplazamiento } from '../src/componentes/entradas/memoriaLista.ts'

test('las etiquetas del filtro van y vuelven de la dirección', () => {
  const elegidas = [3, 'auto:cui:2512345', 'auto:pl:12,3']
  assert.deepEqual(etiquetasDeUrl(etiquetasAUrl(elegidas)), elegidas)
  assert.deepEqual(etiquetasDeUrl(''), [])
  assert.deepEqual(etiquetasDeUrl(null), [])
  assert.deepEqual(etiquetasDeUrl('4,4,basura,%E0%A4%A,auto:x'), [4, 'auto:x'])
})

test('el desplazamiento se guarda por ruta y se lee con tolerancia', () => {
  const m = new Map<string, string>()
  const almacen = { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v) }
  assert.equal(leerDesplazamiento(almacen, '/recibidos'), null)
  guardarDesplazamiento(almacen, '/recibidos', { lista: 812.4, ventana: 0, filas: 200 })
  assert.deepEqual(leerDesplazamiento(almacen, '/recibidos'), { lista: 812, ventana: 0, filas: 200 })
  assert.equal(leerDesplazamiento(almacen, '/otra'), null)
  m.set('punku_desplazamiento:/rota', '{no es json')
  assert.equal(leerDesplazamiento(almacen, '/rota'), null)
  m.set('punku_desplazamiento:/rara', '{"lista":-5,"ventana":"x"}')
  assert.deepEqual(leerDesplazamiento(almacen, '/rara'), { lista: 0, ventana: 0, filas: 0 })
  const lleno = { getItem: () => null, setItem: () => { throw new Error('QuotaExceeded') } }
  assert.doesNotThrow(() => guardarDesplazamiento(lleno, '/recibidos', { lista: 1, ventana: 1, filas: 1 }))
  assert.equal(leerDesplazamiento(null, '/recibidos'), null)
})

test('al volver se piden las filas que había, sin pasar el tope', () => {
  assert.equal(filasAlVolver(100, null), 100)
  assert.equal(filasAlVolver(100, { lista: 0, ventana: 0, filas: 40 }), 100)
  assert.equal(filasAlVolver(100, { lista: 0, ventana: 0, filas: 300 }), 300)
  assert.equal(filasAlVolver(100, { lista: 0, ventana: 0, filas: 900 }), 500)
})
