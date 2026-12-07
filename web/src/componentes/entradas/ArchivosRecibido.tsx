/**
 * LOS ARCHIVOS DE UN RECIBIDO (2026-10-31; `GET/POST /api/entradas/{id}/archivos`, `PUT …/orden`, `PUT/DELETE
 * …/archivos/{aid}`, `POST /api/entradas/{id}/unir`).
 *
 * Edison: «llegan 3, 4, 5 o más archivos y deben estar en un solo lugar, no repartidos como documentos individuales».
 * `VisorArchivos` recorre el principal y sus anexos; `GestionArchivos` suma más, los ordena, los describe, quita el que
 * se subió por error y une a este los recibidos que llegaron por separado (con su vista previa: nada se borra, los
 * unidos quedan archivados).
 *
 * 2026-10-31: el visor también recorre lo que el remitente presentó por la mesa virtual (anexos, subsanaciones, también
 * imágenes) y la respuesta que se le entregó; eso se ve, no se edita. Un anexo puede pasar a ser el principal.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Autocomplete from '@mui/material/Autocomplete'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import ListItemIcon from '@mui/material/ListItemIcon'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Typography from '@mui/material/Typography'
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward'
import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward'
import CloseIcon from '@mui/icons-material/Close'
import StarBorderIcon from '@mui/icons-material/StarBorder'
import DownloadIcon from '@mui/icons-material/Download'
import EditOutlinedIcon from '@mui/icons-material/EditOutlined'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import CallSplitIcon from '@mui/icons-material/CallSplit'
import Checkbox from '@mui/material/Checkbox'
import { PALETA, VisorPdf, api, descargarArchivo, descargarBlob, subirArchivo, type ArchivoVisor } from '@qillqa/tiqsi'
import { peso, pesoDeArchivo, pesoDeTodos } from '../peso'
import type { ArchivoRecibido, Entrada } from './modelo'

type Avisar = (tipo: 'success' | 'error' | 'info', texto: string) => void

/** Una imagen que presentó el remitente (la mesa virtual acepta JPG y PNG), pedida con la sesión. */
function VisorImagen({ ruta, nombre, alto }: { ruta: string; nombre: string; alto: number | string }) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState(false)
  useEffect(() => {
    let vivo = true
    let hecha = ''
    setUrl('')
    setError(false)
    descargarBlob(ruta).then((b) => {
      hecha = URL.createObjectURL(b)
      if (vivo) setUrl(hecha)
      else URL.revokeObjectURL(hecha)
    }).catch(() => vivo && setError(true))
    return () => { vivo = false; if (hecha) URL.revokeObjectURL(hecha) }
  }, [ruta])
  return (
    <Box sx={{ height: alto, overflow: 'auto', display: 'flex', alignItems: 'flex-start', justifyContent: 'center', bgcolor: 'action.hover', borderRadius: 1 }}>
      {error ? <Typography color="text.secondary" sx={{ p: 2 }}>No se pudo abrir la imagen.</Typography>
        : url ? <Box component="img" src={url} alt={nombre} sx={{ maxWidth: '100%', height: 'auto', display: 'block' }} /> : null}
    </Box>
  )
}

/** Los formatos que recibe la Mesa de Partes (2026-11-07, punku/formatos.py), para el `accept` de los selectores. */
export const ACEPTA = 'application/pdf,.pdf,.docx,.doc,.odt,.rtf,.xlsx,.xlsm,.xls,.ods,.csv,.pptx,.ppt,.odp,.txt,.md,image/jpeg,image/png,image/webp,image/tiff,.tif,.tiff,.bmp,.gif'
const FORMATO_LEGIBLE: Record<string, string> = { xlsx: 'Excel', xlsm: 'Excel', xls: 'Excel', ods: 'Hoja ODS', csv: 'CSV', docx: 'Word', doc: 'Word',
  odt: 'Texto ODT', rtf: 'RTF', pptx: 'PowerPoint', ppt: 'PowerPoint', odp: 'Presentación ODP', txt: 'Texto', md: 'Texto',
  jpg: 'Imagen', jpeg: 'Imagen', png: 'Imagen', webp: 'Imagen', tif: 'Escaneo TIFF', tiff: 'Escaneo TIFF', bmp: 'Imagen', gif: 'Imagen' }
export const formatoLegible = (f?: string) => (f && f !== 'pdf' ? FORMATO_LEGIBLE[f] ?? f.toUpperCase() : '')

/** Un recibido del mismo trámite (`GET /api/entradas/{id}/relacionados`). */
interface Relacionado {
  id: number
  registro: string
  titulo: string
  ruta: string
  motivo: string
}

/** La lista del visor completo, como en Outlook (2026-11-15, Edison: «falta la lista de archivos de demás documentos
 *  relacionados o que acompañan»): el documento, sus anexos y los recibidos del mismo trámite. Solo los PDF: una imagen se ve
 *  en la ficha. */
export function archivosDelVisor(lista: ArchivoRecibido[], relacionados: Relacionado[] = []): ArchivoVisor[] {
  const ver = (ruta: string) => () => descargarBlob(`${ruta}?vista=1`).then((b) => URL.createObjectURL(b))
  const propios = lista.filter((x) => !x.tipo || x.tipo === 'pdf').map((x): ArchivoVisor => ({
    clave: `a:${x.id}`, nombre: x.titulo || x.nombre, grupo: x.principal ? 'Documento' : 'Anexos',
    detalle: [x.paginas ? `${x.paginas} pág.` : '', pesoDeArchivo(x), x.titulo && x.titulo !== x.nombre ? x.nombre : ''].filter(Boolean).join(' · ') || undefined,
    obtener: ver(x.ruta), descargar: () => void descargarArchivo(x.ruta, x.en_disco || x.nombre),
  }))
  const otros = relacionados.map((r): ArchivoVisor => ({
    clave: `r:${r.id}`, nombre: r.titulo, grupo: 'Del mismo trámite', detalle: [r.registro, r.motivo].filter(Boolean).join(' · '),
    obtener: ver(r.ruta), descargar: () => void descargarArchivo(r.ruta, `${r.registro || r.titulo}.pdf`),
  }))
  return [...propios, ...otros]
}

/** El visor de un recibido: con varios archivos, una fila de pastillas para pasar de uno a otro. Con `elegido` y
 *  `alElegir` (2026-11-07), qué archivo se ve lo decide quien lo usa: la ficha muestra los datos del que se ve. */
export function VisorArchivos({ entradaId, alto, version = 0, respaldo, elegido, alElegir }: {
  entradaId: number
  alto: number | string
  /** Cambia cuando cambian los archivos: la lista se pide otra vez. */
  version?: number
  /** Nombre del PDF principal mientras llega la lista. */
  respaldo?: string
  /** El id del archivo que se ve (0 = el principal). */
  elegido?: number
  alElegir?: (id: number) => void
}) {
  const [lista, setLista] = useState<ArchivoRecibido[]>([])
  const [propio, setPropio] = useState(0)
  useEffect(() => {
    api<ArchivoRecibido[]>(`/api/entradas/${entradaId}/archivos`).then((l) => { setLista(l); setPropio((a) => (a < l.length ? a : 0)) }).catch(() => setLista([]))
  }, [entradaId, version])
  // Los recibidos del mismo trámite (2026-11-15), para la lista del visor completo.
  const [relacionados, setRelacionados] = useState<Relacionado[]>([])
  useEffect(() => {
    api<Relacionado[]>(`/api/entradas/${entradaId}/relacionados`).then(setRelacionados).catch(() => setRelacionados([]))
  }, [entradaId, version])
  const controlado = elegido !== undefined && alElegir !== undefined
  const indice = controlado ? Math.max(0, lista.findIndex((x) => x.id === elegido)) : propio
  const setActual = (i: number) => (controlado ? alElegir!(lista[i]?.id ?? 0) : setPropio(i))
  const actual = indice
  const a = lista[actual]
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, height: '100%', minHeight: 0 }}>
      {lista.length > 1 && (
        <Box sx={{ display: 'flex', gap: 0.5, overflowX: 'auto', scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' }, flexShrink: 0 }}>
          {lista.map((x, i) => (
            <Chip key={x.id} size="small" onClick={() => setActual(i)} label={`${i + 1} · ${x.titulo || (x.principal ? 'Principal' : x.nombre)}`}
              color={i === actual ? 'primary' : 'default'} variant={i === actual ? 'filled' : 'outlined'}
              title={[x.titulo, x.en_disco || x.nombre].filter(Boolean).join('\n')} sx={{ flexShrink: 0, maxWidth: 260, height: 24, fontSize: 12 }} />
          ))}
        </Box>
      )}
      <Box sx={{ flex: 1, minHeight: 0 }}>
        {a && a.tipo && a.tipo !== 'pdf' ? (
          <VisorImagen key={a.ruta} ruta={a.ruta} nombre={a.nombre} alto={alto} />
        ) : (
          // Para VER, la copia sin acciones al abrirse (`?vista=1`, 2026-11-08: algunos PDF del Estado abrían el diálogo de
          // impresión); para descargar, el original firmado.
          <VisorPdf key={a?.ruta ?? 'principal'} ruta={`${a?.ruta ?? `/api/entradas/${entradaId}/pdf`}?vista=1`} rutaDescarga={a?.ruta ?? `/api/entradas/${entradaId}/pdf`}
            archivos={archivosDelVisor(lista, relacionados)} claveInicial={a ? `a:${a.id}` : undefined}
            alto={alto} nombre={a?.en_disco || a?.nombre || respaldo || 'recibido.pdf'}
            vacio={<Typography color="text.secondary">El PDF no está en el archivo documental.</Typography>} />
        )}
      </Box>
    </Box>
  )
}

/** La sección «Archivos» de la RECEPCIÓN (2026-11-07: la lista vive aquí y no se repite en la ficha): ver cada uno (la
 *  ficha muestra sus datos), descargarlo con su original, sumar, ordenar, describir, quitar y unir otros recibidos. */
export function GestionArchivos({ entradaId, soloLectura, version = 0, principalFijo = false, alCambiar, alAvisar, elegido, alElegir }: {
  entradaId: number
  soloLectura?: boolean
  /** Cambia cuando los archivos cambian por fuera (p. ej. «Hacer principal» desde el pegado). */
  version?: number
  /** En la mesa virtual el principal lo declaró el remitente: no se cambia. */
  principalFijo?: boolean
  alCambiar: () => void
  alAvisar: Avisar
  /** El archivo que se ve en el visor y en la ficha (0 = el principal), y cómo elegir otro. */
  elegido?: number
  alElegir?: (id: number) => void
}) {
  const [lista, setLista] = useState<ArchivoRecibido[]>([])
  const [ocupado, setOcupado] = useState(false)
  const [unir, setUnir] = useState(false)
  const [expediente, setExpediente] = useState(false)
  const [separando, setSeparando] = useState<ArchivoRecibido | null>(null)
  const cargar = () => api<ArchivoRecibido[]>(`/api/entradas/${entradaId}/archivos`).then(setLista).catch(() => setLista([]))
  useEffect(() => { void cargar() }, [entradaId, version])  // eslint-disable-line react-hooks/exhaustive-deps
  const hecho = (l: ArchivoRecibido[], mensaje?: string) => {
    setLista(l)
    if (mensaje) alAvisar('success', mensaje)
    alCambiar()
  }
  const accion = async (f: () => Promise<ArchivoRecibido[]>, mensaje?: string) => {
    setOcupado(true)
    try {
      hecho(await f(), mensaje)
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo.')
    } finally {
      setOcupado(false)
    }
  }
  // Solo lo que subió el equipo se ordena o se quita; lo que presentó el remitente en la mesa virtual, no.
  const anexos = lista.filter((x) => !x.principal && x.editable !== false)
  const mover = (i: number, paso: -1 | 1) => {
    const ids = anexos.map((x) => x.id)
    const j = i + paso
    if (j < 0 || j >= ids.length) return
    ;[ids[i], ids[j]] = [ids[j], ids[i]]
    void accion(() => api(`/api/entradas/${entradaId}/archivos/orden`, { method: 'PUT', body: JSON.stringify({ ids }) }))
  }
  const agregar = (archivos: File[]) => {
    if (!archivos.length) return
    const fd = new FormData()
    archivos.forEach((f) => fd.append('archivos', f))
    void accion(() => subirArchivo<ArchivoRecibido[]>(`/api/entradas/${entradaId}/archivos`, fd), `${archivos.length} archivo(s) sumado(s).`)
  }
  const ocupan = pesoDeTodos(lista)
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, mt: 2 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        {/* Lo que ocupa el envío, junto al rótulo (2026-11-30, Edison: «el tamaño de todos los archivos que entraron;
            necesitamos revisar para comprimir»). Sin lo enlazado a la biblioteca, que no ocupa espacio propio. */}
        <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6, flex: 1 }}>
          {/* El total solo con dos o más: con uno repetiría el peso de su propia fila (2026-11-30). */}
          Archivos{lista.length > 1 ? ` (${lista.length})${ocupan ? ` · ${peso(ocupan)}` : ''}` : ''}
        </Typography>
        {/* El expediente en un PDF, eligiendo qué archivos entran (2026-11-08). */}
        {lista.length > 1 && <Button size="small" startIcon={<DownloadIcon fontSize="small" />} onClick={() => setExpediente(true)}>Expediente…</Button>}
      </Box>
      {/* Una fila por archivo, en columnas fijas (2026-11-08, Edison: «muy abrumador y desordenado; más limpio, con los datos más
          importantes, bien alineados verticalmente»): el número, el nombre del documento (el mismo de la pastilla del visor),
          una línea de apoyo, las páginas, descargar y «⋯» con lo demás. El nombre en disco, al pasar el ratón. */}
      <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1.5, overflow: 'hidden' }}>
        {lista.map((x, i) => {
          const k = anexos.indexOf(x)
          const visto = elegido !== undefined && elegido === x.id
          const titulo = x.titulo || (x.principal ? 'Documento principal' : x.nombre)
          // El tamaño va en la línea tenue de apoyo, no en una columna propia (2026-11-30, Edison: «que me indique
          // sutilmente el tamaño»; el 2026-11-08 pidió que estas filas fueran limpias y alineadas).
          const apoyo = x.principal
            ? ['Principal', formatoLegible(x.formato), pesoDeArchivo(x)].filter(Boolean).join(' · ')
            : [sinNumero(x.descripcion, titulo), formatoLegible(x.formato), pesoDeArchivo(x)].filter(Boolean).join(' · ')
          const alerta = x.propio ? `Es nuestro ${x.propio.numero}, ya vinculado: no hace falta como anexo`
            : x.solo_enlace ? 'Es solo un enlace: elija como principal el documento que llegó' : ''
          return (
            <Box key={x.id} onClick={() => alElegir?.(x.id)}
              sx={{ display: 'grid', gridTemplateColumns: '28px minmax(0, 1fr) 56px 34px 34px', alignItems: 'center', columnGap: 1,
                px: 1, py: 0.75, borderTop: i ? '1px solid' : 'none', borderColor: 'divider', cursor: alElegir ? 'pointer' : 'default',
                bgcolor: visto ? PALETA.guindaSuave : 'transparent', '&:hover': { bgcolor: visto ? PALETA.guindaSuave : 'action.hover' } }}>
              <Typography variant="caption" sx={{ textAlign: 'center', fontWeight: 600, color: visto ? 'primary.main' : 'text.secondary' }}>{i + 1}</Typography>
              <Box sx={{ minWidth: 0 }}>
                <Typography variant="body2" noWrap title={[titulo, x.en_disco, x.nombre !== x.en_disco ? `llegó como «${x.nombre}»` : ''].filter(Boolean).join('\n')}
                  sx={{ fontWeight: x.principal || visto ? 600 : 400 }}>{titulo}</Typography>
                {alerta ? (
                  <Typography variant="caption" component="div" noWrap title={alerta} sx={{ color: PALETA.avisoOscuro }}>{alerta}</Typography>
                ) : apoyo ? (
                  <Typography variant="caption" color="text.secondary" component="div" noWrap title={apoyo}>{apoyo}</Typography>
                ) : null}
              </Box>
              <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'right', whiteSpace: 'nowrap' }}>{x.paginas ? `${x.paginas} pág.` : ''}</Typography>
              <Tooltip title="Descargar">
                <IconButton size="small" aria-label={`Descargar ${titulo}`}
                  onClick={(ev) => { ev.stopPropagation(); void descargarArchivo(x.ruta, x.en_disco).catch((e) => alAvisar('error', e instanceof Error ? e.message : 'No se pudo descargar.')) }}>
                  <DownloadIcon fontSize="small" />
                </IconButton>
              </Tooltip>
              <MenuArchivo x={x} k={k} total={anexos.length} ocupado={ocupado} soloLectura={soloLectura} principalFijo={principalFijo}
                alHacerPrincipal={() => void accion(() => api(`/api/entradas/${entradaId}/archivos/${x.id}/principal`, { method: 'PUT' }), 'Ese archivo es ahora el documento principal.')}
                alMover={(paso) => mover(k, paso)}
                alDescribir={(d) => void accion(() => api(`/api/entradas/${entradaId}/archivos/${x.id}`, { method: 'PUT', body: JSON.stringify({ descripcion: d }) }), 'Descripción guardada.')}
                alQuitar={() => void accion(() => api(`/api/entradas/${entradaId}/archivos/${x.id}`, { method: 'DELETE' }), 'Archivo quitado.')}
                alSeparar={() => setSeparando(x)}
                alOriginal={() => void descargarArchivo(x.original!).catch((e) => alAvisar('error', e instanceof Error ? e.message : 'No se pudo descargar.'))} />
            </Box>
          )
        })}
      </Box>
      {!soloLectura && (
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
          <Button size="small" variant="outlined" component="label" disabled={ocupado}>
            Agregar archivos
            <input type="file" hidden multiple accept={ACEPTA}
              onChange={(e) => { agregar(Array.from(e.target.files ?? [])); e.target.value = '' }} />
          </Button>
          <Button size="small" onClick={() => setUnir(true)}>Unir otros recibidos…</Button>
        </Box>
      )}
      <DialogoExpediente entradaId={entradaId} lista={lista} abierto={expediente} alCerrar={() => setExpediente(false)} alAvisar={alAvisar} />
      {separando && (
        <DialogoSeparar entradaId={entradaId} archivo={separando} alCerrar={() => setSeparando(null)}
          alSeparar={(l) => { setSeparando(null); hecho(l, 'Separado: cada documento es ahora un archivo; el PDF completo quedó en Versiones.') }} alAvisar={alAvisar} />
      )}
      <DialogoUnir entradaId={entradaId} abierto={unir} alCerrar={() => setUnir(false)}
        alUnir={(l) => { setUnir(false); hecho(l, 'Unidos: sus archivos son ahora anexos de este recibido.') }} alAvisar={alAvisar} />
    </Box>
  )
}

/** La descripción sin el número que ya dice el nombre («Informe N° 000070-2026: beneficios…» → «beneficios…»). */
const sinNumero = (descripcion: string, titulo: string): string => {
  const d = (descripcion || '').trim()
  if (!d || d === titulo) return ''
  const m = /^[^:]{0,90}\bN\s*[°º.][^:]*:\s*(.+)$/.exec(d)
  return m ? m[1][0].toUpperCase() + m[1].slice(1) : d
}

/** Lo que se hace con un archivo, en un menú (2026-11-08): hacer principal, subir, bajar, describir, el original y quitar. */
function MenuArchivo({ x, k, total, ocupado, soloLectura, principalFijo, alHacerPrincipal, alMover, alDescribir, alQuitar, alOriginal, alSeparar }: {
  x: ArchivoRecibido
  k: number
  total: number
  ocupado: boolean
  soloLectura?: boolean
  principalFijo?: boolean
  alHacerPrincipal: () => void
  alMover: (paso: -1 | 1) => void
  alDescribir: (descripcion: string) => void
  alQuitar: () => void
  alOriginal: () => void
  alSeparar: () => void
}) {
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const [describir, setDescribir] = useState(false)
  const [texto, setTexto] = useState(x.descripcion)
  const editable = !x.principal && x.editable !== false && !soloLectura
  // Separar lo que trae varios documentos (2026-11-08): el principal (salvo en la mesa virtual) y cada anexo propio.
  const separable = !soloLectura && (x.tipo ?? 'pdf') === 'pdf' && (x.paginas ?? 0) > 1 && (x.principal ? !principalFijo : x.editable !== false)
  if (!editable && !x.original && !separable) return <span />
  const hacer = (f: () => void) => () => { setAncla(null); f() }
  return (
    <>
      <IconButton size="small" aria-label="Más acciones" disabled={ocupado} onClick={(ev) => { ev.stopPropagation(); setAncla(ev.currentTarget) }}>
        <MoreVertIcon fontSize="small" />
      </IconButton>
      <Menu anchorEl={ancla} open={Boolean(ancla)} onClose={() => setAncla(null)} onClick={(ev) => ev.stopPropagation()}>
        {editable && !principalFijo && <MenuItem onClick={hacer(alHacerPrincipal)}><ListItemIcon><StarBorderIcon fontSize="small" /></ListItemIcon>Hacer principal</MenuItem>}
        {editable && k > 0 && <MenuItem onClick={hacer(() => alMover(-1))}><ListItemIcon><ArrowUpwardIcon fontSize="small" /></ListItemIcon>Subir</MenuItem>}
        {editable && k < total - 1 && <MenuItem onClick={hacer(() => alMover(1))}><ListItemIcon><ArrowDownwardIcon fontSize="small" /></ListItemIcon>Bajar</MenuItem>}
        {separable && <MenuItem onClick={hacer(alSeparar)}><ListItemIcon><CallSplitIcon fontSize="small" /></ListItemIcon>Separar documentos…</MenuItem>}
        {editable && <MenuItem onClick={hacer(() => { setTexto(x.descripcion); setDescribir(true) })}><ListItemIcon><EditOutlinedIcon fontSize="small" /></ListItemIcon>Describir…</MenuItem>}
        {x.original && <MenuItem onClick={hacer(alOriginal)}><ListItemIcon><DownloadIcon fontSize="small" /></ListItemIcon>Descargar el original ({formatoLegible(x.formato)})</MenuItem>}
        {editable && <MenuItem onClick={hacer(alQuitar)}><ListItemIcon><CloseIcon fontSize="small" /></ListItemIcon>Quitar (se guarda aparte)</MenuItem>}
      </Menu>
      <Dialog open={describir} onClose={() => setDescribir(false)} fullWidth maxWidth="sm" onClick={(ev) => ev.stopPropagation()}>
        <DialogTitle>Qué contiene</DialogTitle>
        <DialogContent>
          <TextField autoFocus fullWidth size="small" value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Una frase breve" sx={{ mt: 1 }} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDescribir(false)}>Cancelar</Button>
          <Button variant="contained" disableElevation onClick={() => { setDescribir(false); if (texto !== x.descripcion) alDescribir(texto) }}>Guardar</Button>
        </DialogActions>
      </Dialog>
    </>
  )
}

/** El expediente en un PDF (2026-11-08, Edison: «descargar esos documentos en un solo PDF como expediente, eligiendo con
 *  qué adjuntos»): todos marcados; se quita lo que no va; sale en el orden de la lista. */
function DialogoExpediente({ entradaId, lista, abierto, alCerrar, alAvisar }: {
  entradaId: number
  lista: ArchivoRecibido[]
  abierto: boolean
  alCerrar: () => void
  alAvisar: Avisar
}) {
  const pdfs = lista.filter((x) => (x.tipo ?? 'pdf') === 'pdf')
  const [marcados, setMarcados] = useState<Set<number>>(new Set())
  const [bajando, setBajando] = useState(false)
  useEffect(() => { if (abierto) setMarcados(new Set(pdfs.map((x) => x.id))) }, [abierto])  // eslint-disable-line react-hooks/exhaustive-deps
  const elegidos = pdfs.filter((x) => marcados.has(x.id))
  const paginas = elegidos.reduce((t, x) => t + (x.paginas ?? 0), 0)
  // Cuánto va a pesar el expediente (2026-11-30): se arma para enviarlo o adjuntarlo, y el tamaño decide.
  const pesan = pesoDeTodos(elegidos)
  const alternar = (id: number) => setMarcados((m) => { const n = new Set(m); if (n.has(id)) n.delete(id); else n.add(id); return n })
  const bajar = async () => {
    setBajando(true)
    try {
      const principal = lista.find((x) => x.principal)
      const base = (principal?.en_disco || `recibido-${entradaId}`).split('_')[0]
      await descargarArchivo(`/api/entradas/${entradaId}/expediente?ids=${elegidos.map((x) => x.id).join(',')}`, `EXP-${base}.pdf`)
      alCerrar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo armar el expediente.')
    } finally {
      setBajando(false)
    }
  }
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm">
      <DialogTitle>Expediente en un PDF</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>Marque lo que va en el expediente; sale en este orden.</Typography>
        {pdfs.map((x, i) => (
          <Box key={x.id} onClick={() => alternar(x.id)} sx={{ display: 'grid', gridTemplateColumns: '36px 28px minmax(0, 1fr) 56px', alignItems: 'center',
            cursor: 'pointer', borderTop: i ? '1px solid' : 'none', borderColor: 'divider', py: 0.25 }}>
            <Checkbox size="small" checked={marcados.has(x.id)} onChange={() => alternar(x.id)} onClick={(ev) => ev.stopPropagation()} />
            <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'center' }}>{i + 1}</Typography>
            <Typography variant="body2" noWrap title={x.titulo || x.nombre}>{x.titulo || (x.principal ? 'Documento principal' : x.nombre)}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'right' }}>{x.paginas ? `${x.paginas} pág.` : ''}</Typography>
          </Box>
        ))}
      </DialogContent>
      <DialogActions>
        <Typography variant="caption" color="text.secondary" sx={{ flex: 1, pl: 2 }}>{elegidos.length} archivo(s){paginas ? ` · ${paginas} págs.` : ''}{pesan ? ` · ${peso(pesan)}` : ''}</Typography>
        <Button onClick={alCerrar}>Cancelar</Button>
        <Button variant="contained" disableElevation disabled={!elegidos.length || bajando} onClick={() => void bajar()}>Descargar</Button>
      </DialogActions>
    </Dialog>
  )
}

interface SegmentoPropuesto { desde: number; hasta: number; encabezado: string; propio: boolean }

/** Separar un PDF que trae varios documentos (2026-11-08): la propuesta del sistema (dónde empieza cada uno por su
 *  encabezado) se revisa antes de aplicarla. Desmarcar «separar aquí» lo junta con el anterior; lo de la entidad no se suma. */
function DialogoSeparar({ entradaId, archivo, alCerrar, alSeparar, alAvisar }: {
  entradaId: number
  archivo: ArchivoRecibido
  alCerrar: () => void
  alSeparar: (lista: ArchivoRecibido[]) => void
  alAvisar: Avisar
}) {
  const [segs, setSegs] = useState<(SegmentoPropuesto & { cortar: boolean; sumar: boolean })[] | null>(null)
  const [ocupado, setOcupado] = useState(false)
  useEffect(() => {
    api<{ segmentos: SegmentoPropuesto[] }>(`/api/entradas/${entradaId}/archivos/${archivo.id}/separacion`)
      .then((r) => setSegs(r.segmentos.map((s) => ({ ...s, cortar: true, sumar: !s.propio }))))
      .catch((e) => { alAvisar('error', e instanceof Error ? e.message : 'No se pudo leer el PDF.'); alCerrar() })
  }, [entradaId, archivo.id])  // eslint-disable-line react-hooks/exhaustive-deps
  const finales = (segs ?? []).reduce<SegmentoPropuesto[]>((acc, s, k) => {
    if (k === 0 || s.cortar) acc.push({ desde: s.desde, hasta: s.hasta, encabezado: s.encabezado, propio: s.propio && !s.sumar })
    else acc[acc.length - 1] = { ...acc[acc.length - 1], hasta: s.hasta }
    return acc
  }, [])
  const aplicar = async () => {
    setOcupado(true)
    try {
      alSeparar(await api<ArchivoRecibido[]>(`/api/entradas/${entradaId}/archivos/${archivo.id}/separar`, { method: 'POST', body: JSON.stringify({ segmentos: finales }) }))
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo separar.')
    } finally {
      setOcupado(false)
    }
  }
  const cambiar = (k: number, campo: 'cortar' | 'sumar') => setSegs((l) => l && l.map((s, i) => (i === k ? { ...s, [campo]: !s[campo] } : s)))
  return (
    <Dialog open onClose={alCerrar} fullWidth maxWidth="sm">
      <DialogTitle>Separar documentos</DialogTitle>
      <DialogContent>
        {!segs ? <Typography variant="body2" color="text.secondary">Leyendo el PDF…</Typography> : segs.length < 2 ? (
          <Typography variant="body2" color="text.secondary">El PDF trae un solo documento: no hay nada que separar.</Typography>
        ) : (
          <>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
              Cada documento empieza donde aparece su encabezado. Revise y separe; el PDF completo queda en Versiones.
            </Typography>
            {segs.map((s, k) => (
              <Box key={k} sx={{ display: 'grid', gridTemplateColumns: '92px minmax(0, 1fr) 150px', alignItems: 'center', columnGap: 1,
                borderTop: k ? '1px solid' : 'none', borderColor: 'divider', py: 0.5 }}>
                <Typography variant="caption" color="text.secondary">Págs. {s.desde}{s.hasta > s.desde ? ` a ${s.hasta}` : ''}</Typography>
                <Box sx={{ minWidth: 0 }}>
                  <Typography variant="body2" noWrap title={s.encabezado}>{s.encabezado || 'Anexos sin encabezado'}</Typography>
                  {s.propio && (
                    <Typography variant="caption" component="div" sx={{ color: PALETA.avisoOscuro }}>
                      Del despacho: {s.sumar ? 'se sumará como anexo' : 'no se suma (ya está vinculado)'}
                    </Typography>
                  )}
                </Box>
                <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start' }}>
                  {k > 0 && (
                    <Typography component="label" variant="caption" sx={{ display: 'flex', alignItems: 'center', cursor: 'pointer' }}>
                      <Checkbox size="small" checked={s.cortar} onChange={() => cambiar(k, 'cortar')} sx={{ p: 0.5 }} />Separar aquí
                    </Typography>
                  )}
                  {s.propio && s.cortar && (
                    <Typography component="label" variant="caption" sx={{ display: 'flex', alignItems: 'center', cursor: 'pointer' }}>
                      <Checkbox size="small" checked={s.sumar} onChange={() => cambiar(k, 'sumar')} sx={{ p: 0.5 }} />Sumarlo igual
                    </Typography>
                  )}
                </Box>
              </Box>
            ))}
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar}>Cancelar</Button>
        <Button variant="contained" disableElevation disabled={!segs || finales.length < 2 || ocupado} onClick={() => void aplicar()}>
          Separar en {finales.filter((s) => !s.propio).length}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

interface VistaUnir {
  aplicado: boolean
  principal: { id: number; asunto: string; remitente: string }
  archivos: { nombre: string; paginas: number | null }[]
  se_archivan: { id: number; asunto: string; remitente: string }[]
}

function DialogoUnir({ entradaId, abierto, alCerrar, alUnir, alAvisar }: {
  entradaId: number
  abierto: boolean
  alCerrar: () => void
  alUnir: (archivos: ArchivoRecibido[]) => void
  alAvisar: Avisar
}) {
  const [opciones, setOpciones] = useState<Entrada[]>([])
  const [elegidos, setElegidos] = useState<Entrada[]>([])
  const [vista, setVista] = useState<VistaUnir | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!abierto) return
    setElegidos([])
    setVista(null)
    setError('')
    api<{ items: Entrada[] }>('/api/entradas?limite=60').then((r) => setOpciones(r.items.filter((e) => e.id !== entradaId))).catch(() => setOpciones([]))
  }, [abierto, entradaId])
  const buscar = (q: string) =>
    api<{ items: Entrada[] }>(`/api/entradas?limite=60&estado=todas&q=${encodeURIComponent(q)}`)
      .then((r) => setOpciones(r.items.filter((e) => e.id !== entradaId && !elegidos.some((x) => x.id === e.id)))).catch(() => {})
  const pedir = async (aplicar: boolean) => {
    setError('')
    try {
      const r = await api<VistaUnir & { archivos: ArchivoRecibido[] }>(`/api/entradas/${entradaId}/unir`, {
        method: 'POST', body: JSON.stringify({ otros: elegidos.map((e) => e.id), aplicar }),
      })
      if (aplicar) alUnir(r.archivos)
      else setVista(r)
    } catch (e) {
      const m = e instanceof Error ? e.message : 'No se pudo.'
      setError(m)
      alAvisar('error', m)
    }
  }
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm">
      <DialogTitle>Unir otros recibidos a este</DialogTitle>
      <DialogContent dividers sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="body2" color="text.secondary">
          Para los archivos de un mismo envío que se registraron por separado: pasan a ser anexos de este, en este orden, y
          esos recibidos quedan archivados con la nota de a cuál se unieron. Nada se borra.
        </Typography>
        <Autocomplete multiple options={opciones} value={elegidos} filterOptions={(x) => x}
          getOptionLabel={(e) => `n.º ${e.id} · ${e.remitente || 'Sin remitente'} · ${e.asunto || e.documento || e.nombre_original}`}
          onInputChange={(_, v) => { if (v.trim().length >= 2) void buscar(v) }}
          onChange={(_, v) => { setElegidos(v); setVista(null) }}
          renderInput={(p) => <TextField {...p} size="small" label="Recibidos que se unen" placeholder="Remitente, asunto o n.º" />} />
        {error && <Alert severity="error" sx={{ py: 0 }}>{error}</Alert>}
        {vista && (
          <Box>
            <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>Así quedaría: {vista.archivos.length} archivos</Typography>
            {vista.archivos.map((a, i) => (
              <Typography key={`${a.nombre}-${i}`} variant="caption" component="div" noWrap>
                {i + 1}. {a.nombre}{a.paginas ? ` · ${a.paginas} pág.` : ''}{i === 0 ? ' (principal)' : ''}
              </Typography>
            ))}
            <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5 }}>
              Se archivan: {vista.se_archivan.map((e) => `n.º ${e.id} (${e.remitente || e.asunto || 'sin remitente'})`).join(', ')}.
            </Typography>
          </Box>
        )}
      </DialogContent>
      <DialogActions>
        {!vista
          ? <Button variant="outlined" disabled={!elegidos.length} onClick={() => void pedir(false)}>Ver cómo quedaría</Button>
          : <Button variant="contained" onClick={() => void pedir(true)}>Unir</Button>}
      </DialogActions>
    </Dialog>
  )
}
