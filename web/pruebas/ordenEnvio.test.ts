import { test } from 'node:test'
import assert from 'node:assert/strict'
import { fichaDeLoLeido, ordenDeLlegada, principalDelEnvio } from '../src/componentes/entradas/envio.ts'

test('el oficio que remite va primero aunque llegue último (2026-11-18)', () => {
  const llegados = [
    { nombre: 'MATRIZ DE CONSOLIDACIÓN.pdf', principal_puntaje: -3 },
    { nombre: 'Resolución Ministerial.pdf', principal_puntaje: -6 },
    { nombre: 'LEY 32568 -EL PERUANO.PDF', principal_puntaje: -6 },
    { nombre: 'OFICIO 031-2026.pdf', principal_puntaje: 7 },
  ]
  assert.deepEqual(ordenDeLlegada(llegados).map((x) => x.nombre),
    ['OFICIO 031-2026.pdf', 'MATRIZ DE CONSOLIDACIÓN.pdf', 'Resolución Ministerial.pdf', 'LEY 32568 -EL PERUANO.PDF'])
})

test('a igual puntaje (o sin él), el orden en que llegaron', () => {
  const llegados = [{ n: 'b' }, { n: 'a', principal_puntaje: 0 }, { n: 'c' }]
  assert.deepEqual(ordenDeLlegada(llegados).map((x) => x.n), ['b', 'a', 'c'])
})

// LO LEÍDO DE CADA ARCHIVO NO SE PIERDE AL JUNTARLOS (2026-12-08, Edison, con un envío de tres archivos: «cuando es
// documentos con tres archivos los anexos no tienen datos» y «este es el doc principal pero lo puso como anexo 2»).

test('la ficha del anexo sale de lo que el prompt dejó en su fila', () => {
  // La fila de un documento que el resultado listó aparte: sus campos y lo que fue a `ficha_extra`.
  const campos = { documento: 'Informe N° 1052-2022-EF/53.04', clase: 'informe', remitente: 'Rosana Portocarrero',
    asunto: 'Aplicación del sueldo mínimo', std_numero: '2544426', responsable_id: 7 }
  const extra = { dirigido_a: 'Ramos Tineo, César Augusto', accion_requerida: 'Opinar', observaciones: ['una', 'otra'] }
  const f = fichaDeLoLeido(null, campos, extra)
  assert.equal(f.documento, 'Informe N° 1052-2022-EF/53.04')
  assert.equal(f.remitente, 'Rosana Portocarrero')
  assert.equal(f.dirigido_a, 'Ramos Tineo, César Augusto')
  assert.equal(f.accion_requerida, 'Opinar')
  // Una lista se une, como en el servidor.
  assert.equal(f.observaciones, 'una · otra')
  // Lo que no es de la ficha del archivo no viaja.
  assert.equal(f.std_numero, undefined)
  assert.equal(f.responsable_id, undefined)
})

test('la ficha propia del anexo manda sobre lo de la fila, y lo vacío no borra', () => {
  const f = fichaDeLoLeido({ remitente: 'Quien firma de verdad', asunto: '' },
    { remitente: 'Quien leyó la corrida larga', asunto: 'El asunto del envío' }, null)
  assert.equal(f.remitente, 'Quien firma de verdad')
  assert.equal(f.asunto, 'El asunto del envío')
})

test('sin nada leído, la ficha queda vacía: el aviso «no trajo la ficha de este anexo» sigue saliendo', () => {
  assert.deepEqual(fichaDeLoLeido(null, {}, undefined), {})
})

test('al juntarlos, encabeza el oficio aunque llegara último (2026-12-08)', () => {
  const fichas = [{ clase: 'informe' }, { clase: 'informe_tecnico' }, { clase: 'oficio' }]
  assert.equal(principalDelEnvio(fichas), 2)
})

test('sin clase leída no se reordena nada: manda el orden que ya tenían', () => {
  assert.equal(principalDelEnvio([{}, {}, { clase: 'otro' }]), 0)
  assert.equal(principalDelEnvio([{ clase: 'oficio' }, { clase: 'carta' }]), 0)
  assert.equal(principalDelEnvio([]), 0)
})
