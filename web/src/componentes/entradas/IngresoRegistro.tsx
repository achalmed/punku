/**
 * CÓMO LLEGÓ Y PARA QUIÉN (2026-11-14, Edison: «el canal de ingreso… el prompt lo deduce de los indicios y la persona lo
 * confirma antes de registrar»; «distinguir lo que no va dirigido al despacho y se nos manda para conocimiento, revisión o
 * consideración»; «los correos enviados a muchos destinatarios»). En la ventana de registro, arriba de la ficha: el canal
 * con la evidencia que leyó el prompt, a quién va dirigido con su finalidad y, si es una distribución masiva, cuántos
 * destinatarios. Lo propuesto se confirma con un toque; cambiar un valor también lo confirma.
 *
 * 2026-12-07: se lee como la ficha (FichaRevisable) — eran cuatro listas abiertas para datos que casi siempre están
 * bien; ahora son dos o tres líneas de texto y el toque abre la que haya que corregir.
 */
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import CheckIcon from '@mui/icons-material/Check'
import { PALETA } from '@qillqa/tiqsi'
import { Dato, FichaRevisable } from './FichaRevisable'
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
  const cambiar = (c: Partial<DatosFicha>) => { alCambiar(c); alConfirmar() }
  // Quien envió el correo o el mensaje (esquema 15, 2026-11-15) va con la evidencia del canal: no es el remitente.
  const evidencia = [propuesto?.via_evidencia
    ? `lo leyó el prompt: ${propuesto.via_evidencia}${propuesto.via_confianza && propuesto.via_confianza !== 'alta' ? ` (confianza ${propuesto.via_confianza})` : ''}`
    : '', propuesto?.enviado_por ? `lo envió: ${propuesto.enviado_por}` : ''].filter(Boolean).join(' · ')
  return (
    <Box sx={{ borderRadius: 2, border: '1px solid', px: 1.5, py: 1.25,
      borderColor: porConfirmar ? PALETA.avisoBorde : 'divider', bgcolor: porConfirmar ? PALETA.avisoFondo : 'transparent' }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', pb: 0.25 }}>
        <Typography sx={{ fontSize: 12.5, fontWeight: 600, color: porConfirmar ? PALETA.avisoOscuro : 'text.secondary', flex: 1, minWidth: 0 }}>
          Cómo llegó y para quién
        </Typography>
        {porConfirmar ? (
          <Button size="small" variant="outlined" onClick={alConfirmar} startIcon={<CheckIcon />} sx={{ minHeight: 32, py: 0 }}>Es correcto</Button>
        ) : propuesto?.confirmar ? (
          <Typography variant="caption" sx={{ color: 'success.main', fontWeight: 600 }}>Confirmado</Typography>
        ) : null}
      </Box>
      <FichaRevisable>
        <Dato clave="ingreso-via" etiqueta="Canal" valor={datos.via} tipo="select" opciones={VIAS} nota={evidencia || undefined}
          alCambiar={(v) => cambiar({ via: v as Via })} />
        <Dato clave="ingreso-dirigido" etiqueta="Va dirigido a" valor={datos.dirigido} tipo="select" vacio="Sin dato"
          opciones={[{ v: '', t: 'Sin dato' }, ...DIRIGIDOS]} alCambiar={(v) => cambiar({ dirigido: v as Dirigido })} />
        {datos.dirigido && datos.dirigido !== 'despacho' && (
          <Dato clave="ingreso-finalidad" etiqueta="Se nos remite para" valor={finalidad} tipo="select" vacio="No lo dice"
            opciones={[{ v: '', t: 'No lo dice' }, ...FINALIDADES]}
            alCambiar={(v) => { alCambiarFinalidad(v); alConfirmar() }} />
        )}
        {datos.dirigido === 'masivo' && (
          <Dato clave="ingreso-destinatarios" etiqueta="Destinatarios" valor={datos.destinatarios_total} tipo="numero"
            vacio="No se sabe cuántos" extraEditor={{ inputProps: { min: 0, max: 100000 } }}
            alCambiar={(v) => cambiar({ destinatarios_total: v === '' ? null : Math.max(0, Number(v)) })} />
        )}
      </FichaRevisable>
    </Box>
  )
}
