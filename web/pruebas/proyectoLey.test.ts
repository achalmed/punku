// Pruebas de la lógica pura del panel «Proyecto de ley» de un recibido (prompt 25, 2026-11-03). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { contextoDelRecibido, ddmm, mensajeDe } from '../src/componentes/entradas/proyectoLey.ts'

test('la ficha del recibido va debajo del prompt, sin filas vacías', () => {
  const texto = contextoDelRecibido({ registro: 'REC-2026-00012', documento: 'Carta N.º 012-2026-APVA', remitente: 'Asociación de Productores',
    remitente_cargo: '', via: 'whatsapp', fecha_recepcion: '2026-11-01', asunto: 'Propuesta de ley de ferias', resumen: '' })
  assert.match(texto, /^\n---\nFicha del recibido/)
  assert.ok(texto.includes('- Vía: WhatsApp') && texto.includes('- Remitente: Asociación de Productores\n'))
  assert.ok(!texto.includes('Resumen') && !texto.includes('Referencia'))
})

test('el mensaje del grupo con los rótulos del prompt', () => {
  const m = mensajeDe({ titulo: 'Ley que promueve las ferias', proponente: 'Asociación de Productores', pedido: 'patrocinar', via: 'whatsapp',
    fecha_recepcion: '2026-11-01', propuesta: ['Feria semanal municipal'], normas: [{ norma: 'Ley 27972', articulos: '83' }],
    plazo: '2026-11-06', prioridad: 'media' }, '2437652')
  for (const r of ['⚖️ *PROYECTO DE LEY RECIBIDO*', '📌 *Ley que promueve las ferias*', '🔢 N.°: sin presentar', '📥 Llegó: 01/11/2026 por WhatsApp',
    '🔖 Registro STD: N.° 2437652', '🙋 Pide al despacho: patrocinarlo', '- Feria semanal municipal', '📚 Normas: Ley 27972 (art. 83)',
    '⚠️ Alertas: ninguna', '⏳ PLAZO: 06/11/2026', '🚦 PRIORIDAD: MEDIA']) {
    assert.ok(m.includes(r), r)
  }
  assert.ok(!m.includes('\n\n\n'))
})

test('fechas', () => {
  assert.equal(ddmm('2026-11-06'), '06/11/2026')
  assert.equal(ddmm(''), '')
})
