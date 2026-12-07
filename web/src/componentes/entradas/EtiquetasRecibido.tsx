/**
 * ETIQUETAS de lo recibido (2026-11-10): el catálogo compartido, la marca tenue de la lista y de la ficha, el menú para
 * ponerlas (la secretaria, desde la ficha) y el filtro. Copia de las de Gestión documental (qillqasqa,
 * componentes/Etiquetas.tsx) sobre `/api/entradas/etiquetas`; lo puro, en `etiquetas.ts`.
 */
import { useEffect, useReducer, useRef, useState, type ReactNode } from 'react'
import { useTheme } from '@mui/material/styles'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Divider from '@mui/material/Divider'
import ListSubheader from '@mui/material/ListSubheader'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import LocalOfferOutlinedIcon from '@mui/icons-material/LocalOfferOutlined'
import { PALETA, api } from '@qillqa/tiqsi'
import { COLORES_ETIQUETA, autosVisibles, deDocumento, porGrupo, tonos, type ElegidaFiltro, type Etiqueta, type EtiquetaAuto } from './etiquetas'

// El catálogo, una vez por página y al día en todas las pantallas que lo usan.
let catalogo: Etiqueta[] | null = null
let pidiendo: Promise<void> | null = null
const oyentes = new Set<() => void>()
export function recargarEtiquetas(): Promise<void> {
  pidiendo ??= api<{ etiquetas: Etiqueta[] }>('/api/entradas/etiquetas')
    .then((r) => { catalogo = r.etiquetas; oyentes.forEach((f) => f()) })
    .catch(() => { /* sin catálogo: no se pintan */ })
    .finally(() => { pidiendo = null })
  return pidiendo
}
export function useEtiquetas(): Etiqueta[] {
  const [, refrescar] = useReducer((x: number) => x + 1, 0)
  useEffect(() => {
    oyentes.add(refrescar)
    if (!catalogo) void recargarEtiquetas()
    return () => { oyentes.delete(refrescar) }
  }, [])
  return catalogo ?? []
}

/** Una pestaña: rectangular, con punta de flecha hacia fuera, del color de la etiqueta. `ancho` 0: solo la lengüeta. */
export function Pestana({ e, ancho = 150, alPulsar }: { e: Etiqueta | EtiquetaAuto; ancho?: number; alPulsar?: (ev: React.MouseEvent<HTMLElement>) => void }) {
  const sinTexto = ancho < 40
  // La automática se distingue: más tenue y sin el punto de color de la puesta a mano.
  const auto = 'auto' in e
  const t = tonos(e.color, useTheme().palette.mode === 'dark')
  return (
    <Tooltip title={`${e.grupo ? `${e.grupo}: ${e.nombre}` : e.nombre}${auto ? ' · automática' : ''}`} placement="left">
      <Box
        component="span"
        onClick={(ev: React.MouseEvent<HTMLElement>) => { ev.stopPropagation(); alPulsar?.(ev) }}
        sx={{
          display: 'block', height: 22, pl: sinTexto ? 0 : 1, pr: sinTexto ? 0 : 1.6,
          width: sinTexto ? 18 : 'auto', maxWidth: sinTexto ? 18 : ancho, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
          bgcolor: auto ? t.fondoAuto : t.fondo, color: t.texto, typography: 'caption', fontSize: 11, fontWeight: 600, letterSpacing: 0.1, lineHeight: '22px',
          clipPath: 'polygon(0 0, calc(100% - 8px) 0, 100% 50%, calc(100% - 8px) 100%, 0 100%)',
          borderRadius: '2px 0 0 2px', cursor: alPulsar ? 'pointer' : 'default', userSelect: 'none',
          transition: 'transform .12s ease', '&:hover': alPulsar ? { transform: 'translateX(2px)' } : {},
        }}
      >
        {/* La puesta a mano, con su punto de color antes del nombre (sin barras laterales: rediseño del 2026-10-19). */}
        {!sinTexto && !auto && <Box component="span" sx={{ display: 'inline-block', width: 6, height: 6, borderRadius: '50%', bgcolor: t.acento, mr: 0.6, verticalAlign: 'middle', mb: '2px' }} />}
        {sinTexto ? '' : e.nombre}
      </Box>
    </Tooltip>
  )
}

/** Las pestañas de un documento, apiladas, para el borde derecho de la hoja del Formato Word. */
export function PestanasDocumento({ ids, autos, ancho, alPulsar }: { ids: number[] | undefined; autos?: EtiquetaAuto[]; ancho?: number; alPulsar?: (ev: React.MouseEvent<HTMLElement>) => void }) {
  // Primero las puestas a mano; debajo, las automáticas encendidas.
  const lista: (Etiqueta | EtiquetaAuto)[] = [...deDocumento(ids, useEtiquetas()), ...autosVisibles(autos)]
  if (!lista.length) return null
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: (ancho ?? 1) > 0 ? 'flex-start' : 'flex-end', gap: '6px', filter: 'drop-shadow(0 1px 1px rgba(0,0,0,.08))' }}>
      {lista.map((e) => <Pestana key={'auto' in e ? e.clave : e.id} e={e} ancho={ancho} alPulsar={alPulsar} />)}
    </Box>
  )
}

/** Las marcas de la bandeja: tenues, del color de cada etiqueta, en una línea. */
export function MarcasEtiquetas({ ids, autos, sx }: { ids: number[] | undefined; autos?: EtiquetaAuto[]; sx?: object }) {
  const oscuro = useTheme().palette.mode === 'dark'
  const lista: (Etiqueta | EtiquetaAuto)[] = [...deDocumento(ids, useEtiquetas()), ...autosVisibles(autos)]
  if (!lista.length) return null
  return (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5, mt: 0.4, ...sx }}>
      {lista.map((e) => {
        const auto = 'auto' in e
        const t = tonos(e.color, oscuro)
        return (
          <Tooltip key={auto ? e.clave : e.id} title={`${e.grupo ? `${e.grupo}: ${e.nombre}` : e.nombre}${auto ? ' · automática' : ''}`}>
            {/* La automática, con borde punteado y sin relleno; la puesta a mano, con relleno tenue y su punto. */}
            <Box component="span" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5, height: 18, px: 0.75, borderRadius: 1, fontSize: 11, fontWeight: 600, lineHeight: 1, color: t.texto, whiteSpace: 'nowrap', ...(auto ? { border: `1px dashed color-mix(in srgb, ${e.color} 40%, transparent)` } : { bgcolor: t.fondoAuto }) }}>
              {!auto && <Box component="span" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: t.acento, flexShrink: 0 }} />}
              {e.nombre}
            </Box>
          </Tooltip>
        )
      })}
    </Box>
  )
}

/** Las etiquetas por grupo, con casillas: el menú de un documento y el del filtro. */
function ListaPorGrupo({ elegidas, alAlternar }: { elegidas: number[]; alAlternar: (id: number) => void }) {
  const grupos = porGrupo(useEtiquetas())
  const salida: ReactNode[] = []
  grupos.forEach(({ grupo, etiquetas }) => {
    salida.push(<ListSubheader key={`g-${grupo}`} sx={{ lineHeight: '28px', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0.5 }}>{grupo}</ListSubheader>)
    etiquetas.forEach((e) => salida.push(
      <MenuItem key={e.id} dense onClick={() => alAlternar(e.id)} sx={{ gap: 1, pr: 2 }}>
        <Checkbox size="small" checked={elegidas.includes(e.id)} sx={{ p: 0.25 }} />
        <Box component="span" sx={{ width: 10, height: 10, borderRadius: '2px', bgcolor: e.color, flexShrink: 0 }} />
        <Typography variant="body2">{e.nombre}</Typography>
      </MenuItem>,
    ))
  })
  return <>{salida}</>
}

/** Las automáticas, por grupo, con casillas: en el menú de un documento (marcada = encendida) y en el filtro. */
function ListaAutomaticas({ autos, marcada, alAlternar }: { autos: EtiquetaAuto[]; marcada: (a: EtiquetaAuto) => boolean; alAlternar: (a: EtiquetaAuto) => void }) {
  const salida: ReactNode[] = []
  let grupo = ''
  for (const a of autos) {
    if (a.grupo !== grupo) {
      grupo = a.grupo
      salida.push(<ListSubheader key={`ga-${grupo}`} sx={{ lineHeight: '28px', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0.5 }}>{`Automáticas · ${grupo}`}</ListSubheader>)
    }
    salida.push(
      <MenuItem key={a.clave} dense onClick={() => alAlternar(a)} sx={{ gap: 1, pr: 2 }}>
        <Checkbox size="small" checked={marcada(a)} sx={{ p: 0.25 }} />
        <Box component="span" sx={{ width: 10, height: 10, borderRadius: '2px', border: `1px dashed ${a.color}`, flexShrink: 0 }} />
        <Typography variant="body2">{a.nombre}</Typography>
      </MenuItem>,
    )
  }
  return <>{salida}</>
}

/** Crear una etiqueta: nombre, grupo (de los que hay o uno nuevo) y color. */
function NuevaEtiqueta({ alCreada }: { alCreada: (e: Etiqueta) => void }) {
  const grupos = porGrupo(useEtiquetas()).map((g) => g.grupo).filter((g) => g !== 'Otras')
  const [abierta, setAbierta] = useState(false)
  const [nombre, setNombre] = useState('')
  const [grupo, setGrupo] = useState('')
  const [color, setColor] = useState(COLORES_ETIQUETA[2])
  const [error, setError] = useState('')
  const crear = async () => {
    try {
      const e = await api<Etiqueta>('/api/entradas/etiquetas', { method: 'POST', body: JSON.stringify({ nombre, grupo, color }) })
      await recargarEtiquetas()
      setAbierta(false); setNombre(''); setGrupo(''); setError('')
      alCreada(e)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo crear.')
    }
  }
  if (!abierta) {
    return <MenuItem dense onClick={() => setAbierta(true)} sx={{ gap: 1, color: 'text.secondary' }}><AddIcon fontSize="small" />Nueva etiqueta…</MenuItem>
  }
  return (
    <Box sx={{ px: 2, py: 1, display: 'flex', flexDirection: 'column', gap: 1, width: 260 }} onKeyDown={(e) => e.stopPropagation()}>
      <TextField size="small" autoFocus label="Nombre" value={nombre} onChange={(e) => setNombre(e.target.value)} />
      <TextField size="small" label="Grupo (opcional)" value={grupo} onChange={(e) => setGrupo(e.target.value)} inputProps={{ list: 'grupos-etiquetas-recibidos' }} />
      <datalist id="grupos-etiquetas-recibidos">{grupos.map((g) => <option key={g} value={g} />)}</datalist>
      <Box sx={{ display: 'flex', gap: 0.75 }}>
        {COLORES_ETIQUETA.map((c) => (
          <Box key={c} role="button" aria-label={`Color ${c}`} onClick={() => setColor(c)}
            sx={{ width: 20, height: 20, borderRadius: '50%', bgcolor: c, cursor: 'pointer', outline: color === c ? `2px solid ${c}` : 'none', outlineOffset: 2 }} />
        ))}
      </Box>
      {error && <Typography variant="caption" color="error">{error}</Typography>}
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', gap: 1 }}>
        <Button size="small" onClick={() => setAbierta(false)}>Cancelar</Button>
        <Button size="small" variant="contained" disabled={!nombre.trim()} onClick={() => void crear()}>Crear</Button>
      </Box>
    </Box>
  )
}

/** El menú para poner o quitar las etiquetas de un documento; cada cambio se guarda al instante. */
export function MenuEtiquetasRecibido({ ancla, documentoId, ids, autos = [], alCerrar, alCambiar }: {
  ancla: HTMLElement | null; documentoId: number; ids: number[]; autos?: EtiquetaAuto[]; alCerrar: () => void
  alCambiar: (ids: number[], apagadas: string[], autos?: EtiquetaAuto[]) => void
}) {
  const [error, setError] = useState('')
  const apagadas = autos.filter((a) => a.apagada).map((a) => a.clave)
  // Lo elegido al instante (2026-11-10): dos toques seguidos no se pisan aunque el primero aún no haya vuelto.
  const actuales = useRef(ids)
  useEffect(() => { actuales.current = ids }, [ids])
  // Y salen en orden: el último toque es el que queda guardado.
  const cola = useRef<Promise<void>>(Promise.resolve())
  const poner = (nuevas: number[], nuevasApagadas: string[] = apagadas) => {
    actuales.current = nuevas
    cola.current = cola.current.then(() => guardar(nuevas, nuevasApagadas))
    return cola.current
  }
  const guardar = async (nuevas: number[], nuevasApagadas: string[]) => {
    try {
      const r = await api<{ etiquetas: number[]; apagadas: string[]; etiquetas_auto?: EtiquetaAuto[] }>(`/api/entradas/${documentoId}/etiquetas`, { method: 'PUT', body: JSON.stringify({ etiquetas: nuevas, apagadas: nuevasApagadas }) })
      alCambiar(r.etiquetas, r.apagadas ?? nuevasApagadas, r.etiquetas_auto)
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo guardar.')
    }
  }
  const alternar = (id: number) => { const ya = actuales.current; void poner(ya.includes(id) ? ya.filter((x) => x !== id) : [...ya, id]) }
  return (
    <Menu anchorEl={ancla} open={ancla !== null} onClose={alCerrar} slotProps={{ paper: { sx: { maxHeight: 460, minWidth: 240 } } }}>
      <ListaPorGrupo elegidas={ids} alAlternar={alternar} />
      {/* Las automáticas del documento: marcada = se ve; desmarcarla la apaga solo aquí (se recalculan solas). */}
      {autos.length > 0 && <Divider />}
      {autos.length > 0 && (
        <ListaAutomaticas autos={autos} marcada={(a) => !a.apagada}
          alAlternar={(a) => void poner(actuales.current, a.apagada ? apagadas.filter((c) => c !== a.clave) : [...apagadas, a.clave])} />
      )}
      <Divider />
      <NuevaEtiqueta alCreada={(e) => void poner([...actuales.current, e.id])} />
      {error && <Typography variant="caption" color="error" sx={{ px: 2, display: 'block' }}>{error}</Typography>}
    </Menu>
  )
}

/** El botón «Etiquetas» de una franja o una fila: abre el menú del documento. */
export function BotonEtiquetas({ alPulsar, cuantas }: { alPulsar: (ev: React.MouseEvent<HTMLElement>) => void; cuantas: number }) {
  return (
    <Tooltip title="Etiquetas">
      <Button size="small" color="inherit" onClick={(e) => { e.stopPropagation(); alPulsar(e) }} startIcon={<LocalOfferOutlinedIcon sx={{ fontSize: '16px !important' }} />}
        sx={{ color: 'text.secondary', minWidth: 0, px: 0.75 }}>
        {cuantas ? cuantas : ''}
      </Button>
    </Tooltip>
  )
}

/** El filtro por etiquetas, de selección múltiple: deja los documentos que tienen TODAS las elegidas. */
export function FiltroEtiquetas({ elegidas, automaticas = [], alCambiar, tamano = 'normal' }: {
  elegidas: ElegidaFiltro[]; automaticas?: EtiquetaAuto[]; alCambiar: (elegidas: ElegidaFiltro[]) => void; tamano?: 'normal' | 'chico'
}) {
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const cat = useEtiquetas()
  const manuales = elegidas.filter((e): e is number => typeof e === 'number')
  const nombres = [...deDocumento(manuales, cat).map((e) => e.nombre),
    ...elegidas.filter((e): e is string => typeof e === 'string').map((c) => automaticas.find((a) => a.clave === c)?.nombre ?? c.split(':').pop() ?? c)]
  const alternar = (e: ElegidaFiltro) => alCambiar(elegidas.includes(e) ? elegidas.filter((x) => x !== e) : [...elegidas, e])
  const chico = tamano === 'chico'
  return (
    <>
      <Button
        size="small"
        // Un filtro puesto se marca con el borde y el texto en acento, como «Filtros»; relleno competía con la acción
        // principal de la pantalla (Von Restorff, 2026-11-13).
        variant="outlined"
        color="inherit"
        startIcon={<LocalOfferOutlinedIcon sx={{ fontSize: chico ? '14px !important' : undefined }} />}
        onClick={(e) => setAncla(e.currentTarget)}
        sx={{ textTransform: 'none', whiteSpace: 'nowrap', maxWidth: 260, ...(elegidas.length ? { color: PALETA.acento, borderColor: PALETA.acento } : {}), ...(chico ? { fontSize: 12, py: 0.1, px: 1, minHeight: 0 } : {}) }}
      >
        <Box component="span" sx={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>
          {nombres.length ? nombres.join(' + ') : 'Etiquetas'}
        </Box>
      </Button>
      <Menu anchorEl={ancla} open={ancla !== null} onClose={() => setAncla(null)} slotProps={{ paper: { sx: { maxHeight: 460, minWidth: 240 } } }}>
        <ListaPorGrupo elegidas={manuales} alAlternar={alternar} />
        {automaticas.length > 0 && <Divider />}
        {automaticas.length > 0 && <ListaAutomaticas autos={automaticas} marcada={(a) => elegidas.includes(a.clave)} alAlternar={(a) => alternar(a.clave)} />}
        {elegidas.length > 0 && <Divider />}
        {elegidas.length > 0 && <MenuItem dense onClick={() => { alCambiar([]); setAncla(null) }} sx={{ color: 'text.secondary' }}>Quitar el filtro</MenuItem>}
      </Menu>
    </>
  )
}
