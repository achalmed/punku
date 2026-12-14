/**
 * EL PLAZO, DE UN VISTAZO (2026-12-13, Edison: el plazo legible en la lista y en la ficha, con color sobrio solo en lo
 * vencido y en lo que vence pronto). Dos piezas sobre la lectura pura de `plazo.ts`:
 *
 *   · `colorTramo`: el color del texto del plazo. Vencido, el de error; pronto, el de aviso; lo demás, tenue.
 *   · `BarraPlazo`: una barra fina con lo transcurrido del plazo frente al total (de la recepción a la fecha que cuenta).
 *     Neutra mientras va al día; toma el color del tramo cuando vence pronto o ya venció.
 */
import Box from '@mui/material/Box'
import type { SxProps, Theme } from '@mui/material/styles'
import { PALETA } from '@qillqa/tiqsi'
import type { LecturaPlazo, TramoPlazo } from './plazo'

export const colorTramo = (tramo: TramoPlazo): string =>
  tramo === 'vencido' ? PALETA.error : tramo === 'pronto' ? PALETA.avisoOscuro : 'text.secondary'

export function BarraPlazo({ lectura, sx }: { lectura: LecturaPlazo; sx?: SxProps<Theme> }) {
  if (lectura.consumido === null) return null
  const pct = Math.round(lectura.consumido * 100)
  const color = lectura.tramo === 'vencido' ? PALETA.error : lectura.tramo === 'pronto' ? PALETA.avisoOscuro : 'text.disabled'
  const dicho = lectura.dias_total !== null ? `${lectura.dias_pasados} de ${lectura.dias_total} días del plazo` : `${pct} % del plazo`
  return (
    <Box role="img" aria-label={dicho} title={dicho}
      sx={[{ height: 3, borderRadius: 999, bgcolor: 'action.selected', overflow: 'hidden' }, ...(Array.isArray(sx) ? sx : [sx])]}>
      <Box sx={{
        width: `${pct}%`, minWidth: pct > 0 ? 3 : 0, height: '100%', borderRadius: 999, bgcolor: color, transformOrigin: 'left center',
        '@keyframes punku-plazo': { from: { transform: 'scaleX(0)' }, to: { transform: 'none' } },
        animation: 'punku-plazo 360ms cubic-bezier(.2, .7, .2, 1) both',
        '@media (prefers-reduced-motion: reduce)': { animation: 'none' },
      }} />
    </Box>
  )
}
