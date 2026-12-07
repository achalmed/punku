/**
 * LOS FILTROS DE LA LISTA DE CASOS con el panel común de Tiqsi (2026-11-10; fase 3 del plan de los filtros que aprobó
 * Edison). Puro: cada ficha como un registro del motor de facetas y las facetas que tocan según el tipo de caso elegido.
 *  - La ficha: su estado (por defecto, las abiertas y en seguimiento), si tiene acciones pendientes, si tiene documentos y
 *    cuándo se actualizó.
 *  - Los proyectos de inversión: el catálogo del CUI (`FACETAS_CUI`, que se pasa), con la jerarquía y los nombres de la
 *    ficha del SSI del MEF: los mismos del panel de la izquierda del Generador de consolidados (2026-11-12).
 *  - Los demás tipos: los datos propios de su tipo que tienen pocas opciones (la comisión, si se respondió…).
 *  - El lugar en cascada: departamento → provincia → distrito.
 * El semáforo del equipo no es un filtro: los filtros usan los términos del MEF (Edison: «tal como es del MEF»).
 * Pruebas: web/pruebas/facetasCasos.test.ts.
 */
import type { Faceta, Registro, Seleccion } from '@qillqa/tiqsi'

/** Lo que trae cada ficha de `GET /api/entradas/casos` y usan los filtros. */
export interface FichaParaFiltrar {
  id: number
  tipo: string
  clave?: string
  estado: string
  departamento?: string
  provincia?: string
  distrito?: string
  n_documentos?: number
  n_pendientes?: number
  actualizado_en?: string | null
  datos?: Record<string, unknown>
}

export const ESTADO_FICHA: Record<string, string> = { abierto: 'Abierto', en_seguimiento: 'En seguimiento', cerrado: 'Cerrado' }
/** Al abrir la lista, las fichas abiertas y en seguimiento (como antes «Abiertos»); se quita con su «x». */
export const SELECCION_INICIAL: Seleccion = { estado_ficha: { valores: ['Abierto', 'En seguimiento'] } }

// Del catálogo del CUI, lo que arma `registroDeFicha` con otra clave; el CUI y el lugar ya están en las generales.
const DEL_MEF = new Set(['estado', 'situacion', 'fase', 'expediente', 'paralizada', 'pim', 'devengado', 'avance_financiero'])
// Los demás filtros del catálogo del CUI llevan la misma clave de la ficha (`datos.<clave>`): se copian tal cual.
const ES_DE_LA_FICHA = (clave: string, facetasCui: Faceta[]) => facetasCui.some((f) => f.clave === clave) && !['cui', 'bloque', 'departamento', 'provincia', 'distrito'].includes(clave)
const ETIQUETA_CLAVE: Record<string, string> = { proyecto_inversion: 'CUI', proyecto_ley: 'Proyecto de ley', pedido_informacion: 'Pedido' }
// Los datos de la ficha que traen varios valores separados por «; » (punku/consolidados.py `_LISTAS`).
const LISTAS = ['contratistas', 'objeto_contratacion', 'especificas_gasto', 'unidad_ejecutora_presupuestal', 'fuente_financiamiento', 'brecha_indicador', 'brecha_etapa']
const primero = (...v: unknown[]) => v.find((x) => x !== undefined && x !== null && String(x).trim() !== '') ?? ''

/** Una ficha como registro de las facetas: sus datos generales, los del MEF si es un proyecto de inversión y los propios de
 *  su tipo con el prefijo `d_` (para los filtros automáticos de los demás tipos). */
export function registroDeFicha(c: FichaParaFiltrar): Registro {
  const d = c.datos ?? {}
  const r: Registro = {
    id: c.id, clave: c.clave ?? '', estado_ficha: ESTADO_FICHA[c.estado] ?? c.estado,
    pendientes: c.n_pendientes ? 'Con acciones pendientes' : 'Sin acciones pendientes',
    documentos: c.n_documentos ? 'Con documentos' : 'Sin documentos',
    actualizada: (c.actualizado_en ?? '').slice(0, 10),
    departamento: c.departamento ?? '', provincia: c.provincia ?? '', distrito: c.distrito ?? '',
  }
  if (c.tipo === 'proyecto_inversion') {
    Object.assign(r, {
      estado: primero(d.estado_inversion), situacion: primero(d.situacion_viabilidad), fase: primero(d.fase_ciclo),
      expediente: primero(d.expediente_tecnico), paralizada: primero(d.paralizada),
      // El monto de la relación de la entidad, si lo hay; si no, el costo del MEF. El PIM y el devengado del año fiscal.
      monto: primero(d.monto_despacho, d.monto_inversion), pim: primero(d.pim_anio, d.pim), devengado: primero(d.devengado_anio, d.devengado),
      avance_financiero: primero(d.avance_financiero_pct, d.avance_financiero),
    })
  }
  // Los demás datos del catálogo del CUI van con su misma clave (sin pisar los de arriba, que juntan o eligen).
  if (c.tipo === 'proyecto_inversion') for (const [k, v] of Object.entries(d)) if (!(k in r)) r[k] = v
  // La modalidad: el MEF registra varias (separadas por «; »); cada una cuenta aparte.
  if (typeof r.modalidad_ejecucion === 'string') r.modalidad_ejecucion = r.modalidad_ejecucion.split(';').map((x) => x.trim()).filter(Boolean)
  // Los contratistas del SEACE (2026-11-11) y las secciones del SSI que llegan como lista (2026-11-12): igual, cada uno aparte.
  for (const k of LISTAS) if (typeof r[k] === 'string') r[k] = (r[k] as string).split(';').map((x) => x.trim()).filter(Boolean)
  for (const [k, v] of Object.entries(d)) r[`d_${k}`] = v
  return r
}

/** Las facetas de la lista según el tipo elegido (`''`: todos). `campos`: los datos propios de ese tipo con su rótulo
 *  (la tipología); de ellos entran como filtro los que tienen entre dos y veinte opciones en las fichas de ese tipo.
 *  `facetasCui`: las de un CUI (`FACETAS_CUI` de filtrosCui.ts), de las que se toman las del MEF. */
export function facetasDeCasos(tipo: string, campos: Record<string, string>, fichas: FichaParaFiltrar[], facetasCui: Faceta[] = []): Faceta[] {
  const f: Faceta[] = [
    { clave: 'clave', etiqueta: ETIQUETA_CLAVE[tipo] ?? 'Clave (CUI, proyecto de ley…)', tipo: 'codigos', grupo: 'Identificación' },
    { clave: 'estado_ficha', etiqueta: 'Estado de la ficha', tipo: 'categoria', grupo: 'La ficha', orden: ['Abierto', 'En seguimiento', 'Cerrado'] },
    { clave: 'pendientes', etiqueta: 'Acciones pendientes', tipo: 'categoria', grupo: 'La ficha', orden: ['Con acciones pendientes', 'Sin acciones pendientes'] },
    { clave: 'documentos', etiqueta: 'Documentos', tipo: 'categoria', grupo: 'La ficha', orden: ['Con documentos', 'Sin documentos'] },
    { clave: 'actualizada', etiqueta: 'Última actualización', tipo: 'fecha', grupo: 'La ficha' },
  ]
  if (tipo === 'proyecto_inversion') f.push(...facetasCui.filter((x) => DEL_MEF.has(x.clave) || ES_DE_LA_FICHA(x.clave, facetasCui)))
  else if (tipo) {
    const delTipo = fichas.filter((c) => c.tipo === tipo)
    for (const [k, etiqueta] of Object.entries(campos)) {
      const valores = new Set(delTipo.map((c) => String(c.datos?.[k] ?? '').trim()).filter(Boolean))
      const largos = [...valores].some((v) => v.length > 60)
      if (valores.size >= 2 && valores.size <= 20 && !largos) f.push({ clave: `d_${k}`, etiqueta, tipo: 'categoria', grupo: 'Datos de la ficha' })
    }
  }
  f.push(
    { clave: 'departamento', etiqueta: 'Departamento', tipo: 'categoria', grupo: 'Lugar' },
    { clave: 'provincia', etiqueta: 'Provincia', tipo: 'categoria', grupo: 'Lugar', padre: 'departamento' },
    { clave: 'distrito', etiqueta: 'Distrito', tipo: 'categoria', grupo: 'Lugar', padre: 'provincia' },
  )
  return f
}

/** Lo elegido que sigue teniendo su faceta (al cambiar de tipo, los filtros del MEF no quedan puestos sin verse). */
export function seleccionVigente(sel: Seleccion, facetas: Faceta[]): Seleccion {
  const hay = new Set(facetas.map((x) => x.clave))
  return Object.fromEntries(Object.entries(sel).filter(([k]) => hay.has(k)))
}

/** La selección en la URL (`&f=`) y de vuelta; sin `f`, la inicial (las abiertas). */
export function seleccionAUrl(sel: Seleccion): string {
  return JSON.stringify(sel)
}
export function seleccionDeUrl(texto: string | null): Seleccion {
  if (texto === null) return SELECCION_INICIAL
  try {
    const s = JSON.parse(texto) as unknown
    return s && typeof s === 'object' && !Array.isArray(s) ? (s as Seleccion) : SELECCION_INICIAL
  } catch {
    return SELECCION_INICIAL
  }
}
