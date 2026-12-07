/**
 * LO QUE DIJERON LAS AUTORIDADES sobre una agenda (2026-11-18; `POST /api/entradas/agendas/{id}/leer`, `…/leer-archivo`,
 * `…/cargas`, `…/pronunciamientos`).
 *
 * Edison: «ahora mismo están oralizando en vivo; vamos a transcribir o ver sus documentos que van a compartir, pero hay
 * que tener todo listo antes de analizarlos». «Cargar lo que dijo una autoridad» en dos pasos:
 *   1. quién habla (autoridad, cargo, entidad), cuándo y dónde (la sesión), la fuente (medio, URL: su referencia APA) y el
 *      texto: pegado (la transcripción en vivo, subtítulos SRT o VTT, un acta con oradores) o de un archivo (PDF, Word);
 *   2. «Leer»: el sistema lo parte en pronunciamientos con su orador y su minuto, sus tipos de pedido y su postura; se
 *      revisan (quitar los que no van, corregir tipos y postura) y se guardan.
 * Debajo, lo ya cargado por autoridad; tocar un pronunciamiento lo corrige. Lo oído sin transcripción, «Escribir uno».
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import LinearProgress from '@mui/material/LinearProgress'
import ListItemText from '@mui/material/ListItemText'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import { ListaCatalogo, PALETA, api, confirmar, subirArchivo } from '@qillqa/tiqsi'
import { Segmentado, Vacio } from '../entradas/estilo'
import { hoyIso } from '../entradas/apoyo'
import { CLASES_CARGA, POSTURAS, TONO, fechaCorta, type Carga, type DetalleAgenda, type Leido, type Pronunciamiento } from './agendas'

const COLOR_TONO: Record<string, string> = { exito: PALETA.exito, aviso: PALETA.avisoOscuro, error: PALETA.error, neutro: 'text.secondary' }

export default function AutoridadesAgenda({ agenda, vuelta, alCambiar, avisar }: {
  agenda: DetalleAgenda; vuelta: number; alCambiar: () => void; avisar: (t: string, e?: boolean) => void
}) {
  const [prons, setProns] = useState<Pronunciamiento[] | null>(null)
  const [cargas, setCargas] = useState<Carga[]>([])
  const [cargar, setCargar] = useState(false)
  const [escribir, setEscribir] = useState(false)
  const [editar, setEditar] = useState<Pronunciamiento | null>(null)
  const [carga, setCarga] = useState<Carga | null>(null)
  useEffect(() => {
    Promise.all([api<{ pronunciamientos: Pronunciamiento[] }>(`/api/entradas/agendas/${agenda.id}/pronunciamientos`),
      api<{ cargas: Carga[] }>(`/api/entradas/agendas/${agenda.id}/cargas`)])
      .then(([p, c]) => { setProns(p.pronunciamientos); setCargas(c.cargas) }).catch((e) => avisar(String(e?.message ?? e), true))
  }, [agenda.id, vuelta, avisar])
  const nombres = useMemo(() => Object.fromEntries(agenda.tipos_con_otros.map((t) => [t.clave, t.nombre])), [agenda])
  const quitarCarga = async (c: Carga) => {
    if (!(await confirmar(`¿Quitar «${c.titulo}» y sus ${c.pronunciamientos} pronunciamiento(s)? El texto cargado también se quita.`, { aceptar: 'Quitar', peligro: true }))) return
    try { await api(`/api/entradas/agendas/${agenda.id}/cargas/${c.id}`, { method: 'DELETE' }); setCarga(null); alCambiar() } catch (e) { avisar(String((e as Error)?.message ?? e), true) }
  }
  if (!prons) return <LinearProgress />
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
        <Button variant="contained" onClick={() => setCargar(true)} sx={{ minHeight: 44 }}>Cargar lo que dijo una autoridad</Button>
        <Button onClick={() => setEscribir(true)} sx={{ minHeight: 44 }}>Escribir uno</Button>
        <Typography variant="body2" color="text.secondary" sx={{ flex: '1 1 240px' }}>
          Una transcripción de la sesión (también subtítulos SRT o VTT), un acta o el documento que compartieron.
        </Typography>
      </Box>
      {prons.length
        ? <ListaCatalogo items={prons.map((p) => ({
            clave: String(p.id), grupo: [p.autoridad || 'Sin autoridad', p.cargo].filter(Boolean).join(' · '),
            titulo: p.texto.length > 180 ? `${p.texto.slice(0, 178)}…` : p.texto,
            descripcion: [p.postura_etiqueta, p.tipos_nombres.join(', '), [fechaCorta(p.fecha), p.minuto].filter(Boolean).join(' ')].filter(Boolean).join(' · '),
          }))} alElegir={(i) => setEditar(prons.find((p) => String(p.id) === i.clave) ?? null)} />
        : <Vacio titulo="Aún nada de las autoridades" texto="Cargue la transcripción de su intervención o el documento que compartieron." />}
      {cargas.length > 0 && (
        <>
          <Typography sx={{ fontWeight: 600, mt: 1 }}>Lo cargado</Typography>
          <ListaCatalogo buscar={false} items={cargas.map((c) => ({ clave: String(c.id), titulo: c.titulo, descripcion: c.referencia, meta: `${c.pronunciamientos}` }))}
            alElegir={(i) => setCarga(cargas.find((c) => String(c.id) === i.clave) ?? null)} />
        </>
      )}
      {cargar && <CargarDialogo agenda={agenda} nombres={nombres} alCerrar={() => setCargar(false)} alGuardar={() => { setCargar(false); alCambiar() }} avisar={avisar} />}
      {escribir && <EscribirDialogo agenda={agenda} alCerrar={() => setEscribir(false)} alGuardar={() => { setEscribir(false); alCambiar() }} avisar={avisar} />}
      {editar && <EditarDialogo agenda={agenda} p={editar} alCerrar={() => setEditar(null)} alGuardar={() => { setEditar(null); alCambiar() }} avisar={avisar} />}
      <Dialog open={Boolean(carga)} onClose={() => setCarga(null)} fullWidth maxWidth="sm">
        <DialogTitle>{carga?.titulo}</DialogTitle>
        <DialogContent>
          <Typography variant="body2" sx={{ mb: 1 }}>{carga?.referencia}</Typography>
          <Typography variant="body2" color="text.secondary">{carga?.pronunciamientos} pronunciamiento(s) · {carga?.caracteres.toLocaleString('es-PE')} caracteres</Typography>
        </DialogContent>
        <DialogActions>
          <Button color="error" onClick={() => carga && void quitarCarga(carga)}>Quitar la carga</Button>
          <Box sx={{ flex: 1 }} />
          <Button onClick={() => setCarga(null)}>Cerrar</Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}

/** Los tipos de pedido en un menú de varios (el texto dice los elegidos; nada de pastillas). */
function ElegirTipos({ agenda, valor, alCambiar }: { agenda: DetalleAgenda; valor: string[]; alCambiar: (v: string[]) => void }) {
  const nombres = Object.fromEntries(agenda.tipos_con_otros.map((t) => [t.clave, t.nombre]))
  return (
    <TextField select size="small" label="Tipos de pedido" value={valor} fullWidth
      SelectProps={{ multiple: true, renderValue: (v) => (v as string[]).map((c) => nombres[c] ?? c).join(', ') }}
      onChange={(e) => alCambiar(typeof e.target.value === 'string' ? e.target.value.split(',') : (e.target.value as unknown as string[]))}>
      {agenda.tipos_con_otros.map((t) => (
        <MenuItem key={t.clave} value={t.clave} dense>
          <Checkbox size="small" checked={valor.includes(t.clave)} sx={{ p: 0.5, mr: 0.5 }} />
          <ListItemText primary={t.nombre} />
        </MenuItem>
      ))}
    </TextField>
  )
}

function ElegirPostura({ valor, alCambiar }: { valor: string; alCambiar: (v: string) => void }) {
  return (
    <TextField select size="small" label="Postura" value={valor} onChange={(e) => alCambiar(e.target.value)} fullWidth>
      {Object.entries(POSTURAS).map(([k, t]) => <MenuItem key={k} value={k}>{t}</MenuItem>)}
    </TextField>
  )
}

function CargarDialogo({ agenda, nombres, alCerrar, alGuardar, avisar }: {
  agenda: DetalleAgenda; nombres: Record<string, string>; alCerrar: () => void; alGuardar: () => void; avisar: (t: string, e?: boolean) => void
}) {
  const angosta = useMediaQuery(useTheme().breakpoints.down('sm'))
  const [f, setF] = useState({ autoridad: '', cargo: '', entidad: '', fecha: hoyIso(), evento: '', clase: 'transcripcion', medio: '', url: '', texto: '', archivo: '' })
  const [todo, setTodo] = useState(false)
  const [leidos, setLeidos] = useState<(Leido & { va: boolean })[] | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const entrada = useRef<HTMLInputElement>(null)
  const poner = (k: keyof typeof f, v: string) => setF((x) => ({ ...x, [k]: v }))
  const cuerpo = () => ({ texto: f.texto, titulo: f.evento, clase: f.clase, autoridad: f.autoridad, cargo: f.cargo, entidad: f.entidad, fecha: f.fecha, evento: f.evento,
    archivo: f.archivo, fuente: { autor: f.entidad || f.autoridad, fecha: f.fecha, titulo: f.evento, medio: f.medio, url: f.url }, todo })
  const leer = async () => {
    setOcupado(true)
    try {
      const r = await api<{ pronunciamientos: Leido[] }>(`/api/entradas/agendas/${agenda.id}/leer`, { method: 'POST', body: JSON.stringify(cuerpo()) })
      if (!r.pronunciamientos.length) avisar('Nada de esto toca la agenda. Marque «También lo que no toca la agenda» para verlo todo.', true)
      setLeidos(r.pronunciamientos.map((p) => ({ ...p, va: true })))
    } catch (e) { avisar(String((e as Error)?.message ?? e), true) } finally { setOcupado(false) }
  }
  const subir = async (archivo: File) => {
    setOcupado(true)
    try {
      const fd = new FormData()
      fd.append('archivo', archivo)
      const r = await subirArchivo<{ texto: string; nombre: string }>(`/api/entradas/agendas/${agenda.id}/leer-archivo`, fd)
      setF((x) => ({ ...x, texto: r.texto, archivo: r.nombre, clase: /\.pdf$|\.docx?$/i.test(r.nombre) ? 'documento' : x.clase, evento: x.evento || r.nombre.replace(/\.[^.]+$/, '') }))
    } catch (e) { avisar(String((e as Error)?.message ?? e), true) } finally { setOcupado(false) }
  }
  const guardar = async () => {
    if (!leidos) return
    setOcupado(true)
    try {
      const r = await api<{ pronunciamientos: number }>(`/api/entradas/agendas/${agenda.id}/cargas`, { method: 'POST',
        body: JSON.stringify({ ...cuerpo(), pronunciamientos: leidos.filter((p) => p.va).map(({ va: _va, ...p }) => p) }) })
      avisar(`Guardado: ${r.pronunciamientos} pronunciamiento(s). El contraste ya los cuenta.`)
      alGuardar()
    } catch (e) { avisar(String((e as Error)?.message ?? e), true) } finally { setOcupado(false) }
  }
  const ponerLeido = (i: number, cambios: Partial<Leido & { va: boolean }>) => setLeidos((l) => l && l.map((p, j) => (j === i ? { ...p, ...cambios } : p)))
  const campo = { size: 'small' as const, fullWidth: true }
  return (
    <Dialog open onClose={alCerrar} fullWidth maxWidth="md" fullScreen={angosta}>
      <DialogTitle>{leidos ? `Revise los ${leidos.length} pronunciamientos` : 'Cargar lo que dijo una autoridad'}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, pt: '8px !important' }}>
        {ocupado && <LinearProgress />}
        {!leidos && (
          <>
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 1.25 }}>
              <TextField {...campo} label="Quién habla (la autoridad)" value={f.autoridad} onChange={(e) => poner('autoridad', e.target.value)} autoFocus
                helperText="En un acta con oradores, cada uno sale con su nombre." />
              <TextField {...campo} label="Cargo" value={f.cargo} onChange={(e) => poner('cargo', e.target.value)} placeholder="Ministro de Economía y Finanzas" />
              <TextField {...campo} label="Entidad" value={f.entidad} onChange={(e) => poner('entidad', e.target.value)} />
              <TextField {...campo} type="date" label="Fecha" InputLabelProps={{ shrink: true }} value={f.fecha} onChange={(e) => poner('fecha', e.target.value)} />
              <TextField {...campo} label="Sesión o evento" value={f.evento} onChange={(e) => poner('evento', e.target.value)} placeholder="Sustentación del pliego ante la Comisión de Presupuesto"
                sx={{ gridColumn: { sm: '1 / -1' } }} />
              <TextField {...campo} label="Medio (dónde se transmitió o publicó)" value={f.medio} onChange={(e) => poner('medio', e.target.value)} />
              <TextField {...campo} label="Enlace (URL)" value={f.url} onChange={(e) => poner('url', e.target.value)} inputProps={{ inputMode: 'url' }} />
            </Box>
            <Segmentado valor={f.clase} alElegir={(v) => poner('clase', v)} opciones={CLASES_CARGA} etiqueta="Qué es" />
            <TextField {...campo} label="Pegue la transcripción o el texto del documento" multiline minRows={angosta ? 8 : 10} maxRows={20} value={f.texto}
              onChange={(e) => poner('texto', e.target.value)} />
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
              <Button onClick={() => entrada.current?.click()} disabled={ocupado} sx={{ minHeight: 44 }}>Subir un archivo</Button>
              <input ref={entrada} type="file" hidden accept=".pdf,.docx,.odt,.txt,.srt,.vtt,.md"
                onChange={(e) => { const a = e.target.files?.[0]; if (a) void subir(a); e.target.value = '' }} />
              {f.archivo && <Typography variant="body2" color="text.secondary">{f.archivo}</Typography>}
              <FormControlLabel sx={{ ml: 'auto' }} control={<Checkbox size="small" checked={todo} onChange={(e) => setTodo(e.target.checked)} />}
                label={<Typography variant="body2">También lo que no toca la agenda</Typography>} />
            </Box>
          </>
        )}
        {leidos && leidos.map((p, i) => (
          <Box key={i} sx={{ p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider', bgcolor: p.va ? 'background.paper' : 'action.hover', opacity: p.va ? 1 : 0.6,
            display: 'flex', flexDirection: 'column', gap: 1 }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Checkbox checked={p.va} onChange={(e) => ponerLeido(i, { va: e.target.checked })} inputProps={{ 'aria-label': 'Guardar este pronunciamiento' }} sx={{ p: 0.5 }} />
              <TextField size="small" variant="standard" value={p.autoridad} onChange={(e) => ponerLeido(i, { autoridad: e.target.value })} sx={{ flex: 1 }}
                inputProps={{ 'aria-label': 'Quién lo dijo' }} />
              {p.minuto && <Typography variant="caption" color="text.secondary">{p.minuto}</Typography>}
            </Box>
            <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>{p.texto}</Typography>
            <Typography variant="caption" sx={{ color: COLOR_TONO[TONO[p.postura] ?? 'neutro'] }}>
              {POSTURAS[p.postura]}{p.evidencia ? ` (${p.evidencia})` : ''}{p.montos.length ? ` · S/ ${p.montos.map((m) => m.toLocaleString('es-PE')).join('; ')}` : ''}
            </Typography>
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '2fr 1fr' }, gap: 1 }}>
              <ElegirTipos agenda={agenda} valor={p.tipos} alCambiar={(v) => ponerLeido(i, { tipos: v })} />
              <ElegirPostura valor={p.postura} alCambiar={(v) => ponerLeido(i, { postura: v })} />
            </Box>
            <Typography variant="caption" color="text.secondary">{p.tipos.map((t) => nombres[t] ?? t).join(', ')}</Typography>
          </Box>
        ))}
      </DialogContent>
      <DialogActions>
        {leidos ? <Button onClick={() => setLeidos(null)}>Volver al texto</Button> : <Button onClick={alCerrar}>Cancelar</Button>}
        <Box sx={{ flex: 1 }} />
        {leidos
          ? <Button variant="contained" onClick={() => void guardar()} disabled={ocupado || !leidos.some((p) => p.va)}>Guardar {leidos.filter((p) => p.va).length}</Button>
          : <Button variant="contained" onClick={() => void leer()} disabled={ocupado || !f.texto.trim()}>Leer</Button>}
      </DialogActions>
    </Dialog>
  )
}

function EscribirDialogo({ agenda, alCerrar, alGuardar, avisar }: { agenda: DetalleAgenda; alCerrar: () => void; alGuardar: () => void; avisar: (t: string, e?: boolean) => void }) {
  const [f, setF] = useState({ autoridad: '', cargo: '', entidad: '', fecha: hoyIso(), minuto: '', texto: '' })
  const [ocupado, setOcupado] = useState(false)
  const guardar = async () => {
    setOcupado(true)
    try { await api(`/api/entradas/agendas/${agenda.id}/pronunciamientos`, { method: 'POST', body: JSON.stringify(f) }); avisar('Guardado; la regla leyó sus tipos y su postura.'); alGuardar() }
    catch (e) { avisar(String((e as Error)?.message ?? e), true) } finally { setOcupado(false) }
  }
  const poner = (k: keyof typeof f, v: string) => setF((x) => ({ ...x, [k]: v }))
  return (
    <Dialog open onClose={alCerrar} fullWidth maxWidth="sm">
      <DialogTitle>Escribir lo que dijo una autoridad</DialogTitle>
      <DialogContent sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 1.25, pt: '8px !important' }}>
        <TextField size="small" label="Quién lo dijo" value={f.autoridad} onChange={(e) => poner('autoridad', e.target.value)} autoFocus />
        <TextField size="small" label="Cargo" value={f.cargo} onChange={(e) => poner('cargo', e.target.value)} />
        <TextField size="small" label="Entidad" value={f.entidad} onChange={(e) => poner('entidad', e.target.value)} />
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
          <TextField size="small" type="date" label="Fecha" InputLabelProps={{ shrink: true }} value={f.fecha} onChange={(e) => poner('fecha', e.target.value)} />
          <TextField size="small" label="Minuto" value={f.minuto} onChange={(e) => poner('minuto', e.target.value)} placeholder="01:23:45" />
        </Box>
        <TextField size="small" label="Lo que dijo" multiline minRows={4} value={f.texto} onChange={(e) => poner('texto', e.target.value)} sx={{ gridColumn: '1 / -1' }} />
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar}>Cancelar</Button>
        <Button variant="contained" onClick={() => void guardar()} disabled={ocupado || !f.texto.trim() || !f.autoridad.trim()}>Guardar</Button>
      </DialogActions>
    </Dialog>
  )
}

function EditarDialogo({ agenda, p, alCerrar, alGuardar, avisar }: { agenda: DetalleAgenda; p: Pronunciamiento; alCerrar: () => void; alGuardar: () => void; avisar: (t: string, e?: boolean) => void }) {
  const [tipos, setTipos] = useState(p.tipos)
  const [postura, setPostura] = useState(p.postura)
  const [autoridad, setAutoridad] = useState(p.autoridad)
  const [cargo, setCargo] = useState(p.cargo)
  const guardar = async () => {
    try {
      await api(`/api/entradas/agendas/${agenda.id}/pronunciamientos/${p.id}`, { method: 'PUT', body: JSON.stringify({ tipos, postura, autoridad, cargo }) })
      alGuardar()
    } catch (e) { avisar(String((e as Error)?.message ?? e), true) }
  }
  const quitar = async () => {
    if (!(await confirmar('¿Quitar este pronunciamiento?', { aceptar: 'Quitar', peligro: true }))) return
    try { await api(`/api/entradas/agendas/${agenda.id}/pronunciamientos/${p.id}`, { method: 'DELETE' }); alGuardar() } catch (e) { avisar(String((e as Error)?.message ?? e), true) }
  }
  return (
    <Dialog open onClose={alCerrar} fullWidth maxWidth="sm">
      <DialogTitle sx={{ pb: 0.5 }}>{p.autoridad || 'Pronunciamiento'}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, pt: '8px !important' }}>
        <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>{p.texto}</Typography>
        {p.referencia && <Typography variant="caption" color="text.secondary">{p.referencia}{p.minuto ? `, ${p.minuto}` : ''}</Typography>}
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 1.25 }}>
          <TextField size="small" label="Quién lo dijo" value={autoridad} onChange={(e) => setAutoridad(e.target.value)} />
          <TextField size="small" label="Cargo" value={cargo} onChange={(e) => setCargo(e.target.value)} />
          <ElegirTipos agenda={agenda} valor={tipos} alCambiar={setTipos} />
          <ElegirPostura valor={postura} alCambiar={setPostura} />
        </Box>
      </DialogContent>
      <DialogActions>
        <Button color="error" onClick={() => void quitar()}>Quitar</Button>
        <Box sx={{ flex: 1 }} />
        <Button onClick={alCerrar}>Cancelar</Button>
        <Button variant="contained" onClick={() => void guardar()} disabled={!tipos.length}>Guardar</Button>
      </DialogActions>
    </Dialog>
  )
}
