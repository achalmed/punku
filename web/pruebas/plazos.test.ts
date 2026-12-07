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
