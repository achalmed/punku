/**
 * EL LABORATORIO DEL PRESUPUESTO (2026-11-12; `POST /api/entradas/presupuesto/…`, punku/presupuesto.py).
 *
 * Edison: «un consolidado del presupuesto 2027 como un verdadero laboratorio, igual que el de inversión: reúne esos pedidos
 * (entidad, artículo propuesto, monto, sustento, oficio de origen) y genera el oficio a la Comisión de Presupuesto… una
 * tabla de ayuda memoria para el diputado: oficio, entidad que solicita, articulado, monto, estado, para leer en su
 * intervención (PDF breve y vista en celular)».
 *
 * Con las fichas de la tabla del consolidado (las que no son pedidos de articulado se ignoran):
 *   - los indicadores (artículos, entidades, monto pedido, listos para oficiar) y lo que falta (sin texto, sin monto);
 *   - por entidad y por estado, en lista ordenada con su barra (tocar una fila la abre; «Filtrar» filtra el consolidado);
 *   - «Oficio a la Comisión de Presupuesto»: el modelo, el asunto y los párrafos; el ARTICULADO lo pone el sistema;
 *   - «Ayuda memoria»: una tarjeta grande por pedido para leer en la sesión, el guion de corrido, el PDF breve y el Excel;
 *     tras la sesión, «Marcar oralizados».
 */
import { useEffect, useMemo, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Collapse from '@mui/material/Collapse'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { ListaCatalogo, PALETA, api, descargarExcel, token } from '@qillqa/tiqsi'
import { rutaDe } from '../entradas/apoyo'
import { montoCorto } from './LaboratorioCui'
import { Tarjeta } from './TableroCuis'
import { ESTADOS_PEDIDO, guion, resumen, type AyudaMemoria, type GrupoPresupuesto, type TableroPresupuesto } from './presupuesto'

const BARRA = PALETA.acento

export default function LaboratorioPresupuesto({ ids, alAbrirFicha, alFiltrar, alAvisar, alCrear }: {
  /** Los ids de las fichas de la tabla, en su orden (el del oficio y el de la ayuda memoria). */
  ids: number[]
  alAbrirFicha?: (id: number) => void
  /** Filtrar el consolidado por un valor (`campo` de la fuente: `datos_entidad_solicitante`, `datos_estado_pedido`). */
  alFiltrar?: (campo: string, valor: string) => void
  alAvisar: (texto: string, error?: boolean) => void
  /** El borrador del oficio quedó creado: abrirlo en Gestión documental. */
  alCrear?: (documentoId: number, ruta: string | null) => void
}) {
  const [t, setT] = useState<TableroPresupuesto | null>(null)
  const [error, setError] = useState('')
  const [abierta, setAbierta] = useState<string | null>(null)
  const [oficio, setOficio] = useState(false)
  const [ayuda, setAyuda] = useState(false)
  const [vuelta, setVuelta] = useState(0)
  const clave = ids.join(',')
  useEffect(() => {
    setError('')
    if (!ids.length) { setT(null); return }
    api<TableroPresupuesto>('/api/entradas/presupuesto/tablero', { method: 'POST', body: JSON.stringify({ ids: ids.slice(0, 300) }) })
      .then(setT).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo armar el laboratorio.'))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave, vuelta])
  // Los de la tabla que son pedidos de articulado, en su orden.
  const elegidos = useMemo(() => { const s = new Set((t?.filas ?? []).map((f) => f.id)); return ids.filter((i) => s.has(i)) }, [t, ids])
  const nombres = useMemo(() => new Map((t?.filas ?? []).map((f) => [f.id, f])), [t])
  if (error) return <Alert severity="warning">{error}</Alert>
  if (!t) return ids.length ? <LinearProgress /> : null
  if (!t.n) return <Typography variant="body2" color="text.secondary">No hay pedidos de articulado para el Presupuesto en esta tabla.</Typography>

  const lista = (grupos: GrupoPresupuesto[], campo: string, filtrarCampo: string, ver: (f: { entidad: string; estado: string }) => string) => {
    const max = Math.max(1, ...grupos.map((g) => g.monto || g.n))
    return grupos.map((g) => {
      const k = `${campo}:${g.valor}`
      const suyos = t.filas.filter((f) => ver(f) === g.valor)
      return (
        <Box key={k} sx={{ borderTop: '1px solid', borderColor: 'divider' }}>
          <ButtonBase onClick={() => setAbierta((x) => (x === k ? null : k))} aria-expanded={abierta === k}
            sx={{ display: 'block', width: '100%', textAlign: 'left', py: 0.75, px: 0.5, borderRadius: 1, '&:hover': { bgcolor: 'action.hover' } }}>
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
              <Typography variant="body2" sx={{ flex: 1, minWidth: 0, fontWeight: 600, fontStyle: g.valor === '(sin dato)' ? 'italic' : 'normal' }} noWrap>{g.etiqueta}</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>
                {g.n} artículo{g.n === 1 ? '' : 's'}{g.monto ? ` · ${montoCorto(g.monto)}` : ''}
              </Typography>
              <ExpandMoreIcon fontSize="small" sx={{ color: 'text.secondary', transform: abierta === k ? 'rotate(180deg)' : 'none', transition: '.2s' }} />
            </Box>
            <Box sx={{ height: 8, mt: 0.5, borderRadius: 2, bgcolor: 'action.hover', overflow: 'hidden' }}>
              <Box sx={{ height: '100%', width: `${((g.monto || g.n) / max) * 100}%`, bgcolor: BARRA, opacity: 0.6, borderRadius: 2 }} />
            </Box>
          </ButtonBase>
          <Collapse in={abierta === k} unmountOnExit>
            {alFiltrar && g.valor !== '(sin dato)' && (
              <ButtonBase onClick={() => alFiltrar(filtrarCampo, g.valor)} sx={{ ml: 2.5, mb: 0.5, px: 1, py: 0.25, borderRadius: 1, color: 'primary.main', fontSize: 13, fontWeight: 600 }}>
                Filtrar el consolidado por «{g.etiqueta}»
              </ButtonBase>
            )}
            <Box sx={{ pl: 2.5, pb: 0.75 }}>
              {suyos.map((f) => (
                <ButtonBase key={f.id} onClick={() => alAbrirFicha?.(f.id)} disabled={!alAbrirFicha}
                  sx={{ display: 'flex', width: '100%', justifyContent: 'flex-start', textAlign: 'left', gap: 1, py: 0.35, borderRadius: 1, '&:hover': { bgcolor: 'action.hover' } }}>
                  <Typography variant="caption" noWrap sx={{ minWidth: 0, flex: 1 }}>{f.titulo}</Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>{f.monto !== null ? montoCorto(f.monto) : 'sin monto'}</Typography>
                </ButtonBase>
              ))}
            </Box>
          </Collapse>
        </Box>
      )
    })
  }
  const faltan = [
    t.faltan.sin_texto.length ? `${t.faltan.sin_texto.length} sin el texto del artículo` : '',
    t.faltan.sin_monto.length ? `${t.faltan.sin_monto.length} sin monto` : '',
    t.faltan.sin_entidad.length ? `${t.faltan.sin_entidad.length} sin entidad` : '',
  ].filter(Boolean)

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Typography variant="body2" color="text.secondary">
        {resumen(t)} · {t.recibidos} recibido{t.recibidos === 1 ? '' : 's'}{t.anios.length ? ` · Presupuesto ${t.anios.join(', ')}` : ''}
      </Typography>
      <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', sm: 'repeat(4, minmax(0, 1fr))' } }}>
        <Tarjeta etiqueta="Artículos pedidos" valor={String(t.n)} detalle={`${t.entidades} entidad${t.entidades === 1 ? '' : 'es'}`} />
        <Tarjeta etiqueta="Monto pedido" valor={t.monto_total ? montoCorto(t.monto_total) : 'sin monto'} detalle={`en ${t.n_con_monto} de ${t.n}`} />
        <Tarjeta etiqueta="Listos para oficiar" valor={String(t.listos)} detalle="con texto y entidad" barra={(t.listos / t.n) * 100} />
        <Tarjeta etiqueta="Oralizados" valor={String(t.por_estado.find((g) => g.valor === 'oralizado')?.n ?? 0)} detalle="en la sesión de la comisión" />
      </Box>
      {faltan.length > 0 && (
        <Alert severity="info" sx={{ py: 0 }}>
          Falta completar en la ficha: {faltan.join(' · ')}. El oficio los lleva con su título y el aviso de completarlos; nada se inventa.
        </Alert>
      )}
      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
        <Button variant="contained" disableElevation onClick={() => setOficio(true)}>Oficio a la Comisión de Presupuesto</Button>
        <Button variant="outlined" onClick={() => setAyuda(true)}>Ayuda memoria</Button>
      </Box>
      <Box>
        <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>Por entidad que lo pide</Typography>
        {lista(t.por_entidad, 'entidad', 'datos_entidad_solicitante', (f) => f.entidad || '(sin dato)')}
      </Box>
      <Box>
        <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>Por estado del pedido</Typography>
        {lista(t.por_estado, 'estado', 'datos_estado_pedido', (f) => f.estado)}
      </Box>
      <OficioPresupuesto abierto={oficio} ids={elegidos} alCerrar={() => setOficio(false)} alAvisar={alAvisar}
        alCrear={(id, ruta) => { setOficio(false); setVuelta((v) => v + 1); alCrear?.(id, ruta) }} />
      <AyudaMemoriaDialogo abierto={ayuda} ids={elegidos} alCerrar={() => setAyuda(false)} alAvisar={alAvisar}
        alCambiar={() => setVuelta((v) => v + 1)} nombre={(id) => nombres.get(id)?.titulo ?? ''} />
    </Box>
  )
}

interface ModeloPresupuesto {
  clave: string; nombre: string; descripcion: string; asunto: string; referencia: string; entidad: string; cargo: string
  destinatario: string; con_copia: string; antes: string[]; despues: string[]; sugerido: boolean
}
interface Modelos { modelos: ModeloPresupuesto[]; proyecto_ley: string; anio: string; articulado: (string | { negrita: string })[] }
interface Borrador extends Omit<ModeloPresupuesto, 'antes' | 'despues'> { antes: string; despues: string }

/** El oficio con el articulado: el número del proyecto de ley (si se sabe), el modelo y el borrador para revisar. */
function OficioPresupuesto({ abierto, ids, alCerrar, alCrear, alAvisar }: {
  abierto: boolean; ids: number[]; alCerrar: () => void
  alCrear: (documentoId: number, ruta: string | null) => void; alAvisar: (texto: string, error?: boolean) => void
}) {
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))
  const [pl, setPl] = useState('')
  const [datos, setDatos] = useState<Modelos | null>(null)
  const [borrador, setBorrador] = useState<Borrador | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')
  const pedir = async (proyecto: string) => {
    setOcupado(true); setError('')
    try {
      const r = await api<Modelos>('/api/entradas/presupuesto/modelos-oficio', { method: 'POST', body: JSON.stringify({ ids, proyecto_ley: proyecto }) })
      setDatos(r); setPl(r.proyecto_ley)
    } catch (e) { setError(e instanceof Error ? e.message : 'No se pudieron leer los modelos.') } finally { setOcupado(false) }
  }
  useEffect(() => {
    if (!abierto) return
    setBorrador(null); setDatos(null); setPl('')
    if (ids.length) void pedir('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto])
  const crear = async () => {
    if (!borrador) return
    setOcupado(true)
    const partes = (x: string) => x.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean)
    try {
      const r = await api<{ id: number }>('/api/entradas/presupuesto/oficio', { method: 'POST', body: JSON.stringify({
        ids, modelo: borrador.clave, asunto: borrador.asunto, destinatario: borrador.destinatario, cargo: borrador.cargo, entidad: borrador.entidad,
        referencia: borrador.referencia, con_copia: borrador.con_copia, antes: partes(borrador.antes), despues: partes(borrador.despues) }) })
      alAvisar(`Borrador creado con ${ids.length} artículo${ids.length === 1 ? '' : 's'}, vinculado a cada pedido. Revíselo antes de generarlo.`)
      alCrear(r.id, rutaDe(`doc:${r.id}`))
    } catch (e) { alAvisar(e instanceof Error ? e.message : 'No se pudo crear el borrador.', true) } finally { setOcupado(false) }
  }
  const campo = (clave: keyof Borrador, etiqueta: string, extra: Record<string, unknown> = {}) => borrador && (
    <TextField size="small" label={etiqueta} value={String(borrador[clave] ?? '')} fullWidth onChange={(e) => setBorrador({ ...borrador, [clave]: e.target.value })} {...extra} />
  )
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm" fullScreen={celular}>
      <DialogTitle sx={{ pb: 0.5 }}>
        {borrador ? borrador.nombre : 'Oficio a la Comisión de Presupuesto'}
        <Typography variant="body2" color="text.secondary">{ids.length} artículo{ids.length === 1 ? '' : 's'}, en el orden de la tabla</Typography>
      </DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, pt: '8px !important', '& > *': { flexShrink: 0 } }}>
        {ocupado && <LinearProgress />}
        {error && <Alert severity="error">{error}</Alert>}
        {!borrador && datos && (
          <>
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
              <TextField size="small" label="Proyecto de ley de presupuesto (si se conoce)" placeholder="1234/2026-PE" value={pl} onChange={(e) => setPl(e.target.value)} sx={{ flex: 1 }} />
              <Button size="small" onClick={() => void pedir(pl)} disabled={ocupado}>Usar</Button>
            </Box>
            <ListaCatalogo items={datos.modelos.map((m) => ({ clave: m.clave, titulo: m.nombre, descripcion: m.descripcion }))} buscar={false}
              alElegir={(i) => { const m = datos.modelos.find((x) => x.clave === i.clave); if (m) setBorrador({ ...m, antes: m.antes.join('\n\n'), despues: m.despues.join('\n\n') }) }} />
          </>
        )}
        {borrador && datos && (
          <>
            <Typography variant="body2" color="text.secondary">Se crea en Gestión documental como borrador, vinculado a cada pedido: nada se numera aquí.</Typography>
            {campo('asunto', 'Asunto', { multiline: true })}
            {campo('entidad', 'Entidad')}
            <Box sx={{ display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
              {campo('destinatario', 'Destinatario')}
              {campo('cargo', 'Cargo')}
            </Box>
            {campo('referencia', 'Referencia (los oficios de origen)', { multiline: true })}
            {campo('antes', 'Antes del articulado (un párrafo por línea en blanco)', { multiline: true, minRows: celular ? 7 : 5 })}
            <Box sx={{ px: 1.5, py: 1, border: '1px dashed', borderColor: 'divider', borderRadius: 1, maxHeight: 260, overflow: 'auto' }}>
              <Typography variant="caption" color="text.secondary" component="div" sx={{ mb: 0.5 }}>El articulado, como sale (lo arma el sistema con las fichas):</Typography>
              {datos.articulado.map((p, i) => typeof p === 'string'
                ? <Typography key={i} variant="body2" sx={{ mb: 0.75, textAlign: 'justify' }}>{p}</Typography>
                : <Typography key={i} variant="body2" sx={{ fontWeight: 700, mt: i ? 1 : 0, mb: 0.25 }}>{p.negrita}</Typography>)}
            </Box>
            {campo('despues', 'Después del articulado', { multiline: true, minRows: celular ? 6 : 4 })}
          </>
        )}
      </DialogContent>
      <DialogActions>
        {!borrador && <Button onClick={alCerrar}>Cancelar</Button>}
        {borrador && <Button onClick={() => setBorrador(null)}>Otros modelos</Button>}
        {borrador && <Button variant="contained" disableElevation disabled={ocupado || borrador.asunto.trim().length < 3} onClick={() => void crear()}>Crear el borrador</Button>}
      </DialogActions>
    </Dialog>
  )
}

/** Descarga el PDF breve por el armador de informes de Qillqa (`/api/consolidados/pdf`), con la sesión de quien lo pide. */
async function pdfAyuda(am: AyudaMemoria): Promise<void> {
  const r = await fetch('/api/consolidados/pdf', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(token() ? { Authorization: `Bearer ${token()}` } : {}) },
    body: JSON.stringify({ nombre: `ayuda-memoria-presupuesto-${am.anio}`, titulo: am.titulo, texto: am.apertura,
      indicadores: [{ etiqueta: 'Pedidos', valor: String(am.filas.length) }, ...(am.total ? [{ etiqueta: 'Total pedido', valor: am.total_texto }] : [])],
      tablas: [{ titulo: '', cabecera: am.tabla.cabecera, filas: am.tabla.filas }], apaisado: true }),
  })
  if (!r.ok) throw new Error(`No se pudo armar el PDF (${r.status}).`)
  const url = URL.createObjectURL(await r.blob())
  const a = document.createElement('a')
  a.href = url; a.download = `ayuda-memoria-presupuesto-${am.anio}.pdf`
  document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** LA AYUDA MEMORIA: para leer en la sesión. En el celular, una tarjeta grande por pedido; el guion de corrido; PDF y Excel. */
function AyudaMemoriaDialogo({ abierto, ids, alCerrar, alAvisar, alCambiar, nombre }: {
  abierto: boolean; ids: number[]; alCerrar: () => void; alAvisar: (texto: string, error?: boolean) => void
  alCambiar: () => void; nombre: (id: number) => string
}) {
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))
  const [am, setAm] = useState<AyudaMemoria | null>(null)
  const [error, setError] = useState('')
  const [verGuion, setVerGuion] = useState(false)
  const [abiertoTexto, setAbiertoTexto] = useState<number | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const cargar = () => api<AyudaMemoria>('/api/entradas/presupuesto/ayuda-memoria', { method: 'POST', body: JSON.stringify({ ids }) })
    .then(setAm).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo armar la ayuda memoria.'))
  useEffect(() => {
    if (!abierto) return
    setAm(null); setError(''); setVerGuion(false); setAbiertoTexto(null)
    if (ids.length) void cargar()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto])
  const marcar = async (estado: string) => {
    setOcupado(true)
    try {
      const r = await api<{ cambiados: number; etiqueta: string }>('/api/entradas/presupuesto/estado-pedido', { method: 'POST', body: JSON.stringify({ ids, estado }) })
      alAvisar(`${r.cambiados} pedido${r.cambiados === 1 ? '' : 's'}: ${r.etiqueta.toLowerCase()}.`)
      alCambiar(); await cargar()
    } catch (e) { alAvisar(e instanceof Error ? e.message : 'No se pudo cambiar el estado.', true) } finally { setOcupado(false) }
  }
  const texto = am ? guion(am) : ''
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="md" fullScreen={celular}>
      <DialogTitle sx={{ pb: 0.5 }}>
        {am?.titulo ?? 'Ayuda memoria'}
        {am && <Typography variant="body2" color="text.secondary">{am.filas.length} pedido{am.filas.length === 1 ? '' : 's'}{am.total ? ` · ${am.total_texto}` : ''}</Typography>}
      </DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, pt: '8px !important', '& > *': { flexShrink: 0 } }}>
        {(ocupado || (!am && !error)) && <LinearProgress />}
        {error && <Alert severity="error">{error}</Alert>}
        {am && (
          <>
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
              <Button size="small" variant="outlined" onClick={() => void pdfAyuda(am).catch((e) => alAvisar(e instanceof Error ? e.message : 'No se pudo armar el PDF.', true))}>Descargar PDF</Button>
              <Button size="small" onClick={() => void descargarExcel({ nombre: `ayuda-memoria-presupuesto-${am.anio}`, titulo: am.titulo, cabecera: am.tabla.cabecera, filas: am.tabla.filas })
                .catch((e) => alAvisar(e instanceof Error ? e.message : 'No se pudo armar el Excel.', true))}>Excel</Button>
              <Button size="small" onClick={() => setVerGuion((v) => !v)} aria-expanded={verGuion}>{verGuion ? 'Ver las tarjetas' : 'Guion para leer'}</Button>
              <Button size="small" onClick={() => void navigator.clipboard?.writeText(texto).then(() => alAvisar('Guion copiado.'))}>Copiar el guion</Button>
            </Box>
            {verGuion ? (
              <Box sx={{ p: 1.5, border: '1px solid', borderColor: 'divider', borderRadius: 1, bgcolor: 'background.paper' }}>
                {texto.split('\n\n').map((p, i) => <Typography key={i} sx={{ fontSize: celular ? 20 : 16, lineHeight: 1.5, mb: 1.25 }}>{p}</Typography>)}
              </Box>
            ) : (
              <>
                {am.apertura && <Typography sx={{ fontSize: celular ? 20 : 16, fontWeight: 600 }}>{am.apertura}</Typography>}
                {am.filas.map((f) => (
                  // Una tarjeta por pedido, legible de pie y con el celular en la mano: número, entidad, artículo y monto grandes.
                  <Box key={f.id} sx={{ p: 1.5, borderRadius: 2, border: '1px solid', borderColor: 'divider', bgcolor: 'background.paper' }}>
                    <Box sx={{ display: 'flex', gap: 1.25, alignItems: 'baseline' }}>
                      <Typography sx={{ fontSize: 24, fontWeight: 700, color: 'primary.main', fontVariantNumeric: 'tabular-nums', minWidth: 28 }}>{f.n}</Typography>
                      <Box sx={{ flex: 1, minWidth: 0 }}>
                        <Typography sx={{ fontSize: celular ? 20 : 16, fontWeight: 700, lineHeight: 1.3 }}>{f.entidad || 'Entidad por completar'}</Typography>
                        <Typography sx={{ fontSize: celular ? 20 : 16, lineHeight: 1.35, mt: 0.25 }}>{f.articulo || nombre(f.id)}</Typography>
                        <Typography sx={{ fontSize: celular ? 24 : 20, fontWeight: 700, mt: 0.5, fontVariantNumeric: 'tabular-nums' }}>{f.monto !== null ? f.monto_texto : 'Sin monto'}</Typography>
                        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>
                          {[f.oficio, f.cui ? `CUI ${f.cui}` : '', f.pliego, f.estado_etiqueta].filter(Boolean).join(' · ')}
                        </Typography>
                        {f.sustento && <Typography variant="body2" sx={{ mt: 0.5 }}>{f.sustento}</Typography>}
                        {f.texto && (
                          <>
                            <ButtonBase onClick={() => setAbiertoTexto((x) => (x === f.id ? null : f.id))} aria-expanded={abiertoTexto === f.id}
                              sx={{ mt: 0.5, px: 0.5, borderRadius: 1, color: 'primary.main', fontSize: 14, fontWeight: 600 }}>
                              {abiertoTexto === f.id ? 'Ocultar el texto del artículo' : 'Ver el texto del artículo'}
                            </ButtonBase>
                            <Collapse in={abiertoTexto === f.id} unmountOnExit>
                              {f.texto.split(/\n\s*\n/).map((p, i) => <Typography key={i} variant="body2" sx={{ mt: 0.75, textAlign: 'justify' }}>{p}</Typography>)}
                            </Collapse>
                          </>
                        )}
                      </Box>
                    </Box>
                  </Box>
                ))}
                {am.total > 0 && am.filas.length > 1 && (
                  <Typography sx={{ fontSize: celular ? 20 : 16, fontWeight: 700, textAlign: 'right' }}>Total: {am.total_texto}</Typography>
                )}
              </>
            )}
          </>
        )}
      </DialogContent>
      <DialogActions sx={{ flexWrap: 'wrap', gap: 0.5 }}>
        <TextField select size="small" label="Marcar todos como" value="" sx={{ minWidth: 220 }} disabled={!am || ocupado}
          SelectProps={{ native: true }} onChange={(e) => { if (e.target.value) void marcar(e.target.value) }}>
          <option value="" />
          {ESTADOS_PEDIDO.map((s) => <option key={s.clave} value={s.clave}>{s.etiqueta}</option>)}
        </TextField>
        <Box sx={{ flex: 1 }} />
      </DialogActions>
    </Dialog>
  )
}
