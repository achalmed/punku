// La línea de Telegram de la ficha (2026-12-07, src/componentes/entradas/estadoTelegram.ts).
// Correr desde la copia principal de punku:  npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { frase, razonParaNoQuitar, type EstadoDeCopia, type EstadoEnChat } from '../src/componentes/entradas/estadoTelegram.ts'

const estado = (mensajes: EstadoEnChat['mensajes']): EstadoEnChat => ({ mensajes, programado: null, disponible: true })
const aviso = (id: number, tema = 'Recibidos · Nacional', copia?: EstadoDeCopia) =>
  ({ id, tema, creado_en: '2026-12-07T09:00:00-05:00', resumen: 'NUEVO DOCUMENTO RECIBIDO', ...(copia === undefined ? {} : { copia }) })

test('sin avisos se nota, sin gritar', () => {
  assert.equal(frase(estado([])), 'Sin aviso en el grupo de Telegram.')
})

test('con aviso dice en qué tema y desde cuándo', () => {
  const t = frase(estado([aviso(93)]))
  assert.match(t, /^Aviso en «Recibidos · Nacional» desde el /)
  assert.ok(t.includes('07/12'))
})

test('los avisos anteriores se cuentan en singular y en plural', () => {
  assert.ok(frase(estado([aviso(93), aviso(80)])).endsWith('1 aviso anterior.'))
  assert.ok(frase(estado([aviso(93), aviso(80), aviso(70)])).endsWith('2 avisos anteriores.'))
})

test('lo que no se sabe no se afirma: la copia solo se nombra si el chat la informa', () => {
  // Sin `copia` (un chat que no sabe decirlo) no se dice nada de la copia, solo dónde está el aviso.
  assert.ok(!frase(estado([aviso(93)])).includes('copia'))
  assert.ok(!frase(estado([aviso(93, 'Recibidos · Nacional', null)])).includes('copia'))
  assert.ok(!frase(estado([aviso(93, 'Recibidos · Nacional', 'si')])).includes('copia'))
})

test('la copia quitada y el aviso que nunca salió se dicen en la misma línea', () => {
  assert.match(frase(estado([aviso(93, 'Recibidos · Nacional', 'quitada')])), /sigue en «Recibidos · Nacional», ya sin copia en Telegram\.$/)
  assert.match(frase(estado([aviso(93, 'Recibidos · Nacional', 'nunca')])), /; no salió al grupo\.$/)
})

test('quitar se apaga con el motivo de ESTE aviso antes que con el general', () => {
  const con = (mensajes: EstadoEnChat['mensajes'], puede = true) =>
    ({ ...estado(mensajes), telegram: { puede, motivo: puede ? '' : 'El puente con Telegram está apagado.' } })
  assert.equal(razonParaNoQuitar(con([aviso(93, 'Recibidos · Nacional', 'si')])), '')
  assert.equal(razonParaNoQuitar(con([])), 'Este recibido no tiene avisos en el grupo.')
  assert.match(razonParaNoQuitar(con([aviso(93, 'Recibidos · Nacional', 'quitada')])), /ya no tiene copia/)
  // Con el puente apagado, lo de este aviso explica más que lo general.
  assert.match(razonParaNoQuitar(con([aviso(93, 'Recibidos · Nacional', 'nunca')], false)), /nunca salió al grupo/)
  assert.equal(razonParaNoQuitar(con([aviso(93)], false)), 'El puente con Telegram está apagado.')
})

test('un aviso sin tema no inventa uno', () => {
  assert.match(frase(estado([aviso(93, '')])), /^Aviso en el chat desde el /)
})
