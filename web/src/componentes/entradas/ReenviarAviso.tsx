/**
 * ENVIAR OTRO AVISO A TELEGRAM (2026-11-15, Edison: «un botón para volver a mandar a Telegram: abre la ventana de
 * verificación del aviso para revisar y actualizar los datos antes de enviar, con opción de programar el envío y de citar o
 * responder a un mensaje anterior»).
 *
 * La misma verificación del registro (`AvisoPrevio`) con la ficha de hoy: lo que se cambia (naturaleza, prioridad, acción,
 * plazo) queda en el recibido; el texto escrito a mano, solo en este envío. Se manda ahora o a una hora, y puede citar uno de
 * los avisos anteriores del recibido (en el chat y en Telegram sale como respuesta a ese). `POST /api/entradas/{id}/aviso/reenviar`.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import CloseIcon from '@mui/icons-material/Close'
import { api } from '@qillqa/tiqsi'
import AvisoPrevio from './AvisoPrevio'
import { Segmentado } from './estilo'
import { datosDe, type DatosFicha, type Entrada } from './modelo'
import type { AjusteAviso } from './registro'

interface Anterior { id: number; tema: string; creado_en: string | null; resumen: string }
interface Programado { para: string; tema: string; texto: string; responde_a_id: number | null }

const cuando = (iso: string | null) => (iso ? new Date(iso).toLocaleString('es-PE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '')

/** «AAAA-MM-DDTHH:MM» de mañana a las 8:00, hora del navegador: lo que se ofrece al programar. */
function mananaALas8(): string {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  const dos = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T08:00`
}

export default function ReenviarAviso({ abierto, ficha, alCerrar, alHecho }: {
  abierto: boolean
  ficha: Entrada
  alCerrar: () => void
  alHecho: (mensaje: string) => void
}) {
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))
  const [datos, setDatos] = useState<DatosFicha>(() => datosDe(ficha))
  const [ajuste, setAjuste] = useState<AjusteAviso>({})
  const [anteriores, setAnteriores] = useState<Anterior[]>([])
  const [programado, setProgramado] = useState<Programado | null>(null)
  const [disponible, setDisponible] = useState(true)
  const [citar, setCitar] = useState<number | ''>('')
  const [modo, setModo] = useState<'ahora' | 'programar'>('ahora')
  const [hora, setHora] = useState(mananaALas8())
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const extra = (ficha as unknown as { ficha_extra?: Record<string, unknown> }).ficha_extra ?? {}

  useEffect(() => {
    if (!abierto) return
    setDatos(datosDe(ficha))
    setAjuste({ ...(extra.aviso_prioridad ? { aviso_prioridad: String(extra.aviso_prioridad) } : {}),
      ...(extra.aviso_accion ? { aviso_accion: String(extra.aviso_accion) } : {}) })
    setCitar('')
    setModo('ahora')
    setError('')
    api<{ mensajes: Anterior[]; programado: Programado | null; disponible: boolean }>(`/api/entradas/${ficha.id}/aviso/mensajes`)
      .then((r) => { setAnteriores(r.mensajes); setProgramado(r.programado); setDisponible(r.disponible) })
      .catch(() => { setAnteriores([]); setProgramado(null) })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto, ficha.id])

  const enviar = async () => {
    setEnviando(true)
    setError('')
    try {
      const cambios: Partial<DatosFicha> = {}
      if (datos.atencion !== ficha.atencion) cambios.atencion = datos.atencion
      if ((datos.plazo || '') !== (ficha.plazo || '')) cambios.plazo = datos.plazo
      const r = await api<{ enviado?: { canal: string }; programado?: Programado }>(`/api/entradas/${ficha.id}/aviso/reenviar`, {
        method: 'POST',
        body: JSON.stringify({
          ajuste: { naturaleza: ajuste.naturaleza, respuesta_tipo: ajuste.respuesta_tipo, aviso_prioridad: ajuste.aviso_prioridad ?? '',
            aviso_accion: ajuste.aviso_accion ?? '' },
          cambios, texto: ajuste.aviso_texto ?? '', tema: ajuste.tema_chat ?? '', responde_a_id: citar || null,
          programar_para: modo === 'programar' ? hora : '',
        }),
      })
      alHecho(r.programado ? `Aviso programado para el ${cuando(r.programado.para)}.` : `Aviso enviado otra vez a «${r.enviado?.canal ?? 'el chat'}».`)
      alCerrar()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo enviar.')
    } finally {
      setEnviando(false)
    }
  }

  const cancelarProgramado = async () => {
    try {
      await api(`/api/entradas/${ficha.id}/aviso/programado`, { method: 'DELETE' })
      setProgramado(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo cancelar.')
    }
  }

  return (
    <Dialog open={abierto} onClose={enviando ? undefined : alCerrar} fullScreen={celular} maxWidth="md" fullWidth>
      <DialogTitle sx={{ display: 'flex', alignItems: 'center', gap: 1, pr: 1 }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography variant="h6" component="div" sx={{ fontSize: 18 }}>Enviar otro aviso a Telegram</Typography>
          <Typography variant="caption" color="text.secondary" component="div" noWrap>{ficha.documento || ficha.asunto}</Typography>
        </Box>
        <IconButton onClick={alCerrar} aria-label="Cerrar" disabled={enviando}><CloseIcon /></IconButton>
      </DialogTitle>
      <DialogContent dividers sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, px: { xs: 1.5, sm: 3 } }}>
        {/* Qué va a pasar, antes de nada (2026-12-07, Edison: «no se entiende: se va a volver a enviar uno nuevo o solo
            va a editar uno existente»). Es lo segundo que pregunta todo el mundo y la ventana no lo decía. */}
        <Typography variant="body2" color="text.secondary">
          Sale un mensaje <b>nuevo</b> al grupo. El aviso anterior no se edita ni se borra: se queda donde está; si quiere,
          este puede salir como respuesta a él.
        </Typography>
        {!disponible && <Alert severity="info">El aviso lo publica Qillqa: aquí no se puede enviar otro.</Alert>}
        {programado && (
          <Alert severity="info" action={<Button size="small" color="inherit" onClick={() => void cancelarProgramado()}>Cancelar</Button>}>
            Ya hay un envío programado para el {cuando(programado.para)}. Si programa otro, lo reemplaza.
          </Alert>
        )}
        <AvisoPrevio datos={datos} extra={extra} ajuste={ajuste} alCambiar={setAjuste} alCambiarDatos={(c) => setDatos((d) => ({ ...d, ...c }))}
          titulo="El aviso" nota="Revíselo y corríjalo: lo que cambie aquí queda en la ficha; el texto escrito a mano, solo en este envío." />
        <TextField size="small" select label="Responder a un aviso anterior" value={citar} fullWidth InputLabelProps={{ shrink: true }}
          SelectProps={{ displayEmpty: true, renderValue: (v: unknown) => {
            const a = anteriores.find((x) => x.id === v)
            return a ? `${cuando(a.creado_en)} · ${a.tema}` : <em>No, un mensaje nuevo</em>
          } }}
          onChange={(e) => setCitar(e.target.value === '' ? '' : Number(e.target.value))}
          helperText={anteriores.length ? 'Sale como respuesta a ese mensaje en el chat y en Telegram.' : 'Este recibido aún no tiene avisos en el chat.'}>
          <MenuItem value=""><em>No, un mensaje nuevo</em></MenuItem>
          {anteriores.map((a) => (
            <MenuItem key={a.id} value={a.id}>
              <Box sx={{ minWidth: 0 }}>
                <Typography variant="body2" noWrap>{a.resumen || 'Aviso'}</Typography>
                <Typography variant="caption" color="text.secondary">{cuando(a.creado_en)} · {a.tema}</Typography>
              </Box>
            </MenuItem>
          ))}
        </TextField>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25, flexWrap: 'wrap' }}>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>Cuándo</Typography>
          <Segmentado valor={modo} etiqueta="Cuándo enviarlo" opciones={[{ v: 'ahora', t: 'Ahora' }, { v: 'programar', t: 'Programar' }]}
            alElegir={(v) => setModo(v as 'ahora' | 'programar')} />
          {modo === 'programar' && (
            <TextField size="small" type="datetime-local" label="Fecha y hora" value={hora} onChange={(e) => setHora(e.target.value)}
              InputLabelProps={{ shrink: true }} sx={{ minWidth: 220 }} />
          )}
        </Box>
        {error && <Alert severity="error">{error}</Alert>}
      </DialogContent>
      <DialogActions sx={{ px: { xs: 1.5, sm: 3 } }}>
        <Button color="inherit" onClick={alCerrar} disabled={enviando}>Cancelar</Button>
        <Button variant="contained" disableElevation onClick={() => void enviar()} disabled={enviando || !disponible || (modo === 'programar' && !hora)}>
          {enviando ? 'Enviando…' : modo === 'programar' ? 'Programar' : 'Enviar ahora'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
