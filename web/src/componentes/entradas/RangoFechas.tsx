/**
 * EL RANGO DE FECHAS DE RECEPCIÓN (2026-12-07, Edison, sobre la barra de la lista: «aquí podemos filtrar por un rango de
 * fecha»). La franja de cifras ya acotaba «de tal día en adelante» (hoy, 7 días, 30 días, todo); esto acota un TRAMO —del
 * 1 al 15 de noviembre— que es como se revisa lo recibido de una semana o de un mes cerrado.
 *
 * Un botón que dice el rango puesto y, al tocarlo, dos fechas y los tramos de siempre. Vive en la dirección (`?desde=`,
 * `?hasta=`), como los demás filtros, para volver a él.
 */
import { useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import Popover from '@mui/material/Popover'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import DateRangeIcon from '@mui/icons-material/DateRange'
import { PALETA } from '@qillqa/tiqsi'
import { fechaCorta } from './modelo'

const dos = (n: number) => String(n).padStart(2, '0')
const iso = (d: Date) => `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`

/** Los tramos que se eligen de un toque: el mes corriente, el anterior y el año corriente. */
function tramos(): { t: string; desde: string; hasta: string }[] {
  const h = new Date()
  const mes = new Date(h.getFullYear(), h.getMonth(), 1)
  const anterior = new Date(h.getFullYear(), h.getMonth() - 1, 1)
  const finAnterior = new Date(h.getFullYear(), h.getMonth(), 0)
  return [
    { t: 'Este mes', desde: iso(mes), hasta: iso(h) },
    { t: 'Mes pasado', desde: iso(anterior), hasta: iso(finAnterior) },
    { t: 'Este año', desde: `${h.getFullYear()}-01-01`, hasta: iso(h) },
  ]
}

/** Cómo se lee el rango puesto: «Fechas» si no hay ninguno. */
export function textoRango(desde: string, hasta: string): string {
  if (desde && hasta) return `${fechaCorta(desde)} – ${fechaCorta(hasta)}`
  if (desde) return `desde ${fechaCorta(desde)}`
  if (hasta) return `hasta ${fechaCorta(hasta)}`
  return 'Fechas'
}

export default function RangoFechas({ desde, hasta, alCambiar }: {
  desde: string
  hasta: string
  /** Las dos fechas a la vez: vacías, quita el filtro. */
  alCambiar: (desde: string, hasta: string) => void
}) {
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const puesto = Boolean(desde || hasta)
  return (
    <>
      <Tooltip title="Filtrar por la fecha de recepción">
        <Button size="small" color="inherit" onClick={(e) => setAncla(e.currentTarget)}
          startIcon={<DateRangeIcon sx={{ fontSize: '16px !important' }} />}
          sx={{ color: puesto ? PALETA.acento : 'text.secondary', fontWeight: puesto ? 600 : 400,
            minWidth: 0, px: 0.75, py: 0.1, fontSize: 12, textTransform: 'none', whiteSpace: 'nowrap' }}>
          {textoRango(desde, hasta)}
        </Button>
      </Tooltip>
      <Popover open={ancla !== null} anchorEl={ancla} onClose={() => setAncla(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}>
        <Box sx={{ p: 1.5, display: 'flex', flexDirection: 'column', gap: 1.25, width: 268 }}>
          <Typography variant="caption" color="text.secondary">Recibidos entre dos fechas</Typography>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <TextField size="small" type="date" label="Desde" value={desde} InputLabelProps={{ shrink: true }}
              onChange={(e) => alCambiar(e.target.value, hasta)} sx={{ flex: 1 }} />
            <TextField size="small" type="date" label="Hasta" value={hasta} InputLabelProps={{ shrink: true }}
              onChange={(e) => alCambiar(desde, e.target.value)} sx={{ flex: 1 }} />
          </Box>
          <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
            {tramos().map((r) => (
              <Chip key={r.t} size="small" variant="outlined" label={r.t} sx={{ height: 24, fontSize: 12 }}
                onClick={() => { alCambiar(r.desde, r.hasta); setAncla(null) }} />
            ))}
          </Box>
          {puesto && (
            <Button size="small" color="inherit" sx={{ alignSelf: 'flex-start', textTransform: 'none' }}
              onClick={() => { alCambiar('', ''); setAncla(null) }}>Quitar el rango</Button>
          )}
        </Box>
      </Popover>
    </>
  )
}
