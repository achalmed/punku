/**
 * CÓMO LLEGÓ Y PARA QUIÉN (2026-11-14, Edison: «el canal de ingreso… el prompt lo deduce de los indicios y la persona lo
 * confirma antes de registrar»; «distinguir lo que no va dirigido al despacho y se nos manda para conocimiento, revisión o
 * consideración»; «los correos enviados a muchos destinatarios»). En la ventana de registro, arriba de la ficha: el canal
 * con la evidencia que leyó el prompt, a quién va dirigido con su finalidad y, si es una distribución masiva, cuántos
 * destinatarios. Lo propuesto se confirma con un toque; cambiar un valor también lo confirma.
 */
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import CheckIcon from '@mui/icons-material/Check'
import { PALETA } from '@qillqa/tiqsi'
import { DIRIGIDOS, FINALIDADES, VIAS, type DatosFicha, type Dirigido, type IngresoPropuesto, type Via } from './modelo'

export default function IngresoRegistro({ datos, finalidad, propuesto, confirmado, alCambiar, alCambiarFinalidad, alConfirmar }: {
  datos: DatosFicha
  /** La finalidad de lo que se nos remite (`ficha_extra.dirigido_finalidad`). */
  finalidad: string
  propuesto?: IngresoPropuesto | null
  confirmado: boolean
  alCambiar: (cambio: Partial<DatosFicha>) => void
  alCambiarFinalidad: (v: string) => void
  alConfirmar: () => void
}) {
  const porConfirmar = Boolean(propuesto?.confirmar) && !confirmado
  const fila = { display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, minmax(0, 1fr))' } }
  const cambiar = (c: Partial<DatosFicha>) => { alCambiar(c); alConfirmar() }
  // Quien envió el correo o el mensaje (esquema 15, 2026-11-15) va con la evidencia del canal: no es el remitente.
  const evidencia = [propuesto?.via_evidencia
    ? `Lo leyó el prompt: ${propuesto.via_evidencia}${propuesto.via_confianza && propuesto.via_confianza !== 'alta' ? ` (confianza ${propuesto.via_confianza})` : ''}`
    : '', propuesto?.enviado_por ? `Lo envió: ${propuesto.enviado_por}` : ''].filter(Boolean).join(' · ')
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, p: 1.25, borderRadius: 2, border: '1px solid',
      borderColor: porConfirmar ? PALETA.avisoBorde : 'divider', bgcolor: porConfirmar ? PALETA.avisoFondo : 'transparent' }}>
      <Typography variant="body2" sx={{ fontWeight: 600 }}>Cómo llegó y para quién</Typography>
      <Box sx={fila}>
        <TextField size="small" select label="Canal de ingreso" value={datos.via} fullWidth
          onChange={(e) => cambiar({ via: e.target.value as Via })}>
          {VIAS.map((v) => <MenuItem key={v.v} value={v.v}>{v.t}</MenuItem>)}
        </TextField>
        <TextField size="small" select label="A quién va dirigido" value={datos.dirigido ?? ''} fullWidth
          SelectProps={{ displayEmpty: true, renderValue: (v: unknown) => DIRIGIDOS.find((d) => d.v === v)?.t ?? <em>Sin dato</em> }}
          InputLabelProps={{ shrink: true }}
          onChange={(e) => cambiar({ dirigido: e.target.value as Dirigido })}>
          <MenuItem value=""><em>Sin dato</em></MenuItem>
          {DIRIGIDOS.map((d) => <MenuItem key={d.v} value={d.v}>{d.t}</MenuItem>)}
        </TextField>
      </Box>
      {datos.dirigido && datos.dirigido !== 'despacho' && (
        <Box sx={fila}>
          <TextField size="small" select label="Para qué se nos remite" value={finalidad} fullWidth
            SelectProps={{ displayEmpty: true, renderValue: (v: unknown) => FINALIDADES.find((d) => d.v === v)?.t ?? <em>No lo dice</em> }}
            InputLabelProps={{ shrink: true }}
            onChange={(e) => { alCambiarFinalidad(e.target.value); alConfirmar() }}>
            <MenuItem value=""><em>No lo dice</em></MenuItem>
            {FINALIDADES.map((d) => <MenuItem key={d.v} value={d.v}>{d.t}</MenuItem>)}
          </TextField>
          {datos.dirigido === 'masivo' && (
            <TextField size="small" type="number" label="Destinatarios" value={datos.destinatarios_total ?? ''} fullWidth
              inputProps={{ min: 0, max: 100000 }}
              onChange={(e) => cambiar({ destinatarios_total: e.target.value === '' ? null : Math.max(0, Number(e.target.value)) })} />
          )}
        </Box>
      )}
      {(evidencia || porConfirmar || (confirmado && propuesto?.confirmar)) && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          {evidencia && <Typography variant="caption" color="text.secondary" sx={{ flex: '1 1 220px', minWidth: 0 }}>{evidencia}</Typography>}
          {porConfirmar ? (
            <Button size="small" variant="outlined" onClick={alConfirmar} startIcon={<CheckIcon />} sx={{ minHeight: 36 }}>Es correcto</Button>
          ) : propuesto?.confirmar ? (
            <Typography variant="caption" sx={{ color: 'success.main', fontWeight: 600 }}>Confirmado</Typography>
          ) : null}
        </Box>
      )}
    </Box>
  )
}
