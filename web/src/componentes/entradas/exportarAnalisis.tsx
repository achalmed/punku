/**
 * Copiar un análisis o una de sus partes (2026-11-07; Edison: «no quiero que sea necesario copiar toda la respuesta
 * cuando solamente necesitamos una tabla o una sección»). Todo se copia como Markdown (pega bien en notas, chats y
 * documentos) y, cuando hay tabla, también como HTML y TSV: Excel, Calc y Word la reciben con sus columnas.
 */
import type { Valores } from './AnalisisRecibido'

const celda = (v: unknown) => String(v ?? '').replace(/\|/g, '\\|').replace(/\r?\n/g, ' ')

/** Una tabla en Markdown. */
export function tablaMarkdown(cabecera: string[], filas: (string | number | null | undefined)[][]): string {
  if (!cabecera.length) return ''
  const l = [`| ${cabecera.map(celda).join(' | ')} |`, `| ${cabecera.map(() => '---').join(' | ')} |`]
  for (const f of filas) l.push(`| ${cabecera.map((_, i) => celda(f[i])).join(' | ')} |`)
  return l.join('\n') + '\n'
}

/** Una tabla en HTML (lo que Excel, Calc y Word pegan con columnas) y en TSV (lo que pega un editor de texto). */
export function tablaHtmlYTsv(cabecera: string[], filas: (string | number | null | undefined)[][]): { html: string; tsv: string } {
  const esc = (v: unknown) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  const html = `<table><thead><tr>${cabecera.map((c) => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${filas
    .map((f) => `<tr>${cabecera.map((_, i) => `<td>${esc(f[i])}</td>`).join('')}</tr>`).join('')}</tbody></table>`
  const tsv = [cabecera, ...filas].map((f) => f.map((v) => String(v ?? '').replace(/\t/g, ' ').replace(/\r?\n/g, ' ')).join('\t')).join('\n')
  return { html, tsv }
}

/** Copia un texto; con `tabla`, copia también la tabla en HTML y TSV para que las hojas de cálculo la reciban entera. */
export async function copiarComo(markdown: string, tabla?: { cabecera: string[]; tabla: (string | number | null | undefined)[][] }): Promise<void> {
  if (tabla && typeof ClipboardItem !== 'undefined' && navigator.clipboard?.write) {
    const { html, tsv } = tablaHtmlYTsv(tabla.cabecera, tabla.tabla)
    try {
      await navigator.clipboard.write([new ClipboardItem({ 'text/html': new Blob([html], { type: 'text/html' }), 'text/plain': new Blob([tsv], { type: 'text/plain' }) })])
      return
    } catch {
      // sin permiso para HTML: cae al texto
    }
  }
  await navigator.clipboard.writeText(markdown)
}

/** El análisis entero en Markdown: cada sección con su título, la tabla de lo extraído con su fuente. */
export function textoAnalisis(v: Valores, titulo: string): string {
  const l: string[] = [`# ${titulo}`.trim(), '']
  if (v.naturaleza) l.push(`Naturaleza: ${v.naturaleza}.`, '')
  if (v.resumen) l.push(v.resumen, '')
  const lista = (t: string, items?: string[]) => { if (items?.length) l.push(`## ${t}`, '', ...items.map((x) => `- ${x}`), '') }
  lista('Lo nuevo que aporta', v.nuevo)
  if (v.actualizar?.length) l.push('## Propuesto para la ficha', '', tablaMarkdown(['Campo', 'Valor', 'Certeza', 'Fuente'], v.actualizar.map((a) => [a.campo, a.valor, a.certeza ?? '', a.fuente ?? ''])))
  if (v.acciones?.length) l.push('## Acciones y compromisos', '', tablaMarkdown(['Tipo', 'Descripción', 'Quién', 'Plazo', 'Fuente'], v.acciones.map((a) => [a.tipo, a.descripcion, a.quien ?? '', a.plazo ?? '', a.fuente ?? ''])))
  lista('Por verificar', v.por_verificar)
  lista('Conclusiones de la IA', v.conclusiones)
  lista('Ya estaba registrado', v.ya_registrado)
  if (v.extraido?.length) l.push('## Datos extraídos', '', tablaMarkdown(['Dato', 'Valor', 'Página', 'Cita'], v.extraido.map((x) => [x.dato, x.valor ?? 'no consta', x.pagina ?? '', x.cita ?? ''])))
  if (v.texto_para_ficha) l.push('## Texto para la ficha', '', v.texto_para_ficha, '')
  if (v.oficio_propuesto?.asunto) l.push('## Oficio propuesto', '', `Asunto: ${v.oficio_propuesto.asunto}`, ...(v.oficio_propuesto.parrafos ?? []).map((p) => `\n${p}`), '')
  lista('Observaciones', v.observaciones)
  return l.join('\n')
}
