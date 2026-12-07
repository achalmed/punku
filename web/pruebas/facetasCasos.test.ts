// Pruebas de los filtros de la lista de casos con el panel común de Tiqsi (2026-11-10, fase 3). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  SELECCION_INICIAL, facetasDeCasos, registroDeFicha, seleccionDeUrl, seleccionVigente, type FichaParaFiltrar,
} from '../src/componentes/casos/facetasCasos.ts'

const MEF = [{ clave: 'cui', etiqueta: 'CUI', tipo: 'codigos' as const }, { clave: 'estado', etiqueta: 'Estado', tipo: 'categoria' as const },
  { clave: 'pim', etiqueta: 'PIM', tipo: 'rango' as const, formato: 'monto' as const }]
const FICHAS: FichaParaFiltrar[] = [
  { id: 1, tipo: 'proyecto_inversion', clave: '2502788', estado: 'abierto', departamento: 'Ayacucho', provincia: 'Huamanga', n_documentos: 2, n_pendientes: 1,
    actualizado_en: '2026-11-10T10:00:00', datos: { estado_inversion: 'Activo', pim_anio: 'S/ 3,659,753.00', monto_inversion: 'S/ 9,000,000.00' } },
  { id: 2, tipo: 'proyecto_inversion', clave: '2325712', estado: 'cerrado', departamento: 'Ayacucho', provincia: 'Lucanas', n_documentos: 0,
    datos: { estado_inversion: 'Desactivado temporal', pim: 'S/ 0.00' } },
  { id: 3, tipo: 'proyecto_ley', clave: '123/2026', estado: 'en_seguimiento', datos: { comision: 'Presupuesto', estado_iniciativa: 'En comisión' } },
  { id: 4, tipo: 'proyecto_ley', clave: '124/2026', estado: 'abierto', datos: { comision: 'Educación', estado_iniciativa: 'En comisión', autoria: 'x'.repeat(80) } },
]

test('cada ficha como registro: la ficha, los datos del MEF y los de su tipo', () => {
  const r = registroDeFicha(FICHAS[0])
  assert.equal(r.estado_ficha, 'Abierto')
  assert.equal(r.pendientes, 'Con acciones pendientes')
  assert.equal(r.estado, 'Activo')
  assert.equal(r.pim, 'S/ 3,659,753.00')
  assert.equal(r.monto, 'S/ 9,000,000.00')
  assert.equal(r.actualizada, '2026-11-10')
  // Sin PIM del año, el PIM del MEF (el 0 es un dato).
  assert.equal(registroDeFicha(FICHAS[1]).pim, 'S/ 0.00')
  assert.equal(registroDeFicha(FICHAS[2]).d_comision, 'Presupuesto')
})

test('las facetas según el tipo: las del MEF para los CUI; los datos con pocas opciones para los demás', () => {
  const cui = facetasDeCasos('proyecto_inversion', {}, FICHAS, MEF).map((f) => f.clave)
  assert.deepEqual(cui, ['clave', 'estado_ficha', 'pendientes', 'documentos', 'actualizada', 'estado', 'pim', 'departamento', 'provincia', 'distrito'])
  // Comisión tiene dos opciones; el estado de la iniciativa, una; la autoría es texto largo.
  const ley = facetasDeCasos('proyecto_ley', { comision: 'Comisión', estado_iniciativa: 'Estado', autoria: 'Autoría' }, FICHAS, MEF)
  assert.deepEqual(ley.filter((f) => f.grupo === 'Datos de la ficha').map((f) => f.etiqueta), ['Comisión'])
  assert.equal(ley[0].etiqueta, 'Proyecto de ley')
  assert.equal(facetasDeCasos('', {}, FICHAS, MEF).some((f) => f.clave === 'estado'), false)
})

test('por defecto, las abiertas y en seguimiento; al cambiar de tipo, lo del MEF se suelta', () => {
  const regs = FICHAS.map(registroDeFicha)
  const facetas = facetasDeCasos('', {}, FICHAS, MEF)
  // Lo que la selección inicial deja (el motor de Tiqsi se prueba en tiqsi): las abiertas y en seguimiento.
  const quiero = SELECCION_INICIAL.estado_ficha.valores ?? []
  assert.deepEqual(regs.filter((r) => quiero.includes(String(r.estado_ficha))).map((r) => r.id), [1, 3, 4])
  assert.deepEqual(Object.keys(seleccionVigente({ ...SELECCION_INICIAL, estado: { valores: ['Activo'] } }, facetas)), ['estado_ficha'])
  assert.deepEqual(seleccionDeUrl(null), SELECCION_INICIAL)
  assert.deepEqual(seleccionDeUrl('{}'), {})
  assert.deepEqual(seleccionDeUrl('no es json'), SELECCION_INICIAL)
})
