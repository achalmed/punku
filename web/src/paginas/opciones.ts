/**
 * Las vistas de la Mesa de Partes (2026-11-07), como opciones de la página (`Marco.opciones`): lo recibido, los casos, el
 * análisis con sus cuadros y el seguimiento de lo enviado. Todas viven en `/recibidos` con `?vista=`.
 */
import type { OpcionPagina } from '@qillqa/tiqsi'

export type VistaMesa = '' | 'casos' | 'agendas' | 'analitica' | 'seguimiento'

export function opcionesMesa(activa: VistaMesa, ir: (v: VistaMesa) => void): OpcionPagina[] {
  const v: { clave: VistaMesa; etiqueta: string }[] = [
    { clave: '', etiqueta: 'Recibidos' },
    { clave: 'casos', etiqueta: 'Fichas de caso' },
    // Las agendas de pedidos (2026-11-18): el Presupuesto del año y lo que dicen de él las autoridades.
    { clave: 'agendas', etiqueta: 'Agendas de pedidos' },
    { clave: 'analitica', etiqueta: 'Análisis y cuadros' },
    { clave: 'seguimiento', etiqueta: 'Seguimiento de enviados' },
  ]
  return v.map((x) => ({ clave: x.clave || 'recibidos', etiqueta: x.etiqueta, activa: x.clave === activa, alPulsar: () => ir(x.clave) }))
}
