/**
 * EL LABORATORIO DE VARIOS CUI (2026-11-11; etapa 2 del plan del laboratorio que aprobó Edison: «una vez definido el
 * universo de análisis, generar automáticamente consolidados, indicadores, estadísticas, gráficos… al seleccionar un
 * gráfico, indicador, categoría o segmento, profundizar en las inversiones que lo componen y acceder a sus fichas»).
 * `POST /api/entradas/casos/tablero` (punku/laboratorio_cui.py `tablero`), con las MISMAS reglas que la ficha
 * (`LaboratorioCui`): lo agregado cuadra con lo individual. Lo muestra el Generador de consolidados en su pestaña
 * «Tablero» (frontend/src/componentes/consolidados/Resultado.tsx) para los CUI de la tabla. Celular primero:
 *  - los TOTALES en tarjetas (cada suma dice en cuántos CUI hay dato: lo que falta no suma 0);
 *  - las ALERTAS con cuántos CUI tiene cada una; al tocarla, sus CUI, y cada uno abre su ficha;
 *  - la DISTRIBUCIÓN por provincia, función, fase, estado, nivel de gobierno, sector, UEI o tipo: PIM con su devengado
 *    encima y el avance; al tocar una barra se filtra el consolidado por ese valor (`alFiltrar`);
 *  - la EJECUCIÓN por año de todos y los de MENOR AVANCE financiero del año, que abren su ficha.
 */
import { useEffect, useMemo, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import Collapse from '@mui/material/Collapse'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { PALETA, api } from '@qillqa/tiqsi'
import { montoCorto } from './LaboratorioCui'

interface Suma { suma: number; con_dato: number }
interface GrupoTablero { valor: string; cuantos: number; pim: number; devengado: number; costo: number; avance: number | null; ids: number[] }
export interface Tablero {
  total: number; anios: string[]
  totales: Record<string, Suma> & { avance_financiero_pct: { valor: number | null; detalle: string } }
  alertas: { clave: string; nivel: 'alta' | 'media' | 'informativa'; texto: string; cuantos: number; ids: number[] }[]
  dimensiones: { campo: string; etiqueta: string; items: GrupoTablero[] }[]
  anual: { anio: number; pim: number; devengado: number; cuantos: number }[]
  ranking: { id: number; cui: string; titulo: string; pim: number; devengado: number; avance: number; saldo: number }[]
  fichas: { id: number; cui: string; titulo: string }[]
}

export const COLOR_NIVEL: Record<string, string> = { alta: PALETA.error, media: PALETA.avisoOscuro, informativa: PALETA.acento }
const PIM = PALETA.acento
const DEV = PALETA.exito

export default function TableroCuis({ ids, alFiltrar, alAbrirFicha }: {
  /** Los ids de las fichas de la tabla (las que no son proyectos de inversión se ignoran). */
  ids: number[]
  /** Filtrar el consolidado por un valor de una dimensión (`campo` es el de la ficha: provincia, funcion…). */
  alFiltrar?: (campo: string, valor: string) => void
  alAbrirFicha?: (id: number) => void
}) {
  const [t, setT] = useState<Tablero | null>(null)
  const [error, setError] = useState('')
  const [dim, setDim] = useState('provincia')
  const [abierta, setAbierta] = useState<string | null>(null)
  const clave = ids.join(',')
  useEffect(() => {
    setError('')
    api<Tablero>('/api/entradas/casos/tablero', { method: 'POST', body: JSON.stringify({ ids }) }).then(setT).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo armar el tablero.'))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave])
  const nombres = useMemo(() => new Map((t?.fichas ?? []).map((f) => [f.id, f])), [t])
  if (error) return <Alert severity="warning">{error}</Alert>
  if (!t) return <LinearProgress />
  if (!t.total) return <Typography variant="body2" color="text.secondary">No hay proyectos de inversión en esta tabla.</Typography>
  const d = t.dimensiones.find((x) => x.campo === dim) ?? t.dimensiones[0]
  const max = Math.max(1, ...(d?.items ?? []).map((g) => g.pim))
  const tarjeta = (etiqueta: string, s: Suma | undefined) => s && s.con_dato > 0 && (
    <Tarjeta key={etiqueta} etiqueta={etiqueta} valor={montoCorto(s.suma)} detalle={s.con_dato < t.total ? `en ${s.con_dato} de ${t.total} CUI` : `${t.total} CUI`} />
  )
  const listaCuis = (lista: number[]) => (
    <Box sx={{ pl: 2.5, pb: 0.75 }}>
      {lista.map((id) => {
        const f = nombres.get(id)
        return (
          <ButtonBase key={id} onClick={() => alAbrirFicha?.(id)} disabled={!alAbrirFicha}
            sx={{ display: 'flex', width: '100%', justifyContent: 'flex-start', textAlign: 'left', gap: 1, py: 0.35, borderRadius: 1, '&:hover': { bgcolor: 'action.hover' } }}>
            <Typography variant="caption" sx={{ fontVariantNumeric: 'tabular-nums', color: 'primary.main', flexShrink: 0 }}>{f?.cui}</Typography>
            <Typography variant="caption" noWrap sx={{ minWidth: 0 }}>{f?.titulo}</Typography>
          </ButtonBase>
        )
      })}
    </Box>
  )
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Typography variant="body2" color="text.secondary">
        {t.total} proyecto{t.total === 1 ? '' : 's'} de inversión{t.anios.length ? ` · año fiscal ${t.anios.join(', ')}` : ''} · datos de la consulta del MEF de cada ficha
      </Typography>
      <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', sm: 'repeat(3, minmax(0, 1fr))', lg: 'repeat(4, minmax(0, 1fr))' } }}>
        {tarjeta('Costo actualizado', t.totales.costo_actualizado)}
        {tarjeta(`PIM ${t.anios.join('/')}`.trim(), t.totales.pim_anio)}
        {tarjeta(`Devengado ${t.anios.join('/')}`.trim(), t.totales.devengado_anio)}
        {t.totales.avance_financiero_pct.valor !== null && (
          <Tarjeta etiqueta="Avance financiero del año" valor={`${t.totales.avance_financiero_pct.valor.toLocaleString('es-PE', { maximumFractionDigits: 1 })} %`}
            detalle={t.totales.avance_financiero_pct.detalle} barra={t.totales.avance_financiero_pct.valor} />
        )}
        {tarjeta('Devengado acumulado', t.totales.devengado_acumulado)}
        {tarjeta('Saldo por devengar', t.totales.saldo_por_devengar)}
        {tarjeta('Contratado (SEACE)', t.totales.monto_contratado)}
        {t.totales.beneficiarios_num?.con_dato > 0 && (
          <Tarjeta etiqueta="Beneficiarios" valor={t.totales.beneficiarios_num.suma.toLocaleString('es-PE')} detalle={`en ${t.totales.beneficiarios_num.con_dato} de ${t.total} CUI`} />
        )}
      </Box>

      {/* Las alertas: cuántos CUI tiene cada una; al tocarla, sus CUI, que abren su ficha. */}
      <Box sx={{ borderRadius: 2, border: '1px solid', borderColor: 'divider', overflow: 'hidden' }}>
        <Typography variant="body2" sx={{ fontWeight: 600, px: 1.5, pt: 1.25, pb: 0.5 }}>
          {t.alertas.length ? 'Alertas' : 'Sin alertas con los datos del MEF'}
        </Typography>
        {t.alertas.map((a) => (
          <Box key={a.clave} sx={{ borderTop: '1px solid', borderColor: 'divider' }}>
            <ButtonBase onClick={() => setAbierta((x) => (x === a.clave ? null : a.clave))} aria-expanded={abierta === a.clave}
              sx={{ display: 'flex', width: '100%', justifyContent: 'flex-start', gap: 1, px: 1.5, py: 0.9 }}>
              <Box sx={{ width: 9, height: 9, borderRadius: '50%', bgcolor: COLOR_NIVEL[a.nivel], flexShrink: 0 }} />
              <Typography variant="body2" sx={{ flex: 1, textAlign: 'left' }}>{a.texto}</Typography>
              <Typography variant="body2" sx={{ fontWeight: 700, fontVariantNumeric: 'tabular-nums' }}>{a.cuantos}</Typography>
              <ExpandMoreIcon fontSize="small" sx={{ color: 'text.secondary', transform: abierta === a.clave ? 'rotate(180deg)' : 'none', transition: '.2s' }} />
            </ButtonBase>
            <Collapse in={abierta === a.clave} unmountOnExit>{listaCuis(a.ids)}</Collapse>
          </Box>
        ))}
      </Box>

      {/* La distribución por la dimensión elegida: PIM con el devengado encima; tocar la barra filtra el consolidado. */}
      {d && (
        <Box>
          <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mb: 1 }} role="group" aria-label="Distribuir por">
            {t.dimensiones.map((x) => (
              <ButtonBase key={x.campo} onClick={() => { setDim(x.campo); setAbierta(null) }} aria-pressed={x.campo === d.campo}
                sx={{ px: 1.25, py: 0.4, borderRadius: 1.5, border: '1px solid', fontSize: 13, borderColor: x.campo === d.campo ? 'primary.main' : 'divider',
                  bgcolor: x.campo === d.campo ? 'primary.main' : 'transparent', color: x.campo === d.campo ? 'primary.contrastText' : 'text.primary' }}>
                {x.etiqueta}
              </ButtonBase>
            ))}
          </Box>
          <Box sx={{ display: 'flex', gap: 1.5, mb: 0.75 }}><Leyenda color={PIM} texto="PIM" /><Leyenda color={DEV} texto="Devengado" /></Box>
          {d.items.map((g) => {
            const clave = `${d.campo}:${g.valor}`
            return (
              <Box key={g.valor} sx={{ borderTop: '1px solid', borderColor: 'divider' }}>
                <ButtonBase onClick={() => setAbierta((x) => (x === clave ? null : clave))} aria-expanded={abierta === clave}
                  sx={{ display: 'block', width: '100%', textAlign: 'left', py: 0.75, px: 0.5, borderRadius: 1, '&:hover': { bgcolor: 'action.hover' } }}
                  title={`PIM S/ ${g.pim.toLocaleString('es-PE')} · devengado S/ ${g.devengado.toLocaleString('es-PE')}`}>
                  <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
                    <Typography variant="body2" sx={{ flex: 1, minWidth: 0, fontWeight: 600, fontStyle: g.valor === '(sin dato)' ? 'italic' : 'normal' }} noWrap>{g.valor}</Typography>
                    <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>
                      {g.cuantos} CUI · {montoCorto(g.pim)}{g.avance !== null ? ` · ${g.avance.toLocaleString('es-PE', { maximumFractionDigits: 1 })} %` : ''}
                    </Typography>
                  </Box>
                  <Box sx={{ position: 'relative', height: 10, mt: 0.5, borderRadius: 2, bgcolor: 'action.hover', overflow: 'hidden' }}>
                    <Box sx={{ position: 'absolute', inset: 0, width: `${(g.pim / max) * 100}%`, bgcolor: PIM, opacity: 0.35, borderRadius: 2 }} />
                    <Box sx={{ position: 'absolute', inset: 0, width: `${(g.devengado / max) * 100}%`, bgcolor: DEV, borderRadius: 2 }} />
                  </Box>
                </ButtonBase>
                <Collapse in={abierta === clave} unmountOnExit>
                  {alFiltrar && g.valor !== '(sin dato)' && (
                    <ButtonBase onClick={() => alFiltrar(d.campo, g.valor)} sx={{ ml: 2.5, mb: 0.5, px: 1, py: 0.25, borderRadius: 1, color: 'primary.main', fontSize: 13, fontWeight: 600 }}>
                      Filtrar el consolidado por «{g.valor}»
                    </ButtonBase>
                  )}
                  {listaCuis(g.ids)}
                </Collapse>
              </Box>
            )
          })}
        </Box>
      )}

      {t.anual.length > 0 && (
        <Box>
          <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.75 }}>PIM y devengado por año, de todos</Typography>
          {(() => {
            const m = Math.max(1, ...t.anual.flatMap((a) => [a.pim, a.devengado]))
            return t.anual.map((a) => (
              <Box key={a.anio} sx={{ display: 'grid', gridTemplateColumns: '44px minmax(0, 1fr)', alignItems: 'center', gap: 1, py: 0.4 }}>
                <Typography variant="caption" sx={{ fontWeight: 600 }}>{a.anio}</Typography>
                <Box>
                  {[[a.pim, PIM], [a.devengado, DEV]].map(([v, c], j) => (
                    <Box key={j} sx={{ display: 'flex', alignItems: 'center', gap: 0.75 }}>
                      <Box sx={{ height: 8, my: '1px', borderRadius: 2, bgcolor: c as string, width: `${Math.max(0.5, ((v as number) / m) * 100)}%` }} />
                      <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap' }}>{montoCorto(v as number)}</Typography>
                    </Box>
                  ))}
                </Box>
              </Box>
            ))
          })()}
        </Box>
      )}

      {t.ranking.length > 0 && (
        <Box sx={{ borderRadius: 2, border: '1px solid', borderColor: 'divider', overflow: 'hidden' }}>
          <Typography variant="body2" sx={{ fontWeight: 600, px: 1.5, pt: 1.25, pb: 0.5 }}>Menor avance financiero del año</Typography>
          {t.ranking.map((r) => (
            <ButtonBase key={r.id} onClick={() => alAbrirFicha?.(r.id)} disabled={!alAbrirFicha}
              sx={{ display: 'flex', width: '100%', justifyContent: 'flex-start', textAlign: 'left', gap: 1, px: 1.5, py: 0.75, borderTop: '1px solid', borderColor: 'divider', '&:hover': { bgcolor: 'action.hover' } }}>
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography variant="body2" noWrap>{r.titulo}</Typography>
                <Typography variant="caption" color="text.secondary">CUI {r.cui} · PIM {montoCorto(r.pim)} · por devengar {montoCorto(r.saldo)}</Typography>
              </Box>
              <Typography variant="body2" sx={{ fontWeight: 700, color: r.avance < 30 ? COLOR_NIVEL.alta : 'text.primary', fontVariantNumeric: 'tabular-nums' }}>
                {r.avance.toLocaleString('es-PE', { maximumFractionDigits: 1 })} %
              </Typography>
            </ButtonBase>
          ))}
        </Box>
      )}
    </Box>
  )
}

export function Tarjeta({ etiqueta, valor, detalle, barra }: { etiqueta: string; valor: string; detalle?: string; barra?: number }) {
  return (
    <Box sx={{ p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', minWidth: 0 }}>
      <Typography variant="caption" color="text.secondary" noWrap component="div">{etiqueta}</Typography>
      <Typography sx={{ fontSize: 20, fontWeight: 700, lineHeight: 1.25, fontVariantNumeric: 'tabular-nums' }}>{valor}</Typography>
      {barra !== undefined && <LinearProgress variant="determinate" value={Math.max(0, Math.min(100, barra))} sx={{ mt: 0.5, height: 5, borderRadius: 3, bgcolor: 'action.hover' }} />}
      {detalle && <Typography variant="caption" color="text.secondary" noWrap component="div" sx={{ mt: 0.25 }}>{detalle}</Typography>}
    </Box>
  )
}

export const Leyenda = ({ color, texto }: { color: string; texto: string }) => (
  <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
    <Box sx={{ width: 10, height: 10, borderRadius: 0.5, bgcolor: color }} />
    <Typography variant="caption" color="text.secondary">{texto}</Typography>
  </Box>
)
