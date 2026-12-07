/**
 * EL PROYECTO DE LEY QUE TRAE UN RECIBIDO (prompt 25, 2026-11-03): la lógica pura del panel «Proyecto de ley».
 *
 * Edison: «nos llegan varias proposiciones de proyectos de ley al correo, al STD o por WhatsApp; identificar los datos y
 * compartir a Telegram, y que la mesa de partes ya tenga esa capacidad». El prompt se copia con la ficha del recibido
 * debajo (`contextoDelRecibido`), la IA devuelve el bloque `proyecto-ley-recibido` y el mensaje del grupo; si el mensaje
 * no vino, se escribe aquí con los mismos rótulos (`mensajeDe`; el del chat y Telegram lo escribe Qillqa,
 * `redaccion_chat.proyecto_recibido`). Sin React: lo prueba `web/pruebas/proyectoLey.test.ts`.
 */
import type { Entrada, FichaProyectoLey } from './modelo'

export const PEDIDOS: Record<string, string> = {
  firmar: 'firmarlo', adherirse: 'adherirse', patrocinar: 'patrocinarlo (presentarlo como propio)', opinar: 'opinar',
  apoyar: 'apoyarlo en comisión o Pleno', conocimiento: 'conocimiento',
}
export const ORIGENES: Record<string, string> = {
  diputado: 'Diputado', poder_ejecutivo: 'Poder Ejecutivo', otro_poder: 'Otro poder del Estado', institucion_autonoma: 'Institución autónoma',
  gobierno_regional: 'Gobierno regional', gobierno_local: 'Gobierno local', colegio_profesional: 'Colegio profesional',
  ciudadania: 'Ciudadanía', organizacion: 'Organización o gremio', otro: 'Otro',
}
export const PARTES: [string, string][] = [
  ['exposicion_motivos', 'Exposición de motivos'], ['antecedentes', 'Antecedentes'], ['costo_beneficio', 'Costo-beneficio'],
  ['formula_legal', 'Fórmula legal'], ['beneficiarios', 'Beneficiarios'],
]
const VIAS: Record<string, string> = {
  std: 'STD', correo: 'correo', whatsapp: 'WhatsApp', mesa_partes: 'mesa de partes', mesa_virtual: 'mesa de partes virtual',
  mano: 'en mano', otro: 'otro medio',
}

/** «2026-11-06» → «06/11/2026»; lo que no es fecha, tal cual. */
export function ddmm(fecha?: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(fecha ?? '')
  return m ? `${m[3]}/${m[2]}/${m[1]}` : (fecha ?? '')
}

/** Lo que va debajo del prompt al copiarlo: la ficha del recibido, para que la IA no la pida de nuevo. */
export function contextoDelRecibido(e: Partial<Entrada>): string {
  const filas: [string, string | undefined][] = [
    ['Registro', e.registro], ['Documento', e.documento], ['Remitente', [e.remitente, e.remitente_cargo].filter(Boolean).join(', ')],
    ['Institución', e.remitente_institucion_nombre], ['Fecha del documento', e.fecha_documento], ['Fecha de recepción', e.fecha_recepcion],
    ['Vía', e.via ? VIAS[e.via] ?? e.via : ''], ['Registro STD', e.std_numero], ['Asunto', e.asunto], ['Referencia', e.referencia],
    ['Resumen', e.resumen],
  ]
  const lineas = filas.filter(([, v]) => (v ?? '').trim()).map(([k, v]) => `- ${k}: ${(v ?? '').trim()}`)
  return ['', '---', 'Ficha del recibido en la Mesa de Partes (la propuesta va en el PDF o el texto que adjunto):', ...lineas].join('\n')
}

/** El mensaje del grupo con los rótulos del prompt 25, cuando la IA no lo devolvió. */
export function mensajeDe(f: FichaProyectoLey, stdNumero = ''): string {
  const proponente = [f.proponente, f.proponente_cargo].filter(Boolean).join(', ') + (f.grupo_parlamentario ? ` (${f.grupo_parlamentario})` : '')
  const llego = [ddmm(f.fecha_recepcion), f.via ? `por ${VIAS[f.via] ?? f.via}` : ''].filter(Boolean).join(' ')
  const normas = (f.normas ?? []).filter((n) => n.norma).map((n) => (n.articulos ? `${n.norma} (art. ${n.articulos})` : n.norma))
  const alertas = (f.alertas ?? []).filter(Boolean)
  const bloques = [
    ['⚖️ *PROYECTO DE LEY RECIBIDO*'],
    [`📌 *${f.titulo}*`, proponente.trim() && `👤 Propone: ${proponente.trim()}`, `🔢 N.°: ${f.numero || 'sin presentar'}`,
      llego && `📥 Llegó: ${llego}`, stdNumero && `🔖 Registro STD: N.° ${stdNumero}`,
      f.pedido && `🙋 Pide al despacho: ${PEDIDOS[f.pedido] ?? f.pedido}`],
    (f.propuesta ?? []).length ? ['📝 QUÉ PROPONE:', ...(f.propuesta ?? []).slice(0, 4).map((x) => `- ${x}`)] : [],
    [normas.length ? `📚 Normas: ${normas.join('; ')}` : '', `⚠️ Alertas: ${alertas.length ? alertas.join('; ') : 'ninguna'}`],
    [`⏳ PLAZO: ${f.plazo ? ddmm(f.plazo) : 'sin plazo'}`, f.prioridad ? `🚦 PRIORIDAD: ${f.prioridad.toUpperCase()}` : '', f.resumen ? `💬 ${f.resumen}` : ''],
  ]
  return bloques.map((b) => b.filter(Boolean).join('\n')).filter(Boolean).join('\n\n')
}
