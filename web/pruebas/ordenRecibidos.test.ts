// Pruebas de la fecha que muestra cada recibido según el orden de la lista (2026-11-10). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ORDENES, fechaSegunOrden, quienDe } from '../src/componentes/entradas/orden.ts'

test('la fecha de cada ficha cambia con el orden', () => {
  const e = { fecha_documento: '2026-11-03', fecha_recepcion: '2026-11-07', subido_en: '2026-11-08T15:20:00+00:00' }
  assert.equal(fechaSegunOrden(e, 'documento'), '2026-11-03')
  assert.equal(fechaSegunOrden(e, 'subido'), '2026-11-08')
  assert.equal(fechaSegunOrden(e, 'plazo'), '2026-11-07')
  assert.equal(fechaSegunOrden({ ...e, fecha_documento: '' }, 'documento'), '2026-11-07')   // sin fecha del documento, la de recepción
  assert.equal(fechaSegunOrden({ ...e, subido_en: '' }, 'subido'), '2026-11-07')
  assert.equal(fechaSegunOrden(e, 'relevancia'), '2026-11-03')                             // al buscar, la del documento
  // El primero es la relevancia, que SOLO sale cuando hay algo escrito en el buscador (2026-12-09); sin búsqueda, el
  // primero —y el de siempre— es la fecha del documento.
  assert.equal(ORDENES[0].clave, 'relevancia')
  assert.equal(ORDENES.filter((o) => o.clave !== 'relevancia')[0].clave, 'documento')
})


test('quién encabeza la tarjeta: nunca «S/N»', () => {
  assert.equal(quienDe({ remitente: 'Raúl Beryón', documento: 'S/N' }), 'Raúl Beryón')
  assert.equal(quienDe({ remitente: '', remitente_institucion_nombre: 'Congreso de la República', documento: 'S/N' }), 'Congreso de la República')
  assert.equal(quienDe({ remitente: '', documento: 'S/N' }), 'Sin remitente')
  assert.equal(quienDe({ remitente: '', documento: 's/n.' }), 'Sin remitente')
  assert.equal(quienDe({ remitente: '', documento: 'Sin número' }), 'Sin remitente')
  assert.equal(quienDe({ remitente: '', documento: 'Oficio N° 345-2026-PCM/SG' }), 'Oficio N° 345-2026-PCM/SG')
})
