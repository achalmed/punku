// Pruebas de lo puro de la ventana de registro y de la lista (2026-11-14). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { extraConAviso, ingresoPorConfirmar, lineaDescargas, sinLaInicial, trozosDeAviso } from '../src/componentes/entradas/registro.ts'

const INICIAL = { estado_etiqueta: { valores: ['Nueva', 'En atención', 'Respondida'] } }

test('la vista con que se abre la lista no es un filtro puesto', () => {
  assert.deepEqual(sinLaInicial({ ...INICIAL }, INICIAL), {})
  assert.deepEqual(sinLaInicial({}, INICIAL), {})
  const conOtro = { ...INICIAL, via: { valores: ['Correo'] } }
  assert.deepEqual(sinLaInicial(conOtro, INICIAL), { via: { valores: ['Correo'] } })
  // Cambiar el estado sí es un filtro.
  const conArchivadas = { estado_etiqueta: { valores: ['Archivada'] } }
  assert.deepEqual(sinLaInicial(conArchivadas, INICIAL), conArchivadas)
})

test('el aviso ajustado va a ficha_extra y lo vacío vuelve a la regla', () => {
  const extra = { naturaleza: 'solicitud_reunion', personas: [1] }
  assert.deepEqual(extraConAviso(extra, { naturaleza: 'invitacion_ceremonia', aviso_prioridad: 'alta' }),
    { naturaleza: 'invitacion_ceremonia', personas: [1], aviso_prioridad: 'alta' })
  assert.deepEqual(extraConAviso(extra, { naturaleza: '' }), { personas: [1] })
  assert.deepEqual(extraConAviso(undefined, undefined), {})
  assert.equal(extraConAviso({}, { aviso_texto: 'Línea 1\n*Negrita*\n' }).aviso_texto, 'Línea 1\n*Negrita*\n')
})

test('el canal y el destino se confirman solo si el prompt los propuso', () => {
  assert.equal(ingresoPorConfirmar({ confirmar: true }, false), true)
  assert.equal(ingresoPorConfirmar({ confirmar: true }, true), false)
  assert.equal(ingresoPorConfirmar({ confirmar: false }, false), false)
  assert.equal(ingresoPorConfirmar(undefined, undefined), false)
})

test('lo que pasó con el archivo de Descargas, en una frase', () => {
  assert.equal(lineaDescargas([]), '')
  assert.equal(lineaDescargas([{ nombre: 'Oficio.pdf', resultado: 'papelera' }]), 'Se mandó a la papelera «Oficio.pdf» de Descargas.')
  assert.equal(lineaDescargas([{ nombre: 'a.pdf', resultado: 'no_esta' }]),
    'No estaba en las Descargas de la computadora de Qillqa: si lo descargó en otra, bórrelo usted.')
  assert.equal(lineaDescargas([{ nombre: 'a.pdf', resultado: 'papelera' }, { nombre: 'b.pdf', resultado: 'no_esta' }]),
    'Se mandó a la papelera «a.pdf» de Descargas; 1 no estaba en las Descargas de la computadora de Qillqa.')
})

test('las negritas del aviso', () => {
  assert.deepEqual(trozosDeAviso('📌 *NUEVO*\n🏛️ *Remitente:* Ana'), [
    { t: '📌 ', negrita: false }, { t: 'NUEVO', negrita: true }, { t: '\n🏛️ ', negrita: false },
    { t: 'Remitente:', negrita: true }, { t: ' Ana', negrita: false }])
  assert.deepEqual(trozosDeAviso('sin marcas'), [{ t: 'sin marcas', negrita: false }])
})
