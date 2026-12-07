/**
 * LOS PEDIDOS DE ARTICULADO PARA LA LEY DE PRESUPUESTO, lo puro de la web (2026-11-12; punku/presupuesto.py). Los tipos de
 * lo que devuelve `POST /api/entradas/presupuesto/…` y el GUION para leer en la sesión (la ayuda memoria en voz alta),
 * probado en pruebas/presupuesto.test.ts.
 */

export interface GrupoPresupuesto { valor: string; etiqueta: string; n: number; monto: number }
export interface FilaPresupuesto {
  id: number; clave: string; titulo: string; texto: string; entidad: string; pliego: string; monto: number | null; cui: string
  sustento: string; oficio: string; recibido: string; estado: string; anio: string; instrumento: string; departamento: string
}
export interface TableroPresupuesto {
  anio: number; n: number; entidades: number; recibidos: number; monto_total: number; n_con_monto: number; listos: number; anios: string[]
  por_entidad: GrupoPresupuesto[]; por_estado: GrupoPresupuesto[]; por_instrumento: GrupoPresupuesto[]; por_pliego: GrupoPresupuesto[]
  faltan: { sin_texto: number[]; sin_monto: number[]; sin_entidad: number[] }; filas: FilaPresupuesto[]
}
export interface FilaAyuda {
  n: number; id: number; oficio: string; recibido: string; entidad: string; articulo: string; texto: string; pliego: string
  monto: number | null; monto_texto: string; monto_corto: string; cui: string; sustento: string; estado: string; estado_etiqueta: string
}
export interface AyudaMemoria {
  titulo: string; anio: string; apertura: string; total: number; total_texto: string; total_corto: string; filas: FilaAyuda[]
  tabla: { titulo: string; cabecera: string[]; filas: string[][] }
}

/** Los estados del pedido, en el orden en que avanza (los mismos de punku/presupuesto.py `ESTADOS`). */
export const ESTADOS_PEDIDO: { clave: string; etiqueta: string }[] = [
  { clave: 'recibido', etiqueta: 'Recibido' },
  { clave: 'en_oficio', etiqueta: 'En el oficio a la comisión' },
  { clave: 'presentado', etiqueta: 'Presentado a la comisión' },
  { clave: 'oralizado', etiqueta: 'Oralizado en la sesión' },
  { clave: 'incorporado', etiqueta: 'Incorporado en el dictamen' },
  { clave: 'no_incorporado', etiqueta: 'No incorporado' },
]

/**
 * EL GUION PARA ORALIZAR: la apertura y, por pedido, una frase que se lee de corrido («Primero, la Universidad … pide
 * incluir el artículo “…”, por S/ 14 M, con el Oficio N° …»), y el cierre con el total. Sin monto, no se dice monto.
 */
export function guion(am: Pick<AyudaMemoria, 'apertura' | 'filas' | 'total_corto' | 'anio'>): string {
  const ordinales = ['Primero', 'Segundo', 'Tercero', 'Cuarto', 'Quinto', 'Sexto', 'Séptimo', 'Octavo', 'Noveno', 'Décimo']
  const lineas = am.filas.map((f, i) => {
    const quien = f.entidad || 'una entidad'
    const que = f.articulo ? `el artículo “${f.articulo.replace(/\.$/, '')}”` : 'un artículo'
    const cuanto = f.monto !== null && f.monto !== undefined ? `, por ${f.monto_corto}` : ''
    const cui = f.cui ? ` (CUI ${f.cui})` : ''
    const con = f.oficio ? `, con el ${f.oficio}` : ''
    return `${ordinales[i] ?? `${i + 1}.°`}, ${quien} pide incluir ${que}${cui}${cuanto}${con}.`
  })
  const cierre = am.filas.length > 1 && am.total_corto ? `En total, ${am.total_corto} para el Presupuesto ${am.anio}. Pido que la comisión los evalúe.` : ''
  return [am.apertura, ...lineas, cierre].filter(Boolean).join('\n\n')
}

/** «3 artículos · 2 entidades»: el resumen de una línea, con su singular. */
export function resumen(t: Pick<TableroPresupuesto, 'n' | 'entidades'>): string {
  return `${t.n} artículo${t.n === 1 ? '' : 's'} · ${t.entidades} entidad${t.entidades === 1 ? '' : 'es'}`
}
