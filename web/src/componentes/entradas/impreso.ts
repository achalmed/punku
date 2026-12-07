/**
 * ¿Preguntar «¿Este documento se recibió impreso?» al subirlo? (2026-11-11, el contrato de los temas de lo recibido: solo
 * lo que una persona confirma va a «Recibidos · En físico»; la vía o el escaneo no lo deciden). Se pregunta cuando el
 * archivo parece un escaneo (la ficha automática lo dice: sin texto propio, nombre de escáner, foto), cuando el resultado
 * del prompt da la pista de papel o cuando la vía es a mano o por mesa de partes. Sin elegir, es «No». Puro: lo prueba
 * `web/pruebas/impreso.test.ts`.
 */
export interface DatosImpreso {
  parece_escaneo?: boolean
  via?: string
  preguntar_impreso?: string
}

/** El motivo para preguntar, o '' si no hace falta. */
export function porQuePreguntarImpreso(d: DatosImpreso): string {
  if (d.preguntar_impreso) return d.preguntar_impreso
  if (d.via === 'mano' || d.via === 'mesa_partes') return 'llegó por mesa de partes o a mano'
  if (d.parece_escaneo) return 'parece un escaneo'
  return ''
}

/** Lo que viaja al registrar: `recibido_impreso` solo si se preguntó (sin elegir, `false`); nada si no se preguntó. */
export function campoImpreso(preguntado: boolean, elegido: boolean | undefined): { recibido_impreso?: boolean } {
  return preguntado ? { recibido_impreso: elegido === true } : {}
}
