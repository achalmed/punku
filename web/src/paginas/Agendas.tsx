/**
 * LAS AGENDAS DE PEDIDOS de la Mesa de Partes (2026-11-18; `punku/agendas.py`, `/api/entradas/agendas/…`), en
 * `/recibidos?vista=agendas`.
 *
 * Edison: «un consolidado de todos los tipos de pedido relacionados al presupuesto público 2027 de todos los gremios u
 * organizaciones que nos mandaron a Mesa de Partes, para luego contrastar con la oralización que están haciendo los
 * ministros y altos funcionarios… que la Mesa de Partes pueda identificar ello con etiquetas, de manera que más adelante
 * también nos pueda servir para otros casos similares». Sin `?agenda=`, la lista de agendas (la del Presupuesto del año
 * nace sola); con ella, cuatro pestañas (`?pestana=`):
 *   - Pedidos: lo que piden, por tipo; lo que la regla solo vio en el documento queda «por revisar»; una persona incluye,
 *     excluye (con su motivo) o corrige los tipos, y la regla no vuelve a tocarlo.
 *   - Autoridades: «Cargar lo que dijo una autoridad» (pegar la transcripción o subir el acta, leerla en pronunciamientos,
 *     revisarlos y guardarlos con su fuente APA) y lo ya cargado.
 *   - Contraste: por tipo, por pedido y la matriz autoridad × tipo, con su Excel.
 *   - Regla: el nombre, la etiqueta, el año, la ventana, las palabras y los tipos de pedido con sus señales.
 */
import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import LinearProgress from '@mui/material/LinearProgress'
import Snackbar from '@mui/material/Snackbar'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import { FICHA, FICHA_MENOR, FranjaTitulo, ListaCatalogo, Marco, PALETA, VacioFicha, api, confirmar } from '@qillqa/tiqsi'
import { Segmentado } from '../componentes/entradas/estilo'
import PedidosAgenda from '../componentes/agendas/PedidosAgenda'
import AutoridadesAgenda from '../componentes/agendas/AutoridadesAgenda'
import ContrasteAgenda from '../componentes/agendas/ContrasteAgenda'
import { aLineas, deLineas, resumenAgenda, type Agenda, type DetalleAgenda, type TipoPedido } from '../componentes/agendas/agendas'
import { opcionesMesa } from './opciones'

type Pestana = 'pedidos' | 'autoridades' | 'contraste' | 'regla'
const PESTANAS: { v: Pestana; t: string }[] = [
  { v: 'pedidos', t: 'Pedidos' }, { v: 'autoridades', t: 'Autoridades' }, { v: 'contraste', t: 'Contraste' }, { v: 'regla', t: 'Regla' },
]

export default function Agendas() {
  const [consulta, setConsulta] = useSearchParams()
  const aid = Number(consulta.get('agenda') || 0)
  const pestana = (consulta.get('pestana') as Pestana) || 'pedidos'
  const [agendas, setAgendas] = useState<Agenda[] | null>(null)
  const [detalle, setDetalle] = useState<DetalleAgenda | null>(null)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState<{ texto: string; error?: boolean } | null>(null)
  const [vuelta, setVuelta] = useState(0)
  const ir = (cambios: Record<string, string>) => {
    const c = new URLSearchParams(consulta)
    c.set('vista', 'agendas')
    for (const [k, v] of Object.entries(cambios)) { if (v) c.set(k, v); else c.delete(k) }
    setConsulta(c)
  }
  const avisar = useCallback((texto: string, esError = false) => setAviso({ texto, error: esError }), [])
  const recargar = useCallback(() => setVuelta((n) => n + 1), [])

  useEffect(() => {
    setError('')
    api<{ agendas: Agenda[] }>('/api/entradas/agendas').then((r) => setAgendas(r.agendas)).catch((e) => setError(String(e?.message ?? e)))
  }, [vuelta])
  useEffect(() => {
    if (!aid) { setDetalle(null); return }
    api<DetalleAgenda>(`/api/entradas/agendas/${aid}`).then(setDetalle).catch((e) => setError(String(e?.message ?? e)))
  }, [aid, vuelta])

  const resumen = agendas?.find((a) => a.id === aid)
  return (
    <Marco modulo="recibidos" fondo={PALETA.fondo} opciones={opcionesMesa('agendas', (v) => setConsulta(new URLSearchParams(v ? { vista: v } : {})))}
      titulo={detalle ? detalle.nombre : undefined} alVolver={aid ? () => ir({ agenda: '', pestana: '' }) : undefined}>
      <Box sx={{ maxWidth: 1180, width: '100%', mx: 'auto', px: { xs: 1.5, sm: 2.5 }, py: { xs: 1.5, sm: 2 }, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}
        {!agendas && !error && <LinearProgress />}
        {agendas && !aid && <ListaDeAgendas agendas={agendas} alElegir={(id) => ir({ agenda: String(id), pestana: '' })} alCrear={(id) => { recargar(); ir({ agenda: String(id), pestana: 'regla' }) }} avisar={avisar} />}
        {aid > 0 && detalle && (
          <>
            {/* La franja de título (el mosaico, 2026-12-13): la agenda con sus cifras y, a la derecha, sus pestañas. */}
            <FranjaTitulo rotulo={detalle.anio ? `Agenda de pedidos · ${detalle.anio}` : 'Agenda de pedidos'} titulo={detalle.nombre}
              nota={detalle.etiqueta ? `Etiqueta «${detalle.etiqueta}»` : undefined}
              contexto={resumen ? [
                { n: resumen.incluidos ?? 0, texto: 'pedidos', uno: 'pedido', siempre: true },
                { n: resumen.posibles ?? 0, texto: 'por revisar', alPulsar: pestana === 'pedidos' ? undefined : () => ir({ pestana: '' }) },
                { n: resumen.pronunciamientos ?? 0, texto: 'pronunciamientos', uno: 'pronunciamiento', siempre: true, alPulsar: pestana === 'autoridades' ? undefined : () => ir({ pestana: 'autoridades' }) },
              ] : []}>
              <Segmentado<Pestana> valor={pestana} opciones={PESTANAS} alElegir={(v) => ir({ pestana: v === 'pedidos' ? '' : v })} etiqueta="Pestañas de la agenda" />
            </FranjaTitulo>
            {pestana === 'pedidos' && <PedidosAgenda agenda={detalle} vuelta={vuelta} alCambiar={recargar} avisar={avisar} />}
            {pestana === 'autoridades' && <AutoridadesAgenda agenda={detalle} vuelta={vuelta} alCambiar={recargar} avisar={avisar} />}
            {pestana === 'contraste' && <ContrasteAgenda agenda={detalle} vuelta={vuelta} alIrA={(p) => ir({ pestana: p })} />}
            {pestana === 'regla' && <ReglaAgenda agenda={detalle} alGuardar={() => { recargar(); ir({ pestana: '' }) }} alRetirar={() => { recargar(); ir({ agenda: '', pestana: '' }) }} avisar={avisar} />}
          </>
        )}
      </Box>
      <Snackbar open={Boolean(aviso)} autoHideDuration={5000} onClose={() => setAviso(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        <Alert severity={aviso?.error ? 'error' : 'success'} onClose={() => setAviso(null)} variant="filled">{aviso?.texto}</Alert>
      </Snackbar>
    </Marco>
  )
}

function ListaDeAgendas({ agendas, alElegir, alCrear, avisar }: {
  agendas: Agenda[]; alElegir: (id: number) => void; alCrear: (id: number) => void; avisar: (t: string, e?: boolean) => void
}) {
  const [nueva, setNueva] = useState<{ nombre: string; anio: string; palabras: string } | null>(null)
  const crear = async () => {
    if (!nueva) return
    try {
      const a = await api<Agenda>('/api/entradas/agendas', { method: 'POST', body: JSON.stringify({ nombre: nueva.nombre, anio: nueva.anio, palabras: deLineas(nueva.palabras) }) })
      setNueva(null)
      alCrear(a.id)
    } catch (e) { avisar(String((e as Error)?.message ?? e), true) }
  }
  return (
    <>
      {/* La franja de título (el mosaico, 2026-12-13): cuántas agendas hay y lo que reúnen entre todas. */}
      <FranjaTitulo titulo="Agendas de pedidos" vacio="Aún no hay agendas"
        contexto={[
          { n: agendas.length, texto: 'agendas', uno: 'agenda' },
          { n: agendas.reduce((s, a) => s + (a.incluidos ?? 0), 0), texto: 'pedidos', uno: 'pedido' },
          { n: agendas.reduce((s, a) => s + (a.posibles ?? 0), 0), texto: 'por revisar' },
          { n: agendas.reduce((s, a) => s + (a.pronunciamientos ?? 0), 0), texto: 'pronunciamientos', uno: 'pronunciamiento' },
        ]}>
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => setNueva({ nombre: '', anio: '', palabras: '' })} sx={{ minHeight: 44, borderRadius: 999, px: 2, whiteSpace: 'nowrap' }}>Nueva agenda</Button>
      </FranjaTitulo>
      <Typography variant="body2" color="text.secondary" sx={{ px: { xs: 0.5, sm: 1 } }}>
        Un asunto público con su tiempo: lo que piden gremios, organizaciones y entidades, y lo que dicen de ello las autoridades.
      </Typography>
      <Box sx={{ ...FICHA, p: { xs: 1, sm: 1.5 } }}>
        {agendas.length
          ? <ListaCatalogo items={agendas.map((a) => ({ clave: String(a.id), titulo: a.nombre, descripcion: resumenAgenda(a), meta: a.anio || undefined }))}
              alElegir={(i) => alElegir(Number(i.clave))} />
          : <VacioFicha icono={<AddIcon />} titulo="Sin agendas" texto="Cree una para reunir los pedidos de un asunto."
              accion={<Button variant="outlined" color="inherit" onClick={() => setNueva({ nombre: '', anio: '', palabras: '' })} sx={{ borderRadius: 999 }}>Nueva agenda</Button>} />}
      </Box>
      <Dialog open={Boolean(nueva)} onClose={() => setNueva(null)} fullWidth maxWidth="sm">
        <DialogTitle>Nueva agenda</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, pt: '8px !important' }}>
          <TextField size="small" label="Nombre" autoFocus value={nueva?.nombre ?? ''} placeholder="Crédito suplementario 2026"
            onChange={(e) => setNueva((x) => x && { ...x, nombre: e.target.value })} />
          <TextField size="small" label="Año (si tiene)" value={nueva?.anio ?? ''} inputProps={{ inputMode: 'numeric', maxLength: 4 }}
            onChange={(e) => setNueva((x) => x && { ...x, anio: e.target.value })} />
          <TextField size="small" label="Palabras que la reconocen (una por línea)" multiline minRows={3} value={nueva?.palabras ?? ''}
            placeholder={'credito suplementario\nmodificacion presupuestaria'} onChange={(e) => setNueva((x) => x && { ...x, palabras: e.target.value })}
            helperText="Después, en «Regla», sus tipos de pedido y su ventana de fechas." />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setNueva(null)}>Cancelar</Button>
          <Button variant="contained" onClick={() => void crear()} disabled={!nueva?.nombre.trim() || !deLineas(nueva?.palabras ?? '').length}>Crear</Button>
        </DialogActions>
      </Dialog>
    </>
  )
}

/** La regla de la agenda: lo que la reconoce y sus tipos de pedido con sus señales (una por línea). */
function ReglaAgenda({ agenda, alGuardar, alRetirar, avisar }: { agenda: DetalleAgenda; alGuardar: () => void; alRetirar: () => void; avisar: (t: string, e?: boolean) => void }) {
  const [f, setF] = useState(() => ({ nombre: agenda.nombre, etiqueta: agenda.etiqueta, descripcion: agenda.descripcion, anio: agenda.anio, desde: agenda.desde,
    hasta: agenda.hasta, palabras: aLineas(agenda.palabras), tipos_documentales: aLineas(agenda.tipos_documentales),
    tipos: agenda.tipos.map((t) => ({ clave: t.clave, nombre: t.nombre, senales: aLineas(t.senales) })) }))
  const [ocupado, setOcupado] = useState(false)
  const poner = (k: string, v: string) => setF((x) => ({ ...x, [k]: v }))
  const ponerTipo = (i: number, k: keyof TipoPedido, v: string) => setF((x) => ({ ...x, tipos: x.tipos.map((t, j) => (j === i ? { ...t, [k]: v } : t)) }))
  const guardar = async () => {
    setOcupado(true)
    try {
      await api(`/api/entradas/agendas/${agenda.id}`, { method: 'PUT', body: JSON.stringify({ ...f, palabras: deLineas(f.palabras), tipos_documentales: deLineas(f.tipos_documentales),
        tipos: f.tipos.filter((t) => t.nombre.trim()).map((t) => ({ clave: t.clave, nombre: t.nombre, senales: deLineas(t.senales) })) }) })
      avisar('Regla guardada. En «Pedidos», «Buscar en lo recibido» la aplica a lo ya registrado.')
      alGuardar()
    } catch (e) { avisar(String((e as Error)?.message ?? e), true) } finally { setOcupado(false) }
  }
  const retirar = async () => {
    if (!(await confirmar(`¿Retirar la agenda «${agenda.nombre}»? Deja de aplicarse al registrar; sus pedidos y pronunciamientos se conservan.`, { aceptar: 'Retirar', peligro: true }))) return
    try { await api(`/api/entradas/agendas/${agenda.id}`, { method: 'DELETE' }); alRetirar() } catch (e) { avisar(String((e as Error)?.message ?? e), true) }
  }
  const campo = { size: 'small' as const, fullWidth: true }
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, maxWidth: 820 }}>
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '2fr 1fr' }, gap: 1.25 }}>
        <TextField {...campo} label="Nombre" value={f.nombre} onChange={(e) => poner('nombre', e.target.value)} />
        <TextField {...campo} label="Año (si tiene)" value={f.anio} onChange={(e) => poner('anio', e.target.value)} inputProps={{ inputMode: 'numeric', maxLength: 4 }} />
        <TextField {...campo} label="Etiqueta que pone en lo recibido" value={f.etiqueta} onChange={(e) => poner('etiqueta', e.target.value)} />
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
          <TextField {...campo} type="date" label="Desde" InputLabelProps={{ shrink: true }} value={f.desde} onChange={(e) => poner('desde', e.target.value)} />
          <TextField {...campo} type="date" label="Hasta" InputLabelProps={{ shrink: true }} value={f.hasta} onChange={(e) => poner('hasta', e.target.value)} />
        </Box>
      </Box>
      <TextField {...campo} label="Descripción" multiline minRows={2} value={f.descripcion} onChange={(e) => poner('descripcion', e.target.value)} />
      <TextField {...campo} label="Palabras que la reconocen (una por línea; «*» al final para lo que empieza así)" multiline minRows={3} value={f.palabras}
        onChange={(e) => poner('palabras', e.target.value)} helperText="Entra lo que dice una de estas palabras y pide algo (solicitar, incorporar, priorizar…) en el asunto, y trae el año." />
      <TextField {...campo} label="Tipos documentales que bastan (claves, una por línea)" multiline minRows={1} value={f.tipos_documentales}
        onChange={(e) => poner('tipos_documentales', e.target.value)} />
      <Typography sx={{ fontWeight: 600, mt: 0.5 }}>Tipos de pedido</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mt: -1 }}>Cada uno con sus señales; lo que no encaja en ninguno va a «Otros pedidos».</Typography>
      {f.tipos.map((t, i) => (
        <Box key={i} sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr auto', sm: '1fr 2fr auto' }, gap: 1, alignItems: 'start', ...FICHA_MENOR, p: 1.5 }}>
          <TextField {...campo} label="Tipo" value={t.nombre} onChange={(e) => ponerTipo(i, 'nombre', e.target.value)} />
          <TextField {...campo} label="Señales (una por línea)" multiline minRows={2} maxRows={6} value={t.senales} onChange={(e) => ponerTipo(i, 'senales', e.target.value)}
            sx={{ gridColumn: { xs: '1 / -1', sm: 'auto' }, gridRow: { xs: 2, sm: 'auto' } }} />
          <IconButton aria-label={`Quitar el tipo ${t.nombre}`} onClick={() => setF((x) => ({ ...x, tipos: x.tipos.filter((_, j) => j !== i) }))} sx={{ width: 44, height: 44 }}>
            <DeleteOutlineIcon />
          </IconButton>
        </Box>
      ))}
      <Box><Button startIcon={<AddIcon />} onClick={() => setF((x) => ({ ...x, tipos: [...x.tipos, { clave: '', nombre: '', senales: '' }] }))}>Agregar un tipo</Button></Box>
      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center', pt: 1 }}>
        <Button variant="contained" onClick={() => void guardar()} disabled={ocupado || !f.nombre.trim()} sx={{ minHeight: 44 }}>Guardar la regla</Button>
        <Box sx={{ flex: 1 }} />
        <Button color="error" onClick={() => void retirar()} sx={{ minHeight: 44 }}>Retirar la agenda</Button>
      </Box>
    </Box>
  )
}
