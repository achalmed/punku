// Pruebas de la norma que ya está en la biblioteca Calibre (2026-11-18). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { calibrePorOmision, libroOfrecido, lineaBiblioteca } from '../src/componentes/entradas/biblioteca.ts'

const ley = { calibre_id: 10, titulo: 'Ley N.° 32568', identico: true, por: 'huella', enlazable: true, motivo: '' }

test('el mismo archivo se enlaza solo; la misma norma con otro archivo, no', () => {
  assert.equal(calibrePorOmision({ biblioteca: [ley] }), 10)
  assert.equal(calibrePorOmision({ biblioteca: [{ ...ley, identico: false, por: 'identificador' }] }), null)
  assert.equal(calibrePorOmision({ biblioteca: [{ ...ley, enlazable: false, motivo: 'otro disco' }] }), null)
  assert.equal(calibrePorOmision({}), null)
})

test('se ofrece el primero que se puede enlazar', () => {
  const otroDisco = { ...ley, calibre_id: 3, enlazable: false, motivo: 'otro disco' }
  assert.equal(libroOfrecido({ biblioteca: [otroDisco, { ...ley, identico: false }] })?.calibre_id, 10)
  assert.equal(libroOfrecido({ biblioteca: [otroDisco] })?.calibre_id, 3)
  assert.equal(libroOfrecido({ biblioteca: [] }), null)
})

test('la línea dice qué hay y qué pasa con el archivo', () => {
  assert.equal(lineaBiblioteca(ley, 10), 'Ya está en la biblioteca: Ley N.° 32568 (Calibre #10). Se enlaza: el mismo archivo, sin otra copia.')
  assert.equal(lineaBiblioteca(ley, null), 'Ya está en la biblioteca: Ley N.° 32568 (Calibre #10). Se guarda una copia aparte.')
  const otra = { ...ley, identico: false }
  assert.equal(lineaBiblioteca(otra, null), 'La biblioteca tiene esta norma con otro archivo: Ley N.° 32568 (Calibre #10). Se guarda la copia recibida.')
  assert.equal(lineaBiblioteca(otra, 10), 'La biblioteca tiene esta norma: Ley N.° 32568 (Calibre #10). Se guarda la versión de la biblioteca, sin otra copia.')
  assert.match(lineaBiblioteca({ ...ley, enlazable: false, motivo: 'La biblioteca y los recibidos están en discos distintos.' }, null), /No se enlaza: La biblioteca y los recibidos están en discos distintos\.$/)
})
