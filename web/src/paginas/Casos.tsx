/**
 * CASOS de la Mesa de Partes (2026-11-07; `punku/api_casos.py`): las fichas que reúnen los documentos de un mismo asunto.
 *
 * El audio del equipo: «que estén haciendo una lista de los CUI, qué CUI están en verde, que están actualizados sus
 * presupuestos; y el otro grupo, quiénes piden modificación de ley, quiénes piden archivamiento; luego, oficios por cada
 * uno de esos CUI». Aquí:
 *   - el BUSCADOR por CUI o por número de proyecto de ley abre la ficha, la que existe o la que se propone crear con los
 *     documentos que traen ese código (Edison: «ingresar el CUI y abrir la ficha»);
 *   - el CUADRO de casos, por tipo, con sus columnas propias, el semáforo y las acciones pendientes, se filtra y se
 *     descarga en Excel o CSV tal como está filtrado. Los FILTROS son el panel común de Tiqsi (2026-11-10, fase 3 del plan
 *     de los filtros; `facetasCasos.ts`): la ficha, los datos del MEF con sus términos si son proyectos de inversión, los
 *     datos de su tipo y el lugar en cascada, cada opción con cuántas fichas deja; lo elegido viaja en la URL (`&f=`) y se
 *     guarda como consulta (vista «casos»);
 *   - la FICHA del caso (`FichaCaso`): sus datos, la situación oficial con su fuente, sus documentos y los sugeridos, sus
 *     acciones, sus análisis, su historial, el oficio del caso y su exportación.
 * `?vista=casos` · `&caso=<id>` abre una · `&buscar=cui:2345678` busca por código.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import InputAdornment from '@mui/material/InputAdornment'
import LinearProgress from '@mui/material/LinearProgress'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import SearchIcon from '@mui/icons-material/Search'
import DownloadIcon from '@mui/icons-material/Download'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import FolderSpecialOutlinedIcon from '@mui/icons-material/FolderSpecialOutlined'
import AccountBalanceOutlinedIcon from '@mui/icons-material/AccountBalanceOutlined'
import GavelOutlinedIcon from '@mui/icons-material/GavelOutlined'
import QuestionAnswerOutlinedIcon from '@mui/icons-material/QuestionAnswerOutlined'
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined'
import PersonOutlineIcon from '@mui/icons-material/PersonOutline'
import PolicyOutlinedIcon from '@mui/icons-material/PolicyOutlined'
import RecordVoiceOverOutlinedIcon from '@mui/icons-material/RecordVoiceOverOutlined'
import HistoryEduOutlinedIcon from '@mui/icons-material/HistoryEduOutlined'
import RuleOutlinedIcon from '@mui/icons-material/RuleOutlined'
import WorkOutlineOutlinedIcon from '@mui/icons-material/WorkOutlineOutlined'
import MiscellaneousServicesOutlinedIcon from '@mui/icons-material/MiscellaneousServicesOutlined'
import WarningAmberOutlinedIcon from '@mui/icons-material/WarningAmberOutlined'
import ForumOutlinedIcon from '@mui/icons-material/ForumOutlined'
import MapOutlinedIcon from '@mui/icons-material/MapOutlined'
import VolunteerActivismOutlinedIcon from '@mui/icons-material/VolunteerActivismOutlined'
import PaymentsOutlinedIcon from '@mui/icons-material/PaymentsOutlined'
import RequestQuoteOutlinedIcon from '@mui/icons-material/RequestQuoteOutlined'
import UnfoldMoreIcon from '@mui/icons-material/UnfoldMore'
import TuneIcon from '@mui/icons-material/Tune'
import ButtonBase from '@mui/material/ButtonBase'
import Popover from '@mui/material/Popover'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import Menu from '@mui/material/Menu'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import RefreshIcon from '@mui/icons-material/Refresh'
import { ANCHO_RIEL, AsaLista, BotonRedondo, FICHA, FranjaTitulo, RielLista, VacioFicha, filaElegida, filaVelo, usePanelRecogido, Desplazable, FiltrosFacetados, ListaCatalogo, Marco, useAltoHastaAbajo, PALETA, api, copiarTabla, descargarExcel, descargarTexto, filtrarFacetas, resumenFacetas, tablaCsv, tablaMarkdown, type Seleccion, type TablaExportable } from '@qillqa/tiqsi'
import { sinGritos, tipologia, type Tipologia } from '../componentes/entradas/modelo'
import { COLOR_SEMAFORO, sinPrefijo, type CasoBreve } from '../componentes/entradas/CasosRecibido'
import FichaCaso from '../componentes/casos/FichaCaso'
import { FACETAS_CUI } from '../componentes/casos/filtrosCui'
import { facetasDeCasos, registroDeFicha, seleccionAUrl, seleccionDeUrl, seleccionVigente } from '../componentes/casos/facetasCasos'
import { opcionesDeTipo, rotuloDeTipo } from '../componentes/casos/tiposCaso'
import { opcionesMesa } from './opciones'

interface CasoFila extends CasoBreve {
  entidad: string
  provincia: string
  distrito: string
  situacion: string
  datos: Record<string, string>
  resumen: string
  creado_en?: string | null
  actualizado_en: string | null
}

interface Propuesta { tipo: string; clave: string; titulo: string; etiqueta: string; recibidos: { ref: string; entrada_id: number; asunto: string; remitente: string; fecha: string }[] }

/** «2345678» → cui; «123/2026», «PL 123-2026» → pl; lo demás, texto. */
export function codigoDe(q: string): { tipo: string; valor: string } | null {
  const t = q.trim()
  const m = /^(cui|pl|snip)\s*[:\s]\s*(.+)$/i.exec(t)
  if (m) return { tipo: m[1].toLowerCase(), valor: m[2].trim() }
  if (/^\d{7}$/.test(t.replace(/[\s.-]/g, ''))) return { tipo: 'cui', valor: t.replace(/\D/g, '') }
  if (/^(p\.?\s?l\.?\s*)?\d{1,5}\s*[/-]\s*\d{4}/i.test(t)) return { tipo: 'pl', valor: t.replace(/^p\.?\s?l\.?\s*/i, '') }
  return null
}

export default function Casos() {
  const tema = useTheme()
  const ancha = useMediaQuery(tema.breakpoints.up('md'))
  // La lista de fichas se recoge para dejarle el ancho a la ficha abierta (2026-12-13).
  const [listaRecogida, alternarLista] = usePanelRecogido('casos_lista')
  const altoVentana = useAltoHastaAbajo(ancha)
  const [consulta, setConsulta] = useSearchParams()
  const [tipos, setTipos] = useState<Tipologia | null>(null)
  const [filas, setFilas] = useState<CasoFila[] | null>(null)
  const [q, setQ] = useState('')
  const [propuesta, setPropuesta] = useState<Propuesta | null>(null)
  const [aviso, setAviso] = useState<{ tipo: 'success' | 'error' | 'info'; texto: string } | null>(null)
  const tipo = consulta.get('tipo') ?? ''
  // Lo elegido en el panel de filtros, en la URL (`&f=`); sin ella, las fichas abiertas y en seguimiento.
  // Memoizada por su texto: un objeto nuevo en cada dibujo rehace los cálculos que dependen de ella sin fin.
  const fTexto = consulta.get('f')
  const sel = useMemo(() => seleccionDeUrl(fTexto), [fTexto])
  const [universo, setUniverso] = useState(false)
  const abierto = Number(consulta.get('caso') ?? '') || null
  const poner = (cambios: Record<string, string>) => {
    const c = new URLSearchParams(consulta)
    for (const [k, v] of Object.entries(cambios)) { if (v) c.set(k, v); else c.delete(k) }
    setConsulta(c, { replace: !('caso' in cambios) })
  }
  const soloLectura = (localStorage.getItem('qillqa_rol') ?? '') === 'invitado'
  const avisar = (t: 'success' | 'error' | 'info', texto: string) => setAviso({ tipo: t, texto })

  useEffect(() => { tipologia().then(setTipos).catch(() => setTipos(null)) }, [])
  // Se traen TODAS las fichas (solo el texto buscado filtra en el servidor); el tipo y los filtros se aplican aquí, con las
  // cuentas de cada opción al día (el panel común de Tiqsi).
  const filtros = useCallback(() => {
    const p = new URLSearchParams({ estado: 'todos', limite: '5000' })
    if (q.trim() && !codigoDe(q)) p.set('q', q.trim())
    return p
  }, [q])
  const cargar = useCallback(async () => {
    try {
      const r = await api<{ items: CasoFila[] }>(`/api/entradas/casos?${filtros()}`)
      setFilas(r.items)
    } catch (e) {
      setFilas([])
      avisar('error', e instanceof Error ? e.message : 'No se pudo cargar los casos.')
    }
  }, [filtros])
  const camposDelTipo = useMemo(() => (tipo ? tipos?.casos[tipo]?.campos ?? {} : {}), [tipo, tipos])
  const facetas = useMemo(() => facetasDeCasos(tipo, camposDelTipo, filas ?? [], FACETAS_CUI), [tipo, camposDelTipo, filas])
  // Las pestañas cuentan con los filtros de la ficha y del lugar (los de un tipo, como los del MEF, no cuentan en otro).
  const facetasGenerales = useMemo(() => facetasDeCasos('', {}, filas ?? []), [filas])
  const registros = useMemo(() => (filas ?? []).map(registroDeFicha), [filas])
  const registrosDelTipo = useMemo(() => registros.filter((_, i) => !tipo || filas?.[i]?.tipo === tipo), [registros, filas, tipo])
  const visibles = useMemo(() => {
    const ids = new Set(filtrarFacetas(registrosDelTipo, facetas, sel).map((r) => r.id))
    return (filas ?? []).filter((c) => ids.has(c.id))
  }, [registrosDelTipo, facetas, sel, filas])
  // Cuántas fichas hay de cada tipo con los demás filtros (las pestañas de tipo, 2026-11-08); calculado, no guardado.
  const porTipo = useMemo(() => {
    const ids = new Set(filtrarFacetas(registros, facetasGenerales, seleccionVigente(sel, facetasGenerales)).map((r) => r.id))
    return (filas ?? []).filter((c) => ids.has(c.id)).reduce<Record<string, number>>((acc, c) => { acc[c.tipo] = (acc[c.tipo] ?? 0) + 1; return acc }, {})
  }, [registros, facetasGenerales, sel, filas])
  // El selector de tipo (2026-11-14): la lista ordenada con su cuenta; los tipos sin fichas, al final en su grupo.
  const opcionesTipo = useMemo(() => opcionesDeTipo(tipos?.casos ?? {}, porTipo, tipos?.identificadores ?? {}, tipo), [tipos, porTipo, tipo])
  const rotuloTipo = rotuloDeTipo(opcionesTipo, tipo)
  const ponerSel = (s: Seleccion) => poner({ f: seleccionAUrl(s) })
  // Al cambiar de tipo, lo elegido en filtros que el otro tipo no tiene (los del MEF) se suelta.
  const ponerTipo = (t: string) => poner({ tipo: t, f: seleccionAUrl(seleccionVigente(sel, facetasDeCasos(t, t ? tipos?.casos[t]?.campos ?? {} : {}, filas ?? [], FACETAS_CUI))) })
  useEffect(() => { const t = setTimeout(() => void cargar(), q ? 300 : 0); return () => clearTimeout(t) }, [cargar, q])

  // Buscar por código: la ficha que existe se abre; si no, la propuesta con sus documentos.
  const buscarCodigo = useCallback(async (texto: string) => {
    const c = codigoDe(texto)
    if (!c) return
    try {
      const r = await api<{ caso: { id: number } | null; propuesta: Propuesta | null }>(`/api/entradas/casos/clave/${c.tipo}/${encodeURIComponent(c.valor)}`)
      if (r.caso) { setPropuesta(null); poner({ caso: String(r.caso.id), buscar: '' }) }
      else setPropuesta(r.propuesta)
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo buscar.')
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [consulta])
  useEffect(() => {
    const b = consulta.get('buscar')
    if (b) { setQ(b.replace(/^(cui|pl):/i, '')); void buscarCodigo(b) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [consulta.get('buscar')])

  const crearDesdePropuesta = async () => {
    if (!propuesta) return
    try {
      const c = await api<{ id: number }>('/api/entradas/casos', { method: 'POST', body: JSON.stringify({
        tipo: propuesta.tipo, clave: propuesta.clave, titulo: propuesta.titulo, vincular: propuesta.recibidos.map((r) => r.ref) }) })
      setPropuesta(null)
      poner({ caso: String(c.id), buscar: '' })
      void cargar()
      avisar('success', 'Ficha creada con sus documentos.')
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo crear la ficha.')
    }
  }

  // El cuadro tal como se ve (con los filtros del panel), en Excel o CSV.
  const descargar = (formato: 'xlsx' | 'csv') => {
    const t = cuadro()
    if (!t.filas.length) return avisar('info', 'No hay filas que descargar.')
    if (formato === 'csv') return descargarTexto(`${t.nombre}.csv`, tablaCsv(t), 'text/csv;charset=utf-8')
    void descargarExcel(t).catch((e) => avisar('error', e instanceof Error ? e.message : 'No se pudo descargar.'))
  }
  // El cuadro tal como se ve, para pegarlo con columnas en Excel, Calc o Word, o en Markdown (2026-11-07).
  const cuadro = (): TablaExportable => {
    const campos = tipo ? Object.keys(tipos?.casos[tipo]?.campos ?? {}) : []
    return {
      nombre: `casos${tipo ? `-${tipo}` : ''}`, titulo: `Casos${tipo ? `: ${tipos?.casos[tipo]?.etiqueta ?? tipo}` : ''}`,
      nota: `Filtros: ${[...resumenFacetas(facetas, sel).map((x) => x.texto), q.trim() && !codigoDe(q) ? `texto «${q.trim()}»` : ''].filter(Boolean).join(' · ') || 'ninguno'}`,
      cabecera: ['Tipo', 'Clave', 'Título', 'Entidad', 'Provincia', 'Distrito', 'Estado', 'Semáforo', 'Situación oficial', 'Documentos', 'Pendientes', ...campos.map((k) => tipos?.casos[tipo]?.campos[k] ?? k)],
      filas: visibles.map((c) => [c.tipo_etiqueta, c.clave, c.titulo, c.entidad, c.provincia, c.distrito, c.estado, c.semaforo ?? '', c.situacion, c.n_documentos ?? 0, c.n_pendientes ?? 0, ...campos.map((k) => c.datos?.[k] ?? '')]),
    }
  }
  const copiarCuadro = (como: 'tabla' | 'markdown') => {
    const t = cuadro()
    if (!t.filas.length) return avisar('info', 'No hay filas que copiar.')
    void (como === 'tabla' ? copiarTabla(t) : navigator.clipboard.writeText(tablaMarkdown(t)))
      .then(() => avisar('success', como === 'tabla' ? `Cuadro copiado (${t.filas.length} filas): péguelo en Excel, Calc o Word.` : 'Cuadro copiado en Markdown.'))
      .catch(() => avisar('error', 'No se pudo copiar.'))
  }
  // Lo que se ve de cada caso en la lista: lo más útil de su tipo (el cuadro de los CUI: su situación, el PIM y el devengado).
  // (cada fila, según SU tipo, aunque no se filtre), con rótulos cortos
  // La clave con su rótulo corto en la lista: «CUI 2519492», «PL 123/2026», «Pedido 0011-2026-…».
  const CLAVE: Record<string, string> = { proyecto_inversion: 'CUI', proyecto_ley: 'PL', pedido_informacion: 'Pedido' }
  const ICONO_TIPO: Record<string, ReactNode> = {
    proyecto_inversion: <AccountBalanceOutlinedIcon fontSize="small" />, proyecto_ley: <GavelOutlinedIcon fontSize="small" />, pedido_informacion: <QuestionAnswerOutlinedIcon fontSize="small" />,
    actividad_representacion: <GroupsOutlinedIcon fontSize="small" />, solicitud_ciudadana: <PersonOutlineIcon fontSize="small" />, fiscalizacion: <PolicyOutlinedIcon fontSize="small" />,
    articulo_presupuesto: <RequestQuoteOutlinedIcon fontSize="small" />,
    // Los tipos de 2026-11-14.
    control_politico: <RecordVoiceOverOutlinedIcon fontSize="small" />, iniciativa_legislativa: <HistoryEduOutlinedIcon fontSize="small" />,
    implementacion_norma: <RuleOutlinedIcon fontSize="small" />, demanda_laboral: <WorkOutlineOutlinedIcon fontSize="small" />,
    servicio_publico: <MiscellaneousServicesOutlinedIcon fontSize="small" />, emergencia: <WarningAmberOutlinedIcon fontSize="small" />,
    conflicto_social: <ForumOutlinedIcon fontSize="small" />, demarcacion_territorial: <MapOutlinedIcon fontSize="small" />,
    derechos_humanos: <VolunteerActivismOutlinedIcon fontSize="small" />, financiamiento: <PaymentsOutlinedIcon fontSize="small" />,
  }
  const [actualizandoMef, setActualizandoMef] = useState(false)
  const actualizarMef = async () => {
    setActualizandoMef(true)
    avisar('info', 'Consultando el MEF proyecto por proyecto…')
    try {
      const r = await api<{ total: number; items: { clave: string; cambiados?: string[]; error?: string }[] }>('/api/entradas/casos/mef', { method: 'POST' })
      const errores = r.items.filter((x) => x.error)
      avisar(errores.length ? 'info' : 'success', `${r.total - errores.length} de ${r.total} proyecto(s) al día con el MEF${errores.length ? `; sin respuesta: ${errores.map((x) => x.clave).join(', ')}` : ''}.`)
      void cargar()
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo consultar el MEF.')
    } finally {
      setActualizandoMef(false)
    }
  }

  const [anclaFiltros, setAnclaFiltros] = useState<HTMLElement | null>(null)
  const [anclaMas, setAnclaMas] = useState<HTMLElement | null>(null)
  // El botón redondo no da su elemento al pulsar: el menú se ancla a la caja que lo envuelve.
  const anclaDeMas = useRef<HTMLElement | null>(null)
  const [anclaTipo, setAnclaTipo] = useState<HTMLElement | null>(null)
  const nFiltros = resumenFacetas(facetas, sel).length

  const lista = (
    <Desplazable sx={{ flex: 1 }} sxContenido={{ pb: 0.75 }}>
      {filas === null && <LinearProgress />}
      {propuesta && (
        <Alert severity="info" sx={{ m: 1.5 }} action={!soloLectura && <Button size="small" color="inherit" onClick={() => void crearDesdePropuesta()}>Crear la ficha</Button>}>
          <b>No hay ficha de {propuesta.etiqueta.toLowerCase()} {propuesta.clave}.</b>{' '}
          {propuesta.recibidos.length ? `${propuesta.recibidos.length} documento(s) traen ese código: ${propuesta.recibidos.slice(0, 3).map((r) => r.asunto || r.remitente).join('; ')}.` : 'Ningún documento registrado lo trae aún.'}
        </Alert>
      )}
      {/* Las fichas por tipo (2026-11-08, Edison: «no solo recibimos casos o CUI…»). Eran pestañas; con los tipos de
          2026-11-14 son dieciocho y la barra no escala: un botón con el tipo y su cuenta abre la lista ordenada. */}
      <ButtonBase onClick={(e) => setAnclaTipo(e.currentTarget)} focusRipple aria-haspopup="dialog" aria-label={`Tipo de caso: ${rotuloTipo.titulo}, ${rotuloTipo.cuenta} fichas. Cambiar`}
        sx={{ display: 'flex', width: '100%', justifyContent: 'space-between', gap: 1, px: 2, minHeight: 48, borderBottom: '1px solid', borderColor: 'divider', textAlign: 'left',
          ...filaVelo }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25, minWidth: 0 }}>
          <Box sx={{ color: 'text.secondary', display: 'grid', flexShrink: 0 }}>{(tipo && ICONO_TIPO[tipo]) || <FolderSpecialOutlinedIcon fontSize="small" />}</Box>
          <Typography variant="body2" noWrap sx={{ fontWeight: 600 }}>{rotuloTipo.titulo}</Typography>
        </Box>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, color: 'text.secondary', flexShrink: 0 }}>
          <Typography variant="body2" sx={{ fontVariantNumeric: 'tabular-nums' }}>{rotuloTipo.cuenta}</Typography>
          <UnfoldMoreIcon fontSize="small" />
        </Box>
      </ButtonBase>
      <Popover open={Boolean(anclaTipo)} anchorEl={anclaTipo} onClose={() => setAnclaTipo(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }} transformOrigin={{ vertical: 'top', horizontal: 'left' }}
        slotProps={{ paper: { sx: { p: 1.25, width: 380, maxWidth: 'calc(100vw - 24px)', borderRadius: 3, overflow: 'auto',
          // Sobre la barra inferior del celular, nunca debajo (2026-11-14).
          maxHeight: 'min(calc(100dvh - var(--qillqa-barra-inferior, 0px) - 220px), 640px)' } } }}>
        <ListaCatalogo placeholder="Buscar un tipo de caso"
          items={opcionesTipo.map((o) => ({ clave: o.clave || '_todas', titulo: o.titulo, descripcion: o.descripcion, grupo: o.grupo, meta: String(o.cuenta), activo: o.clave === tipo }))}
          alElegir={(i) => { setAnclaTipo(null); ponerTipo(i.clave === '_todas' ? '' : i.clave) }} />
      </Popover>
      {filas && filas.length > 0 && (
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', px: 2, py: 0.5 }} noWrap>
          {visibles.length} ficha{visibles.length === 1 ? '' : 's'}{nFiltros ? ` · ${resumenFacetas(facetas, sel).map((x) => x.texto).join(' · ')}` : ''}
        </Typography>
      )}
      {filas && visibles.map((c) => {
        const elegido = c.id === abierto
        const semaforo = COLOR_SEMAFORO[c.semaforo ?? '']
        return (
          <ButtonBase key={c.id} onClick={() => poner({ caso: String(c.id) })} focusRipple
            aria-current={elegido ? 'true' : undefined}
            // La fila del mosaico (2026-12-13): un velo al cursor y la elegida en tinta (lo que iba en color hereda la letra).
            sx={{ display: 'flex', width: 'calc(100% - 12px)', mx: '6px', alignItems: 'flex-start', textAlign: 'left', gap: 1.5, px: 1.25, py: 1.5, borderRadius: '14px', position: 'relative',
              ...filaVelo,
              '&::after': { content: '""', position: 'absolute', left: 10, right: 10, bottom: 0, height: '1px', bgcolor: elegido ? 'transparent' : 'divider' },
              ...(elegido ? { ...filaElegida, '& .fila-icono': { bgcolor: 'background.paper', color: 'text.primary' }, '& .fila-detalle': { opacity: 0.72 } } : {}) }}>
            {/* El tipo de caso en un círculo; el semáforo que pone el equipo, como un punto en su borde (2026-11-08). */}
            <Box sx={{ position: 'relative', flexShrink: 0 }}>
              <Box className="fila-icono" sx={{ width: 36, height: 36, borderRadius: '50%', display: 'grid', placeItems: 'center', bgcolor: 'action.selected', color: 'text.secondary' }}>{ICONO_TIPO[c.tipo] ?? <FolderSpecialOutlinedIcon fontSize="small" />}</Box>
              {semaforo && <Box title={`Semáforo: ${c.semaforo}`} sx={{ position: 'absolute', right: -1, bottom: -1, width: 12, height: 12, borderRadius: '50%', bgcolor: semaforo, border: '2px solid', borderColor: elegido ? 'text.primary' : 'background.paper' }} />}
            </Box>
            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography variant="body2" sx={{ fontWeight: 600, lineHeight: 1.4, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                {sinGritos(sinPrefijo(c.titulo, c.tipo_etiqueta, c.clave)) || c.tipo_etiqueta}
              </Typography>
              {/* Dos líneas tenues con columnas FIJAS (2026-11-08, Edison: «alinear verticalmente y mostrar lo relevante»). */}
              <Box className="fila-detalle" sx={{ display: 'grid', gridTemplateColumns: '118px minmax(0, 1fr)', columnGap: 1, mt: 0.5, '& > *': { minWidth: 0 } }}>
                <Typography variant="caption" color="text.secondary" noWrap sx={{ fontVariantNumeric: 'tabular-nums' }}>{c.clave ? `${CLAVE[c.tipo] ?? ''} ${c.clave}`.trim() : c.tipo_etiqueta}</Typography>
                <Typography variant="caption" color="text.secondary" noWrap title={sinGritos(c.entidad, 'titulo')}>{[c.distrito, c.provincia].filter(Boolean).join(', ') || sinGritos(c.entidad, 'titulo')}</Typography>
                <Typography variant="caption" noWrap sx={{ color: c.n_documentos ? 'text.secondary' : PALETA.avisoOscuro, fontWeight: !c.n_documentos && elegido ? 600 : 400 }}>
                  {c.n_documentos ? `${c.n_documentos} documento${c.n_documentos === 1 ? '' : 's'}` : 'sin documentos'}
                </Typography>
                <Typography variant="caption" color="text.secondary" noWrap>
                  {[c.situacion ? sinGritos(c.situacion) : '', c.n_pendientes ? `${c.n_pendientes} pendiente${c.n_pendientes === 1 ? '' : 's'}` : ''].filter(Boolean).join(' · ')}
                </Typography>
              </Box>
            </Box>
          </ButtonBase>
        )
      })}
      {filas && visibles.length === 0 && !propuesta && (
        <VacioFicha icono={<FolderSpecialOutlinedIcon />} titulo="Sin fichas con estos filtros" texto="Busque un CUI de siete dígitos, un proyecto de ley (123/2026) o un texto." />
      )}
    </Desplazable>
  )

  const detalle = abierto ? (
    <FichaCaso key={abierto} id={abierto} soloLectura={soloLectura} alCambiar={() => void cargar()} alAvisar={avisar} alCerrar={ancha ? undefined : () => poner({ caso: '' })} />
  ) : (
    <VacioFicha icono={<FolderSpecialOutlinedIcon />} titulo="Elija una ficha" texto="O busque un CUI, un proyecto de ley o un texto para abrir o crear una." sx={{ minHeight: '100%', justifyContent: 'center' }} />
  )

  // Lo que se hace con el cuadro de fichas (antes en el «⋮» de la barra genérica del anfitrión).
  const acciones = [
    { etiqueta: 'Copiar el cuadro (Excel, Calc, Word)', icono: <ContentCopyIcon fontSize="small" />, alPulsar: () => copiarCuadro('tabla') },
    { etiqueta: 'Copiar el cuadro en Markdown', icono: <ContentCopyIcon fontSize="small" />, alPulsar: () => copiarCuadro('markdown') },
    { etiqueta: 'Descargar el cuadro en Excel', icono: <DownloadIcon fontSize="small" />, alPulsar: () => descargar('xlsx') },
    { etiqueta: 'Descargar el cuadro en CSV', icono: <DownloadIcon fontSize="small" />, alPulsar: () => descargar('csv') },
    // El cuadro de los CUI al día con la consulta de inversiones del MEF (2026-11-07).
    !soloLectura && { etiqueta: actualizandoMef ? 'Consultando el MEF…' : 'Actualizar los proyectos de inversión del MEF', alPulsar: () => void actualizarMef(), deshabilitada: actualizandoMef },
  ].filter(Boolean) as { etiqueta: string; icono?: ReactNode; alPulsar: () => void; deshabilitada?: boolean }[]

  return (
    <Marco modulo="recibidos" fondo={PALETA.fondo} opciones={opcionesMesa('casos', (v) => setConsulta(new URLSearchParams(v ? { vista: v } : {})))}>
      {/* En la PC, la página ocupa justo la ventana: la lista y la ficha, cada una con su barra (2026-11-09). */}
      <Box ref={altoVentana.ref} sx={{ display: 'flex', flexDirection: 'column', gap: { xs: 1, md: 1.5 }, p: { xs: 1, sm: 1.5 }, flex: 1, minHeight: 0, ...(ancha ? { height: altoVentana.alto, flex: 'none', overflow: 'hidden' } : {}) }}>
        {/* La franja de título (el mosaico, 2026-12-13): el nombre de la vista con cuántas fichas hay a la vista y, a la
            derecha, lo que era la barra: el buscador, los filtros, actualizar y lo que se hace con el cuadro. */}
        <FranjaTitulo titulo="Fichas de caso" sx={{ flexShrink: 0, py: { xs: 1.5, md: 1.5, lg: 1.75 }, gap: { xs: 1.25, md: 3 } }}
          vacio={filas ? 'Sin fichas con estos filtros' : ' '}
          contexto={filas ? [
            { n: visibles.length, texto: tipo ? `fichas de ${rotuloTipo.titulo.toLowerCase()}` : 'fichas', uno: tipo ? `ficha de ${rotuloTipo.titulo.toLowerCase()}` : 'ficha' },
            { n: visibles.filter((c) => !c.n_documentos).length, texto: 'sin documentos' },
            { n: visibles.reduce((a, c) => a + (c.n_pendientes ?? 0), 0), texto: 'acciones pendientes', uno: 'acción pendiente' },
          ] : []}>
            <TextField size="small" placeholder="CUI, proyecto de ley (123/2026) o texto" value={q} onChange={(e) => { setQ(e.target.value); setPropuesta(null) }}
              onKeyDown={(e) => { if (e.key === 'Enter') void buscarCodigo(q) }} inputProps={{ 'aria-label': 'Buscar una ficha' }}
              InputProps={{ sx: { borderRadius: 999, bgcolor: 'background.paper', pl: 1.5 }, startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> }}
              sx={{ flex: { xs: '1 1 96px', md: '0 1 auto' }, width: { md: 280, lg: 340 }, minWidth: 0 }}
              helperText={codigoDe(q) ? `Enter: abrir la ficha del ${codigoDe(q)!.tipo === 'cui' ? 'CUI' : 'proyecto de ley'} ${codigoDe(q)!.valor}` : undefined} />
            <Button variant="outlined" color="inherit" startIcon={<TuneIcon fontSize="small" />} onClick={(e) => setAnclaFiltros(e.currentTarget)}
              sx={{ flexShrink: 0, minWidth: 0, minHeight: 40, borderRadius: 999, borderColor: nFiltros ? 'text.primary' : 'divider', color: nFiltros ? 'text.primary' : 'text.secondary' }}>
              <Box component="span" sx={{ display: { xs: 'none', sm: 'inline' } }}>Filtros</Box>{nFiltros ? ` · ${nFiltros}` : ''}
            </Button>
            {/* El panel común de filtros de Tiqsi: cada opción con cuántas fichas deja; se guarda como consulta. */}
            <Popover open={Boolean(anclaFiltros)} anchorEl={anclaFiltros} onClose={() => setAnclaFiltros(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}
              slotProps={{ paper: { sx: { p: 1.5, width: 400, maxWidth: 'calc(100vw - 24px)', maxHeight: 'min(78dvh, 720px)', overflow: 'auto', borderRadius: 3 } } }}>
              <Typography sx={{ fontWeight: 600, mb: 1 }}>Filtros{tipo ? ` de ${(tipos?.casos[tipo]?.etiqueta ?? tipo).toLowerCase()}` : ''}</Typography>
              <FiltrosFacetados facetas={facetas} registros={registrosDelTipo} seleccion={sel} alCambiar={ponerSel}
                universo={universo} alCambiarUniverso={setUniverso} vista="casos" unidad="fichas" />
            </Popover>
            <BotonRedondo titulo="Actualizar" alPulsar={() => void cargar()} sx={{ color: 'text.secondary' }}><RefreshIcon /></BotonRedondo>
            <Box component="span" ref={anclaDeMas} sx={{ display: 'inline-flex', flexShrink: 0 }}>
              <BotonRedondo titulo="Copiar, descargar o consultar el MEF" alPulsar={() => setAnclaMas(anclaDeMas.current)} sx={{ color: 'text.secondary' }}><MoreVertIcon /></BotonRedondo>
            </Box>
            <Menu open={Boolean(anclaMas)} anchorEl={anclaMas} onClose={() => setAnclaMas(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}
              slotProps={{ paper: { sx: { borderRadius: 2.5, minWidth: 260 } } }}>
              {acciones.map((a) => (
                <MenuItem key={a.etiqueta} disabled={a.deshabilitada} onClick={() => { setAnclaMas(null); a.alPulsar() }}>
                  {a.icono && <ListItemIcon>{a.icono}</ListItemIcon>}
                  <ListItemText inset={!a.icono} primaryTypographyProps={{ variant: 'body2' }}>{a.etiqueta}</ListItemText>
                </MenuItem>
              ))}
            </Menu>
        </FranjaTitulo>
        {ancha ? (
          <Box sx={{ flex: 1, minHeight: 0, display: 'grid', gap: 1.5, gridTemplateRows: 'minmax(0, 1fr)', gridTemplateColumns: listaRecogida ? `${ANCHO_RIEL}px minmax(0, 1fr)` : '420px minmax(0, 1fr)' }}>
            {listaRecogida && <RielLista rotulo="Mostrar la lista de fichas" alPulsar={alternarLista} sx={{ alignSelf: 'stretch', pt: 1, position: 'static' }} />}
            {/* El asa va FUERA de la ficha de la lista (que recorta a sus esquinas): asoma en el hueco entre las dos. */}
            <Box sx={{ display: listaRecogida ? 'none' : 'flex', flexDirection: 'column', minHeight: 0, minWidth: 0 }}>
              <AsaLista rotulo="Ocultar la lista de fichas" alPulsar={alternarLista} arriba={14} hueco={12} />
              <Box sx={{ ...FICHA, overflow: 'hidden', flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column' }}>{lista}</Box>
            </Box>
            <Box sx={{ ...FICHA, overflow: 'hidden', minHeight: 0, display: 'flex', flexDirection: 'column' }}><Desplazable sx={{ flex: 1 }}>{detalle}</Desplazable></Box>
          </Box>
        ) : (
          <>
            <Box sx={{ ...FICHA, overflow: 'clip', display: 'flex', flexDirection: 'column', flex: '1 0 auto' }}>{lista}</Box>
            <Dialog fullScreen open={Boolean(abierto)} onClose={() => poner({ caso: '' })}>{detalle}</Dialog>
          </>
        )}
      </Box>
      {aviso && (
        <Box sx={{ position: 'fixed', bottom: 'calc(var(--qillqa-barra-inferior, 0px) + 16px)', left: 0, right: 0, display: 'flex', justifyContent: 'center', zIndex: 1400, px: 2 }}>
          <Alert severity={aviso.tipo} variant="filled" onClose={() => setAviso(null)}>{aviso.texto}</Alert>
        </Box>
      )}
      {aviso && <AutoCerrar alCerrar={() => setAviso(null)} clave={aviso.texto} />}
    </Marco>
  )
}

function AutoCerrar({ alCerrar, clave }: { alCerrar: () => void; clave: string }) {
  useEffect(() => { const t = setTimeout(alCerrar, 5000); return () => clearTimeout(t) }, [clave, alCerrar])
  return null
}
