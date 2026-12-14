/**
 * LA FICHA DE UN CASO (2026-11-07; `GET/PUT /api/entradas/casos/{id}` y sus vínculos, acciones, oficio y exportación).
 *
 * Edison: «la secretaria debe poder abrir la ficha del proyecto y encontrar toda la información que Qillqa haya
 * sistematizado; no quiero que revise manualmente todos los documentos anteriores para comprender la situación». Arriba,
 * lo que es (tipo, clave, título, semáforo y estado de la entidad) y la SITUACIÓN OFICIAL con su fuente, que solo pone una
 * persona; después, los campos propios de su tipo; los documentos (los vinculados y los que traen su clave sin estar aún),
 * las acciones pendientes, los análisis y el historial de cada cambio con su fuente.
 *
 * Un PROYECTO DE INVERSIÓN abre su LABORATORIO arriba (2026-11-11, `LaboratorioCui`: indicadores, alertas, ejecución,
 * contratos, obras, línea de tiempo, brecha y grupos), y sus datos quedan plegados en «Todos los datos de la ficha».
 *
 * LECTURA PRIMERO (2026-11-12, Edison: «moderna, interactiva y limpia… datos fáciles de copiar, no una montaña de
 * formularios»): los datos van en secciones de lectura (`datosFicha.tsx`), una fila por dato con su «Copiar», y la sección
 * y la ficha entera también se copian en texto plano. Un dato se edita al tocarlo y queda en el borrador hasta «Guardar»
 * (la barra al pie); lo vacío no se muestra: «Completar n datos vacíos» en su sección y, si la sección entera está
 * vacía, en la línea «Sin datos aún». El estado y el semáforo se cambian desde su menú; vincular un documento y agregar
 * una acción se abren al tocar. Una columna en el celular, dos en la tableta y tres en la PC ancha. El contrato de datos
 * no cambió: el mismo `PUT` parcial.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Collapse from '@mui/material/Collapse'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import InputBase from '@mui/material/InputBase'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import Menu from '@mui/material/Menu'
import LinearProgress from '@mui/material/LinearProgress'
import Link from '@mui/material/Link'
import MenuItem from '@mui/material/MenuItem'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import CloseIcon from '@mui/icons-material/Close'
import CheckIcon from '@mui/icons-material/Check'
import DownloadIcon from '@mui/icons-material/Download'
import LinkOffIcon from '@mui/icons-material/LinkOff'
import AddIcon from '@mui/icons-material/Add'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import EditNoteOutlinedIcon from '@mui/icons-material/EditNoteOutlined'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import FolderOpenOutlinedIcon from '@mui/icons-material/FolderOpenOutlined'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import TravelExploreOutlinedIcon from '@mui/icons-material/TravelExploreOutlined'
import { PALETA, api, descargarArchivo } from '@qillqa/tiqsi'
import LaboratorioCui from './LaboratorioCui'
import LaboratorioCaso from './LaboratorioCaso'
import { rutaDe } from '../entradas/apoyo'
import OficioCui from './OficioCui'
import { COLOR_SEMAFORO, sinPrefijo } from '../entradas/CasosRecibido'
import { sinGritos } from '../entradas/modelo'
import { copiarTexto } from '../mesa/modelo'
import { BotonCopiar, SeccionFicha, textoDeSeccion, type DatoFicha } from './datosFicha'
import { EJEMPLO_APA, pareceApa } from '@qillqa/tiqsi/apa'

// La fuente de la situación la escribe una persona (hasta 300 caracteres): en APA 7 (2026-11-16, Edison: «las fuentes deben
// ser estrictamente en sistema APA, en todo el sistema Qillqa»; qillqa/docs/decisiones.md §Toda fuente, en APA 7). Se
// ayuda con un ejemplo y se avisa, sin bloquear, si no tiene la forma; la que trae «Consultar en el MEF» ya va en APA.
const AYUDA_FUENTE = {
  ayuda: `En APA 7 (autor, año, título, URL). Por ejemplo: ${EJEMPLO_APA}`,
  aviso: (v: string) => (pareceApa(v) ? '' : 'No parece una referencia APA 7: autor, el año entre paréntesis, el título y la URL.'),
}

/** Un texto con sus URL como enlaces (la URL entera, partiendo línea donde haga falta). */
function ConEnlace({ texto }: { texto: string }) {
  return <>{texto.split(/(https?:\/\/\S+)/).map((t, i) => (i % 2 ? <Link key={i} href={t} target="_blank" rel="noopener noreferrer">{t}</Link> : t))}</>
}

interface Documento { vinculo_id: number; ref: string; rol: string; origen: string; motivo: string; titulo: string; detalle: string; fecha: string; resumen?: string; entrada_id?: number; documento_id?: number; archivo_id?: number }
interface Accion { id: number; tipo: string; tipo_etiqueta: string; descripcion: string; quien: string; plazo: string; estado: string; origen: string; responsable: string; fuente_ref: string }
interface Ficha {
  id: number; tipo: string; tipo_etiqueta: string; clave: string; clave_tipo: string; titulo: string; entidad: string
  departamento: string; provincia: string; distrito: string; estado: string; semaforo: string; situacion: string; situacion_fuente: string
  datos: Record<string, string>; campos: Record<string, string>; resumen: string; nota: string
  documentos: Documento[]; sugeridos: { ref: string; entrada_id: number; asunto: string; remitente: string; fecha: string }[]
  acciones: Accion[]
  analisis: { id: number; perfil_etiqueta: string; estado: string; resumen: string; usuario: string; creado_en: string | null; entrada_id: number | null }[]
  historial: { id: number; campo: string; antes: string; despues: string; fuente: string; usuario: string; creado_en: string | null }[]
  enlaces: { etiqueta: string; url: string; interno?: string }[]
  /** Cómo se agrupan los campos del tipo en la ficha (tipologia.yml, 2026-11-08). */
  grupos?: { etiqueta: string; campos: string[] }[]
  creado_en?: string | null
  n_documentos?: number
}

const TIPOS_ACCION: [string, string][] = [['accion', 'Acción de la entidad'], ['oficiar', 'Oficio por emitir'], ['reiterar', 'Reiterar el pedido'],
  ['compromiso', 'Compromiso'], ['pedido', 'Pedido recibido'], ['verificacion', 'Por verificar'], ['solicitud_modificacion', 'Solicitud de modificación'],
  ['solicitud_archivo', 'Solicitud de archivo'], ['solicitud_continuidad', 'Solicitud de continuidad'], ['observacion', 'Observación']]
const ESTADOS: Record<string, string> = { abierto: 'Abierto', en_seguimiento: 'En seguimiento', cerrado: 'Cerrado' }
const SEMAFOROS: Record<string, string> = { verde: 'Verde', ambar: 'Ámbar', rojo: 'Rojo' }
const ROLES: [string, string][] = [['documento', 'Documento'], ['antecedente', 'Antecedente'], ['respuesta', 'Respuesta'], ['informe_tecnico', 'Informe técnico'], ['expediente_tecnico', 'Expediente técnico'],
  ['oficio_enviado', 'Oficio enviado'], ['solicitud', 'Solicitud'], ['actividad', 'Actividad de representación'], ['otro', 'Otro']]
const hostDe = (url: string) => { try { return new URL(url).hostname.replace(/^www\./, '') } catch { return 'el navegador' } }
const fechaHora = (iso: string | null) => (iso ? new Date(iso).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' }) : '')

/** Un dato del tipo como texto (2026-11-13): la carga de algunos casos guarda números, listas u objetos, y `trim()` sobre
 *  ellos dejaba la ficha en blanco en el celular de Edison (ficha 101). Una lista va separada por comas (puro). */
export function textoDato(v: unknown): string {
  if (v === null || v === undefined) return ''
  if (typeof v === 'string') return v
  if (Array.isArray(v)) return v.map(textoDato).filter(Boolean).join(', ')
  if (typeof v === 'object') return Object.entries(v as Record<string, unknown>).map(([k, x]) => `${k}: ${textoDato(x)}`).join('; ')
  return String(v)
}

export default function FichaCaso({ id, soloLectura, alCambiar, alAvisar, alCerrar }: {
  id: number
  soloLectura?: boolean
  alCambiar: () => void
  alAvisar: (t: 'success' | 'error' | 'info', texto: string) => void
  alCerrar?: () => void
}) {
  const navegar = useNavigate()
  const [f, setF] = useState<Ficha | null>(null)
  const [edit, setEdit] = useState<Partial<Ficha> & { datos?: Record<string, string> }>({})
  const [pestana, setPestana] = useState<'documentos' | 'acciones' | 'analisis' | 'historial'>('documentos')
  const [ocupado, setOcupado] = useState(false)
  const [nueva, setNueva] = useState({ tipo: 'accion', descripcion: '', plazo: '' })
  const [vinculo, setVinculo] = useState({ ref: '', rol: 'documento' })
  // La consulta de inversiones del MEF (2026-11-07): lo que dice hoy del CUI y qué cambiaría en la ficha.
  const [mef, setMef] = useState<{ resumen: string; fuente: string; enlace: string; situacion_sugerida: string; cambios: { campo: string; etiqueta: string; antes: string; despues: string }[] } | null>(null)
  const [consultando, setConsultando] = useState(false)
  // Los modelos de oficio de un CUI (2026-11-08): la lista de modelos en vez del oficio en blanco.
  const [modelosCui, setModelosCui] = useState(false)
  // Lo que se abre al tocar (2026-11-12): el título, los menús del estado y del semáforo, los formularios de vincular y de
  // agregar una acción, y las secciones que aún no tienen datos.
  const [editandoTitulo, setEditandoTitulo] = useState(false)
  const [anclaMas, setAnclaMas] = useState<HTMLElement | null>(null)
  const [anclaEstado, setAnclaEstado] = useState<{ el: HTMLElement; que: 'estado' | 'semaforo' } | null>(null)
  const [verVincular, setVerVincular] = useState(false)
  const [verNuevaAccion, setVerNuevaAccion] = useState(false)
  const [abiertas, setAbiertas] = useState<Set<string>>(new Set())
  // En un proyecto de inversión los datos van plegados bajo el laboratorio; en los demás casos, a la vista.
  const [verCampos, setVerCampos] = useState(false)
  const pestanasRef = useRef<HTMLDivElement>(null)
  const [oficio, setOficio] = useState<{ asunto: string; destinatario: string; cargo: string; entidad: string; referencia: string; parrafos: string; accion_id?: number } | null>(null)

  const cargar = useCallback(() => api<Ficha>(`/api/entradas/casos/${id}`).then((x) => { setF(x); setEdit({}) }).catch((e) => alAvisar('error', e instanceof Error ? e.message : 'No se pudo abrir el caso.')),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [id])
  useEffect(() => { void cargar() }, [cargar])

  const hacer = async (f2: () => Promise<Ficha | unknown>, mensaje: string) => {
    setOcupado(true)
    try {
      const r = await f2()
      if (r && typeof r === 'object' && 'documentos' in (r as object)) { setF(r as Ficha); setEdit({}) } else await cargar()
      alCambiar()
      if (mensaje) alAvisar('success', mensaje)
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo.')
    } finally {
      setOcupado(false)
    }
  }
  if (!f) return <LinearProgress />
  const valor = <K extends keyof Ficha>(k: K): Ficha[K] => (k in edit ? (edit as Ficha)[k] : f[k])
  const dato = (k: string) => (edit.datos && k in edit.datos ? edit.datos[k] : textoDato(f.datos[k]))
  const sucio = Object.keys(edit).length > 0
  const guardar = () => hacer(() => api<Ficha>(`/api/entradas/casos/${id}`, { method: 'PUT', body: JSON.stringify(edit) }), 'Ficha guardada.')
  const pendientes = f.acciones.filter((a) => a.estado === 'pendiente')
  const esInversion = f.tipo === 'proyecto_inversion' && Boolean(f.clave)
  const consultarMef = async () => {
    setConsultando(true)
    try {
      setMef(await api(`/api/entradas/casos/${id}/mef`))
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo consultar el MEF.')
    } finally {
      setConsultando(false)
    }
  }
  const abrirDoc = (d: Documento) => {
    const ruta = d.entrada_id ? `/recibidos?ver=${d.entrada_id}${d.archivo_id ? `&archivo=${d.archivo_id}` : ''}` : d.documento_id ? rutaDe(`doc:${d.documento_id}`) : rutaDe(d.ref)
    if (ruta) navegar(ruta)
  }
  const prepararOficio = (accion?: Accion) => {
    const ultimo = f.documentos.find((d) => d.ref.startsWith('entrada:'))
    setOficio({ asunto: accion?.descripcion ?? (f.clave ? `Solicito información sobre el proyecto con CUI ${f.clave}` : `Sobre ${f.titulo}`), destinatario: '', cargo: '', entidad: f.entidad,
      referencia: ultimo?.detalle.split(' · ')[0] ?? '', parrafos: 'Es grato dirigirme a usted para saludarlo cordialmente y, ', accion_id: accion?.id })
  }

  // Las secciones de lectura (2026-11-12): cada dato en su fila con «Copiar»; se edita al tocarlo y queda en el borrador.
  const SUPERIORES = ['situacion', 'situacion_fuente', 'entidad', 'departamento', 'provincia', 'distrito', 'resumen'] as const
  const cambiar = (clave: string, v: string) => setEdit((e) => (clave.startsWith('dato:')
    ? { ...e, datos: { ...(e.datos ?? {}), [clave.slice(5)]: v } }
    : { ...e, [clave]: v }))
  const cambiados = new Set<string>([...Object.keys(edit).filter((k) => k !== 'datos'), ...Object.keys(edit.datos ?? {}).map((k) => `dato:${k}`)])
  const sup = (k: (typeof SUPERIORES)[number], etiqueta: string, largo?: boolean): DatoFicha => ({ clave: k, etiqueta, valor: String(valor(k) ?? ''), largo })
  const grupos = f.grupos?.length ? f.grupos : []
  const agrupados = new Set(grupos.flatMap((g) => g.campos))
  const otros = Object.keys(f.campos).filter((k) => !agrupados.has(k))
  const delTipo = (k: string): DatoFicha => ({ clave: `dato:${k}`, etiqueta: f.campos[k] ?? k, valor: dato(k) })
  const secciones: { titulo: string; nota?: string; datos: DatoFicha[]; siempre?: boolean }[] = [
    { titulo: 'Situación oficial', nota: 'La pone una persona, con la fuente que la dice; ningún análisis la cambia.', siempre: true,
      datos: [sup('situacion', 'Situación', true), { ...sup('situacion_fuente', 'Fuente'), ...AYUDA_FUENTE }] },
    { titulo: 'Resumen', datos: [sup('resumen', 'Resumen sistematizado', true)] },
    { titulo: 'Dónde y quién', datos: [sup('entidad', 'Entidad'), sup('departamento', 'Departamento'), sup('provincia', 'Provincia'), sup('distrito', 'Distrito')] },
    ...grupos.map((g) => ({ titulo: g.etiqueta, datos: g.campos.filter((k) => k in f.campos).map(delTipo) })),
    ...(otros.length ? [{ titulo: grupos.length ? 'Otros datos' : 'Datos del caso', datos: otros.map(delTipo) }] : []),
    ...(f.enlaces.length ? [{ titulo: 'Enlaces', datos: f.enlaces.map((l, i): DatoFicha => ({ clave: `enlace:${i}`, etiqueta: l.etiqueta, valor: l.interno ? 'Abrir en Qillqa' : `Abrir en ${hostDe(l.url)}`,
      enlace: l.interno ? { alAbrir: () => navegar(l.interno!) } : { href: l.url } })) }] : []),
  ]
  const conDatos = (s: (typeof secciones)[number]) => s.siempre || abiertas.has(s.titulo) || s.datos.some((d) => d.valor.trim() || cambiados.has(d.clave))
  const sinDatos = secciones.filter((s) => !conDatos(s))
  const nConDatos = secciones.filter((s) => s.titulo !== 'Enlaces').reduce((n, s) => n + s.datos.filter((d) => d.valor.trim()).length, 0)
  const titulo = 'titulo' in edit ? edit.titulo ?? '' : sinGritos(sinPrefijo(f.titulo, f.tipo_etiqueta, f.clave))
  const claveTexto = f.clave ? `${f.clave_tipo === 'cui' ? 'CUI' : f.clave_tipo === 'pl' ? 'PL' : ''} ${f.clave}`.trim() : ''
  const semaforo = String(valor('semaforo') ?? '')
  const estado = String(valor('estado') ?? '')
  const nacio = (() => {
    // De dónde nació, dicho con su fuente (2026-11-08): el primer registro del historial («creado»).
    const fuente = f.historial.find((h) => h.campo === 'creado')?.fuente ?? ''
    return fuente.startsWith('lista:') ? `Nació de la ${fuente.slice(6)}` : fuente.startsWith('analisis:') ? `Nació del análisis n.º ${fuente.slice(9)}`
      : f.creado_en ? `Creada el ${new Date(f.creado_en).toLocaleDateString('es-PE')}` : ''
  })()
  const sustento = f.documentos.length ? `${f.documentos.length} documento${f.documentos.length === 1 ? '' : 's'} la sustenta${f.documentos.length === 1 ? '' : 'n'}` : 'sin documentos todavía'
  // Toda la ficha en texto plano: lo que se pega en un correo, un chat o un informe.
  const textoFicha = () => [
    [titulo, [f.tipo_etiqueta, claveTexto].filter(Boolean).join(' · '), [ESTADOS[estado] ?? estado, semaforo ? `semáforo ${SEMAFOROS[semaforo] ?? semaforo}` : ''].filter(Boolean).join(' · ')].filter(Boolean).join('\n'),
    ...secciones.filter((s) => s.titulo !== 'Enlaces').map((s) => textoDeSeccion(s.titulo, s.datos)),
    f.documentos.length ? ['DOCUMENTOS', ...f.documentos.map((d) => `${[d.fecha, d.titulo].filter(Boolean).join(' · ')}`)].join('\n') : '',
    pendientes.length ? ['PENDIENTES', ...pendientes.map((a) => `${a.tipo_etiqueta}: ${a.descripcion}${a.plazo ? ` (plazo ${a.plazo})` : ''}`)].join('\n') : '',
    f.enlaces.filter((l) => !l.interno).length ? ['ENLACES', ...f.enlaces.filter((l) => !l.interno).map((l) => `${l.etiqueta}: ${l.url}`)].join('\n') : '',
  ].filter(Boolean).join('\n\n')
  const copiarFicha = async () => alAvisar((await copiarTexto(textoFicha())) ? 'success' : 'error', 'Ficha copiada.')
  const masAcciones = [
    f.clave && f.clave_tipo && { etiqueta: 'Abrir el expediente consolidado', icono: <FolderOpenOutlinedIcon fontSize="small" />, alPulsar: () => navegar(`/consolidados?expediente=${encodeURIComponent(`${f.clave_tipo}:${f.clave}`)}`) },
    f.clave_tipo === 'cui' && f.clave && { etiqueta: consultando ? 'Consultando el MEF…' : 'Consultar en el MEF', icono: <TravelExploreOutlinedIcon fontSize="small" />, alPulsar: () => void consultarMef(), deshabilitada: consultando },
    { etiqueta: 'Descargar en Excel', icono: <DownloadIcon fontSize="small" />, alPulsar: () => void descargarArchivo(`/api/entradas/casos/${id}/exportar?formato=xlsx`) },
    { etiqueta: 'Descargar en Markdown', icono: <DownloadIcon fontSize="small" />, alPulsar: () => void descargarArchivo(`/api/entradas/casos/${id}/exportar?formato=md`) },
  ].filter(Boolean) as { etiqueta: string; icono: React.ReactNode; alPulsar: () => void; deshabilitada?: boolean }[]
  const lineaTenue = { variant: 'caption' as const, color: 'text.secondary', component: 'div' as const, sx: { lineHeight: 1.45 } }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: '100%', bgcolor: PALETA.superficieTenue ?? 'background.default' }}>
      {/* El ENCABEZADO: qué es (tipo y clave, que se copia), el título (se edita al tocarlo), de dónde nació y su estado. */}
      <Box sx={{ px: { xs: 2, sm: 2.5 }, pt: 1.75, pb: 1.5, bgcolor: 'background.paper', borderBottom: '1px solid', borderColor: 'divider' }}>
        <Box sx={{ display: 'flex', gap: 0.5, alignItems: 'center' }}>
          <Typography variant="caption" color="text.secondary" sx={{ flex: 1, minWidth: 0, display: 'flex', alignItems: 'center', gap: 0.5, fontWeight: 600, letterSpacing: '0.02em' }} noWrap>
            {f.tipo_etiqueta}{claveTexto && <> · <Box component="span" sx={{ fontVariantNumeric: 'tabular-nums', color: 'text.primary' }}>{claveTexto}</Box></>}
            {claveTexto && <BotonCopiar texto={f.clave} etiqueta={f.clave_tipo === 'cui' ? 'el CUI' : 'la clave'} visible />}
          </Typography>
          <Tooltip title="Copiar toda la ficha (para un correo, un chat o un informe)">
            <Button size="small" color="inherit" aria-label="Copiar toda la ficha" onClick={() => void copiarFicha()}
              sx={{ textTransform: 'none', color: 'text.secondary', borderRadius: 999, px: { xs: 0.75, sm: 1.25 }, minWidth: 0, flexShrink: 0, gap: 0.75 }}>
              <ContentCopyIcon sx={{ fontSize: 16 }} />
              <Box component="span" sx={{ display: { xs: 'none', sm: 'inline' } }}>Copiar ficha</Box>
            </Button>
          </Tooltip>
          <Tooltip title="Expediente, MEF y descargas"><IconButton size="small" aria-label="Más acciones de la ficha" onClick={(e) => setAnclaMas(e.currentTarget)}><MoreVertIcon fontSize="small" /></IconButton></Tooltip>
          {alCerrar && <IconButton size="small" onClick={alCerrar} aria-label="Cerrar"><CloseIcon fontSize="small" /></IconButton>}
          <Menu open={Boolean(anclaMas)} anchorEl={anclaMas} onClose={() => setAnclaMas(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}
            slotProps={{ paper: { sx: { borderRadius: 2.5, minWidth: 250 } } }}>
            {masAcciones.map((a) => (
              <MenuItem key={a.etiqueta} disabled={a.deshabilitada} onClick={() => { setAnclaMas(null); a.alPulsar() }}>
                <ListItemIcon>{a.icono}</ListItemIcon>
                <ListItemText primaryTypographyProps={{ variant: 'body2' }}>{a.etiqueta}</ListItemText>
              </MenuItem>
            ))}
          </Menu>
        </Box>
        {/* El título sin «Tipo clave» delante; se guarda tal como se escribe (el tipo y la clave viven en sus campos). */}
        {editandoTitulo ? (
          <InputBase autoFocus fullWidth multiline value={titulo} placeholder="Título del caso" inputProps={{ 'aria-label': 'Título del caso' }}
            onChange={(e) => setEdit((x) => ({ ...x, titulo: e.target.value }))} onBlur={() => setEditandoTitulo(false)}
            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === 'Escape') { e.preventDefault(); setEditandoTitulo(false) } }}
            sx={{ fontSize: 20, fontWeight: 600, lineHeight: 1.35, mt: 0.5, px: 1, mx: -1, borderRadius: 1.5, boxShadow: `0 0 0 2px ${PALETA.acento}55` }} />
        ) : (
          <Typography component="h2" role={soloLectura ? undefined : 'button'} tabIndex={soloLectura ? undefined : 0} title={soloLectura ? undefined : 'Tocar para editar el título'}
            onClick={() => !soloLectura && setEditandoTitulo(true)} onKeyDown={(e) => { if (e.key === 'Enter' && !soloLectura) setEditandoTitulo(true) }}
            sx={{ fontSize: 20, fontWeight: 600, lineHeight: 1.35, mt: 0.5, px: 1, mx: -1, borderRadius: 1.5, cursor: soloLectura ? 'default' : 'text', overflowWrap: 'anywhere',
              '&:hover': soloLectura ? undefined : { bgcolor: 'action.hover' }, color: titulo ? 'text.primary' : 'text.disabled' }}>
            {titulo || 'Sin título'}
            {'titulo' in edit && <Box component="span" title="Sin guardar" sx={{ display: 'inline-block', width: 7, height: 7, ml: 0.75, borderRadius: '50%', bgcolor: PALETA.acento, verticalAlign: 'middle' }} />}
          </Typography>
        )}
        <Typography {...lineaTenue} sx={{ ...lineaTenue.sx, mt: 0.25 }}>{[nacio, sustento].filter(Boolean).join(' · ')}</Typography>
        {/* El estado de la entidad y el semáforo: un toque abre sus opciones; los pendientes llevan a su lista. */}
        <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', alignItems: 'center', mt: 1.25 }}>
          <Button size="small" color="inherit" disabled={soloLectura} onClick={(e) => setAnclaEstado({ el: e.currentTarget, que: 'estado' })} endIcon={soloLectura ? undefined : <ExpandMoreIcon sx={{ fontSize: 16 }} />}
            sx={{ textTransform: 'none', borderRadius: 999, px: 1.25, py: 0.25, bgcolor: 'action.hover', color: 'text.primary', '&.Mui-disabled': { color: 'text.primary' } }}>
            {ESTADOS[estado] ?? (estado || 'Sin estado')}
          </Button>
          <Button size="small" color="inherit" disabled={soloLectura} onClick={(e) => setAnclaEstado({ el: e.currentTarget, que: 'semaforo' })} endIcon={soloLectura ? undefined : <ExpandMoreIcon sx={{ fontSize: 16 }} />}
            startIcon={<Box sx={{ width: 9, height: 9, borderRadius: '50%', bgcolor: COLOR_SEMAFORO[semaforo] ?? 'transparent', border: semaforo ? 0 : '1px solid', borderColor: 'text.disabled' }} />}
            sx={{ textTransform: 'none', borderRadius: 999, px: 1.25, py: 0.25, bgcolor: 'action.hover', color: 'text.primary', '&.Mui-disabled': { color: 'text.primary' } }}>
            {semaforo ? SEMAFOROS[semaforo] ?? semaforo : 'Sin semáforo'}
          </Button>
          {pendientes.length > 0 && (
            <Button size="small" color="inherit" onClick={() => { setPestana('acciones'); pestanasRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }}
              sx={{ textTransform: 'none', borderRadius: 999, px: 1.25, py: 0.25, color: PALETA.avisoOscuro ?? 'warning.main' }}>
              {pendientes.length} pendiente{pendientes.length === 1 ? '' : 's'}
            </Button>
          )}
          <Menu open={Boolean(anclaEstado)} anchorEl={anclaEstado?.el} onClose={() => setAnclaEstado(null)} slotProps={{ paper: { sx: { borderRadius: 2.5, minWidth: 190 } } }}>
            {(anclaEstado?.que === 'estado' ? Object.entries(ESTADOS) : [['', 'Sin semáforo'], ...Object.entries(SEMAFOROS)]).map(([k, t]) => {
              const actual = anclaEstado?.que === 'estado' ? estado : semaforo
              return (
                <MenuItem key={k} selected={actual === k} onClick={() => { const que = anclaEstado!.que; setAnclaEstado(null); setEdit((x) => ({ ...x, [que]: k })) }}>
                  {anclaEstado?.que === 'semaforo' && <ListItemIcon><Box sx={{ width: 10, height: 10, borderRadius: '50%', bgcolor: COLOR_SEMAFORO[k] ?? 'transparent', border: k ? 0 : '1px solid', borderColor: 'text.disabled' }} /></ListItemIcon>}
                  <ListItemText primaryTypographyProps={{ variant: 'body2' }}>{t}</ListItemText>
                  {actual === k && <CheckIcon fontSize="small" sx={{ ml: 1, color: 'text.secondary' }} />}
                </MenuItem>
              )
            })}
          </Menu>
        </Box>
      </Box>

      <Box sx={{ p: { xs: 1.5, sm: 2 }, display: 'flex', flexDirection: 'column', gap: 2 }}>
        {/* El laboratorio de la inversión: se vuelve a leer cuando la ficha se pone al día con el MEF. */}
        {esInversion && <Box sx={{ p: { xs: 1.5, sm: 2 }, borderRadius: 3, bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider' }}><LaboratorioCui key={String(f.datos.consulta_mef ?? '')} id={id} /></Box>}
        {/* Lo que no es un CUI (2026-11-11, etapa 4): sus acciones, sus oficios con sus respuestas y sus recibidos. */}
        {!esInversion && <LaboratorioCaso id={id} alAbrir={(e) => navegar(e)} version={`${f.documentos.length}-${f.acciones.map((a) => a.estado).join('')}`} />}
        {/* En un PROYECTO DE INVERSIÓN los datos van plegados bajo el laboratorio (Edison, 2026-11-12: «volver a plegarlos»;
            antes, «mostrarse progresivamente, sin saturar la pantalla»); en los demás casos, a la vista. */}
        {esInversion && (
          <Button onClick={() => setVerCampos((v) => !v)} color="inherit" aria-expanded={verCampos}
            endIcon={<ExpandMoreIcon sx={{ transform: verCampos ? 'rotate(180deg)' : 'none', transition: '.2s' }} />}
            sx={{ justifyContent: 'space-between', textTransform: 'none', fontWeight: 600, bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider', borderRadius: 3, px: 1.75, py: 1,
              '&:hover': { bgcolor: 'background.paper', borderColor: 'text.disabled' } }}>
            <span>Todos los datos de la ficha <Box component="span" sx={{ fontWeight: 400, color: 'text.secondary' }}>· {nConDatos} con dato</Box></span>
          </Button>
        )}
        <Collapse in={!esInversion || verCampos} unmountOnExit={false}>
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
        {/* Los DATOS en secciones de lectura: una columna en el celular, dos en la tableta y tres en la PC ancha. La sección
            con un texto largo (un resumen de varios párrafos) va arriba a todo el ancho: en una columna se volvía una tira
            angosta y muy alta (prueba en vivo, 2026-11-12). */}
        {(() => {
          const visibles = secciones.filter(conDatos)
          const ancha = (x: (typeof secciones)[number]) => x.datos.some((d) => d.valor.length > 280)
          const seccion = (x: (typeof secciones)[number]) => (
            <SeccionFicha key={x.titulo} titulo={x.titulo} nota={x.nota} datos={x.datos} siempre={x.siempre || abiertas.has(x.titulo)} editable={!soloLectura}
              cambiados={cambiados} alCambiar={cambiar} alAvisar={(ok) => !ok && alAvisar('error', 'No se pudo copiar.')} />
          )
          return (
            <>
              {visibles.some(ancha) && <Box sx={{ mb: -1.5 }}>{visibles.filter(ancha).map(seccion)}</Box>}
              <Box sx={{ columnWidth: '300px', columnGap: '12px', mb: -1.5 }}>{visibles.filter((x) => !ancha(x)).map(seccion)}</Box>
            </>
          )
        })()}
        {sinDatos.length > 0 && (
          <Typography {...lineaTenue}>
            Sin datos aún: {sinDatos.map((s, i) => (
              <span key={s.titulo}>{i > 0 && ', '}
                {soloLectura ? s.titulo : <Link component="button" variant="caption" onClick={() => setAbiertas((a) => new Set(a).add(s.titulo))} sx={{ verticalAlign: 'baseline' }}>{s.titulo}</Link>}
              </span>
            ))}.
          </Typography>
        )}
        </Box>
        </Collapse>
      </Box>

      <Box ref={pestanasRef} sx={{ bgcolor: 'background.paper', borderTop: '1px solid', borderColor: 'divider', flex: 1 }}>
        <Tabs value={pestana} onChange={(_, v) => setPestana(v)} variant="scrollable" sx={{ px: 1, minHeight: 42, borderBottom: '1px solid', borderColor: 'divider', '& .MuiTab-root': { minHeight: 42, textTransform: 'none' } }}>
          <Tab value="documentos" label={`Documentos · ${f.documentos.length}`} />
          <Tab value="acciones" label={`Acciones · ${pendientes.length}`} />
          <Tab value="analisis" label={`Análisis · ${f.analisis.length}`} />
          <Tab value="historial" label="Historial" />
        </Tabs>
        <Box sx={{ px: { xs: 2, sm: 2.5 }, py: 1.5, display: 'flex', flexDirection: 'column' }}>
          {pestana === 'documentos' && (
            <>
              {f.sugeridos.length > 0 && (
                <Alert severity="info" sx={{ py: 0.25, mb: 1, borderRadius: 2 }}
                  action={!soloLectura && <Button size="small" color="inherit" disabled={ocupado} onClick={() => void hacer(async () => {
                    let ultimo: unknown = null
                    for (const s of f.sugeridos) ultimo = await api(`/api/entradas/casos/${id}/vinculos`, { method: 'POST', body: JSON.stringify({ ref: s.ref, rol: 'documento', motivo: `trae la misma clave ${f.clave}` }) })
                    return ultimo
                  }, 'Documentos sumados.')}>Sumar</Button>}>
                  {f.sugeridos.length} documento{f.sugeridos.length === 1 ? ' trae' : 's traen'} {f.clave_tipo === 'cui' ? 'el CUI' : 'la clave'} {f.clave} y aún no está{f.sugeridos.length === 1 ? '' : 'n'} en la ficha.
                </Alert>
              )}
              {f.documentos.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ py: 1 }}>Sin documentos todavía.</Typography>}
              {f.documentos.map((d) => (
                <Box key={d.vinculo_id} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', py: 1, borderBottom: '1px solid', borderColor: 'divider', '& .quitar': { opacity: { xs: 0.7, md: 0 } }, '&:hover .quitar, & .quitar:focus-visible': { opacity: 1 }, '@media (hover: none)': { '& .quitar': { opacity: 1 } } }}>
                  <Box role="button" tabIndex={0} sx={{ minWidth: 0, flex: 1, cursor: 'pointer' }} onClick={() => abrirDoc(d)} onKeyDown={(e) => { if (e.key === 'Enter') abrirDoc(d) }}>
                    <Typography variant="body2" sx={{ fontWeight: 600 }}>{d.titulo}</Typography>
                    <Typography {...lineaTenue}>{[d.fecha, d.detalle, d.rol !== 'documento' ? d.rol.replace('_', ' ') : ''].filter(Boolean).join(' · ')}</Typography>
                    {d.resumen && <Typography variant="caption" component="div" sx={{ mt: 0.25, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{d.resumen}</Typography>}
                  </Box>
                  {!soloLectura && (
                    <Tooltip title="Quitar del caso (el documento no se toca)">
                      <IconButton className="quitar" size="small" aria-label="Quitar del caso" onClick={() => void hacer(() => api(`/api/entradas/casos/${id}/vinculos/${d.vinculo_id}`, { method: 'DELETE' }), 'Quitado del caso.')}><LinkOffIcon fontSize="small" /></IconButton>
                    </Tooltip>
                  )}
                </Box>
              ))}
              {!soloLectura && !verVincular && (
                <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mt: 1 }}>
                  <Button size="small" startIcon={<AddIcon />} onClick={() => setVerVincular(true)} sx={{ textTransform: 'none' }}>Vincular un documento</Button>
                  <Button size="small" startIcon={<EditNoteOutlinedIcon />} onClick={() => (f.tipo === 'proyecto_inversion' && f.clave ? setModelosCui(true) : prepararOficio())} sx={{ textTransform: 'none' }}>
                    {f.tipo === 'proyecto_inversion' && f.clave ? 'Generar oficio' : 'Redactar un oficio'}
                  </Button>
                </Box>
              )}
              {!soloLectura && verVincular && (
                <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center', mt: 1.25 }}>
                  {/* Vincular otro registro: un recibido por su número, un documento propio («doc:N») o una Semana («sr:N»). */}
                  <TextField size="small" autoFocus label="N.º de recibido, doc:N o sr:N" value={vinculo.ref} onChange={(e) => setVinculo({ ...vinculo, ref: e.target.value })} sx={{ flex: '1 1 200px' }} />
                  <TextField select size="small" label="Como" value={vinculo.rol} onChange={(e) => setVinculo({ ...vinculo, rol: e.target.value })} sx={{ flex: '1 1 150px' }}>
                    {ROLES.map(([k, t]) => <MenuItem key={k} value={k}>{t}</MenuItem>)}
                  </TextField>
                  <Box sx={{ display: 'flex', gap: 0.5, ml: 'auto' }}>
                    <Button size="small" color="inherit" onClick={() => setVerVincular(false)}>Cancelar</Button>
                    <Button size="small" variant="contained" disableElevation disabled={ocupado || !vinculo.ref.trim()} onClick={() => {
                      const r = vinculo.ref.trim()
                      const ref = /^\d+$/.test(r) ? `entrada:${r}` : r.replace(/\s+/g, '').toLowerCase()
                      void hacer(() => api(`/api/entradas/casos/${id}/vinculos`, { method: 'POST', body: JSON.stringify({ ref, rol: vinculo.rol }) }).then((x) => { setVinculo({ ref: '', rol: 'documento' }); setVerVincular(false); return x }), 'Vinculado al caso.')
                    }}>Vincular</Button>
                  </Box>
                </Box>
              )}
            </>
          )}
          {pestana === 'acciones' && (
            <>
              {f.acciones.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ py: 1 }}>Sin acciones registradas.</Typography>}
              {f.acciones.map((a) => (
                <Box key={a.id} sx={{ display: 'flex', gap: 1, alignItems: 'center', py: 0.875, borderBottom: '1px solid', borderColor: 'divider', opacity: a.estado === 'pendiente' ? 1 : 0.6 }}>
                  <Box sx={{ minWidth: 0, flex: 1 }}>
                    <Typography variant="body2" sx={{ textDecoration: a.estado === 'hecha' ? 'line-through' : 'none' }}>{a.descripcion}</Typography>
                    <Typography {...lineaTenue}>{[a.tipo_etiqueta, a.quien, a.responsable && `a cargo de ${a.responsable}`, a.plazo && `plazo ${a.plazo}`, a.estado !== 'pendiente' ? a.estado : ''].filter(Boolean).join(' · ')}</Typography>
                  </Box>
                  {!soloLectura && a.estado === 'pendiente' && (
                    <>
                      {(a.tipo === 'oficiar' || a.tipo === 'reiterar') && <Button size="small" onClick={() => prepararOficio(a)} sx={{ textTransform: 'none' }}>Redactar</Button>}
                      <Tooltip title="Hecha"><IconButton size="small" aria-label="Marcar como hecha" onClick={() => void hacer(() => api(`/api/entradas/casos/${id}/acciones/${a.id}`, { method: 'PUT', body: JSON.stringify({ estado: 'hecha' }) }), '')}><CheckIcon fontSize="small" /></IconButton></Tooltip>
                      <Tooltip title="Descartar"><IconButton size="small" aria-label="Descartar" onClick={() => void hacer(() => api(`/api/entradas/casos/${id}/acciones/${a.id}`, { method: 'PUT', body: JSON.stringify({ estado: 'descartada' }) }), '')}><CloseIcon fontSize="small" /></IconButton></Tooltip>
                    </>
                  )}
                  {!soloLectura && a.estado !== 'pendiente' && <Button size="small" sx={{ textTransform: 'none' }} onClick={() => void hacer(() => api(`/api/entradas/casos/${id}/acciones/${a.id}`, { method: 'PUT', body: JSON.stringify({ estado: 'pendiente' }) }), '')}>Reabrir</Button>}
                </Box>
              ))}
              {!soloLectura && !verNuevaAccion && (
                <Button size="small" startIcon={<AddIcon />} onClick={() => setVerNuevaAccion(true)} sx={{ textTransform: 'none', alignSelf: 'flex-start', mt: 1 }}>Agregar una acción</Button>
              )}
              {!soloLectura && verNuevaAccion && (
                <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center', mt: 1.25 }}>
                  <TextField size="small" autoFocus label="Qué" value={nueva.descripcion} onChange={(e) => setNueva({ ...nueva, descripcion: e.target.value })} sx={{ flex: '1 1 100%' }} />
                  <TextField select size="small" label="Tipo" value={nueva.tipo} onChange={(e) => setNueva({ ...nueva, tipo: e.target.value })} sx={{ flex: '1 1 180px' }}>
                    {TIPOS_ACCION.map(([k, t]) => <MenuItem key={k} value={k}>{t}</MenuItem>)}
                  </TextField>
                  <TextField size="small" type="date" label="Plazo" InputLabelProps={{ shrink: true }} value={nueva.plazo} onChange={(e) => setNueva({ ...nueva, plazo: e.target.value })} sx={{ flex: '1 1 150px' }} />
                  <Box sx={{ display: 'flex', gap: 0.5, ml: 'auto' }}>
                    <Button size="small" color="inherit" onClick={() => setVerNuevaAccion(false)}>Cancelar</Button>
                    <Button size="small" variant="contained" disableElevation disabled={ocupado || nueva.descripcion.trim().length < 2}
                      onClick={() => void hacer(() => api(`/api/entradas/casos/${id}/acciones`, { method: 'POST', body: JSON.stringify(nueva) }).then((r) => { setNueva({ tipo: 'accion', descripcion: '', plazo: '' }); setVerNuevaAccion(false); return r }), 'Acción registrada.')}>Agregar</Button>
                  </Box>
                </Box>
              )}
            </>
          )}
          {pestana === 'analisis' && (
            <>
              {f.analisis.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ py: 1 }}>Sin análisis. Ábralo desde un documento del caso: «Análisis».</Typography>}
              {f.analisis.map((a) => (
                <Box key={a.id} sx={{ py: 1, borderBottom: '1px solid', borderColor: 'divider' }}>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>{a.perfil_etiqueta}</Typography>
                  <Typography {...lineaTenue}>{[a.estado === 'aplicado' ? 'llevado a la ficha' : a.estado, fechaHora(a.creado_en), a.usuario].filter(Boolean).join(' · ')}</Typography>
                  {a.resumen && <Typography variant="caption" component="div" sx={{ whiteSpace: 'pre-wrap', mt: 0.25 }}>{a.resumen}</Typography>}
                  {a.entrada_id && <Link component="button" variant="caption" data-ruta={`/recibidos?ver=${a.entrada_id}`} onClick={() => navegar(`/recibidos?ver=${a.entrada_id}`)}>Ver el documento</Link>}
                </Box>
              ))}
            </>
          )}
          {pestana === 'historial' && f.historial.map((h) => (
            <Box key={h.id} sx={{ py: 0.75, borderBottom: '1px solid', borderColor: 'divider' }}>
              <Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>
                <Box component="span" sx={{ fontWeight: 600 }}>{h.campo}</Box>
                {h.antes ? <Box component="span" sx={{ color: 'text.secondary' }}>: «{h.antes.slice(0, 120)}» → </Box> : ': '}«{h.despues.slice(0, 160)}»
              </Typography>
              <Typography {...lineaTenue}>{[fechaHora(h.creado_en), h.usuario || 'el sistema', h.fuente.startsWith('analisis:') ? `del análisis n.º ${h.fuente.slice(9)}` : h.fuente].filter(Boolean).join(' · ')}</Typography>
            </Box>
          ))}
        </Box>
      </Box>

      {/* Lo editado queda en el borrador hasta guardarlo: la barra queda al pie mientras haya cambios. */}
      {sucio && !soloLectura && (
        <Box sx={{ position: 'sticky', bottom: 0, zIndex: 2, display: 'flex', gap: 1, alignItems: 'center', px: { xs: 2, sm: 2.5 }, py: 1.25,
          bgcolor: 'background.paper', borderTop: '1px solid', borderColor: 'divider', boxShadow: '0 -6px 18px rgba(0,0,0,.06)' }}>
          <Typography variant="body2" color="text.secondary" sx={{ flex: 1 }}>{cambiados.size} cambio{cambiados.size === 1 ? '' : 's'} sin guardar</Typography>
          <Button color="inherit" onClick={() => setEdit({})} disabled={ocupado}>Descartar</Button>
          <Button variant="contained" disableElevation onClick={() => void guardar()} disabled={ocupado}>Guardar</Button>
        </Box>
      )}

      <Dialog open={Boolean(mef)} onClose={() => setMef(null)} fullWidth maxWidth="sm">
        <DialogTitle>Lo que dice hoy el MEF del CUI {f.clave}</DialogTitle>
        {mef && (
          <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            <Typography variant="body2"><b>{mef.resumen}</b></Typography>
            {/* La fuente en APA 7, con la URL entera como enlace (2026-11-16). */}
            <Typography variant="caption" color="text.secondary" sx={{ overflowWrap: 'anywhere' }}>Fuente: <ConEnlace texto={mef.fuente} /></Typography>
            {mef.cambios.length === 0 ? (
              <Alert severity="success" sx={{ py: 0 }}>La ficha ya está al día con el MEF.</Alert>
            ) : (
              <Box>
                <Typography variant="overline" sx={{ color: 'text.secondary' }}>Se pondría al día</Typography>
                {mef.cambios.map((c) => (
                  <Typography key={c.campo} variant="body2" sx={{ py: 0.25 }}><b>{c.etiqueta}:</b> {c.despues}{c.antes ? <Box component="span" sx={{ color: 'text.secondary' }}> (antes: {c.antes})</Box> : null}</Typography>
                ))}
                <Typography variant="caption" color="text.secondary">Lo que escribió el equipo (el nombre, las unidades) no se pisa: solo se llena si está vacío.</Typography>
              </Box>
            )}
          </DialogContent>
        )}
        <DialogActions>
          {!soloLectura && mef?.situacion_sugerida && (
            <Button disabled={ocupado} onClick={() => { const m = mef!; void hacer(() => api<Ficha>(`/api/entradas/casos/${id}`, { method: 'PUT', body: JSON.stringify({ situacion: m.situacion_sugerida, situacion_fuente: m.fuente }) }), 'Situación oficial registrada con su fuente.').then(() => setMef(null)) }}>
              Usar como situación oficial
            </Button>
          )}
          {!soloLectura && mef && mef.cambios.length > 0 && (
            <Button variant="contained" disableElevation disabled={ocupado} onClick={() => void hacer(async () => (await api<{ caso: Ficha }>(`/api/entradas/casos/${id}/mef`, { method: 'POST' })).caso, 'Ficha puesta al día con el MEF.').then(() => setMef(null))}>
              Poner la ficha al día
            </Button>
          )}
        </DialogActions>
      </Dialog>

      <OficioCui casoId={modelosCui ? id : null} abierto={modelosCui} alCerrar={() => setModelosCui(false)}
        alAvisar={(t, error) => alAvisar(error ? 'error' : 'success', t)}
        alCrear={(_, ruta) => { setModelosCui(false); void cargar(); alCambiar(); if (ruta) navegar(ruta) }} />

      <Dialog open={Boolean(oficio)} onClose={() => setOficio(null)} fullWidth maxWidth="sm">
        <DialogTitle>Borrador del oficio del caso</DialogTitle>
        {oficio && (
          <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, pt: '8px !important' }}>
            <Typography variant="body2" color="text.secondary">Se crea en Gestión documental como borrador, vinculado a este caso. Revíselo allí antes de generarlo: nada se numera aquí.</Typography>
            <TextField size="small" label="Asunto" value={oficio.asunto} onChange={(e) => setOficio({ ...oficio, asunto: e.target.value })} multiline />
            <TextField size="small" label="Entidad" value={oficio.entidad} onChange={(e) => setOficio({ ...oficio, entidad: e.target.value })} />
            <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: '1fr 1fr' }}>
              <TextField size="small" label="Destinatario" value={oficio.destinatario} onChange={(e) => setOficio({ ...oficio, destinatario: e.target.value })} />
              <TextField size="small" label="Cargo" value={oficio.cargo} onChange={(e) => setOficio({ ...oficio, cargo: e.target.value })} />
            </Box>
            <TextField size="small" label="Referencia" value={oficio.referencia} onChange={(e) => setOficio({ ...oficio, referencia: e.target.value })} />
            <TextField size="small" label="Cuerpo (un párrafo por línea en blanco)" value={oficio.parrafos} onChange={(e) => setOficio({ ...oficio, parrafos: e.target.value })} multiline minRows={4} />
          </DialogContent>
        )}
        <DialogActions>
          <Button onClick={() => setOficio(null)}>Cancelar</Button>
          <Button variant="contained" disableElevation disabled={ocupado || !oficio || oficio.asunto.trim().length < 3} onClick={() => {
            const o = oficio!
            void hacer(async () => {
              const r = await api<{ id: number; caso: Ficha }>(`/api/entradas/casos/${id}/oficio`, { method: 'POST', body: JSON.stringify({
                ...o, parrafos: o.parrafos.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean) }) })
              setOficio(null)
              const ruta = rutaDe(`doc:${r.id}`)
              if (ruta) navegar(ruta)
              return r.caso
            }, 'Borrador creado y vinculado al caso.')
          }}>Crear el borrador</Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
