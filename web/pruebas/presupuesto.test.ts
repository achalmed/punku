// Pruebas del guion de la ayuda memoria del Presupuesto (2026-11-12). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { guion, resumen } from '../src/componentes/casos/presupuesto.ts'

const fila = (n: number, extra: Record<string, unknown> = {}) => ({
  n, id: n, oficio: `Oficio N° ${n}`, recibido: '', entidad: `Entidad ${n}`, articulo: `Artículo ${n}.`, texto: '', pliego: '',
  monto: 14_000_000, monto_texto: 'S/ 14 000 000,00', monto_corto: 'S/ 14 M', cui: '', sustento: '', estado: 'recibido', estado_etiqueta: 'Recibido', ...extra,
})

test('el guion se lee de corrido: apertura, un pedido por párrafo y el total', () => {
  const g = guion({ apertura: 'Señor presidente: traigo 2 pedidos.', anio: '2027', total_corto: 'S/ 17 M',
    filas: [fila(1), fila(2, { monto: null, monto_corto: 'sin monto', cui: '2502788', oficio: '' })] })
  const partes = g.split('\n\n')
  assert.equal(partes[0], 'Señor presidente: traigo 2 pedidos.')
  assert.equal(partes[1], 'Primero, Entidad 1 pide incluir el artículo “Artículo 1”, por S/ 14 M, con el Oficio N° 1.')
  assert.equal(partes[2], 'Segundo, Entidad 2 pide incluir el artículo “Artículo 2” (CUI 2502788).')
  assert.equal(partes[3], 'En total, S/ 17 M para el Presupuesto 2027. Pido que la comisión los evalúe.')
})

test('con un solo pedido no hay total aparte, y el resumen dice su singular', () => {
  assert.equal(guion({ apertura: 'A.', anio: '2027', total_corto: 'S/ 14 M', filas: [fila(1)] }).split('\n\n').length, 2)
  assert.equal(resumen({ n: 1, entidades: 1 }), '1 artículo · 1 entidad')
  assert.equal(resumen({ n: 3, entidades: 2 }), '3 artículos · 2 entidades')
})
