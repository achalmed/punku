// El caso completo de un recibido (2026-11-14; casoCompleto.ts): el número de WhatsApp sigue la regla del servidor
// (punku/compartir.py::numero_whatsapp) y cada respuesta sale una vez. Desde la raíz: npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { fechaCorta, numeroWhatsapp, respuestasDe, textoRol, type OficioDelCaso } from '../src/componentes/entradas/casoCompleto.ts'

test('el número de WhatsApp, como en el servidor', () => {
  assert.equal(numeroWhatsapp('987 654 321'), '51987654321')
  assert.equal(numeroWhatsapp('+51 987654321'), '51987654321')
  assert.equal(numeroWhatsapp('066 312345'), '')
})

test('cada respuesta una vez, aunque responda como destinataria y como copia', () => {
  const r = (id: number) => ({ id, asunto: '', remitente: '', fecha_recepcion: '', estado: 'nueva' })
  const o: OficioDelCaso = { id: 1, numero: 'Oficio N° 1', asunto: '', estado: 'ENVIADO', destinatarios: [{ linea: 'A', nombre: 'A', respuestas: [r(5)] }],
    copias: [{ linea: 'B', nombre: 'B', respuestas: [r(5)] }], sin_asignar: [r(6)], respondieron: 1, faltan: 0 }
  assert.deepEqual(respuestasDe([o]).map((x) => [x.r.id, x.a]), [[5, 'A'], [6, '']])
})

test('textos breves', () => {
  assert.equal(fechaCorta('2026-11-21'), '21 nov')
  assert.equal(textoRol('traslado'), 'traslado a la entidad competente')
})
