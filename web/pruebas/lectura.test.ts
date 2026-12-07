// Pruebas del reconocimiento de un resultado de prompt pegado en cualquier parte (2026-11-03). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { contextoSeguimiento, formatoPegado, promptDeRespuesta } from '../src/componentes/entradas/lectura.ts'

test('reconoce el bloque con o sin comillas, con texto antes y el mensaje con rótulos', () => {
  assert.equal(formatoPegado('```yaml\ntipo: documento-recibido\nversion: 8\nasunto: x\n```'), 'documento-recibido')
  assert.equal(formatoPegado('Aquí tiene:\n\ntipo: "documento-recibido"\nversion: 7'), 'documento-recibido')
  assert.equal(formatoPegado("tipo: 'proyecto-ley-recibido'\nversion: 1"), 'proyecto-ley-recibido')
  assert.equal(formatoPegado('📌 *NUEVO DOCUMENTO RECIBIDO*\n\n📄 OFICIO N.° 12'), 'documento-recibido')
  assert.equal(formatoPegado('🗓️ AGENDA — NUEVA ACTIVIDAD'), 'documento-recibido')
})

test('lo demás se pega como texto', () => {
  assert.equal(formatoPegado('Juan Pérez Quispe'), null)
  assert.equal(formatoPegado('el tipo: documento-recibido no está solo en su línea'), null)
  assert.equal(formatoPegado(''), null)
})

test('reconoce el seguimiento de un recibido (prompt 29)', () => {
  assert.equal(formatoPegado('```yaml\ntipo: seguimiento-recibido\nversion: 1\n```'), 'seguimiento-recibido')
})

test('el contexto del prompt de seguimiento trae la ficha y lo ya registrado, sin lo retirado', () => {
  const t = contextoSeguimiento({ registro: 'REC-2026-00189', asunto: 'Límite de inversión', remitente: 'Federación' },
    [{ fecha: '2026-11-14', clase: 'nota', texto: 'Se asignó', destino: '' }, { fecha: '2026-11-15', clase: 'llamada', texto: 'Vieja', retirada: true }],
    { nota: 'Nota', llamada: 'Llamada' }, '2026-11-18')
  assert.match(t, /- Registro: REC-2026-00189/)
  assert.match(t, /- 2026-11-14 · Nota: Se asignó/)
  assert.doesNotMatch(t, /Vieja/)
  assert.match(t, /Fecha de hoy: 2026-11-18/)
  assert.match(contextoSeguimiento({}, [], {}, '2026-11-18'), /- ninguna/)
})

test('el prompt de respuesta suma lo actuado al final, o nada si el seguimiento no está (2026-11-16)', () => {
  const t = promptDeRespuesta('# Prompt 35\n\n', '\n---\n# Respuesta a un documento recibido\n',
    [{ fecha: '2026-11-14', clase: 'llamada', texto: 'Se llamó al remitente' }], { llamada: 'Llamada' })
  assert.match(t, /^# Prompt 35\n\n---\n# Respuesta a un documento recibido\n/)
  assert.match(t, /## Actuaciones ya registradas en el seguimiento del recibido\n\n- 2026-11-14 · Llamada: Se llamó al remitente\n$/)
  assert.doesNotMatch(promptDeRespuesta('P', 'C', null, {}), /Actuaciones/)
  assert.match(promptDeRespuesta('P', 'C', [], {}), /- ninguna/)
})
