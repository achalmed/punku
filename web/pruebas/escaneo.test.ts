// Pruebas de «Fotografiar páginas» (2026-12-19): las fotos de un documento en papel, un solo PDF. Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { girarDerecha, mover, nombreEscaneo, pdfDeJpegs, tamanoPagina } from '../src/componentes/entradas/escaneo.ts'

// Un JPEG real de 2 × 3 píxeles (Pillow), para que el PDF lleve bytes de imagen de verdad.
const JPEG = Uint8Array.from(atob(
  '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oMCUoKSj/2wBDAQcHBwoIChMKChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCj/wAARCAADAAIDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDgKKKK+eP2E//Z',
), (c) => c.charCodeAt(0))

const latin1 = (b: Uint8Array) => Array.from(b, (c) => String.fromCharCode(c)).join('')

test('la página toma la proporción de la foto con el lado corto de una A4', () => {
  const [w, h] = tamanoPagina(1500, 2000)
  assert.equal(w, 595.28)
  assert.ok(Math.abs(h - 793.71) < 0.01)
  const [w2, h2] = tamanoPagina(2000, 1000)
  assert.equal(h2, 595.28)
  assert.ok(Math.abs(w2 - 1190.56) < 0.01)
  assert.throws(() => tamanoPagina(0, 10))
})

test('un PDF con una página por foto, en el orden dado', () => {
  const pdf = latin1(pdfDeJpegs([{ jpeg: JPEG, ancho: 2, alto: 3 }, { jpeg: JPEG, ancho: 3, alto: 2 }]))
  assert.ok(pdf.startsWith('%PDF-1.4\n'))
  assert.ok(pdf.endsWith('%%EOF\n'))
  assert.match(pdf, /\/Type \/Pages \/Kids \[4 0 R 7 0 R\] \/Count 2/)
  assert.equal(pdf.match(/\/Type \/Page /g)?.length, 2)
  assert.equal(pdf.match(/\/Filter \/DCTDecode/g)?.length, 2)
  // El JPEG va tal cual, sin recomprimir.
  assert.ok(pdf.includes(latin1(JPEG)))
  // La segunda foto es apaisada: su página también.
  assert.match(pdf, /7 0 obj\n<< \/Type \/Page \/Parent 2 0 R \/MediaBox \[0 0 892\.92 595\.28\]/)
})

test('cada entrada de la tabla de referencias apunta a su objeto', () => {
  const pdf = latin1(pdfDeJpegs([{ jpeg: JPEG, ancho: 2, alto: 3 }, { jpeg: JPEG, ancho: 2, alto: 3 }, { jpeg: JPEG, ancho: 2, alto: 3 }]))
  const inicio = Number(pdf.match(/startxref\n(\d+)\n%%EOF\n$/)![1])
  assert.ok(pdf.slice(inicio).startsWith('xref\n0 13\n'))
  const filas = pdf.slice(inicio).split('\n').slice(3, 15)
  filas.forEach((fila, i) => {
    assert.equal(fila.length + 1, 20, 'cada entrada mide 20 bytes')
    const en = Number(fila.slice(0, 10))
    assert.ok(pdf.slice(en).startsWith(`${i + 1} 0 obj\n`), `el objeto ${i + 1}`)
  })
  // El largo declarado de cada imagen es el del JPEG.
  assert.equal(pdf.match(new RegExp(`/Length ${JPEG.length} >>`, 'g'))?.length, 3)
})

test('sin páginas o con una vacía no hay PDF', () => {
  assert.throws(() => pdfDeJpegs([]), /No hay páginas/)
  assert.throws(() => pdfDeJpegs([{ jpeg: new Uint8Array(), ancho: 2, alto: 3 }]), /página 1 está vacía/)
})

test('girar, mover y el nombre del escaneo', () => {
  assert.equal(girarDerecha(0), 90)
  assert.equal(girarDerecha(270), 0)
  assert.deepEqual(mover(['a', 'b', 'c'], 0, 1), ['b', 'a', 'c'])
  assert.deepEqual(mover(['a', 'b', 'c'], 2, -1), ['a', 'c', 'b'])
  assert.deepEqual(mover(['a', 'b', 'c'], 0, -1), ['a', 'b', 'c'])
  assert.equal(nombreEscaneo(new Date(2026, 11, 19, 9, 5)), 'Escaneo-2026-12-19-0905.pdf')
})
