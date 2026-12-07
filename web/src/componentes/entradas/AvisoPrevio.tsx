/**
 * EL AVISO QUE SALDRÁ AL CHAT Y A TELEGRAM, ANTES DE REGISTRAR (2026-11-14, Edison: «una vista previa del aviso, para ajustar
 * antes de enviar: prioridad, acción, la naturaleza real, el tema del chat y el texto. El aviso sale como quedó confirmado»).
 * El texto lo compone Qillqa con la misma función que al registrar (`POST /api/entradas/aviso/vista-previa`, por
 * «redaccion.v1»); lo que se ajusta aquí viaja con la ficha a `ficha_extra` y el aviso sale así.
 *
 * 2026-11-15 (Edison: «“Según el plazo” no se relaciona con el “PRIORIDAD: MEDIA” del texto… que sea más interactivo, con
 * opciones para elegir si aplica»): la prioridad, la acción y el plazo son botones a la vista; la automática dice cuál es
 * («Según el plazo · Media») y lo que se toca cambia el texto de abajo. La acción y el plazo son los de la ficha (la
 * atención y su fecha): el aviso y lo registrado no se contradicen. También lo usa `ReenviarAviso` (lo ya registrado).
 */
import { useEffect, useMemo, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { PALETA, api } from '@qillqa/tiqsi'
import { NATURALEZAS, RESPUESTA_TIPOS, fechaCorta, type Atencion, type DatosFicha } from './modelo'
import { extraConAviso, trozosDeAviso, type AjusteAviso } from './registro'

export interface VistaAviso {
  disponible: boolean
  texto: string
  tema: string
  tema_nombre: string
  tema_regla: string
  temas_chat: { clave: string; nombre: string }[]
  /** La prioridad que sale con la regla del plazo («Media»), para nombrar la automática. */
  prioridad_texto?: string
}

const PRIORIDADES = [{ v: 'alta', t: 'Alta' }, { v: 'media', t: 'Media' }, { v: 'informativo', t: 'Informativo' }]
const ACCIONES: { v: Atencion; t: string }[] = [
  { v: 'conocimiento', t: 'Solo conocimiento' }, { v: 'responder', t: 'Responder' }, { v: 'agendar', t: 'Agendar' },
  { v: 'emitir_opinion', t: 'Opinar' }, { v: 'interceder', t: 'Interceder' },
]
const PLAZOS = [{ v: 0, t: 'Sin plazo' }, { v: 7, t: '7 hábiles' }, { v: 15, t: '15 hábiles' }]

/** Una fila de opciones a la vista: rótulo arriba y botones que se envuelven en el celular (40 px con el dedo). */
function Opciones<T extends string | number>({ rotulo, valor, opciones, alElegir, nota }: {
  rotulo: string
  valor: T | null
  opciones: { v: T; t: string }[]
  alElegir: (v: T) => void
  nota?: string
}) {
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
      <Typography variant="caption" color="text.secondary">{rotulo}{nota ? ` · ${nota}` : ''}</Typography>
      <ToggleButtonGroup exclusive size="small" value={valor} onChange={(_, v) => { if (v !== null) alElegir(v as T) }} aria-label={rotulo}
        sx={{ flexWrap: 'wrap', gap: 0.5, '& .MuiToggleButton-root': { border: '1px solid', borderColor: 'divider', borderRadius: '8px !important',
          textTransform: 'none', px: 1.25, py: 0.25, minHeight: 32, ml: '0 !important', '@media (pointer: coarse)': { minHeight: 40 } },
          '& .MuiToggleButton-root.Mui-selected': { borderColor: 'text.primary', fontWeight: 600 } }}>
        {opciones.map((o) => <ToggleButton key={String(o.v)} value={o.v}>{o.t}</ToggleButton>)}
      </ToggleButtonGroup>
    </Box>
  )
}

export default function AvisoPrevio({ datos, extra, ajuste, alCambiar, alCambiarDatos, titulo = 'Aviso al chat y a Telegram',
  nota = 'Sale al registrar, tal como se ve aquí.', alVista }: {
  datos: DatosFicha
  /** Lo demás de la ficha que trajo el pegado (la naturaleza y el tipo de respuesta que propuso el prompt). */
  extra: Record<string, unknown>
  ajuste: AjusteAviso
  alCambiar: (a: AjusteAviso) => void
  /** La acción (atención) y el plazo son de la ficha: cambiarlos aquí la cambia. */
  alCambiarDatos: (c: Partial<DatosFicha>) => void
  titulo?: string
  nota?: string
  /** El texto compuesto, para quien lo usa (reenviar manda lo que se ve). */
  alVista?: (v: VistaAviso | null) => void
}) {
  const [vista, setVista] = useState<VistaAviso | null>(null)
  const [error, setError] = useState(false)
  const [editando, setEditando] = useState(false)
  const [calculando, setCalculando] = useState<number | null>(null)
  // Los días hábiles elegidos, para que su botón quede marcado (la ficha solo guarda la fecha).
  const [dias, setDias] = useState<number | null>(null)
  const ficha = useMemo(() => ({ ...datos, ficha_extra: extraConAviso(extra, { ...ajuste, aviso_texto: '' }) }), [datos, extra, ajuste])
  const clave = JSON.stringify(ficha)
  useEffect(() => {
    let vivo = true
    const t = setTimeout(() => {
      api<VistaAviso>('/api/entradas/aviso/vista-previa', { method: 'POST', body: JSON.stringify({ ficha }) })
        .then((r) => { if (vivo) { setVista(r); setError(false); alVista?.(r) } })
        .catch(() => { if (vivo) { setError(true); alVista?.(null) } })
    }, 350)
    return () => { vivo = false; clearTimeout(t) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave])

  const valor = (k: keyof AjusteAviso, propuesto = '') => (k in ajuste ? ajuste[k] ?? '' : propuesto)
  const naturaleza = valor('naturaleza', String(extra.naturaleza ?? ''))
  const respuesta = valor('respuesta_tipo', String(extra.respuesta_tipo ?? ''))
  const esRespuesta = Boolean(datos.responde_a_documento_id || datos.responde_a_propuesto || datos.categoria === 'respuesta' || respuesta)
  const texto = ajuste.aviso_texto ?? ''
  const prioridad = valor('aviso_prioridad')
  const automatica = `Según el plazo${vista?.prioridad_texto ? ` · ${vista.prioridad_texto}` : ''}`

  const ponerPlazo = async (n: number) => {
    setDias(n)
    if (!n) return alCambiarDatos({ plazo: '' })
    setCalculando(n)
    try {
      const r = await api<{ plazo: string }>(`/api/entradas/plazo?dias=${n}&desde=${encodeURIComponent(datos.fecha_recepcion || '')}`)
      alCambiarDatos({ plazo: r.plazo })
    } catch { /* el plazo se pone a mano en la ficha */ } finally {
      setCalculando(null)
    }
  }
  const fila = { display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, minmax(0, 1fr))' } }
  const lista = (etiqueta: string, v: string, opciones: { v: string; t: string }[], alElegir: (v: string) => void, vacio = 'Sin dato') => (
    <TextField size="small" select label={etiqueta} value={v} fullWidth InputLabelProps={{ shrink: true }}
      SelectProps={{ displayEmpty: true, renderValue: (x: unknown) => opciones.find((o) => o.v === x)?.t ?? <em>{vacio}</em> }}
      onChange={(e) => alElegir(e.target.value)}>
      <MenuItem value=""><em>{vacio}</em></MenuItem>
      {opciones.map((o) => <MenuItem key={o.v} value={o.v}>{o.t}</MenuItem>)}
    </TextField>
  )

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider' }}>
      <Box>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>{titulo}</Typography>
        <Typography variant="caption" color="text.secondary">{nota}</Typography>
      </Box>
      <Opciones rotulo="Prioridad" valor={prioridad || 'auto'} opciones={[{ v: 'auto', t: automatica }, ...PRIORIDADES]}
        alElegir={(v) => alCambiar({ ...ajuste, aviso_prioridad: v === 'auto' ? '' : v })} />
      <Opciones rotulo="Acción" valor={datos.atencion} opciones={ACCIONES} alElegir={(v) => alCambiarDatos({ atencion: v })} />
      <Opciones rotulo="Plazo" nota={datos.plazo ? `vence el ${fechaCorta(datos.plazo)}` : 'sin fecha'}
        valor={calculando ?? (datos.plazo ? dias : 0)} opciones={PLAZOS} alElegir={(v) => void ponerPlazo(v)} />
      <TextField size="small" label="La acción en palabras (opcional)" value={valor('aviso_accion')} fullWidth
        placeholder="Confirmar la asistencia por teléfono…" InputLabelProps={{ shrink: true }}
        onChange={(e) => alCambiar({ ...ajuste, aviso_accion: e.target.value })} />
      <Box sx={fila}>
        {lista('Naturaleza', naturaleza, NATURALEZAS, (v) => alCambiar({ ...ajuste, naturaleza: v }))}
        {vista && lista('Tema del chat', valor('tema_chat') || vista.tema,
          vista.temas_chat.map((t) => ({ v: t.clave, t: t.clave === vista.tema_regla ? `${t.nombre} (la regla)` : t.nombre })),
          (v) => alCambiar({ ...ajuste, tema_chat: v === vista.tema_regla ? '' : v }), 'Según la regla')}
        {esRespuesta && lista('Tipo de respuesta', respuesta, RESPUESTA_TIPOS, (v) => alCambiar({ ...ajuste, respuesta_tipo: v }))}
      </Box>
      {editando ? (
        <TextField size="small" multiline minRows={8} maxRows={20} label="Texto del aviso" value={texto || vista?.texto || ''} fullWidth
          onChange={(e) => alCambiar({ ...ajuste, aviso_texto: e.target.value })} />
      ) : vista?.disponible ? (
        <Box sx={{ p: 1.25, borderRadius: 2, bgcolor: PALETA.superficieTenue, fontSize: 13, lineHeight: 1.5, whiteSpace: 'pre-wrap',
          wordBreak: 'break-word', maxHeight: 360, overflow: 'auto' }}>
          {trozosDeAviso(texto || vista.texto).map((x, i) => (x.negrita ? <b key={i}>{x.t}</b> : <span key={i}>{x.t}</span>))}
        </Box>
      ) : (
        <Typography variant="caption" color="text.secondary">
          {error ? 'No se pudo armar la vista previa; el aviso saldrá igual.' : vista ? 'El aviso lo compone Qillqa: aquí no hay vista previa.' : 'Armando la vista previa…'}
        </Typography>
      )}
      {vista?.disponible && (
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
          {!editando && <Button size="small" onClick={() => { setEditando(true); if (!texto) alCambiar({ ...ajuste, aviso_texto: vista.texto }) }}>Editar el texto</Button>}
          {editando && <Button size="small" onClick={() => setEditando(false)}>Listo</Button>}
          {texto && <Button size="small" color="inherit" onClick={() => { setEditando(false); alCambiar({ ...ajuste, aviso_texto: '' }) }}>Volver al automático</Button>}
          {texto && <Typography variant="caption" color="text.secondary">El texto escrito a mano no cambia si después corrige la ficha.</Typography>}
        </Box>
      )}
    </Box>
  )
}
