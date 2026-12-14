/**
 * La propuesta «Crear también en la Agenda» que acompaña a un recibido que convoca a una
 * actividad (2026-10-06; desde el 2026-10-11 la trae el pegado). Si el evento ya está en
 * la Agenda, se vincula en vez de crearlo otra vez. La usan la subida y el detalle.
 *
 * Desde el 2026-11-11, si el documento CAMBIA una actividad que ya está (la reprograma, la suspende, la cancela, le cambia
 * el lugar o los temas; también la ocurrencia de esa fecha de una serie), la propuesta es actualizarla, con lo que cambia
 * en una línea por dato; si dos actividades pueden ser esa, la persona elige cuál (nunca se adivina).
 */
import Box from '@mui/material/Box'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import Radio from '@mui/material/Radio'
import RadioGroup from '@mui/material/RadioGroup'
import Typography from '@mui/material/Typography'
import { PALETA } from '@qillqa/tiqsi'
import { fechaCorta, type ActividadAgenda, type CambioAgenda, type EventoPropuesto } from './modelo'

/** «jue 03/09 18:30» (sin hora si es de todo el día). */
export const cuandoDe = (ev: Pick<EventoPropuesto, 'inicio' | 'todo_el_dia'>) => {
  const d = new Date(`${ev.inicio.slice(0, 10)}T12:00:00`)
  const dia = d.toLocaleDateString('es-PE', { weekday: 'short' }).replace('.', '')
  return `${dia} ${fechaCorta(ev.inicio).slice(0, 5)}${ev.todo_el_dia ? '' : ` ${ev.inicio.slice(11, 16)}`}`
}

const lineaDe = (a: ActividadAgenda) => [cuandoDe(a), a.titulo, a.serie ? 'se repite' : ''].filter(Boolean).join(' · ')

/** El título de la propuesta según lo que el documento hace en la Agenda. */
export function tituloPropuesta(existente: boolean, cambio?: CambioAgenda | null): string {
  switch (cambio?.accion) {
    // 2026-12-11: la respuesta que concede la reunión que el despacho pidió la confirma; no es una solicitud.
    case 'actualizar': return `${cambio.confirma ? 'La entidad la confirma' : cambio.cambio_nombre}: actualizar la actividad que ya está en la Agenda`
    case 'nada': return 'Vincular a la actividad que ya está en la Agenda (no cambia nada)'
    case 'elegir': return `${cambio.cambio_nombre}: elija qué actividad de la Agenda es`
    case 'sin_actividad': return `${cambio.cambio_nombre}: no hay en la Agenda una actividad que coincida`
    default: return existente ? 'Vincular al evento que ya está en la Agenda'
      : cambio?.confirma ? 'Llevar a la Agenda, confirmada (la entidad concede lo que el despacho pidió)' : 'Llevar a la Agenda, por confirmar'
  }
}

export default function PropuestaEvento({ evento, existente, marcado, alMarcar, cambio, eleccion, alElegir }: {
  evento: EventoPropuesto
  existente: { id: number; titulo: string; inicio: string } | null | undefined
  marcado: boolean
  alMarcar: (v: boolean) => void
  cambio?: CambioAgenda | null
  eleccion?: string | null
  alElegir?: (clave: string) => void
}) {
  const sinNada = cambio?.accion === 'sin_actividad'
  const objetivo = cambio?.objetivo
  const detalle = objetivo && (cambio?.accion === 'actualizar' || cambio?.accion === 'nada')
    ? lineaDe(objetivo)
    : existente
      ? [cuandoDe({ ...evento, inicio: existente.inicio }), existente.titulo].join(' · ')
      : [cuandoDe(evento), evento.titulo, evento.lugar].filter(Boolean).join(' · ')
  return (
    <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 0.5, p: 0.75, borderRadius: 1.5, border: '1px solid', borderColor: 'divider', bgcolor: PALETA.superficieTenue }}>
      <Checkbox size="small" checked={marcado && !sinNada} disabled={sinNada} onChange={(e) => alMarcar(e.target.checked)}
        inputProps={{ 'aria-label': tituloPropuesta(Boolean(existente), cambio) }} />
      <Box sx={{ minWidth: 0, pt: 0.75 }}>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>
          {/* 2026-10-18: lo que pide un recibido es una solicitud; entra «Por confirmar», fuera del calendario. */}
          {tituloPropuesta(Boolean(existente), cambio)}
        </Typography>
        {cambio?.accion !== 'elegir' && (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', wordBreak: 'break-word' }}>{detalle}</Typography>
        )}
        {cambio?.accion === 'actualizar' && cambio.cambios.map((l) => (
          <Typography key={l} variant="caption" color="text.secondary" sx={{ display: 'block', wordBreak: 'break-word' }}>{l}</Typography>
        ))}
        {cambio?.accion === 'elegir' && (
          <RadioGroup value={eleccion ?? ''} onChange={(_, v) => alElegir?.(v)}>
            {cambio.candidatos.map((a) => (
              <FormControlLabel key={a.clave} value={a.clave} disabled={!marcado} control={<Radio size="small" />}
                label={<Typography variant="caption" sx={{ wordBreak: 'break-word' }}>{lineaDe(a)}</Typography>} />
            ))}
          </RadioGroup>
        )}
      </Box>
    </Box>
  )
}
