/**
 * RECIBIDOS — la bandeja de entrada de la entidad (2026-10-06; backend/app/api/entradas.py).
 *
 * Lo que llega (cartas de gremios, pedidos de municipios, invitaciones, citaciones,
 * respuestas a nuestros oficios) se registra arrastrando sus PDF: el sistema lee la
 * ficha (n.º STD, remitente, fecha, asunto, atención, plazo) y avisa de los duplicados.
 * Cada entrada tiene responsable, plazo y estado; «Responder» crea el oficio vinculado.
 *
 *   ┌ filtros ─────────────────────────────────────────────────────────────┐
 *   │ lista                 │ ficha y acciones          │ PDF (≥ 1440 px)   │
 *   └───────────────────────┴───────────────────────────┴───────────────────┘
 * En el celular, la lista; el detalle se abre a pantalla completa.
 *
 * Consulta: `?ver=<id>` abre una entrada; `?subir=1` abre la subida (con `&pegar=<id de
 * mensaje>` del chat, la ficha de la primera fila se llena con ese resultado de prompt);
 * `?estado=`, `?vencidas=1`, `?responsable=yo|sin|<id>`, `?atencion=`, `?campana=` filtran; `?pedido=todos|<subtipo>`
 * es la vista «Respuestas a pedidos» de información (2026-10-27), con su franja y `?institucion=<id>`.
 * Módulo propio desde el 2026-10-12 (fase 9.6): sus opciones están en `navegacion.ts`.
 *
 * Los FILTROS son el panel común de Tiqsi (2026-11-10, fase 4 del plan de los filtros): `&f=` lleva lo elegido con las
 * claves de la fuente «recibidos» de los consolidados; el servidor lo aplica y cuenta (`GET /api/entradas?f=`, `panel`),
 * así cada opción dice cuántos documentos deja aunque la lista llegue por partes. Al abrirse, todo menos lo archivado.
 * Lo filtrado se abre tal cual en el Generador de consolidados (servicio del anfitrión `consolidados.ruta`). Los filtros
 * de los enlaces de siempre (`?estado=`, `?vencidas=1`, `?responsable=yo`…) siguen valiendo y se dicen aparte.
 */
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import Popover from '@mui/material/Popover'
import Badge from '@mui/material/Badge'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import RefreshIcon from '@mui/icons-material/Refresh'
import TuneIcon from '@mui/icons-material/Tune'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import ButtonBase from '@mui/material/ButtonBase'
import Menu from '@mui/material/Menu'
import SortIcon from '@mui/icons-material/Sort'
import CheckIcon from '@mui/icons-material/Check'
import LinearProgress from '@mui/material/LinearProgress'
import Dialog from '@mui/material/Dialog'
import Snackbar from '@mui/material/Snackbar'
import Alert from '@mui/material/Alert'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined'
import MoveToInboxOutlinedIcon from '@mui/icons-material/MoveToInboxOutlined'
import TableChartOutlinedIcon from '@mui/icons-material/TableChartOutlined'
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined'
import { sinLaInicial } from '../componentes/entradas/registro'
import { Desplazable, ElegirEntrada, FiltrosFacetados, Marco, PALETA, api, resumenFacetas, servicio, type ConteosServidor, type Faceta, type Seleccion } from '@qillqa/tiqsi'
import { hoyIso, textoDeMensaje, type MiembroEquipo } from '../componentes/entradas/apoyo'
import SubirEntradas, { ADMITIDOS, ZonaSoltar, type PegadoEnSubida } from '../componentes/entradas/SubirEntradas'
import DetalleEntrada from '../componentes/entradas/DetalleEntrada'
import PapeleraRecibidos, { restaurar } from '../componentes/entradas/PapeleraRecibidos'
import { ESTADOS, ORDENES, PEDIDOS, atencionDe, fechaCorta, fechaSegunOrden, pedidoDe, sinGritos, type Entrada, type OrdenRecibidos, estadoVisible } from '../componentes/entradas/modelo'
import { textoLimite } from '../componentes/entradas/plazo'
import { FiltroEtiquetas, MarcasEtiquetas } from '../componentes/entradas/EtiquetasRecibido'
import { quienDe } from '../componentes/entradas/orden'
import { notaDeBusqueda, tonoDeBusqueda, type Busqueda } from '../componentes/entradas/busqueda'
import { autosDisponibles, pasaEtiquetas, type ElegidaFiltro } from '../componentes/entradas/etiquetas'
import { etiquetasAUrl, etiquetasDeUrl, filasAlVolver, guardarDesplazamiento, leerDesplazamiento } from '../componentes/entradas/memoriaLista'
import { BarraPedidos } from '../componentes/entradas/PedidosInformacion'
import FranjaCifras from '../componentes/entradas/FranjaCifras'
import RangoFechas from '../componentes/entradas/RangoFechas'
import { Buscador, Iniciales, MarcaCopiaTelegram, Vacio } from '../componentes/entradas/estilo'
import { VisorArchivos } from '../componentes/entradas/ArchivosRecibido'
import Casos from './Casos'
import Agendas from './Agendas'
import Analitica from './Analitica'
import { opcionesMesa } from './opciones'

type Aviso = { tipo: 'success' | 'error' | 'info'; texto: string; /** «Deshacer» una eliminación: su id en la papelera. */ deshacer?: number }

/** «Oficio Múltiple N°0014-2026-2027-ABC-CD/CRP» → «0014»: lo que cabe en una línea de la bandeja (el completo, al pasar el ratón). */
const numeroCorto = (numero: string): string => /\d{3,}/.exec(numero)?.[0] ?? numero
/** Cuántos recibidos trae cada página de la lista (2026-11-09). */
const POR_PAGINA = 100

/** `sessionStorage`, o null si el navegador no lo deja leer (ventana privada, datos bloqueados). */
function sessionStorageSeguro(): Storage | null {
  try { return window.sessionStorage } catch { return null }
}
/** Al abrir la lista, todo menos lo archivado (como antes); es `SELECCION_INICIAL_MESA` de punku/consolidados.py. */
const SELECCION_INICIAL: Seleccion = { estado_etiqueta: { valores: ['Nueva', 'En atención', 'Respondida'] } }
function seleccionDeUrl(texto: string | null, porDefecto: Seleccion): Seleccion {
  if (texto === null) return porDefecto
  try { const s = JSON.parse(texto) as unknown; return s && typeof s === 'object' && !Array.isArray(s) ? (s as Seleccion) : porDefecto } catch { return porDefecto }
}

function FilaEntrada({ e, activa, hoy, orden, alElegir }: { e: Entrada; activa: boolean; hoy: string; orden: OrdenRecibidos; alElegir: () => void }) {
  const abierta = e.estado === 'nueva' || e.estado === 'en_atencion'
  // Una respuesta que no pide nada al despacho (2026-11-09, punku/atencion.py): abierta, pero sin nada que atender.
  const sinAccion = abierta && e.requiere_atencion === false
  // La invitación cuyo evento ya pasó está cerrada (2026-11-25): no se resalta como nueva.
  const nueva = e.estado === 'nueva' && !e.evento_pasado
  const quien = quienDe(e)
  return (
    <ButtonBase
      onClick={alElegir}
      sx={{
        display: 'flex', width: '100%', alignItems: 'flex-start', textAlign: 'left', gap: 1.5, pl: 2, pr: 1.75, py: 1.5,
        borderBottom: '1px solid', borderColor: 'divider', position: 'relative',
        bgcolor: activa ? `${PALETA.acento}0F` : 'transparent',
        '&:hover': { bgcolor: activa ? `${PALETA.acento}14` : 'action.hover' },
        // La elegida, con una raya del acento a la izquierda (como un correo abierto).
        '&::before': { content: '""', position: 'absolute', left: 0, top: 8, bottom: 8, width: 3, borderRadius: '0 3px 3px 0', bgcolor: activa ? PALETA.acento : 'transparent' },
      }}
    >
      {/* Como una bandeja de correo (2026-10-22; rediseño del 2026-11-08): la inicial de quien escribe, quién y cuándo, el
          asunto en dos líneas y UNA línea tenue con lo demás. Solo el plazo vencido o por vencer y lo que hay que revisar
          llevan color; lo nuevo, en negrita y con la inicial en el acento. */}
      <Iniciales nombre={e.remitente || ""} resaltado={nueva} />
      <Box sx={{ minWidth: 0, flex: 1 }}>
        <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
          <Typography variant="body2" sx={{ fontWeight: nueva ? 700 : 600, flex: 1, minWidth: 0, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflowWrap: 'anywhere' }}>{quien}</Typography>
          {/* La fecha según el orden elegido (2026-11-10): la del documento, la de subida o la de recepción. */}
          <Typography variant="caption" title={ORDENES.find((o) => o.clave === orden)?.fecha}
            sx={{ flexShrink: 0, fontVariantNumeric: 'tabular-nums', color: nueva ? 'text.primary' : 'text.secondary', fontWeight: nueva ? 600 : 400 }}>
            {fechaCorta(fechaSegunOrden(e, orden))}
          </Typography>
        </Box>
        <Typography variant="body2" sx={{ mt: 0.25, color: nueva ? 'text.primary' : 'text.secondary', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden', lineHeight: 1.4 }}>
          {/* El nombre del archivo nunca hace de asunto (2026-11-10, REC-2026-00110 «Scan20261110123940»). */}
          {e.asunto || e.documento ? sinGritos(e.asunto || e.documento) : <Box component="span" sx={{ fontStyle: 'italic' }}>Sin asunto, por completar</Box>}
        </Typography>
        <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5, display: 'flex', gap: 0.75, alignItems: 'flex-start', minWidth: 0, position: 'relative' }}>
          {/* El plazo en una columna fija (2026-11-08, Edison: «“venció hace x días” debe estar alineado verticalmente»). */}
          <Box component="span" sx={{ width: 112, flexShrink: 0, color: e.vencida ? PALETA.error : e.por_vencer ? PALETA.avisoOscuro : 'text.secondary', fontWeight: e.vencida || e.por_vencer ? 600 : 400 }}>
            {e.evento_pasado ? 'evento pasado' : sinAccion ? 'sin acción' : (e.plazo_limite || e.plazo) && abierta ? textoLimite(e, hoy) : e.estado === 'respondida' ? 'respondido' : e.estado === 'archivada' ? 'archivado' : 'sin plazo'}
          </Box>
          {/* Lo demás en hasta dos renglones (2026-11-16, Edison: «hay letras ocultas»; antes uno solo con «…»). */}
          <Box component="span" sx={{ flex: 1, minWidth: 0, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflowWrap: 'anywhere' }}>
          {[
            <span key="e">{e.evento_pasado ? 'Cerrado' : estadoVisible(e.estado, e.forma_atencion)}</span>,
            e.pedido ? <Box key="i" component="span" sx={{ color: 'text.primary', fontWeight: 600 }}>{pedidoDe(e.pedido)}</Box> : null,
            e.responde_a ? <span key="o" title={e.responde_a.numero}>responde al {numeroCorto(e.responde_a.numero)}</span> : null,
            !e.responde_a && e.responde_a_propuesto_doc
              ? <Box key="op" component="span" sx={{ color: PALETA.avisoOscuro, fontWeight: 600 }} title={e.responde_a_propuesto_doc.numero}>¿responde al {numeroCorto(e.responde_a_propuesto_doc.numero)}?</Box> : null,
            // Pide fecha en la Agenda (2026-12-07, Edison: «si falta agendar, un indicativo»): mientras no la tiene se
            // lee «falta agendar» en el color de aviso; cuando la Agenda ya la tiene, «agendado».
            e.falta_agendar ? <Box key="ag" component="span" sx={{ color: PALETA.avisoOscuro, fontWeight: 600 }}>falta agendar</Box>
              : !e.pedido && e.atencion === 'agendar' ? <span key="ag">agendado</span>
              : !e.pedido && e.atencion ? <span key="a">{atencionDe(e.atencion)}</span> : null,
            e.requiere_revision ? <Box key="r" component="span" sx={{ color: PALETA.avisoOscuro, fontWeight: 600 }}>por revisar</Box> : null,
            e.mesa ? <Box key="m" component="span" sx={{ color: e.mesa.vencido ? PALETA.error : 'inherit' }}>mesa virtual: {e.mesa.estado_texto.toLowerCase()}</Box> : null,
            e.responsable ? <span key="q">{e.responsable}</span> : null,
            (e.n_archivos ?? 1) > 1 ? <span key="n">{e.n_archivos} archivos</span> : null,
            e.campana ? <span key="k">{e.campana}</span> : null,
          ].filter(Boolean).flatMap((x, i) => (i ? [<Box key={`·${i}`} component="span" sx={{ opacity: 0.5, mx: 0.75 }}>·</Box>, x] : [x]))}
          </Box>
          {/* ¿Su aviso sigue en el grupo de Telegram? (2026-12-07). FUERA DEL FLUJO, dentro del `pr: 1.75` que la fila
              ya reserva: no le quita ancho a nada, así que ninguna fila crece un renglón por llevarla, y queda
              alineada de fila en fila para recorrer la lista de un vistazo. En el flujo apretaba lo de al lado y a
              375 px el borde la cortaba (las dos cosas, vistas en pantalla el 2026-12-07).
              `right: 0` y no `-11px`: colgada fuera del relleno caía justo en el carril de la barra de desplazamiento,
              que la tapaba fila tras fila (2026-12-07, Edison: «la barra está tapando los puntos»). La barra tiene su
              propio carril reservado abajo (`scrollbarGutter`), así que ya no se pisan. */}
          <MarcaCopiaTelegram copias={e.copias_telegram} fecha={fechaCorta} sx={{ position: 'absolute', right: 0, top: 0 }} />
        </Typography>
        {/* Las etiquetas, tenues (2026-11-10): las puestas a mano con su punto; las automáticas, con borde punteado. */}
        <MarcasEtiquetas ids={e.etiquetas} autos={e.etiquetas_auto} />
      </Box>
    </ButtonBase>
  )
}

/** La Mesa de Partes con sus vistas (2026-11-07): lo recibido, los casos, el análisis con sus cuadros y el seguimiento de
 *  lo enviado, todas en `/recibidos` (`?vista=`), para que los enlaces de siempre sigan valiendo. */
export default function MesaDePartes() {
  const [consulta] = useSearchParams()
  const vista = consulta.get('vista') ?? ''
  if (vista === 'casos') return <Casos />
  if (vista === 'agendas') return <Agendas />
  if (vista === 'analitica' || vista === 'seguimiento') return <Analitica vista={vista} />
  return <Entradas />
}

function Entradas() {
  const tema = useTheme()
  const ancha = useMediaQuery(tema.breakpoints.up('md'))
  const muyAncha = useMediaQuery('(min-width:1440px)')
  const [consulta, setConsulta] = useSearchParams()
  const navegar = useNavigate()
  const ruta = useLocation().pathname
  const [lista, setLista] = useState<Entrada[] | null>(null)
  // El panel común de filtros: sus facetas y conteos los da el servidor con cada página (`panel`).
  const [panel, setPanel] = useState<{ facetas: Faceta[]; conteos: ConteosServidor } | null>(null)
  // Cómo le fue a lo buscado (2026-12-03): «exacta» (todos cumplen cada palabra) o «aproximada» (ninguno las cumplía
  // todas, así que salen los que más se acercan) y las palabras que no se exigieron por no decidir nada.
  const [busqueda, setBusqueda] = useState<Busqueda | null>(null)
  const [total, setTotal] = useState(0)
  const [equipo, setEquipo] = useState<MiembroEquipo[]>([])
  const [campanas, setCampanas] = useState<{ campana: string; total: number; abiertas: number }[]>([])
  // Lo buscado vive en la dirección (`?q=`, 2026-11-13): al volver de una ficha o de otro módulo sigue ahí. El campo
  // tiene su estado propio (escribir no espera a la dirección) y la escribe con replace al dejar de teclear.
  const qUrl = consulta.get('q') ?? ''
  const [q, setQ] = useState(qUrl)
  const qEscrito = useRef(qUrl)
  useEffect(() => {
    // Cambió por fuera (Atrás, un enlace, «vista»): el campo la sigue; lo que escribió este mismo campo no lo pisa.
    if (qUrl !== qEscrito.current) { qEscrito.current = qUrl; setQ(qUrl) }
  }, [qUrl])
  useEffect(() => {
    const v = q.trim()
    if (v === qEscrito.current) return
    const t = setTimeout(() => {
      qEscrito.current = v
      setConsulta((c) => {
        const n = new URLSearchParams(c)
        if (v) n.set('q', v)
        else n.delete('q')
        return n
      }, { replace: true })
    }, 400)
    return () => clearTimeout(t)
  }, [q, setConsulta])
  const [aviso, setAviso] = useState<Aviso | null>(null)
  const [soltados, setSoltados] = useState<File[]>([])
  const [subiendo, setSubiendo] = useState(false)
  // Entrada doble (fase 9.5): el pegado que acompaña a la subida (abrir la caja, o el texto del chat).
  const [pegado, setPegado] = useState<PegadoEnSubida | null>(null)
  const [anclaNuevo, setAnclaNuevo] = useState<HTMLElement | null>(null)
  const [encima, setEncima] = useState(false)
  // En escritorio la página ocupa justo la ventana (lista, ficha y PDF con su propio desplazamiento):
  // su alto es la ventana menos lo que queda arriba (barra y opciones del módulo), medido.
  const raiz = useRef<HTMLDivElement | null>(null)
  const [arriba, setArriba] = useState(90)
  useLayoutEffect(() => {
    const medir = () => raiz.current && setArriba(Math.max(0, Math.round(raiz.current.getBoundingClientRect().top + window.scrollY)))
    medir()
    window.addEventListener('resize', medir)
    return () => window.removeEventListener('resize', medir)
  }, [ancha])
  const rol = localStorage.getItem('qillqa_rol') ?? ''
  const soloLectura = rol === 'invitado'

  const ver = Number(consulta.get('ver') ?? '') || null
  const estado = consulta.get('estado') ?? ''
  const atencion = consulta.get('atencion') ?? ''
  const responsable = consulta.get('responsable') ?? ''
  const vencidas = consulta.get('vencidas') === '1'
  // Lo demorado y lo que vence pronto, por separado (2026-11-25, punku/plazos.py).
  const demoradas = consulta.get('demoradas') === '1'
  const porVencer = consulta.get('por_vencer') === '1'
  const campana = consulta.get('campana') ?? ''
  // Mesa de partes virtual (2026-10-12): `?via=mesa_virtual` deja solo lo que llegó por la página pública.
  const via = consulta.get('via') ?? ''
  // Respuestas a pedidos de información (2026-10-27): «todos» o un tipo, y la entidad que respondió.
  const pedido = consulta.get('pedido') ?? ''
  const institucion = consulta.get('institucion') ?? ''
  // Las cifras de la franja (2026-10-28): lo recibido desde una fecha, las respuestas a documentos nuestros y las
  // vinculaciones por confirmar.
  const desde = consulta.get('desde') ?? ''
  // El otro extremo del rango de recepción y «los que falta agendar» (2026-12-07).
  const hasta = consulta.get('hasta') ?? ''
  const sinAgendar = consulta.get('sin_agendar') === '1'
  const responde = consulta.get('responde') === '1'
  const propuesta = consulta.get('propuesta') === '1'
  // ¿Llegó con filtros de un enlace de siempre (el Inicio, la franja, un pedido)? Entonces el panel empieza vacío.
  const legado = Boolean(estado || atencion || responsable || campana || vencidas || demoradas || porVencer || via || pedido || institucion || desde || hasta || sinAgendar || responde || propuesta)
  // Memoizada por su texto: un objeto nuevo en cada dibujo rehace la carga sin fin.
  const fTexto = consulta.get('f')
  const sel = useMemo(() => seleccionDeUrl(fTexto, legado ? {} : SELECCION_INICIAL), [fTexto, legado])
  const [version, setVersion] = useState(0)
  // El orden (2026-11-10): por omisión, la fecha del documento; se recuerda en este navegador.
  const [orden, setOrdenEstado] = useState<OrdenRecibidos>(() => {
    try { const o = localStorage.getItem('punku_orden_recibidos'); return (ORDENES.some((x) => x.clave === o) ? o : 'documento') as OrdenRecibidos } catch { return 'documento' }
  })
  const setOrden = (o: OrdenRecibidos) => { setOrdenEstado(o); try { localStorage.setItem('punku_orden_recibidos', o) } catch { /* sin almacenamiento */ } }
  // Al BUSCAR manda la relevancia, no la fecha (2026-12-09, Edison: «pongo una palabra y muestra documentos que nada
  // tienen que ver»): el puntaje del servidor pone arriba lo que más se acerca. Si durante la búsqueda se elige otro
  // orden, vale ese mientras dure; al vaciar el buscador vuelve el de siempre, que es el que se recuerda.
  const buscando = q.trim().length > 0
  const [ordenEnBusqueda, setOrdenEnBusqueda] = useState<OrdenRecibidos | null>(null)
  useEffect(() => { if (!buscando) setOrdenEnBusqueda(null) }, [buscando])
  const ordenVisible: OrdenRecibidos = buscando ? (ordenEnBusqueda ?? 'relevancia') : orden
  const elegirOrden = (o: OrdenRecibidos) => (buscando ? setOrdenEnBusqueda(o) : setOrden(o))
  const [anclaOrden, setAnclaOrden] = useState<HTMLElement | null>(null)
  // Las etiquetas del filtro: las puestas a mano las filtra el servidor; las automáticas, lo que ya se cargó.
  // Como el panel, viven en la dirección (`?etq=`, `?universo=1`; 2026-11-13) para volver a ellas.
  const etqTexto = consulta.get('etq') ?? ''
  const filtroEtiquetas = useMemo(() => etiquetasDeUrl(etqTexto), [etqTexto])
  const setFiltroEtiquetas = (elegidas: ElegidaFiltro[]) => ponerVarios({ etq: etiquetasAUrl(elegidas) })
  const universo = consulta.get('universo') === '1'
  const setUniverso = (u: boolean) => ponerVarios({ universo: u ? '1' : '' })
  const etiquetasManuales = filtroEtiquetas.filter((x): x is number => typeof x === 'number').join(',')

  const poner = (clave: string, valor: string) => ponerVarios({ [clave]: valor })
  const ponerVarios = (cambios: Record<string, string>) => {
    const c = new URLSearchParams(consulta)
    for (const [clave, valor] of Object.entries(cambios)) {
      if (valor) c.set(clave, valor)
      else c.delete(clave)
    }
    setConsulta(c, { replace: !('ver' in cambios) })
  }

  // Por partes (2026-11-09, con «Todo»): la primera página al filtrar; «Cargar más» trae la siguiente.
  const parametros = useCallback(() => {
    const p = new URLSearchParams()
    if (q.trim()) p.set('q', q.trim())
    if (estado) p.set('estado', estado)
    if (atencion) p.set('atencion', atencion)
    if (responsable) p.set('responsable', responsable)
    if (vencidas) p.set('vencidas', 'true')
    if (demoradas) p.set('demoradas', 'true')
    if (porVencer) p.set('por_vencer', 'true')
    if (campana) p.set('campana', campana)
    if (via) p.set('via', via)
    if (pedido) p.set('pedido', pedido)
    if (institucion) p.set('institucion', institucion)
    if (desde) p.set('desde', desde)
    if (hasta) p.set('hasta', hasta)
    if (sinAgendar) p.set('sin_agendar', 'true')
    if (responde) p.set('responde', 'true')
    if (propuesta) p.set('propuesta', 'true')
    p.set('limite', String(POR_PAGINA))
    if (ordenVisible !== 'plazo') p.set('orden', ordenVisible)
    if (etiquetasManuales) p.set('etiqueta', etiquetasManuales)
    p.set('f', JSON.stringify(sel))
    if (universo) p.set('universo', 'true')
    return p
  }, [q, estado, atencion, responsable, vencidas, demoradas, porVencer, campana, via, pedido, institucion, desde, hasta, sinAgendar, responde, propuesta, ordenVisible, etiquetasManuales, sel, universo])

  // Dónde se quedó la lista (2026-11-13): se lee al montar, la primera carga trae las filas que había y, ya dibujadas, se
  // vuelve a ese punto; desde ahí se guarda al desplazarse (en la lista, en la PC; en la ventana, en el celular).
  const recuerdo = useRef(leerDesplazamiento(sessionStorageSeguro(), ruta))
  const desplazable = useRef<HTMLDivElement | null>(null)
  const restaurado = useRef(false)
  const cargar = useCallback(async () => {
    try {
      const p = parametros()
      if (!restaurado.current && recuerdo.current) p.set('limite', String(filasAlVolver(POR_PAGINA, recuerdo.current)))
      const r = await api<{ total: number; items: Entrada[]; panel?: { facetas: Faceta[]; conteos: ConteosServidor }; busqueda?: Busqueda }>(`/api/entradas?${p}`)
      setLista(r.items)
      setTotal(r.total)
      setPanel(r.panel ?? null)
      setBusqueda(r.busqueda ?? null)
      setVersion((v) => v + 1)
    } catch (e) {
      setLista([])
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo cargar la bandeja.' })
    }
  }, [parametros])

  const [cargandoMas, setCargandoMas] = useState(false)
  const cargarMas = async () => {
    if (!lista) return
    const p = parametros()
    p.set('desde_n', String(lista.length))
    setCargandoMas(true)
    try {
      const r = await api<{ total: number; items: Entrada[] }>(`/api/entradas?${p}`)
      const ya = new Set(lista.map((e) => e.id))
      setLista([...lista, ...r.items.filter((e) => !ya.has(e.id))])
      setTotal(r.total)
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudieron cargar más.' })
    } finally {
      setCargandoMas(false)
    }
  }

  useEffect(() => {
    const t = setTimeout(() => void cargar(), q ? 300 : 0)
    return () => clearTimeout(t)
  }, [cargar, q])
  useLayoutEffect(() => {
    if (restaurado.current || lista === null) return
    restaurado.current = true
    const d = recuerdo.current
    if (!d) return
    if (desplazable.current && d.lista) desplazable.current.scrollTop = d.lista
    if (d.ventana) window.scrollTo(0, d.ventana)
  }, [lista])
  const filasCargadas = lista?.length ?? 0
  useEffect(() => {
    let t: ReturnType<typeof setTimeout> | undefined
    const guardar = () => {
      if (!restaurado.current) return
      clearTimeout(t)
      t = setTimeout(() => guardarDesplazamiento(sessionStorageSeguro(), ruta,
        { lista: desplazable.current?.scrollTop ?? 0, ventana: window.scrollY, filas: filasCargadas }), 150)
    }
    const el = desplazable.current
    window.addEventListener('scroll', guardar, { passive: true })
    el?.addEventListener('scroll', guardar, { passive: true })
    return () => { clearTimeout(t); window.removeEventListener('scroll', guardar); el?.removeEventListener('scroll', guardar) }
  }, [ruta, filasCargadas, ancha])
  useEffect(() => {
    api<MiembroEquipo[]>('/api/admin/equipo').then(setEquipo).catch(() => setEquipo([]))
    api<{ campana: string; total: number; abiertas: number }[]>('/api/entradas/campanas').then(setCampanas).catch(() => {})
  }, [])
  // «Registrar recibidos» desde el menú (`?subir=1`); con `&pegar=<id>` (chat) se trae el texto
  // del mensaje y la primera ficha se llena con él.
  useEffect(() => {
    if (consulta.get('subir') !== '1' || soloLectura) return
    const mid = Number(consulta.get('pegar') ?? '')
    const c = new URLSearchParams(consulta)
    c.delete('subir')
    c.delete('pegar')
    setConsulta(c, { replace: true })
    setSoltados([])
    if (mid) {
      textoDeMensaje(mid)
        .then((texto) => { setPegado({ abrir: true, texto }); setSubiendo(true) })
        .catch(() => { setAviso({ tipo: 'error', texto: 'No se pudo traer el mensaje del chat; pegue el texto a mano.' }); setPegado({ abrir: true }); setSubiendo(true) })
    } else {
      setPegado(null)
      setSubiendo(true)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [consulta])

  const refrescar = () => {
    void cargar()
    api<{ campana: string; total: number; abiertas: number }[]>('/api/entradas/campanas').then(setCampanas).catch(() => {})
  }
  const nombresCampanas = useMemo(() => campanas.map((c) => c.campana), [campanas])
  const hoy = hoyIso()
  const avisar = (tipo: Aviso['tipo'], texto: string) => setAviso({ tipo, texto })
  const abrirSubida = (archivos: File[], conPegado: PegadoEnSubida | null = null) => {
    if (soloLectura) return
    setSoltados(archivos)
    setPegado(conPegado)
    setSubiendo(true)
  }

  const [anclaFiltros, setAnclaFiltros] = useState<HTMLElement | null>(null)
  const [papelera, setPapelera] = useState(false)
  // Los filtros de los enlaces de siempre, en palabras (se dicen aparte en el panel y se quitan juntos).
  const deEnlace = [
    estado === 'abiertas' ? 'por atender' : estado === 'todas' ? 'con lo archivado' : estado ? (ESTADOS.find((x) => x.v === estado)?.t ?? estado).toLowerCase() : '',
    pedido ? (pedido === 'todos' ? 'respuestas a pedidos' : PEDIDOS.find((x) => x.v === pedido)?.t ?? pedido) : '',
    atencion ? atencionDe(atencion) : '',
    responsable === 'yo' ? 'a mi cargo' : responsable === 'sin' ? 'sin responsable' : responsable ? equipo.find((m) => String(m.id) === responsable)?.nombre_completo ?? 'un responsable' : '',
    campana ? `campaña «${campana}»` : '', vencidas ? 'vencidos' : '', demoradas ? 'demorados' : '', porVencer ? 'por vencer' : '', via === 'mesa_virtual' ? 'mesa virtual' : '', sinAgendar ? 'por agendar' : '',
    desde && hasta ? `recibidos del ${desde} al ${hasta}` : desde ? `desde el ${desde}` : hasta ? `hasta el ${hasta}` : '',
    responde ? 'responden a un oficio nuestro' : '', propuesta ? 'vinculación por confirmar' : '',
  ].filter(Boolean)
  // La vista con que se abre (todo menos lo archivado, `SELECCION_INICIAL`) no es un filtro puesto (2026-11-14, Edison: al
  // entrar aparecía «Quitar filtros» sin que nadie hubiera filtrado): solo cuenta lo que la persona cambió.
  const puestos = panel ? resumenFacetas(panel.facetas, sinLaInicial(sel, SELECCION_INICIAL)) : []
  const filtrosActivos = deEnlace.length + puestos.length
  const LEGADO = ['estado', 'atencion', 'responsable', 'campana', 'vencidas', 'demoradas', 'por_vencer', 'via', 'pedido', 'institucion', 'desde', 'hasta', 'sin_agendar', 'responde', 'propuesta']
  const quitarDeEnlace = () => {
    const c = new URLSearchParams(consulta)
    for (const k of LEGADO) c.delete(k)
    setConsulta(c, { replace: true })
  }
  const quitarFiltros = () => {
    // De vuelta a la vista con que se abre la lista (sin `f`, la selección inicial).
    const c = new URLSearchParams(consulta)
    for (const k of LEGADO) c.delete(k)
    c.delete('f')
    setConsulta(c, { replace: true })
  }
  const ponerSel = (s: Seleccion) => ponerVarios({ f: JSON.stringify(s) })
  // Lo filtrado, en el Generador de consolidados (fuente «recibidos», las mismas facetas); solo dentro de Qillqa.
  const rutaConsolidado = servicio<(c: object, nombre?: string) => string>('consolidados.ruta')
  const abrirEnConsolidados = () => {
    if (!rutaConsolidado) return
    setAnclaFiltros(null)
    navegar(rutaConsolidado({ fuente: 'recibidos', facetas: sel }, 'Recibidos filtrados en la Mesa de Partes'))
  }
  // La barra (rediseño del 2026-11-08): en la PC, «Registrar documentos», el buscador, «Filtros» y actualizar en una fila;
  // en el celular, el buscador con sus dos botones al lado (filtros y registrar), para que la lista empiece arriba.
  const filtros = (
    <Box sx={{ px: { xs: 1.5, sm: 2 }, py: 1.25, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', display: 'flex', gap: 1, alignItems: 'center' }}>
      {!soloLectura && (
        // Una sola acción rellena a la vista (Von Restorff, 2026-11-13): con una ficha abierta al lado, la principal es su
        // «Responder» y «Registrar documentos» pasa a delineado.
        <Button variant={ancha && ver ? 'outlined' : 'contained'} startIcon={<UploadFileOutlinedIcon />} onClick={(e) => setAnclaNuevo(e.currentTarget)}
          sx={{ whiteSpace: 'nowrap', borderRadius: 999, px: 2, flexShrink: 0, display: { xs: 'none', sm: 'inline-flex' } }}>
          Registrar documentos
        </Button>
      )}
      <Buscador valor={q} alCambiar={setQ} placeholder="Buscar remitente, asunto, n.º STD…" />
      <Tooltip title="Filtros">
        <IconButton onClick={(e) => setAnclaFiltros(e.currentTarget)} aria-label="Filtros" sx={{ flexShrink: 0, border: '1px solid', borderColor: filtrosActivos ? PALETA.acento : 'divider', color: filtrosActivos ? PALETA.acento : 'text.secondary' }}>
          <Badge color="primary" badgeContent={filtrosActivos} invisible={!filtrosActivos}><TuneIcon fontSize="small" /></Badge>
        </IconButton>
      </Tooltip>
      <Tooltip title="Actualizar">
        <IconButton onClick={() => void cargar()} aria-label="Actualizar" sx={{ flexShrink: 0, display: { xs: 'none', sm: 'inline-flex' } }}><RefreshIcon fontSize="small" /></IconButton>
      </Tooltip>
      {!soloLectura && (
        <Tooltip title="Registrar documentos">
          <IconButton onClick={(e) => setAnclaNuevo(e.currentTarget)} aria-label="Registrar documentos"
            sx={{ flexShrink: 0, display: { xs: 'inline-flex', sm: 'none' }, bgcolor: 'primary.main', color: 'primary.contrastText', '&:hover': { bgcolor: 'primary.dark' } }}>
            <UploadFileOutlinedIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      )}
      <Popover open={anclaFiltros !== null} anchorEl={anclaFiltros} onClose={() => setAnclaFiltros(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}
        slotProps={{ paper: { sx: { p: 1.5, width: 400, maxWidth: 'calc(100vw - 24px)', maxHeight: 'min(78dvh, 720px)', overflow: 'auto', display: 'grid', gap: 1.25, borderRadius: 3 } } }}>
        <Typography sx={{ fontWeight: 600 }}>Filtros</Typography>
        {/* Lo que vino en el enlace (el Inicio, la franja de cifras, un pedido): se aplica además del panel. */}
        {deEnlace.length > 0 && (
          <Typography variant="caption" color="text.secondary" component="div" sx={{ display: 'flex', alignItems: 'center', gap: 0.5, flexWrap: 'wrap' }}>
            Del enlace: {deEnlace.join(' · ')}
            <Button size="small" onClick={quitarDeEnlace} sx={{ minWidth: 0, py: 0, textTransform: 'none' }}>Quitar</Button>
          </Typography>
        )}
        {panel
          ? <FiltrosFacetados facetas={panel.facetas} conteos={panel.conteos} seleccion={sel} alCambiar={ponerSel} universo={universo} alCambiarUniverso={setUniverso} vista="recibidos" unidad="documentos" />
          : <LinearProgress />}
        <Box sx={{ display: 'flex', gap: 1, borderTop: '1px solid', borderColor: 'divider', pt: 1.25 }}>
          {/* La papelera (2026-10-31): lo eliminado para volver a subirlo. */}
          <Button size="small" color="inherit" startIcon={<DeleteOutlineIcon fontSize="small" />} sx={{ color: 'text.secondary' }}
            onClick={() => { setAnclaFiltros(null); setPapelera(true) }}>Papelera</Button>
          {rutaConsolidado && (
            <Tooltip title={deEnlace.length || q.trim() ? 'Con lo elegido en el panel (no con los filtros del enlace ni lo buscado)' : 'Con lo elegido en el panel'}>
              <Button size="small" color="inherit" startIcon={<TableChartOutlinedIcon fontSize="small" />} sx={{ color: 'text.secondary' }} onClick={abrirEnConsolidados}>
                Abrir en Consolidados
              </Button>
            </Tooltip>
          )}
          <Button size="small" color="inherit" startIcon={<RefreshIcon fontSize="small" />} sx={{ color: 'text.secondary', ml: 'auto', display: { sm: 'none' } }}
            onClick={() => { setAnclaFiltros(null); void cargar() }}>Actualizar</Button>
        </Box>
      </Popover>
    </Box>
  )

  const nota = notaDeBusqueda(busqueda, total)
  // `scrollbarGutter: stable`: el carril de la barra se reserva siempre, esté o no, así que nada de la fila queda
  // debajo de ella y la lista no se mueve un pelo al aparecer (2026-12-07, Edison: «la barra está tapando los puntos»).
  const listaVista = (
    <Desplazable ref={desplazable} sx={{ flex: 1, bgcolor: 'background.paper', scrollbarGutter: 'stable' }}>
      {lista === null && <LinearProgress />}
      {lista && (
        <Box sx={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 1, px: 2, py: 0.75, borderBottom: '1px solid', borderColor: 'divider', position: 'sticky', top: 0, zIndex: 1, bgcolor: 'background.paper' }}>
          <Typography variant="caption" color="text.secondary" sx={{ flex: 1 }}>
            {total} {pedido ? (total === 1 ? 'respuesta a pedido' : 'respuestas a pedidos') : total === 1 ? 'documento' : 'documentos'}{campana ? ` en «${campana}»` : ''}
          </Typography>
          {filtrosActivos > 0 && <Button size="small" onClick={quitarFiltros} sx={{ minWidth: 0, py: 0 }}>Quitar filtros</Button>}
          {nota && (
            <Typography variant="caption" sx={{ width: '100%', color: tonoDeBusqueda(busqueda), display: 'flex', alignItems: 'center', gap: 0.5 }}>
              {busqueda && busqueda.modo !== 'exacta' && <InfoOutlinedIcon sx={{ fontSize: 14 }} />}{nota}
            </Typography>
          )}
          {/* Ordenar y filtrar por etiquetas (2026-11-10, Edison: «poner el botón de ordenar, filtrar, etc. las fichas»). */}
          <FiltroEtiquetas tamano="chico" elegidas={filtroEtiquetas} alCambiar={setFiltroEtiquetas}
            automaticas={autosDisponibles((lista ?? []).map((e) => e.etiquetas_auto))} />
          <RangoFechas desde={desde} hasta={hasta} alCambiar={(d, h) => ponerVarios({ desde: d, hasta: h })} />
          <Tooltip title={`Ordenar: ${ORDENES.find((o) => o.clave === ordenVisible)?.nombre}`}>
            <Button size="small" color="inherit" onClick={(ev) => setAnclaOrden(ev.currentTarget)} startIcon={<SortIcon sx={{ fontSize: '16px !important' }} />}
              sx={{ color: 'text.secondary', minWidth: 0, px: 0.75, py: 0.1, fontSize: 12, textTransform: 'none', whiteSpace: 'nowrap' }}>
              {ORDENES.find((o) => o.clave === ordenVisible)?.nombre}
            </Button>
          </Tooltip>
          <Menu anchorEl={anclaOrden} open={anclaOrden !== null} onClose={() => setAnclaOrden(null)}>
            {ORDENES.filter((o) => o.clave !== 'relevancia' || buscando).map((o) => (
              <MenuItem key={o.clave} dense selected={o.clave === ordenVisible} onClick={() => { elegirOrden(o.clave); setAnclaOrden(null) }} sx={{ gap: 1 }}>
                <Box component="span" sx={{ width: 18, display: 'inline-flex' }}>{o.clave === ordenVisible && <CheckIcon fontSize="small" />}</Box>
                <Box>
                  <Typography variant="body2">{o.nombre}</Typography>
                  <Typography variant="caption" color="text.secondary">Cada ficha muestra {o.fecha}</Typography>
                </Box>
              </MenuItem>
            ))}
          </Menu>
        </Box>
      )}
      {lista?.filter((e) => pasaEtiquetas(e.etiquetas, filtroEtiquetas.filter((x) => typeof x === 'string'), e.etiquetas_auto)).map((e) => (
        <FilaEntrada key={e.id} e={e} hoy={hoy} orden={ordenVisible} activa={e.id === ver} alElegir={() => ponerVarios({ ver: String(e.id), archivo: '' })} />
      ))}
      {lista && lista.length > 0 && lista.length < total && (
        <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 1, py: 1.5 }}>
          <Button size="small" onClick={() => void cargarMas()} disabled={cargandoMas}>
            {cargandoMas ? 'Cargando…' : `Cargar más (${total - lista.length})`}
          </Button>
        </Box>
      )}
      {lista?.length === 0 && (
        <Vacio icono={<MoveToInboxOutlinedIcon />} titulo={busqueda ? `Nada con «${q.trim()}»` : 'Nada con estos filtros'}
          texto={busqueda
            ? 'Se buscó en el asunto, el remitente, el número, el texto del documento y sus anexos, también por la sigla, por el nombre entero y por palabras parecidas. Pruebe con menos palabras, o entre comillas para la frase exacta.'
            : filtrosActivos ? 'Quite algún filtro o busque otra cosa.' : 'Lo que llegue al despacho aparecerá aquí.'}
          accion={!soloLectura ? <Box sx={{ mt: 1, width: '100%', maxWidth: 360 }}><ZonaSoltar alElegir={abrirSubida} /></Box> : undefined} />
      )}
    </Desplazable>
  )

  const detalle = ver ? (
    <DetalleEntrada
      key={ver}
      id={ver}
      equipo={equipo}
      campanas={nombresCampanas}
      pdfAparte={muyAncha}
      soloLectura={soloLectura}
      alCambiar={refrescar}
      alCerrar={ancha ? undefined : () => poner('ver', '')}
      alEliminar={(pid, etiqueta) => {
        poner('ver', '')
        setAviso({ tipo: 'success', texto: `${etiqueta} está en la papelera.`, deshacer: pid })
      }}
      alAvisar={avisar}
    />
  ) : (
    <Vacio icono={<MoveToInboxOutlinedIcon />} titulo="Elija un documento" texto="Su ficha, sus archivos y lo que se puede hacer con él aparecen aquí." />
  )

  const elegida = lista?.find((e) => e.id === ver)

  return (
    <Marco modulo="recibidos" fondo={PALETA.fondo} opciones={opcionesMesa('', (v) => setConsulta(new URLSearchParams(v ? { vista: v } : {})))}>
      <Box
        onDragOver={(e) => {
          if (soloLectura || !e.dataTransfer.types.includes('Files')) return
          e.preventDefault()
          setEncima(true)
        }}
        onDragLeave={(e) => {
          if (e.currentTarget === e.target) setEncima(false)
        }}
        onDrop={(e) => {
          if (soloLectura) return
          e.preventDefault()
          setEncima(false)
          const pdfs = Array.from(e.dataTransfer.files).filter((f) => ADMITIDOS.test(f.name))
          if (pdfs.length) abrirSubida(pdfs)
          else avisar('error', 'Solo se registran PDF, Word o imágenes.')
        }}
        ref={raiz}
        sx={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 0, position: 'relative', ...(ancha ? { height: `calc(100dvh - ${arriba}px)`, flex: 'none', overflow: 'hidden' } : {}) }}
      >
        {filtros}
        <FranjaCifras filtros={{ desde, hasta, estado, atencion, sinAgendar, vencidas, demoradas, responde, propuesta }} version={version} poner={ponerVarios} alCambiar={refrescar} alAvisar={avisar} />
        {pedido && (
          <BarraPedidos
            filtros={{ pedido, estado, vencidas, institucion }}
            version={version}
            poner={ponerVarios}
            alCambiar={refrescar}
            alAvisar={avisar}
          />
        )}
        {encima && (
          <Box sx={{ position: 'absolute', inset: 8, zIndex: 5, border: '2px dashed', borderColor: 'primary.main', borderRadius: 2, bgcolor: `${PALETA.fondo}EB`, display: 'flex', alignItems: 'center', justifyContent: 'center', pointerEvents: 'none' }}>
            <Typography sx={{ fontWeight: 600, color: 'primary.main' }}>Suelte los PDF para leer sus fichas</Typography>
          </Box>
        )}
        {ancha ? (
          <Box sx={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateRows: 'minmax(0, 1fr)', gridTemplateColumns: muyAncha && ver ? '400px minmax(0, 1fr) minmax(0, 1fr)' : '400px minmax(0, 1fr)' }}>
            <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: 0, borderRight: '1px solid', borderColor: 'divider' }}>{listaVista}</Box>
            <Box sx={{ minHeight: 0, overflow: 'hidden', bgcolor: 'background.paper' }}>{detalle}</Box>
            {muyAncha && ver && (
              <Box sx={{ minHeight: 0, p: 1.5, borderLeft: '1px solid', borderColor: 'divider' }}>
                <VisorArchivos entradaId={ver} alto="100%" version={version} respaldo={elegida?.nombre_original}
                  elegido={Number(consulta.get('archivo') ?? '0') || 0} alElegir={(a) => poner('archivo', a ? String(a) : '')} />
              </Box>
            )}
          </Box>
        ) : (
          <>
            {listaVista}
            <Dialog fullScreen open={Boolean(ver)} onClose={() => poner('ver', '')}>
              {detalle}
            </Dialog>
          </>
        )}
      </Box>

      <ElegirEntrada
        ancla={anclaNuevo}
        alCerrar={() => setAnclaNuevo(null)}
        tipo="documento-recibido"
        etiquetaManual="Subir los PDF"
        alManual={() => abrirSubida([])}
        alPrompt={() => abrirSubida([], { abrir: true })}
      />
      <SubirEntradas
        abierto={subiendo}
        archivos={soltados}
        pegado={pegado}
        equipo={equipo}
        campanas={nombresCampanas}
        alCerrar={() => setSubiendo(false)}
        alTerminar={(creadas, nota) => {
          refrescar()
          // Sumar a un recibido ya registrado (2026-11-14) solo refresca: la ventana dice lo que pasó.
          if (!creadas.length) return
          avisar('success', [`${creadas.length} documento(s) recibido(s) registrado(s).`, nota].filter(Boolean).join(' '))
          if (creadas.length === 1) poner('ver', String(creadas[0]))
        }}
      />
      <PapeleraRecibidos abierto={papelera} soloLectura={soloLectura} alCerrar={() => setPapelera(false)}
        alRestaurar={(id, registro) => { refrescar(); poner('ver', String(id)); avisar('success', `${registro} volvió a la Mesa de Partes.`) }} />
      <Snackbar open={aviso !== null} autoHideDuration={aviso?.deshacer ? 8000 : 5000} onClose={() => setAviso(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        {aviso ? (
          <Alert severity={aviso.tipo} variant="filled" onClose={() => setAviso(null)}
            // El tema pinta con tinta los botones de un aviso (`.MuiAlert … colorInherit`): aquí, el color del aviso.
            action={aviso.deshacer ? (
              <Button color="inherit" size="small" sx={{ '&&&': { color: 'inherit' }, fontWeight: 600 }} onClick={() => {
                const pid = aviso.deshacer!
                setAviso(null)
                void restaurar(pid).then((r) => { refrescar(); poner('ver', String(r.id)); avisar('success', 'Restaurado.') })
                  .catch((e) => avisar('error', e instanceof Error ? e.message : 'No se pudo restaurar.'))
              }}>Deshacer</Button>
            ) : undefined}>
            {aviso.texto}
          </Alert>
        ) : undefined}
      </Snackbar>
    </Marco>
  )
}

