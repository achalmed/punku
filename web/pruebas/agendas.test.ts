// Pruebas de lo puro de las agendas de pedidos (2026-11-18). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { deLineas, dichoDe, fechaCorta, lineaPedido, porTipo, resumenAgenda, tablaContraste, tablaMatriz, type Contraste } from '../src/componentes/agendas/agendas.ts'

test('la línea de una agenda dice sus pedidos, lo que falta revisar y lo que dijeron', () => {
  assert.equal(resumenAgenda({ incluidos: 38, posibles: 10, pronunciamientos: 1 }), '38 pedidos · 10 por revisar · 1 pronunciamiento')
  assert.equal(resumenAgenda({ incluidos: 1 }), '1 pedido · 0 pronunciamientos')
})

test('la línea de un pedido no repite quién pide', () => {
  assert.equal(lineaPedido({ registro: 'REC-2026-00087', institucion: 'Sindicato X', remitente: 'Ana', clase_remitente: 'Sindicato o federación', fecha: '2026-11-10' }),
    'REC-2026-00087 · Sindicato X · Sindicato o federación · 10 nov.')
  assert.equal(lineaPedido({ registro: 'REC-1', institucion: '', remitente: 'Municipalidad', clase_remitente: 'Municipalidad', fecha: '' }), 'REC-1 · Municipalidad')
  assert.equal(fechaCorta('2026-09-01'), '1 set.')
})

test('las palabras, una por línea, sin vacías ni repetidas', () => {
  assert.deepEqual(deLineas('presupuesto\n\n Crédito  suplementario ;presupuesto\n'), ['presupuesto', 'Crédito suplementario'])
})

test('los pedidos, agrupados por su tipo principal y en el orden de la agenda', () => {
  const tipos = [{ clave: 'a', nombre: 'A', senales: [] }, { clave: 'b', nombre: 'B', senales: [] }, { clave: 'otros', nombre: 'Otros', senales: [] }]
  const g = porTipo([{ tipos: ['b', 'a'] }, { tipos: [] }, { tipos: ['b'] }], tipos)
  assert.deepEqual(g.map((x) => [x.tipo.clave, x.filas.length]), [['b', 2], ['otros', 1]])
})

test('las tablas del contraste para Excel', () => {
  const c = {
    pedidos: [{ registro: 'REC-1', fecha: '2026-11-10', institucion: '', remitente: 'Sindicato', clase_remitente: 'Sindicato o federación', asunto: 'Escala',
      tipos: ['remuneraciones'], contraste_etiqueta: 'Una autoridad lo descarta', cita: { autoridad: 'Ministro', postura: 'descarta', texto: 'No hay espacio.' } }],
    tipos: [{ clave: 'remuneraciones', nombre: 'Remuneraciones', senales: [] }, { clave: 'pensiones', nombre: 'Pensiones', senales: [] }],
    matriz: [{ autoridad: 'Ministro', cargo: 'MEF', tipo_autoridad: 'ministro', n: 2, tipos: {}, dominante: { remuneraciones: 'descarta' } }],
  } as unknown as Contraste
  const t = tablaContraste(c, { remuneraciones: 'Remuneraciones' })
  assert.deepEqual(t.filas[0], ['REC-1', '2026-11-10', 'Sindicato', 'Sindicato o federación', 'Escala', 'Remuneraciones', 'Una autoridad lo descarta', 'Ministro',
    'Lo descarta', 'No hay espacio.'])
  const m = tablaMatriz(c)
  assert.deepEqual(m.cabecera, ['Autoridad', 'Cargo', 'Pronunciamientos', 'Remuneraciones'])
  assert.deepEqual(m.filas[0], ['Ministro', 'MEF', '2', 'Lo descarta'])
})

test('lo que se dijo de un pedido: la cita o el sentido de su tema', () => {
  assert.equal(dichoDe({ cita: { autoridad: 'Jefa', texto: 'Lo incluimos.' } as never, tema_postura: '', tema_autoridad: '' }), 'Jefa: «Lo incluimos.»')
  assert.equal(dichoDe({ cita: null, tema_postura: 'compromete', tema_autoridad: 'Ministro de Economía' }),
    'Sobre su tema en general, Ministro de Economía: se compromete o lo incluye')
  assert.equal(dichoDe({ cita: null, tema_postura: '', tema_autoridad: '' }), '')
})
