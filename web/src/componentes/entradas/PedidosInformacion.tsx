/**
 * RESPUESTAS A LOS PEDIDOS DE INFORMACIÓN DEL DESPACHO (2026-10-27; punku/entradas.py::PEDIDOS,
 * `GET /api/entradas/pedidos/resumen`).
 *
 * Edison: «el diputado quiere tener acceso a toda esa documentación… etiquetas o filtros para que fácilmente pueda
 * acceder», y la misma noche: «eran las respuestas a los pedidos de información que nosotros hacíamos». La franja que
 * aparece sobre la lista cuando la vista es `?pedido=…`: el tipo de respuesta (atiende, en parte, deriva, pide plazo),
 * las que nadie revisó y la entidad que respondió, como pastillas (en el celular se deslizan de lado) y, en «⋮», el
 * interruptor de lo automático y la pasada sobre lo ya registrado, que primero simula y solo un administrador aplica
 * (y deshace: el registro de la última pasada vive en la base de la Mesa de Partes).
 */
import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import LinearProgress from '@mui/material/LinearProgress'
import ListItemText from '@mui/material/ListItemText'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Switch from '@mui/material/Switch'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import { api } from '@qillqa/tiqsi'
import { PEDIDOS, fechaCorta, pedidoDe, type ResumenPedidos } from './modelo'

/** Lo que la franja lee y escribe de la consulta de la página (los mismos filtros de siempre). */
export interface FiltrosPedidos {
  pedido: string
  estado: string
  vencidas: boolean
  institucion: string
}

interface Cambio {
  id: number
  asunto: string
  remitente: string
  fecha_recepcion: string
  antes: string
  despues: string
  senal: string
}

interface Pasada {
  aplicado: boolean
  revisados: number
  a_mano: number
  cambios: Cambio[]
  por_subtipo: Record<string, number>
  deshacer: unknown[]
}

const esAdmin = () => localStorage.getItem('qillqa_rol') === 'administrador'

export function BarraPedidos({ filtros, version, poner, alCambiar, alAvisar }: {
  filtros: FiltrosPedidos
  /** Cambia cuando la lista se recarga: los conteos se piden otra vez. */
  version: number
  poner: (cambios: Record<string, string>) => void
  alCambiar: () => void
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
}) {
  const [r, setR] = useState<ResumenPedidos | null>(null)
  const [automatico, setAutomatico] = useState<boolean | null>(null)
  const [ultima, setUltima] = useState<{ en: string; cambios: number } | null>(null)
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const [anclaEntidad, setAnclaEntidad] = useState<HTMLElement | null>(null)
  const [pasada, setPasada] = useState(false)
  useEffect(() => {
    api<ResumenPedidos>('/api/entradas/pedidos/resumen').then(setR).catch(() => setR(null))
  }, [version])
  useEffect(() => {
    api<{ automatico: boolean; ultima_pasada: { en: string; cambios: number } | null }>('/api/entradas/pedidos/ajuste')
      .then((a) => { setAutomatico(a.automatico); setUltima(a.ultima_pasada) }).catch(() => {})
  }, [version])

  const sinRevisar = filtros.estado === 'nueva'
  const pastilla = (clave: string, texto: string, n: number | undefined, activa: boolean, alElegir: () => void) => (
    <Chip key={clave} size="small" label={n === undefined ? texto : `${texto} ${n}`} onClick={alElegir}
      variant={activa ? 'filled' : 'outlined'} color={activa ? 'primary' : 'default'}
      sx={{ flexShrink: 0, height: 28, borderColor: 'divider', fontWeight: activa ? 600 : 400 }} />
  )

  const cambiarAutomatico = async (v: boolean) => {
    try {
      const a = await api<{ automatico: boolean }>('/api/entradas/pedidos/ajuste', { method: 'PUT', body: JSON.stringify({ automatico: v }) })
      setAutomatico(a.automatico)
      alAvisar('success', a.automatico ? 'Las respuestas se clasificarán solas al registrar.' : 'Las respuestas se clasificarán solo a mano.')
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo guardar.')
    }
  }

  const deshacer = async () => {
    setAncla(null)
    try {
      const d = await api<{ restaurados: number }>('/api/entradas/pedidos/deshacer', { method: 'POST', body: JSON.stringify({}) })
      alAvisar('success', `Pasada deshecha: ${d.restaurados} recibido(s) como estaban.`)
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo deshacer.')
    }
  }

  const entidad = r?.entidades.find((x) => String(x.id) === filtros.institucion)
  const fila = { display: 'flex', gap: 0.75, overflowX: 'auto', scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' }, minWidth: 0 } as const

  // Sin título propio: la cabecera del módulo ya dice «Respuestas a pedidos». Dos filas de pastillas que se deslizan de
  // lado en el celular: el tipo de respuesta (con «⋮» al final) y las sin revisar con la entidad.
  return (
    <Box sx={{ borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', px: { xs: 1.5, sm: 2 }, py: 1, display: 'flex', flexDirection: 'column', gap: 0.75 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
        <Box sx={{ ...fila, flex: 1 }}>
          {pastilla('todos', 'Todas', r?.total, filtros.pedido === 'todos', () => poner({ pedido: 'todos' }))}
          {PEDIDOS.map((p) => pastilla(p.v, p.t, r?.por_subtipo[p.v], filtros.pedido === p.v, () => poner({ pedido: filtros.pedido === p.v ? 'todos' : p.v })))}
        </Box>
        <IconButton size="small" aria-label="Más opciones de las respuestas" onClick={(e) => setAncla(e.currentTarget)}><MoreVertIcon fontSize="small" /></IconButton>
      </Box>
      <Box sx={fila}>
        {pastilla('sin_revisar', 'Sin revisar', r?.sin_revisar, sinRevisar, () => poner({ estado: sinRevisar ? '' : 'nueva', vencidas: '' }))}
        {r && r.entidades.length > 0 && (
          <Chip size="small" label={entidad ? entidad.siglas || entidad.nombre : 'Entidad'} deleteIcon={<ExpandMoreIcon />}
            onDelete={(e: { currentTarget: Element }) => setAnclaEntidad(e.currentTarget.closest<HTMLElement>('.MuiChip-root'))}
            onClick={(e) => setAnclaEntidad(e.currentTarget)} variant={entidad ? 'filled' : 'outlined'} color={entidad ? 'primary' : 'default'}
            sx={{ flexShrink: 0, height: 28, maxWidth: 220, borderColor: 'divider', fontWeight: entidad ? 600 : 400 }} />
        )}
      </Box>
      <Menu anchorEl={anclaEntidad} open={anclaEntidad !== null} onClose={() => setAnclaEntidad(null)} slotProps={{ paper: { sx: { maxHeight: 360, maxWidth: 340 } } }}>
        <MenuItem selected={!filtros.institucion} onClick={() => { setAnclaEntidad(null); poner({ institucion: '' }) }}>
          <ListItemText primary="Todas las entidades" primaryTypographyProps={{ variant: 'body2' }} />
        </MenuItem>
        {r?.entidades.map((x) => (
          <MenuItem key={x.id} selected={String(x.id) === filtros.institucion} onClick={() => { setAnclaEntidad(null); poner({ institucion: String(x.id) }) }}>
            <ListItemText primary={x.siglas || x.nombre} secondary={x.siglas ? x.nombre : undefined}
              primaryTypographyProps={{ variant: 'body2', noWrap: true }} secondaryTypographyProps={{ variant: 'caption', noWrap: true }} />
            <Typography variant="caption" color="text.secondary" sx={{ ml: 1.5 }}>{x.total}</Typography>
          </MenuItem>
        ))}
      </Menu>
      <Menu anchorEl={ancla} open={ancla !== null} onClose={() => setAncla(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}>
        <MenuItem disabled={!esAdmin() || automatico === null} onClick={() => automatico !== null && void cambiarAutomatico(!automatico)}>
          <ListItemText primary="Clasificar solas al registrar" secondary={esAdmin() ? 'Lo puesto a mano no cambia' : 'Lo cambia un administrador'}
            primaryTypographyProps={{ variant: 'body2' }} secondaryTypographyProps={{ variant: 'caption' }} />
          <Switch size="small" edge="end" checked={Boolean(automatico)} tabIndex={-1} />
        </MenuItem>
        <MenuItem onClick={() => { setAncla(null); setPasada(true) }}>
          <ListItemText primary="Clasificar lo ya registrado…" secondary="Primero muestra qué cambiaría"
            primaryTypographyProps={{ variant: 'body2' }} secondaryTypographyProps={{ variant: 'caption' }} />
        </MenuItem>
        {ultima && esAdmin() && (
          <MenuItem onClick={() => void deshacer()}>
            <ListItemText primary="Deshacer la última pasada" secondary={`${ultima.cambios} recibido(s), ${fechaCorta(ultima.en)}`}
              primaryTypographyProps={{ variant: 'body2' }} secondaryTypographyProps={{ variant: 'caption' }} />
          </MenuItem>
        )}
      </Menu>
      <DialogoPasada abierto={pasada} alCerrar={() => setPasada(false)} alAplicar={() => { setPasada(false); alCambiar() }} alAvisar={alAvisar} />
    </Box>
  )
}

function DialogoPasada({ abierto, alCerrar, alAplicar, alAvisar }: {
  abierto: boolean
  alCerrar: () => void
  alAplicar: () => void
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
}) {
  const [sim, setSim] = useState<Pasada | null>(null)
  // A pantalla completa por debajo de 600 px, y reacciona al girar el celular (antes se medía una sola vez).
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!abierto) return
    setSim(null)
    setError('')
    api<Pasada>('/api/entradas/pedidos/clasificar', { method: 'POST', body: JSON.stringify({ aplicar: false }) })
      .then(setSim).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo simular.'))
  }, [abierto])

  const aplicar = async () => {
    setOcupado(true)
    try {
      const r = await api<Pasada>('/api/entradas/pedidos/clasificar', { method: 'POST', body: JSON.stringify({ aplicar: true }) })
      alAvisar('success', `${r.cambios.length} recibido(s) clasificado(s). Se deshace desde «⋮».`)
      alAplicar()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo aplicar.')
    } finally {
      setOcupado(false)
    }
  }

  const resumen = sim ? [
    ...PEDIDOS.map((p) => (sim.por_subtipo[p.v] ? `${sim.por_subtipo[p.v]} ${p.t.toLowerCase()}` : '')),
    sim.por_subtipo.quitados ? `${sim.por_subtipo.quitados} dejan de ser respuesta` : '',
  ].filter(Boolean).join(' · ') : ''

  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm" fullScreen={celular}>
      <DialogTitle>Clasificar lo ya registrado</DialogTitle>
      <DialogContent dividers>
        {!sim && !error && <LinearProgress />}
        {error && <Typography color="error" variant="body2">{error}</Typography>}
        {sim && (
          <>
            <Typography variant="body2" sx={{ mb: 1 }}>
              {sim.cambios.length
                ? `Cambiarían ${sim.cambios.length} de ${sim.revisados}: ${resumen}.`
                : `Revisados ${sim.revisados}: no hay nada que cambiar.`}
              {sim.a_mano ? ` ${sim.a_mano === 1 ? 'Uno puesto a mano no se toca' : `${sim.a_mano} puestos a mano no se tocan`}.` : ''}
            </Typography>
            {sim.cambios.map((c) => (
              <Box key={c.id} sx={{ py: 0.9, borderTop: '1px solid', borderColor: 'divider' }}>
                <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
                  <Typography variant="body2" sx={{ fontWeight: 600, flex: 1, minWidth: 0 }} noWrap>{c.remitente || 'Sin remitente'}</Typography>
                  <Typography variant="caption" color="text.secondary">{fechaCorta(c.fecha_recepcion)}</Typography>
                </Box>
                <Typography variant="body2" color="text.secondary" noWrap>{c.asunto}</Typography>
                <Typography variant="caption" component="div">
                  {(c.antes ? `${pedidoDe(c.antes)} → ` : '') + (c.despues ? pedidoDe(c.despues) : 'No es respuesta a un pedido')}
                  <Box component="span" sx={{ color: 'text.secondary' }}>{c.senal ? ` · ${c.senal}` : ''}</Box>
                </Typography>
              </Box>
            ))}
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button variant="contained" disabled={!sim?.cambios.length || ocupado || !esAdmin()} onClick={() => void aplicar()}>
          {esAdmin() ? 'Aplicar' : 'Aplica un administrador'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
