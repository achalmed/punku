// Pruebas de los filtros de un CUI (2026-11-10; la jerarquía oficial, 2026-11-12). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { FACETAS_CUI, conAccion } from '../src/componentes/casos/filtrosCui.ts'

test('las acciones sobre lo que se ve: solo, sumar y quitar', () => {
  const elegidos = new Set([1, 3])
  assert.deepEqual([...conAccion(elegidos, [2, 4], 'solo')], [2, 4])
  assert.deepEqual([...conAccion(elegidos, [2, 3], 'sumar')].sort(), [1, 2, 3])
  assert.deepEqual([...conAccion(elegidos, [3, 4], 'quitar')], [1])
  assert.deepEqual([...elegidos], [1, 3])                                                         // no cambia la original
})

test('el catálogo: los grupos de la ficha del SSI en su orden, cada sección una sola vez y seguida', () => {
  const grupos = [...new Set(FACETAS_CUI.map((f) => f.grupo))]
  assert.deepEqual(grupos, ['Datos Generales', 'Ejecución Financiera', 'Contrataciones', 'INFObras', 'Indicadores calculados por Qillqa', 'Del despacho', 'Lugar'])
  const secciones = FACETAS_CUI.map((f) => `${f.grupo}|${f.seccion ?? ''}`).filter((s, i, a) => s !== a[i - 1])
  assert.equal(new Set(secciones).size, secciones.length)
  assert.ok(FACETAS_CUI.some((f) => f.seccion === 'I. INFORMACIÓN FINANCIERA (S/)' && f.clave === 'pim'))
  assert.equal(new Set(FACETAS_CUI.map((f) => f.clave)).size, FACETAS_CUI.length)
})
