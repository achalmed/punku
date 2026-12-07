/**
 * EL REGISTRO REVISADO ANTES DE REGISTRAR (2026-11-14, Edison; Qillqa docs/plataforma/propuesta-registro-recibidos.md): lo puro
 * de la ventana de registro (canal y destino por confirmar, el aviso ajustado, el archivo de Descargas) y de la lista
 * («Quitar filtros» solo con un filtro puesto). Lo prueba `web/pruebas/registro.test.ts`.
 */

/** La selección de la lista sin lo que es igual a la vista con que se abre: eso no es un filtro que la persona puso. */
export function sinLaInicial<T extends Record<string, unknown>>(s: T, inicial: Record<string, unknown>): T {
  const salida: Record<string, unknown> = { ...s }
  for (const [k, v] of Object.entries(inicial)) {
    if (JSON.stringify(salida[k]) === JSON.stringify(v)) delete salida[k]
  }
  return salida as T
}

/** Lo que se ajusta del aviso en la ventana; va a `ficha_extra` del recibido y el aviso sale así. */
export interface AjusteAviso {
  naturaleza?: string
  respuesta_tipo?: string
  aviso_prioridad?: string
  aviso_accion?: string
  aviso_texto?: string
  tema_chat?: string
}

const CLAVES_AVISO: (keyof AjusteAviso)[] = ['naturaleza', 'respuesta_tipo', 'aviso_prioridad', 'aviso_accion', 'aviso_texto', 'tema_chat']

/** `ficha_extra` con lo ajustado del aviso: lo que la persona dejó en blanco vuelve a la regla (se quita). */
export function extraConAviso(extra: Record<string, unknown> | null | undefined, ajuste: AjusteAviso | undefined): Record<string, unknown> {
  const salida: Record<string, unknown> = { ...(extra ?? {}) }
  for (const k of CLAVES_AVISO) {
    if (!ajuste || !(k in ajuste)) continue
    const v = (ajuste[k] ?? '').trim()
    if (v) salida[k] = k === 'aviso_texto' ? (ajuste[k] ?? '') : v
    else delete salida[k]
  }
  return salida
}

/** ¿Falta confirmar el canal y el destino? Solo si el prompt propuso algo y la persona no lo confirmó ni lo cambió. */
export function ingresoPorConfirmar(propuesto: { confirmar?: boolean } | null | undefined, confirmado: boolean | undefined): boolean {
  return Boolean(propuesto?.confirmar) && !confirmado
}

export interface ResultadoDescarga {
  nombre: string
  resultado: 'papelera' | 'no_esta' | 'error'
}

/** Lo que pasó con el archivo de Descargas, en una frase; '' si no se intentó. */
export function lineaDescargas(lista: ResultadoDescarga[] | null | undefined): string {
  if (!lista?.length) return ''
  const enPapelera = lista.filter((x) => x.resultado === 'papelera').map((x) => `«${x.nombre}»`)
  const faltan = lista.filter((x) => x.resultado === 'no_esta').length
  const fallos = lista.filter((x) => x.resultado === 'error').length
  const partes: string[] = []
  if (enPapelera.length) partes.push(`Se mandó a la papelera ${enPapelera.join(', ')} de Descargas`)
  if (faltan) partes.push(faltan === lista.length
    ? 'No estaba en las Descargas de la computadora de Qillqa: si lo descargó en otra, bórrelo usted'
    : `${faltan} no estaba${faltan === 1 ? '' : 'n'} en las Descargas de la computadora de Qillqa`)
  if (fallos) partes.push(`${fallos} no se pudo${fallos === 1 ? '' : 'ieron'} mandar a la papelera`)
  return `${partes.join('; ')}.`
}

/** El texto del aviso con las *negritas* de WhatsApp y Telegram, en trozos para pintarlo (`negrita` o no). */
export function trozosDeAviso(texto: string): { t: string; negrita: boolean }[] {
  const salida: { t: string; negrita: boolean }[] = []
  const re = /\*([^*\n]+)\*/g
  let desde = 0
  for (let m = re.exec(texto); m; m = re.exec(texto)) {
    if (m.index > desde) salida.push({ t: texto.slice(desde, m.index), negrita: false })
    salida.push({ t: m[1], negrita: true })
    desde = m.index + m[0].length
  }
  if (desde < texto.length) salida.push({ t: texto.slice(desde), negrita: false })
  return salida
}
