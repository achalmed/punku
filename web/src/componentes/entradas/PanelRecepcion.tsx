/**
 * RECEPCIÓN de lo registrado a mano (2026-10-31, Edison: la pestaña «Mesa virtual» «se ve limpia»; lo que sube el equipo,
 * lo que llega por correo o por el STD no tenía una vista así). La misma gramática de `PanelMesaVirtual`, adaptada a su
 * origen: por dónde llegó y quién lo registró y lo atiende, las acciones que la cabecera no tiene (asignar, poner en
 * atención), el cargo y la institución del remitente con «guardar en el Directorio», la referencia y el resumen del
 * documento, sus archivos y su historia.
 *
 * El estado, el plazo, los números de registro y del STD, el documento, el remitente y las fechas los pinta UNA vez
 * `DetalleEntrada` (`datosRecibido`) justo encima de este panel; las acciones (responder, agendar, crear tarea, archivar,
 * eliminar) y el pegado del prompt están en la cabecera y en «Ficha»: aquí NO se repiten (2026-11-08, Edison: «hay mucha
 * duplicidad… abrumador»; «hay mucha información en la cabecera, mover donde corresponda»).
 */
import { useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { PALETA, api } from '@qillqa/tiqsi'
import type { MiembroEquipo } from './apoyo'
import { FilaCopiar } from './PanelMesaVirtual'
import RemitenteAlDirectorio from './RemitenteAlDirectorio'
import { ATENCIONES, fechaCorta, revisionVigente, type FichaCompleta, type RevisionFicha } from './modelo'

type Avisar = (tipo: 'success' | 'error' | 'info', texto: string) => void


/** «14/10/2026 15:20» de un instante, en la hora de quien mira; una fecha sola, «14/10/2026». */
export const cuando = (iso?: string | null): string => {
  if (!iso) return ''
  if (iso.length <= 10) return fechaCorta(iso)
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? fechaCorta(iso.slice(0, 10))
    : d.toLocaleString('es-PE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false })
}

export default function PanelRecepcion({
  ficha,
  equipo,
  soloLectura,
  alCambiar,
  alAvisar,
}: {
  ficha: FichaCompleta
  equipo: MiembroEquipo[]
  soloLectura: boolean
  alCambiar: () => void
  alAvisar: Avisar
}) {
  const [dialogo, setDialogo] = useState<'asignar' | null>(null)
  const [responsable, setResponsable] = useState<number | ''>('')
  const [atencion, setAtencion] = useState(ficha.atencion)
  const [plazo, setPlazo] = useState(ficha.plazo || '')
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')
  const abierta = ficha.estado === 'nueva' || ficha.estado === 'en_atencion'

  const abrir = (d: 'asignar') => {
    setDialogo(d)
    setError('')
    setResponsable(ficha.responsable_id ?? '')
    setAtencion(ficha.atencion)
    setPlazo(ficha.plazo || '')
  }

  const guardar = async (cuerpo: object, mensaje: string) => {
    setOcupado(true)
    setError('')
    try {
      await api(`/api/entradas/${ficha.id}`, { method: 'PUT', body: JSON.stringify(cuerpo) })
      setDialogo(null)
      alAvisar('success', mensaje)
      alCambiar()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo guardar.')
    } finally {
      setOcupado(false)
    }
  }

  // El cargo del remitente y el del Directorio, de acuerdo: hacia el directorio (lo que firma el documento) o desde él.
  const sincronizar = async (sentido: 'al_directorio' | 'del_directorio' | 'mantener', campo: 'cargo' | 'organizacion_cargo' = 'cargo') => {
    setOcupado(true)
    try {
      const r = await api<{ hecho: string }>(`/api/mesa-virtual/entradas/${ficha.id}/contacto`, { method: 'PUT', body: JSON.stringify({ sentido, campo }) })
      alAvisar('success', `Remitente: ${r.hecho}.`)
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo sincronizar.')
    } finally {
      setOcupado(false)
    }
  }

  const historia = [...(ficha.historia ?? [])].reverse()
  const nombre = (id: number | null | undefined) => equipo.find((m) => m.id === id)?.nombre_completo ?? ''
  const remitenteEnCabecera = Boolean(ficha.remitente)

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      {!soloLectura && abierta && (
        // Quién lo atiende, junto a Asignar; la vía y quién lo registró los dice la historia (2026-11-08: antes, dos veces).
        <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', alignItems: 'center' }}>
          <Typography variant="body2" color={ficha.responsable ? 'text.primary' : 'text.secondary'} sx={{ mr: 0.5 }}>
            {ficha.responsable ? `A cargo de ${ficha.responsable}` : 'Sin responsable'}
          </Typography>
          {/* Delineado aunque falte responsable: la acción rellena de la ficha es «Responder» (Von Restorff, 2026-11-13). */}
          <Button size="small" variant="outlined" onClick={() => abrir('asignar')}>
            {ficha.responsable_id ? 'Reasignar' : 'Asignar'}
          </Button>
          {ficha.estado === 'nueva' && (
            <Button size="small" variant="outlined" disabled={ocupado}
              onClick={() => void guardar({ estado: 'en_atencion' }, 'En atención.')}>
              En atención
            </Button>
          )}
          {/* «Eliminar» vive en la cabecera (2026-11-08: antes también aquí). */}
        </Box>
      )}

      {/* El remitente como lo dice el DOCUMENTO (nombre, cargo, institución) y su ficha del Directorio: si el cargo que
          firma no es el que el directorio tiene, se ponen de acuerdo con un toque, en el sentido que se elija (2026-11-08,
          Edison: «el cargo no concuerda con el documento… los datos del remitente deben sincronizar con el Directorio»). */}
      <Box>
        <Typography variant="subtitle2" sx={{ mb: 0.5 }}>Remitente</Typography>
        {/* La ficha contra su PDF, tras el OCR (2026-11-17, REC-2026-00224): otro documento o un remitente que no firma. No
            cambia nada sola: lo dice y, si se sabe quién firma, ofrece ponerlo con su cargo. */}
        {(() => {
          const rev = ficha.ficha_extra?.revision_ficha as RevisionFicha | undefined
          if (!rev || !revisionVigente(rev, ficha.remitente, ficha.asunto)) return null
          return (
            <Alert severity="warning" sx={{ py: 0.25, mb: 0.75, '& .MuiAlert-message': { width: '100%' } }}>
              {rev.mensaje}
              {rev.motivo === 'ajeno' && ' Hágalo en «Ficha», con «Pegar el resultado».'}
              {rev.motivo === 'no_firma' && rev.firma && !soloLectura && (
                <Box sx={{ mt: 0.5 }}>
                  <Button size="small" variant="outlined" disabled={ocupado} sx={{ minHeight: 36 }}
                    onClick={() => void guardar({ remitente: rev.firma, remitente_persona_id: null,
                      ...(rev.firma_cargo ? { remitente_cargo: rev.firma_cargo } : {}),
                      origen_campos: { remitente: 'persona', ...(rev.firma_cargo ? { remitente_cargo: 'persona' } : {}) } },
                    'Remitente corregido: quien firma el documento.')}>
                    Usar «{rev.firma}»{rev.firma_cargo ? ' y su cargo' : ''}
                  </Button>
                </Box>
              )}
            </Alert>
          )
        })()}
        <FilaCopiar rotulo="Nombre" valor={ficha.remitente} alAvisar={alAvisar} />
        <FilaCopiar rotulo="Cargo" valor={ficha.remitente_cargo} alAvisar={alAvisar} />
        <FilaCopiar rotulo="Institución" valor={ficha.remitente_institucion_nombre} alAvisar={alAvisar} />
        {!remitenteEnCabecera && !ficha.remitente_institucion_nombre && (
          <Typography variant="body2" color="text.secondary">Sin identificar: complételo en «Ficha» o pegue el resultado del prompt.</Typography>
        )}
        {/* Enlazado a un contacto que NO es quien firma (2026-11-08, Edison: «¿cómo va a salir como remitente el diputado?»). */}
        {ficha.remitente_contacto_distinto && (
          <Typography variant="caption" component="div" sx={{ color: PALETA.avisoOscuro, mt: 0.5 }}>
            Está enlazado a {ficha.remitente_contacto_distinto}, que no es quien firma. Use «enlazar con otro» abajo.
          </Typography>
        )}
        {/* El cargo del documento frente a los dos del Directorio, el de la INSTITUCIÓN y el de la ORGANIZACIÓN (junta,
            sindicato, frente; 2026-11-08, Edison: «comparar y elegir»): se usa uno de ellos aquí, se guarda el del documento en
            el Directorio (en la institución o en la organización) o se mantienen los dos; el aviso no vuelve a salir. */}
        {(() => {
          if (!ficha.remitente_persona_id || ficha.remitente_contacto_distinto || ficha.remitente_cargo_directorio === undefined || !ficha.remitente_cargo) return null
          const plano = (t?: string) => (t ?? '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim()
          const doc = ficha.remitente_cargo
          const inst = ficha.remitente_cargo_directorio ?? ''
          const org = ficha.remitente_cargo_organizacion ?? ''
          if ([inst, org].some((c) => c && plano(c) === plano(doc)) || ficha.cargo_conciliado === doc) return null
          const fila = (rotulo: string, valor: string, campo: 'cargo' | 'organizacion_cargo') => (
            <Box sx={{ display: 'grid', gridTemplateColumns: '170px minmax(0, 1fr) auto', columnGap: 1, alignItems: 'center', py: 0.25 }}>
              <Typography variant="caption" color="text.secondary">{rotulo}</Typography>
              <Typography variant="body2" sx={{ color: valor ? 'text.primary' : 'text.disabled' }}>{valor || 'sin cargo'}</Typography>
              {!soloLectura && valor ? <Button size="small" disabled={ocupado} onClick={() => void sincronizar('del_directorio', campo)}>Usar este</Button> : <span />}
            </Box>
          )
          return (
            <Box sx={{ mt: 1, p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider', bgcolor: 'action.hover' }}>
              <Typography variant="body2" sx={{ mb: 0.5 }}>El cargo no coincide con el del Directorio. Elija cuál vale:</Typography>
              <Box sx={{ display: 'grid', gridTemplateColumns: '170px minmax(0, 1fr) auto', columnGap: 1, alignItems: 'center', py: 0.25 }}>
                <Typography variant="caption" color="text.secondary">Este documento</Typography>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>{doc}</Typography>
                <span />
              </Box>
              {fila('Directorio · institución', inst, 'cargo')}
              {fila(`Directorio · organización${ficha.remitente_organizacion ? ` (${ficha.remitente_organizacion})` : ''}`, org, 'organizacion_cargo')}
              {!soloLectura && (
                <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', mt: 0.75 }}>
                  <Button size="small" variant="outlined" disabled={ocupado} onClick={() => void sincronizar('al_directorio', 'organizacion_cargo')}>Guardar en la organización</Button>
                  <Button size="small" variant="outlined" disabled={ocupado} onClick={() => void sincronizar('al_directorio', 'cargo')}>Guardar en la institución</Button>
                  <Button size="small" color="inherit" disabled={ocupado} onClick={() => void sincronizar('mantener', 'cargo')}>Mantener los dos</Button>
                </Box>
              )}
            </Box>
          )
        })()}
      </Box>
      {remitenteEnCabecera && (
        <RemitenteAlDirectorio entradaId={ficha.id} soloLectura={soloLectura} mesa={false} alCambiar={alCambiar} alAvisar={alAvisar} />
      )}

      {/* Del documento, lo que la cabecera no dice: su referencia y su resumen (el tipo, el número y las fechas, arriba). */}
      {(ficha.referencia || ficha.resumen) && (
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 0.5 }}>Documento</Typography>
          {ficha.referencia && <Typography variant="body2" color="text.secondary">Referencia: {ficha.referencia}</Typography>}
          {ficha.resumen && <Typography variant="body2" color="text.secondary" sx={{ whiteSpace: 'pre-wrap' }}>{ficha.resumen}</Typography>}
        </Box>
      )}

      {/* Los archivos del envío: los muestra debajo «GestionArchivos» (2026-11-07), con ver, descargar y su original. */}
      {historia.length > 0 && (
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 0.5 }}>Historia</Typography>
          {historia.map((h, i) => (
            <Box key={`${h.fecha}-${i}`} sx={{ py: 0.6, borderBottom: '1px solid', borderColor: 'divider' }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>
                {h.texto} <Typography component="span" variant="caption" color="text.secondary">· {cuando(h.fecha)}{h.usuario ? ` · ${h.usuario}` : ''}</Typography>
              </Typography>
              {h.nota && <Typography variant="body2" color="text.secondary">{h.nota}</Typography>}
            </Box>
          ))}
        </Box>
      )}

      <Dialog open={dialogo === 'asignar'} onClose={() => !ocupado && setDialogo(null)} fullWidth maxWidth="xs">
        <DialogTitle>{ficha.responsable_id ? 'Reasignar' : 'Asignar'}</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, pt: '8px !important' }}>
          <TextField select label="Quién lo atiende" value={responsable} onChange={(e) => setResponsable(e.target.value === '' ? '' : Number(e.target.value))} autoFocus>
            {equipo.map((m) => <MenuItem key={m.id} value={m.id}>{m.nombre_completo}</MenuItem>)}
          </TextField>
          <TextField select label="Qué pide" value={atencion} onChange={(e) => setAtencion(e.target.value as typeof atencion)}>
            {ATENCIONES.map((a) => <MenuItem key={a.v} value={a.v}>{a.t}</MenuItem>)}
          </TextField>
          <TextField type="date" label="Plazo" value={plazo} onChange={(e) => setPlazo(e.target.value)} InputLabelProps={{ shrink: true }}
            helperText="Vacío: sin plazo." />
          {error && <Alert severity="error" sx={{ py: 0 }}>{error}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogo(null)} disabled={ocupado}>Cancelar</Button>
          <Button variant="contained" disableElevation disabled={ocupado || responsable === ''}
            onClick={() => void guardar({ responsable_id: responsable, atencion, plazo },
              `Asignado a ${nombre(responsable === '' ? null : responsable) || 'su responsable'}.`)}>
            Asignar
          </Button>
        </DialogActions>
      </Dialog>

    </Box>
  )
}
