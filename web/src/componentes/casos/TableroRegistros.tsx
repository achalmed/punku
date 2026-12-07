/**
 * EL MISMO LABORATORIO PARA LO QUE NO ES UN CUI (2026-11-11; etapa 4 del laboratorio: «el mismo patrón en otros casos:
 * pedidos de información y recibidos por entidad»). El tablero de los OFICIOS ENVIADOS que esperan respuesta o de los
 * RECIBIDOS (punku/laboratorio_registros.py), con el mismo lenguaje que el de los CUI (`TableroCuis`):
 *  - las tarjetas con lo que importa (respondidos, vencidos sin respuesta; por atender, plazo vencido, días hasta atender);
 *  - las alertas con cuántos registros tiene cada una; al tocarla, sus registros, que se abren;
 *  - la distribución por entidad, situación, tipo, responsable, mes o caso: el total con la «parte» (respondidos,
 *    atendidos) encima; al tocar una barra se filtra el consolidado por ese valor (`alFiltrar`);
 *  - los que llevan más tiempo esperando.
 * Lo usan el Generador (pestaña «Tablero» de esas fuentes: `fuente` e `ids`) y la ficha de un caso que no es un CUI
 * (`LaboratorioCaso`: el tablero ya calculado en `tablero`).
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import Collapse from '@mui/material/Collapse'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { PALETA, api } from '@qillqa/tiqsi'
import { COLOR_NIVEL, Leyenda, Tarjeta } from './TableroCuis'

export interface TableroDeRegistros {
  total: number; objeto: string; parte: string; resumen: string
  tarjetas: { etiqueta: string; valor: string; detalle: string; proporcion: number | null }[]
  alertas: { clave: string; nivel: 'alta' | 'media' | 'informativa'; texto: string; cuantos: number; ids: string[] }[]
  dimensiones: { campo: string; etiqueta: string; items: { valor: string; cuantos: number; parte: number; ids: string[] }[]; mas: number }[]
  ranking: { titulo: string; ids: string[] }
  registros: Record<string, { titulo: string; detalle: string; enlace: string }>
}

const TOTAL = PALETA.acento
const PARTE = PALETA.exito

export default function TableroRegistros({ fuente, ids, tablero, alFiltrar, alAbrir, compacto }: {
  /** Del Generador: la fuente (`recibidos`, `enviados_seguimiento`) y los id de las filas de la tabla. */
  fuente?: string
  ids?: string[]
  /** De la ficha: el tablero ya calculado. */
  tablero?: TableroDeRegistros | null
  alFiltrar?: (campo: string, valor: string) => void
  /** Abrir un registro por su enlace (una ruta de la web). */
  alAbrir?: (enlace: string) => void
  /** En la ficha: sin el resumen de arriba ni el ranking. */
  compacto?: boolean
}) {
  const [pedido, setPedido] = useState<TableroDeRegistros | null>(null)
  const [error, setError] = useState('')
  const [dim, setDim] = useState('')
  const [abierta, setAbierta] = useState<string | null>(null)
  const clave = fuente && ids ? `${fuente}:${ids.join(',')}` : ''
  useEffect(() => {
    if (!clave) return
    setError('')
    api<TableroDeRegistros>('/api/entradas/casos/tablero-registros', { method: 'POST', body: JSON.stringify({ fuente, ids }) })
      .then(setPedido).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo armar el tablero.'))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave])
  const t = tablero ?? pedido
  if (error) return <Alert severity="warning">{error}</Alert>
  if (!t) return <LinearProgress />
  if (!t.total) return <Typography variant="body2" color="text.secondary">No hay registros en esta tabla.</Typography>
  const d = t.dimensiones.find((x) => x.campo === dim) ?? t.dimensiones[0]
  const max = Math.max(1, ...(d?.items ?? []).map((g) => g.cuantos))
  const lista = (idsLista: string[]) => (
    <Box sx={{ pl: 2.5, pb: 0.75 }}>
      {idsLista.map((id) => {
        const r = t.registros[id]
        return (
          <ButtonBase key={id} onClick={() => r?.enlace && alAbrir?.(r.enlace)} disabled={!alAbrir || !r?.enlace}
            sx={{ display: 'block', width: '100%', textAlign: 'left', py: 0.35, borderRadius: 1, '&:hover': { bgcolor: 'action.hover' } }}>
            <Typography variant="caption" noWrap component="div" sx={{ color: 'primary.main' }}>{r?.titulo || id}</Typography>
            {r?.detalle && <Typography variant="caption" noWrap component="div" color="text.secondary">{r.detalle}</Typography>}
          </ButtonBase>
        )
      })}
    </Box>
  )
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      {!compacto && <Typography variant="body2" color="text.secondary">{t.resumen}</Typography>}
      <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', sm: 'repeat(3, minmax(0, 1fr))', lg: 'repeat(4, minmax(0, 1fr))' } }}>
        {t.tarjetas.map((c) => (
          <Tarjeta key={c.etiqueta} etiqueta={c.etiqueta} valor={c.valor}
            detalle={c.proporcion !== null ? [`${(c.proporcion * 100).toLocaleString('es-PE', { maximumFractionDigits: 0 })} % del total`, c.detalle].filter(Boolean).join(' · ') : c.detalle}
            barra={c.proporcion !== null ? c.proporcion * 100 : undefined} />
        ))}
      </Box>

      {/* Las alertas: cuántos registros tiene cada una; al tocarla, sus registros. En la ficha, solo si hay alguna. */}
      {(!compacto || t.alertas.length > 0) && <Box sx={{ borderRadius: 2, border: '1px solid', borderColor: 'divider', overflow: 'hidden' }}>
        <Typography variant="body2" sx={{ fontWeight: 600, px: 1.5, pt: 1.25, pb: 0.5 }}>{t.alertas.length ? 'Alertas' : 'Sin alertas'}</Typography>
        {t.alertas.map((a) => (
          <Box key={a.clave} sx={{ borderTop: '1px solid', borderColor: 'divider' }}>
            <ButtonBase onClick={() => setAbierta((x) => (x === a.clave ? null : a.clave))} aria-expanded={abierta === a.clave}
              sx={{ display: 'flex', width: '100%', justifyContent: 'flex-start', gap: 1, px: 1.5, py: 0.9 }}>
              <Box sx={{ width: 9, height: 9, borderRadius: '50%', bgcolor: COLOR_NIVEL[a.nivel], flexShrink: 0 }} />
              <Typography variant="body2" sx={{ flex: 1, textAlign: 'left' }}>{a.texto}</Typography>
              <Typography variant="body2" sx={{ fontWeight: 700, fontVariantNumeric: 'tabular-nums' }}>{a.cuantos}</Typography>
              <ExpandMoreIcon fontSize="small" sx={{ color: 'text.secondary', transform: abierta === a.clave ? 'rotate(180deg)' : 'none', transition: '.2s' }} />
            </ButtonBase>
            <Collapse in={abierta === a.clave} unmountOnExit>{lista(a.ids)}</Collapse>
          </Box>
        ))}
      </Box>}

      {/* La distribución: el total con la parte (respondidos, atendidos) encima; tocar la barra abre sus registros. */}
      {/* En la ficha, la distribución solo cuando hay de qué (tres registros o más). */}
      {d && (!compacto || t.total >= 3) && (
        <Box>
          {t.dimensiones.length > 1 && (
            <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mb: 1 }} role="group" aria-label="Distribuir por">
              {t.dimensiones.map((x) => (
                <ButtonBase key={x.campo} onClick={() => { setDim(x.campo); setAbierta(null) }} aria-pressed={x.campo === d.campo}
                  sx={{ px: 1.25, py: 0.4, borderRadius: 1.5, border: '1px solid', fontSize: 13, borderColor: x.campo === d.campo ? 'primary.main' : 'divider',
                    bgcolor: x.campo === d.campo ? 'primary.main' : 'transparent', color: x.campo === d.campo ? 'primary.contrastText' : 'text.primary' }}>
                  {x.etiqueta}
                </ButtonBase>
              ))}
            </Box>
          )}
          <Box sx={{ display: 'flex', gap: 1.5, mb: 0.75 }}><Leyenda color={TOTAL} texto="Total" /><Leyenda color={PARTE} texto={t.parte} /></Box>
          {d.items.map((g) => {
            const k = `${d.campo}:${g.valor}`
            return (
              <Box key={g.valor} sx={{ borderTop: '1px solid', borderColor: 'divider' }}>
                <ButtonBase onClick={() => setAbierta((x) => (x === k ? null : k))} aria-expanded={abierta === k}
                  sx={{ display: 'block', width: '100%', textAlign: 'left', py: 0.75, px: 0.5, borderRadius: 1, '&:hover': { bgcolor: 'action.hover' } }}>
                  <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
                    <Typography variant="body2" sx={{ flex: 1, minWidth: 0, fontWeight: 600, fontStyle: g.valor === '(sin dato)' ? 'italic' : 'normal' }} noWrap>{g.valor}</Typography>
                    <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>
                      {g.cuantos} · {t.parte.toLowerCase()} {g.parte}
                    </Typography>
                  </Box>
                  <Box sx={{ position: 'relative', height: 10, mt: 0.5, borderRadius: 2, bgcolor: 'action.hover', overflow: 'hidden' }}>
                    <Box sx={{ position: 'absolute', inset: 0, width: `${(g.cuantos / max) * 100}%`, bgcolor: TOTAL, opacity: 0.35, borderRadius: 2 }} />
                    <Box sx={{ position: 'absolute', inset: 0, width: `${(g.parte / max) * 100}%`, bgcolor: PARTE, borderRadius: 2 }} />
                  </Box>
                </ButtonBase>
                <Collapse in={abierta === k} unmountOnExit>
                  {alFiltrar && g.valor !== '(sin dato)' && (
                    <ButtonBase onClick={() => alFiltrar(d.campo, g.valor)} sx={{ ml: 2.5, mb: 0.5, px: 1, py: 0.25, borderRadius: 1, color: 'primary.main', fontSize: 13, fontWeight: 600 }}>
                      Filtrar el consolidado por «{g.valor}»
                    </ButtonBase>
                  )}
                  {lista(g.ids)}
                </Collapse>
              </Box>
            )
          })}
          {d.mas > 0 && <Typography variant="caption" color="text.secondary">y {d.mas} más</Typography>}
        </Box>
      )}

      {!compacto && t.ranking.ids.length > 0 && (
        <Box sx={{ borderRadius: 2, border: '1px solid', borderColor: 'divider', overflow: 'hidden' }}>
          <Typography variant="body2" sx={{ fontWeight: 600, px: 1.5, pt: 1.25, pb: 0.5 }}>{t.ranking.titulo}</Typography>
          {t.ranking.ids.map((id) => {
            const r = t.registros[id]
            return (
              <ButtonBase key={id} onClick={() => r?.enlace && alAbrir?.(r.enlace)} disabled={!alAbrir || !r?.enlace}
                sx={{ display: 'block', width: '100%', textAlign: 'left', px: 1.5, py: 0.75, borderTop: '1px solid', borderColor: 'divider', '&:hover': { bgcolor: 'action.hover' } }}>
                <Typography variant="body2" noWrap>{r?.titulo || id}</Typography>
                <Typography variant="caption" color="text.secondary" noWrap component="div">{r?.detalle}</Typography>
              </ButtonBase>
            )
          })}
        </Box>
      )}
    </Box>
  )
}
