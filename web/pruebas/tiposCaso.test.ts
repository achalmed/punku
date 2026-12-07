// Pruebas del selector de tipo de caso (2026-11-14). Desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { GRUPO_VACIOS, opcionesDeTipo, rotuloDeTipo } from '../src/componentes/casos/tiposCaso.ts'

const CASOS = {
  proyecto_inversion: { etiqueta: 'Proyecto de inversión', clave: 'cui' },
  proyecto_ley: { etiqueta: 'Proyecto de ley', clave: 'pl' },
  demanda_laboral: { etiqueta: 'Demanda laboral o gremial' },
  emergencia: { etiqueta: 'Emergencia o desastre' },
  general: { etiqueta: 'Caso' },
}
const IDENTS = { cui: 'CUI (inversión pública)', pl: 'Proyecto de ley' }

test('primero todas, luego los que tienen fichas de más a menos y al final los vacíos en su grupo', () => {
  const o = opcionesDeTipo(CASOS, { demanda_laboral: 4, proyecto_inversion: 65, emergencia: 4 }, IDENTS)
  assert.deepEqual(o.map((x) => x.clave), ['', 'proyecto_inversion', 'demanda_laboral', 'emergencia', 'proyecto_ley'])
  assert.equal(o[0].cuenta, 73)
  assert.equal(o[1].descripcion, 'Se busca por su CUI')
  assert.equal(o.at(-1)?.grupo, GRUPO_VACIOS)
  assert.ok(o.slice(0, 4).every((x) => !x.grupo))
})

test('el caso general solo aparece si tiene fichas o si es el elegido', () => {
  assert.ok(!opcionesDeTipo(CASOS, {}).some((x) => x.clave === 'general'))
  assert.ok(opcionesDeTipo(CASOS, { general: 1 }).some((x) => x.clave === 'general' && !x.grupo))
  assert.ok(opcionesDeTipo(CASOS, {}, {}, 'general').some((x) => x.clave === 'general'))
})

test('el botón dice el tipo elegido y su cuenta', () => {
  const o = opcionesDeTipo(CASOS, { proyecto_ley: 2 })
  assert.deepEqual(rotuloDeTipo(o, 'proyecto_ley'), { titulo: 'Proyecto de ley', cuenta: 2 })
  assert.deepEqual(rotuloDeTipo(o, ''), { titulo: 'Todas las fichas', cuenta: 2 })
  assert.deepEqual(rotuloDeTipo(o, 'no_existe'), { titulo: 'Todas las fichas', cuenta: 2 })
})
