/**
 * ETIQUETAS de lo recibido (2026-11-10): lo puro, como las de Gestión documental (qillqasqa/web/src/etiquetas.ts). Edison:
 * «etiquetas en la Mesa de Partes como las que tiene el modo Word en Gestión documental, con colorcito, breves y exactas».
 * El catálogo vive en `GET /api/entradas/etiquetas`; cada recibido trae `etiquetas` (ids) y `etiquetas_auto`.
 */

export interface Etiqueta { id: number; nombre: string; grupo: string; color: string; orden: number; activa: boolean }

/** Una etiqueta AUTOMÁTICA (2026-10-29): la calcula el servidor (sus CUI en el consolidado, un proyecto de ley en
 *  seguimiento, si responde a un oficio); no se guarda, cambia sola y cada documento la puede apagar (`apagada`). Clave «auto:<grupo>:<valor>». */
export interface EtiquetaAuto { clave: string; nombre: string; grupo: string; color: string; auto: true; apagada?: boolean }

/** Lo que se elige en el filtro: el id de una etiqueta puesta a mano o la clave de una automática. */
export type ElegidaFiltro = number | string

/** Las etiquetas de un documento, en el orden del catálogo (las retiradas no se muestran). */
export function deDocumento(ids: readonly number[] | undefined, catalogo: readonly Etiqueta[]): Etiqueta[] {
  if (!ids?.length) return []
  return catalogo.filter((e) => e.activa && ids.includes(e.id))
}

/** ¿Pasa el filtro? Todas las elegidas a la vez (Semana de representación Y Urgente; también las automáticas
 *  encendidas); sin filtro, todo pasa. */
export function pasaEtiquetas(ids: readonly number[] | undefined, elegidas: readonly ElegidaFiltro[], autos?: readonly EtiquetaAuto[]): boolean {
  return elegidas.every((e) => (typeof e === 'number' ? Boolean(ids?.includes(e)) : Boolean(autos?.some((a) => a.clave === e && !a.apagada))))
}

/** Las automáticas que se muestran (sin las apagadas). */
export const autosVisibles = (autos: readonly EtiquetaAuto[] | undefined): EtiquetaAuto[] => (autos ?? []).filter((a) => !a.apagada)

/** Las automáticas presentes en una lista de documentos, una vez cada una, por grupo y nombre: las opciones del filtro. */
export function autosDisponibles(listas: readonly (readonly EtiquetaAuto[] | undefined)[]): EtiquetaAuto[] {
  const porClave = new Map<string, EtiquetaAuto>()
  for (const l of listas) for (const a of autosVisibles(l)) if (!porClave.has(a.clave)) porClave.set(a.clave, { ...a, apagada: false })
  return [...porClave.values()].sort((a, b) => a.grupo.localeCompare(b.grupo, 'es') || a.nombre.localeCompare(b.nombre, 'es'))
}

/** El catálogo por grupos, en su orden; las sin grupo, al final como «Otras». */
export function porGrupo(catalogo: readonly Etiqueta[]): { grupo: string; etiquetas: Etiqueta[] }[] {
  const grupos = new Map<string, Etiqueta[]>()
  for (const e of catalogo) {
    if (!e.activa) continue
    const g = e.grupo || 'Otras'
    grupos.set(g, [...(grupos.get(g) ?? []), e])
  }
  const salida = [...grupos.entries()].map(([grupo, etiquetas]) => ({ grupo, etiquetas }))
  return [...salida.filter((g) => g.grupo !== 'Otras'), ...salida.filter((g) => g.grupo === 'Otras')]
}

/** Los colores para una etiqueta nueva: distinguibles y legibles con letra blanca. */
export const COLORES_ETIQUETA = ['#C5221F', '#E37400', '#1967D2', '#188038', '#8430CE', '#00796B', '#B0006D', '#5F6368']

/** Los tonos de una etiqueta, sutiles (2026-10-29, Edison: «los colores y la combinación me gustan; bajarlos un
 *  poquito a más sutil para no parecer muy colorido»): fondo claro y poco saturado del mismo tono, texto del mismo tono
 *  más oscuro (o más claro, en oscuro) y el color pleno solo en el punto de la puesta a mano. La automática, más tenue.
 *  El texto se lee sobre su pastel con ≥ 4,5:1 (WCAG 1.4.3, 2026-11-13): si con la mezcla de siempre no llega (el
 *  naranja #E37400 daba 3,9:1), se lleva más hacia el negro (o el blanco, en oscuro) de 4 en 4 puntos hasta llegar; los
 *  colores que ya llegaban no cambian. Lo prueba pruebas/etiquetas.test.ts. */
export function tonos(color: string, oscuro: boolean) {
  const base = oscuro ? '#1f1f1f' : '#ffffff'
  const extremo = oscuro ? '#ffffff' : '#000000'
  const pFondo = oscuro ? 26 : 16
  let pTexto = oscuro ? 52 : 80
  const c = rgb(color)
  if (c) {
    const fondo = mezcla(c, rgb(base)!, pFondo)
    while (pTexto > 20 && contraste(mezcla(c, rgb(extremo)!, pTexto), fondo) < 4.5) pTexto -= 4
  }
  return {
    fondo: `color-mix(in srgb, ${color} ${pFondo}%, ${base})`,
    fondoAuto: `color-mix(in srgb, ${color} ${oscuro ? 13 : 7}%, ${base})`,
    texto: `color-mix(in srgb, ${color} ${pTexto}%, ${extremo})`,
    acento: `color-mix(in srgb, ${color} ${oscuro ? 70 : 85}%, ${base})`,
  }
}

type Rgb = [number, number, number]
function rgb(hex: string): Rgb | null {
  const m = /^#([0-9a-f]{6})$/i.exec(hex.trim())
  return m ? [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16)) as Rgb : null
}
/** color-mix(in srgb, a p%, b): la mezcla lineal en sRGB que hace el navegador. */
function mezcla(a: Rgb, b: Rgb, p: number): Rgb { return a.map((v, i) => v * p / 100 + b[i] * (1 - p / 100)) as Rgb }
function luz(c: Rgb) {
  const [r, g, b] = c.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
/** La razón de contraste de WCAG 2.2 entre dos colores. */
export function contraste(a: Rgb, b: Rgb) {
  const [x, y] = [luz(a), luz(b)]
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05)
}
