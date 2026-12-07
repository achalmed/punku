/**
 * LAS AGENDAS DE PEDIDOS, lo puro de la web (2026-11-18; `punku/agendas.py`, `GET /api/entradas/agendas/…`). Los tipos de
 * lo que devuelve la API, las líneas de resumen y las tablas que se descargan en Excel; probado en pruebas/agendas.test.ts.
 */

export interface TipoPedido { clave: string; nombre: string; senales: string[] }
export interface Agenda {
  id: number; nombre: string; descripcion: string; etiqueta: string; etiqueta_id: number | null; anio: string; desde: string; hasta: string
  palabras: string[]; tipos: TipoPedido[]; tipos_documentales: string[]; activa: boolean
  incluidos?: number; posibles?: number; excluidos?: number; pronunciamientos?: number; cargas?: number
}
export interface DetalleAgenda extends Agenda {
  tipos_con_otros: TipoPedido[]; posturas: Record<string, string>; tipos_autoridad: Record<string, string>
  estados: Record<string, string>; estados_contraste: Record<string, string>
}
export interface Pedido {
  id: number; entrada_id: number; registro: string; fecha: string; documento: string; remitente: string; cargo: string; institucion: string
  clase_remitente: string; departamento: string; asunto: string; resumen: string; enlace: string; estado: 'incluido' | 'posible' | 'excluido'
  estado_etiqueta: string; tipos: string[]; tipos_nombres: string[]; confianza: string; motivo: string; origen: string; nota: string
}
export interface Pronunciamiento {
  id: number; carga_id: number | null; autoridad: string; cargo: string; entidad: string; tipo_autoridad: string; tipo_autoridad_etiqueta: string
  fecha: string; minuto: string; texto: string; tipos: string[]; tipos_nombres: string[]; postura: string; postura_etiqueta: string
  evidencia: string; montos: number[]; origen: string; carga: string; evento: string; referencia: string
}
/** Un pronunciamiento leído y aún no guardado (lo que devuelve `POST …/leer`). */
export interface Leido {
  orden: number; autoridad: string; cargo: string; entidad: string; tipo_autoridad: string; minuto: string; texto: string; tipos: string[]
  motivo: string; postura: string; evidencia: string; montos: number[]
}
export interface Carga {
  id: number; titulo: string; clase: string; autoridad: string; cargo: string; entidad: string; fecha: string; evento: string
  fuente: Record<string, string>; referencia: string; caracteres: number; pronunciamientos: number
}
export interface Cita { pronunciamiento: number; autoridad: string; cargo: string; postura: string; texto: string; claves: string[]; fecha: string; minuto: string }
export interface PedidoContraste extends Pedido {
  contraste: string; contraste_etiqueta: string; directos: number[]; por_tema: number[]; cita: Cita | null
  /** Lo que se dijo de su tema sin nombrar su pedido: la mejor postura y quién la dijo. */
  tema_postura: string; tema_autoridad: string
}

/** Lo que se dijo de un pedido, en una línea: la cita de quien lo nombró o, si solo se habló de su tema, en qué sentido. */
export function dichoDe(p: Pick<PedidoContraste, 'cita' | 'tema_postura' | 'tema_autoridad'>, largo = 160): string {
  if (p.cita) return `${p.cita.autoridad}: «${p.cita.texto.slice(0, largo)}${p.cita.texto.length > largo ? '…' : ''}»`
  if (p.tema_postura) return `Sobre su tema en general, ${p.tema_autoridad || 'una autoridad'}: ${(POSTURAS[p.tema_postura] ?? p.tema_postura).toLowerCase()}`
  return ''
}
export interface TipoContraste {
  clave: string; nombre: string; pedidos: number; pronunciamientos: number; atendidos: number; lectura: string
  posturas: Record<string, number>; estados: Record<string, number>
}
export interface FilaMatriz { autoridad: string; cargo: string; tipo_autoridad: string; n: number; tipos: Record<string, Record<string, number>>; dominante: Record<string, string> }
export interface Contraste {
  pedidos: PedidoContraste[]; por_tipo: TipoContraste[]; por_estado: { estado: string; etiqueta: string; n: number }[]
  matriz: FilaMatriz[]; n_pedidos: number; n_pronunciamientos: number; atendidos: number; tipos: TipoPedido[]; por_clase: { clase: string; n: number }[]
}

const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`

/** «38 pedidos · 10 por revisar · 4 pronunciamientos»: la línea de una agenda en la lista. */
export function resumenAgenda(a: Pick<Agenda, 'incluidos' | 'posibles' | 'pronunciamientos'>): string {
  const partes = [plural(a.incluidos ?? 0, 'pedido', 'pedidos')]
  if (a.posibles) partes.push(`${a.posibles} por revisar`)
  partes.push(plural(a.pronunciamientos ?? 0, 'pronunciamiento', 'pronunciamientos'))
  return partes.join(' · ')
}

/** «REC-2026-00087 · Sindicato del RENIEC · Sindicato o federación · 10 nov.»: lo que va bajo el asunto de un pedido. */
export function lineaPedido(p: Pick<Pedido, 'registro' | 'institucion' | 'remitente' | 'clase_remitente' | 'fecha'>): string {
  const quien = p.institucion || p.remitente
  return [p.registro, quien, p.clase_remitente !== quien ? p.clase_remitente : '', fechaCorta(p.fecha)].filter(Boolean).join(' · ')
}

const MESES = ['ene.', 'feb.', 'mar.', 'abr.', 'may.', 'jun.', 'jul.', 'ago.', 'set.', 'oct.', 'nov.', 'dic.']
export function fechaCorta(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '')
  return m ? `${Number(m[3])} ${MESES[Number(m[2]) - 1]}` : ''
}

/** Las palabras de una agenda en un campo de texto: una por línea (y de vuelta, sin vacías ni repetidas). */
export const aLineas = (v: string[]): string => v.join('\n')
export function deLineas(t: string): string[] {
  const vistas = new Set<string>()
  return t.split(/[\n;]/).map((x) => x.replace(/\s+/g, ' ').trim()).filter((x) => x && !vistas.has(x.toLowerCase()) && vistas.add(x.toLowerCase()))
}

/** Los pedidos agrupados por su tipo principal, en el orden de la agenda (el de la pantalla). */
export function porTipo<T extends { tipos: string[] }>(filas: T[], tipos: TipoPedido[]): { tipo: TipoPedido; filas: T[] }[] {
  return tipos.map((t) => ({ tipo: t, filas: filas.filter((f) => (f.tipos[0] ?? 'otros') === t.clave) })).filter((g) => g.filas.length)
}

/** La tabla del contraste por pedido, para Excel: quién pide, qué pide, y qué dijo la autoridad que lo nombró. */
export function tablaContraste(c: Contraste, nombres: Record<string, string>): { cabecera: string[]; filas: string[][] } {
  const cabecera = ['Registro', 'Recibido', 'Quién pide', 'Clase de remitente', 'Asunto', 'Tipos de pedido', 'Lo que dijeron las autoridades',
    'Autoridad', 'Postura', 'Lo que dijo']
  const filas = c.pedidos.map((p) => [p.registro, p.fecha, p.institucion || p.remitente, p.clase_remitente, p.asunto,
    p.tipos.map((t) => nombres[t] ?? t).join('; '), p.contraste_etiqueta ?? '', p.cita?.autoridad ?? '', p.cita ? (POSTURAS[p.cita.postura] ?? p.cita.postura) : '',
    p.cita?.texto ?? ''])
  return { cabecera, filas }
}

/** La matriz autoridad × tipo, para Excel: en cada celda, la postura que más dijo esa autoridad de ese tipo. */
export function tablaMatriz(c: Contraste): { cabecera: string[]; filas: string[][] } {
  const tipos = c.tipos.filter((t) => c.matriz.some((m) => m.dominante[t.clave]))
  return {
    cabecera: ['Autoridad', 'Cargo', 'Pronunciamientos', ...tipos.map((t) => t.nombre)],
    filas: c.matriz.map((m) => [m.autoridad, m.cargo, String(m.n), ...tipos.map((t) => (m.dominante[t.clave] ? POSTURAS[m.dominante[t.clave]] ?? '' : ''))]),
  }
}

export const POSTURAS: Record<string, string> = {
  compromete: 'Se compromete o lo incluye', condiciona: 'Lo condiciona o lo evalúa', descarta: 'Lo descarta', menciona: 'Solo lo menciona',
}
/** El color de cada postura y de cada estado del contraste (texto tenue, nunca una pastilla). */
export const TONO: Record<string, 'exito' | 'aviso' | 'error' | 'neutro'> = {
  compromete: 'exito', condiciona: 'aviso', descarta: 'error', menciona: 'neutro',
  considerado: 'exito', condicionado: 'aviso', descartado: 'error', mencionado: 'neutro', solo_tema: 'neutro', sin_pronunciamiento: 'neutro',
}

export const CLASES_CARGA: { v: string; t: string }[] = [
  { v: 'transcripcion', t: 'Transcripción' }, { v: 'acta', t: 'Acta' }, { v: 'documento', t: 'Documento' }, { v: 'nota', t: 'Nota' },
]
