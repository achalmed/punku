import { test } from 'node:test'
import assert from 'node:assert/strict'
import { textoLimite } from '../src/componentes/entradas/plazo.ts'

const HOY = '2026-11-25'
const t = (plazo_limite: string, plazo_origen: 'fijado' | 'evento' | 'sugerido', demorada = false) =>
  textoLimite({ plazo: plazo_limite, plazo_limite, plazo_origen, demorada }, HOY)

test('el plazo que cuenta, en palabras', () => {
  assert.equal(t('2026-11-18', 'fijado'), 'venció hace 7 días')
  assert.equal(t('2026-11-27', 'fijado'), 'vence en 2 días')
  assert.equal(t('2026-11-25', 'evento'), 'evento hoy')
  assert.equal(t('2026-11-26', 'evento'), 'evento mañana')
  assert.equal(t('2026-12-09', 'evento'), 'evento en 14 días')
  assert.equal(t('2026-11-18', 'sugerido', true), 'demora 7 días')
  assert.equal(t('2026-11-24', 'sugerido', true), 'demora 1 día')
  assert.equal(t('2026-11-18', 'sugerido'), 'venció hace 7 días')   // la reunión que espera decisión
  assert.equal(textoLimite({ plazo: '' }, HOY), '')
  assert.equal(textoLimite({ plazo: '2026-11-24' }, HOY), 'venció ayer')   // una API anterior
})

import { lecturaPlazo } from '../src/componentes/entradas/plazo.ts'

test('la lectura del plazo: texto, tramo y lo consumido', () => {
  const base = { plazo: '2026-11-30', plazo_limite: '2026-11-30', plazo_origen: 'fijado', fecha_recepcion: '2026-11-20' }
  // A mitad de camino y al día: sin color, media barra.
  assert.deepEqual(lecturaPlazo({ ...base, vencida: false, por_vencer: false }, HOY),
    { texto: 'vence en 5 días', tramo: 'al_dia', fecha: '2026-11-30', consumido: 0.5, dias_total: 10, dias_pasados: 5 })
  // El tramo lo dice el servidor.
  assert.equal(lecturaPlazo({ ...base, plazo_limite: '2026-11-26', por_vencer: true }, HOY)?.tramo, 'pronto')
  assert.equal(lecturaPlazo({ ...base, plazo_limite: '2026-11-26', por_vencer: true }, HOY)?.texto, 'vence mañana')
  const vencido = lecturaPlazo({ ...base, plazo_limite: '2026-11-21', vencida: true }, HOY)
  assert.deepEqual([vencido?.texto, vencido?.tramo, vencido?.consumido, vencido?.dias_pasados], ['venció hace 4 días', 'vencido', 1, 1])
  // Lo demorado (la fecha la puso la regla) no es un vencimiento.
  const demora = lecturaPlazo({ ...base, plazo_limite: '2026-11-18', plazo_origen: 'sugerido', demorada: true, vencida: false }, HOY)
  assert.deepEqual([demora?.texto, demora?.tramo], ['demora 7 días', 'demora'])
  // Sin marcas del servidor (una API anterior): lo pasado es vencido.
  assert.equal(lecturaPlazo({ plazo: '2026-11-24' }, HOY)?.tramo, 'vencido')
  assert.equal(lecturaPlazo({ plazo: '2026-11-28' }, HOY)?.tramo, 'al_dia')
  // Sin fecha de recepción no hay barra; sin plazo no hay lectura.
  assert.equal(lecturaPlazo({ plazo: '2026-11-28' }, HOY)?.consumido, null)
  assert.equal(lecturaPlazo({ plazo: '' }, HOY), null)
  // El plazo que nació vencido (anterior a la recepción): lleno, sin «x de y días».
  const nacio = lecturaPlazo({ plazo: '2026-11-10', fecha_recepcion: '2026-11-20', vencida: true }, HOY)
  assert.deepEqual([nacio?.consumido, nacio?.dias_total], [1, null])
  // El recibido de hoy con plazo a futuro: nada consumido.
  assert.equal(lecturaPlazo({ plazo: '2026-12-05', fecha_recepcion: HOY, vencida: false }, HOY)?.consumido, 0)
})
