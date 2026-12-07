/** El caso completo de un recibido (2026-11-14; `GET /api/entradas/{id}/hilo`, punku/api_hilo.py): los tipos y lo puro. */

export interface ContactoBeneficiario {
  via: 'whatsapp' | 'correo' | 'mesa_partes'
  valor: string
  etiqueta: string
}

export interface Beneficiario {
  nombre: string
  cargo: string
  persona_id: number | null
  institucion_id: number | null
  institucion: string
  contactos: ContactoBeneficiario[]
  /** El pedido llegó por nuestra mesa virtual: su trámite, donde la respuesta puede quedar para descargar (C4). */
  tramite?: { expediente: string; estado: string } | null
}

export interface Compromiso { id: number; tipo: string; descripcion: string; plazo: string; estado: string; caso_id: number }

export interface RespuestaDelCaso {
  id: number
  asunto: string
  remitente: string
  fecha_recepcion: string
  estado: string
  documento?: string
  resumen?: string
  compromisos?: Compromiso[]
  estudiada?: boolean
  compartida?: number
}

export interface DestinatarioDelOficio { linea: string; nombre: string; respuestas: RespuestaDelCaso[] }

export interface OficioDelCaso {
  id: number
  numero: string
  asunto: string
  estado: string
  rol?: string
  destinatarios: DestinatarioDelOficio[]
  copias: DestinatarioDelOficio[]
  sin_asignar: RespuestaDelCaso[]
  respondieron: number
  faltan: number
}

export interface Compartido { id: number; entrada_id: number; via: string; via_texto: string; destinatario: string; contacto: string; por: string; en: string | null }

export interface CasoCompleto {
  entrada_id: number
  /** null: la respuesta llegó a un oficio que no está ligado a ningún recibido (no se sabe quién lo pidió). */
  pedido: { id: number; asunto: string; remitente: string; fecha_recepcion: string; estado: string; documento: string; resumen: string; es_este: boolean } | null
  oficios: OficioDelCaso[]
  cuentas: { respondieron: number; faltan: number; respuestas: number }
  casos: { id: number; titulo: string; estado: string; tipo: string }[]
  semanas: number[]
  beneficiario: Beneficiario
  compartidos: Compartido[]
}

/** Los dígitos para wa.me (la regla de punku/compartir.py::numero_whatsapp): 9 dígitos que empiezan en 9 → con 51. */
export function numeroWhatsapp(texto: string): string {
  const t = (texto ?? '').trim()
  const d = t.replace(/\D/g, '')
  if (d.length === 9 && d.startsWith('9')) return `51${d}`
  if (d.length === 11 && d.startsWith('519')) return d
  if (t.startsWith('+') && d.length >= 8 && d.length <= 15) return d
  return ''
}

const ROL: Record<string, string> = {
  respuesta: 'nuestra respuesta', traslado: 'traslado a la entidad competente', consulta: 'consulta a otra entidad',
}
export const textoRol = (rol?: string): string => ROL[rol ?? ''] ?? (rol ? rol.replace(/_/g, ' ') : '')

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
/** «2026-11-21» → «21 nov». */
export function fechaCorta(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '')
  return m ? `${Number(m[3])} ${MESES[Number(m[2]) - 1]}` : ''
}

/** Todas las respuestas del caso, una vez cada una, con a quién se le pidió. */
export function respuestasDe(oficios: OficioDelCaso[]): { r: RespuestaDelCaso; oficio: OficioDelCaso; a: string }[] {
  const vistas = new Set<number>()
  const salida: { r: RespuestaDelCaso; oficio: OficioDelCaso; a: string }[] = []
  for (const o of oficios) {
    for (const d of [...o.destinatarios, ...o.copias]) {
      for (const r of d.respuestas) if (!vistas.has(r.id)) { vistas.add(r.id); salida.push({ r, oficio: o, a: d.nombre }) }
    }
    for (const r of o.sin_asignar) if (!vistas.has(r.id)) { vistas.add(r.id); salida.push({ r, oficio: o, a: '' }) }
  }
  return salida
}
