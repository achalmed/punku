// El texto de cada etiqueta se lee sobre su pastel (WCAG 1.4.3, ≥ 4,5:1) en las dos paletas, y los colores que ya
// llegaban no cambian (2026-11-13; qillqa/docs/plataforma/rediseno-macos.md §Todas las disciplinas). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { COLORES_ETIQUETA, contraste, tonos } from '../src/componentes/entradas/etiquetas.ts'

type Rgb = [number, number, number]
const hex = (h: string): Rgb => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)) as Rgb
/** Resuelve «color-mix(in srgb, #abc123 80%, #000000)» como lo hace el navegador. */
function mezcla(css: string): Rgb {
  const m = /color-mix\(in srgb, (#\w{6}) (\d+)%, (#\w{6})\)/.exec(css)
  assert.ok(m, css)
  const [a, p, b] = [hex(m[1]), Number(m[2]) / 100, hex(m[3])]
  return a.map((v, i) => v * p + b[i] * (1 - p)) as Rgb
}

test('WCAG 1.4.3: el texto de cada etiqueta da ≥ 4,5:1 sobre su pastel, en clara y en oscura', () => {
  for (const color of [...COLORES_ETIQUETA, '#B06000', '#F2C200']) {
    for (const oscuro of [false, true]) {
      const t = tonos(color, oscuro)
      for (const fondo of [t.fondo, t.fondoAuto]) {
        const c = contraste(mezcla(t.texto), mezcla(fondo))
        assert.ok(c >= 4.5, `${color} ${oscuro ? 'oscura' : 'clara'}: ${c.toFixed(2)}:1`)
      }
    }
  }
})

test('los colores que ya llegaban conservan su mezcla; el naranja se oscurece', () => {
  assert.match(tonos('#C5221F', false).texto, / 80%, #000000/)
  assert.match(tonos('#C5221F', true).texto, / 52%, #ffffff/)
  assert.doesNotMatch(tonos('#E37400', false).texto, / 80%,/)
  assert.match(tonos('rgb(1,2,3)', false).texto, / 80%,/)   // lo que no es hex se deja como estaba
})
