/**
 * ANÁLISIS Y CUADROS de la Mesa de Partes, y SEGUIMIENTO DE ENVIADOS (2026-11-07; `punku/api_analitica.py`).
 *
 * Edison: «transformar la información en tablas, gráficos, indicadores y reportes; combinar filtros; descargar lo
 * filtrado»; la secretaria: «no puedo dar seguimiento a los oficios». Dos vistas:
 *   - `?vista=analitica`: los filtros combinables (periodo, tipo, categoría, vía, estado, respuesta a pedido, entidad,
 *     ubicación, código, tipo de caso, pendientes, vencidos), los indicadores, el gráfico de la dimensión que se elija
 *     (se descarga en SVG o PNG), la tabla dinámica de dos dimensiones y los registros, que se descargan en Excel o CSV
 *     tal como están filtrados;
 *   - `?vista=seguimiento`: los documentos ENVIADOS que esperan respuesta, con su situación, los días y las respuestas que
 *     llegaron, por entidad; nada se inventa: sin respuesta registrada dice «sin respuesta».
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import FormControlLabel from '@mui/material/FormControlLabel'
import LinearProgress from '@mui/material/LinearProgress'
import MenuItem from '@mui/material/MenuItem'
import Switch from '@mui/material/Switch'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import DownloadIcon from '@mui/icons-material/Download'
import RefreshIcon from '@mui/icons-material/Refresh'
import TuneIcon from '@mui/icons-material/Tune'
import Popover from '@mui/material/Popover'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import { BotonRedondo, Desplazable, FICHA, FICHA_MENOR, FranjaTitulo, GraficoBarras, Marco, MenuTabla, PALETA, Tesela, api, descargarArchivo, useAltoHastaAbajo, TablaDesplazable } from '@qillqa/tiqsi'
import { CATEGORIAS, PEDIDOS, VIAS, tipologia, type Tipologia } from '../componentes/entradas/modelo'
import { Almacenamiento } from '../componentes/entradas/Almacenamiento'
import { Caducidad } from '../componentes/entradas/Caducidad'
import { rutaDe } from '../componentes/entradas/apoyo'
import { Buscador, Segmentado } from '../componentes/entradas/estilo'
import { opcionesMesa, type VistaMesa } from './opciones'

interface Barra { valor: string; etiqueta: string; total: number }
interface Respuesta {
  indicadores: Record<string, number | null | Record<string, number>>
  dimensiones: Record<string, string>
  cuadro: Barra[]
  cruce?: { filas: { valor: string; etiqueta: string }[]; columnas: { valor: string; etiqueta: string }[]; celdas: Record<string, Record<string, number>>;
    totales_filas: Record<string, number>; totales_columnas: Record<string, number> }
}
interface Registro { id: number; registro: string; fecha_recepcion: string; documento: string; asunto: string; entidad: string; tipo_documental_etiqueta: string;
  estado_etiqueta: string; pedido_etiqueta: string; provincia: string; distrito: string; cui: string[]; casos: string[]; vencida: boolean; plazo: string; responsable: string }
interface Enviado { id: number; numero: string; asunto: string; entidad: string; estado: string; situacion: string; situacion_etiqueta: string; vence: string;
  dias_para_vencer: number | null; n_respuestas: number; primera_respuesta: string; ultima_respuesta_tipo: string; respuestas: { entrada_id: number; fecha: string; documento: string }[] }

const FILTROS = ['desde', 'hasta', 'tipo_documental', 'categoria', 'via', 'estado', 'pedido', 'entidad', 'departamento', 'provincia', 'distrito',
  'identificador', 'valor', 'caso_tipo', 'pendientes', 'vencidas', 'q'] as const

const INDICADORES: [string, string, string?][] = [
  ['recibidos', 'Documentos'], ['abiertos', 'Por atender'], ['vencidos', 'Vencidos', 'error'], ['respuestas_a_pedidos', 'Respuestas a pedidos'],
  ['respuestas_parciales', 'Respuestas incompletas', 'aviso'], ['con_cui', 'Con CUI'], ['cui_distintos', 'CUI distintos'],
  ['con_proyecto_de_ley', 'Con proyecto de ley'], ['entidades', 'Entidades'], ['dias_promedio_atencion', 'Días promedio para atender'],
  ['casos', 'Casos'], ['acciones_pendientes', 'Acciones pendientes', 'aviso'],
]

// El gráfico de barras vive en Tiqsi web desde el 2026-11-08 (lo comparten la analítica y el motor de consolidados de Qillqa).

export default function Analitica({ vista }: { vista: 'analitica' | 'seguimiento' }) {
  const navegar = useNavigate()
  const ancha = useMediaQuery(useTheme().breakpoints.up('md'))
  const altoVentana = useAltoHastaAbajo(ancha)
  const [consulta, setConsulta] = useSearchParams()
  const [tipos, setTipos] = useState<Tipologia | null>(null)
  const [datos, setDatos] = useState<Respuesta | null>(null)
  const [registros, setRegistros] = useState<{ total: number; items: Registro[] } | null>(null)
  const [enviados, setEnviados] = useState<{ total: number; items: Enviado[]; situaciones: Record<string, { etiqueta: string; total: number }>; entidades_pendientes: { entidad: string; total: number }[] } | null>(null)
  const [error, setError] = useState('')
  const dimension = consulta.get('dimension') ?? 'tipo_documental'
  const filasPor = consulta.get('filas_por') ?? 'mes'
  const columnasPor = consulta.get('columnas_por') ?? 'categoria'
  const situacion = consulta.get('situacion') ?? ''
  const poner = (cambios: Record<string, string>) => {
    const c = new URLSearchParams(consulta)
    for (const [k, v] of Object.entries(cambios)) { if (v) c.set(k, v); else c.delete(k) }
    setConsulta(c, { replace: true })
  }
  useEffect(() => { tipologia().then(setTipos).catch(() => setTipos(null)) }, [])
  const params = useMemo(() => {
    const p = new URLSearchParams()
    for (const k of FILTROS) {
      const v = consulta.get(k)
      if (v) p.set(k, k === 'pendientes' || k === 'vencidas' ? 'true' : v)
    }
    return p
  }, [consulta])

  const cargar = useCallback(async () => {
    setError('')
    try {
      if (vista === 'seguimiento') {
        const p = new URLSearchParams()
        if (situacion) p.set('situacion', situacion)
        if (consulta.get('entidad')) p.set('entidad', consulta.get('entidad')!)
        setEnviados(await api(`/api/entradas/analitica/seguimiento?${p}`))
        return
      }
      const p = new URLSearchParams(params)
      p.set('dimension', dimension)
      p.set('filas_por', filasPor)
      p.set('columnas_por', columnasPor)
      const [a, r] = await Promise.all([api<Respuesta>(`/api/entradas/analitica?${p}`), api<{ total: number; items: Registro[] }>(`/api/entradas/analitica/registros?${params}&limite=200`)])
      setDatos(a)
      setRegistros(r)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo calcular.')
    }
  }, [vista, params, dimension, filasPor, columnasPor, situacion, consulta])
  useEffect(() => { const t = setTimeout(() => void cargar(), 250); return () => clearTimeout(t) }, [cargar])

  const descargar = (ruta: string, formato: 'xlsx' | 'csv', p: URLSearchParams) => {
    const q = new URLSearchParams(p)
    q.set('formato', formato)
    void descargarArchivo(`${ruta}?${q}`).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo descargar.'))
  }
  const dimensiones = datos?.dimensiones ?? { mes: 'Mes de recepción', tipo_documental: 'Tipo documental' }
  const ir = (v: VistaMesa) => setConsulta(new URLSearchParams(v ? { vista: v } : {}))
  const campo = (k: (typeof FILTROS)[number], etiqueta: string, opciones?: [string, string][]) => (
    <TextField key={k} size="small" select={Boolean(opciones)} label={etiqueta} value={consulta.get(k) ?? ''} onChange={(e) => poner({ [k]: e.target.value })} fullWidth
      type={k === 'desde' || k === 'hasta' ? 'date' : 'text'} InputLabelProps={k === 'desde' || k === 'hasta' ? { shrink: true } : undefined}>
      {opciones && [<MenuItem key="" value="">Todos</MenuItem>, ...opciones.map(([v, t]) => <MenuItem key={v} value={v}>{t}</MenuItem>)]}
    </TextField>
  )
  // Los filtros con su etiqueta y sus opciones, una sola vez: el panel los pinta y las pastillas de lo puesto los nombran.
  const CAMPOS: [(typeof FILTROS)[number], string, [string, string][] | undefined][] = [
    ['desde', 'Desde', undefined], ['hasta', 'Hasta', undefined],
    ['tipo_documental', 'Materia', Object.entries(tipos?.materias ?? {})],
    ['categoria', 'Relación con el despacho', CATEGORIAS.filter((c) => !c.vieja).map((c) => [c.v, c.t])],
    ['pedido', 'Respuesta a pedido', [['todos', 'Todas las respuestas'], ...PEDIDOS.map((p) => [p.v, p.t] as [string, string])]],
    ['estado', 'Estado', [['abiertas', 'Por atender'], ['nueva', 'Nueva'], ['en_atencion', 'En atención'], ['respondida', 'Respondida'], ['archivada', 'Archivada']]],
    ['via', 'Vía', VIAS.map((v) => [v.v, v.t])],
    ['caso_tipo', 'Tipo de caso', Object.entries(tipos?.casos ?? {}).map(([k, v]) => [k, v.etiqueta])],
    ['entidad', 'Entidad', undefined], ['provincia', 'Provincia', undefined], ['distrito', 'Distrito', undefined],
    ['identificador', 'Código', Object.entries(tipos?.identificadores ?? {})],
  ]
  const activos = FILTROS.filter((k) => consulta.get(k) && k !== 'q').length
  const [anclaFiltros, setAnclaFiltros] = useState<HTMLElement | null>(null)
  const textoDe = (k: string, v: string) => {
    const c = CAMPOS.find(([x]) => x === k)
    if (k === 'pendientes') return 'Con pendientes'
    if (k === 'vencidas') return 'Vencidos'
    if (k === 'valor') return `Valor del código: ${v}`
    return `${c?.[1] ?? k}: ${c?.[2]?.find(([x]) => x === v)?.[1] ?? v}`
  }
  // Una cifra que filtra al tocarla (cuando su filtro existe); las demás solo informan.
  const FILTRO_DE: Record<string, Record<string, string>> = {
    abiertos: { estado: 'abiertas' }, vencidos: { vencidas: '1' }, respuestas_a_pedidos: { pedido: 'todos' }, con_cui: { identificador: 'cui' }, acciones_pendientes: { pendientes: '1' },
  }
  const filtroActivo = (f?: Record<string, string>) => Boolean(f) && Object.entries(f!).every(([k, v]) => consulta.get(k) === v)
  const alternarFiltro = (f: Record<string, string>) => () => poner(filtroActivo(f) ? Object.fromEntries(Object.keys(f).map((x) => [x, ''])) : f)
  const cifraDe = (k: string): number => { const v = datos?.indicadores[k]; return typeof v === 'number' ? v : 0 }

  const contenido = (
      <Box sx={{ p: { xs: 1, sm: 1.5 }, display: 'flex', flexDirection: 'column', gap: { xs: 1.5, md: 2 }, maxWidth: 1400, mx: 'auto', width: '100%' }}>
        {error && <Alert severity="error">{error}</Alert>}
        {vista === 'analitica' && (
          <>
            {/* La barra (rediseño del 2026-11-08): el buscador y «Filtros» (un panel con todos), y debajo lo puesto, que se quita
                de un toque. Excel y CSV, junto a la tabla de registros. */}
            <FranjaTitulo titulo="Análisis y cuadros" vacio={datos ? 'Nada con estos filtros' : ' '}
              contexto={datos ? [
                { n: cifraDe('recibidos'), texto: 'documentos', uno: 'documento' },
                { n: cifraDe('vencidos'), texto: 'vencidos', uno: 'vencido', alerta: true, alPulsar: alternarFiltro(FILTRO_DE.vencidos) },
              ] : []}>
              <Buscador valor={consulta.get('q') ?? ''} alCambiar={(v) => poner({ q: v })} placeholder="Buscar en asunto, remitente o texto" sx={{ flex: { xs: '1 1 150px', md: '0 1 auto' }, width: { md: 280, lg: 340 } }} />
              <Button variant="outlined" color="inherit" startIcon={<TuneIcon fontSize="small" />} onClick={(e) => setAnclaFiltros(e.currentTarget)}
                sx={{ flexShrink: 0, minHeight: 40, borderRadius: 999, borderColor: activos ? 'text.primary' : 'divider', color: activos ? 'text.primary' : 'text.secondary' }}>
                Filtros{activos ? ` · ${activos}` : ''}
              </Button>
              <BotonRedondo titulo="Actualizar" alPulsar={() => void cargar()} sx={{ color: 'text.secondary' }}><RefreshIcon /></BotonRedondo>
            </FranjaTitulo>
            <Popover open={Boolean(anclaFiltros)} anchorEl={anclaFiltros} onClose={() => setAnclaFiltros(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}
              slotProps={{ paper: { sx: { p: 2, width: 560, maxWidth: 'calc(100vw - 24px)', borderRadius: 3, display: 'flex', flexDirection: 'column', gap: 1.5 } } }}>
              <Box sx={{ display: 'flex', alignItems: 'center' }}>
                <Typography sx={{ fontWeight: 600, flex: 1 }}>Filtros</Typography>
                {activos > 0 && <Button size="small" onClick={() => setConsulta(new URLSearchParams({ vista: 'analitica' }), { replace: true })}>Quitar todos</Button>}
              </Box>
              <Box sx={{ display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
                {CAMPOS.map(([k, e, o]) => campo(k, e, o))}
                {consulta.get('identificador') && campo('valor', 'Valor del código')}
              </Box>
              <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
                <FormControlLabel sx={{ ml: 0 }} control={<Switch size="small" checked={consulta.get('pendientes') === '1'} onChange={(e) => poner({ pendientes: e.target.checked ? '1' : '' })} />} label={<Typography variant="body2">Con pendientes</Typography>} />
                <FormControlLabel sx={{ ml: 0 }} control={<Switch size="small" checked={consulta.get('vencidas') === '1'} onChange={(e) => poner({ vencidas: e.target.checked ? '1' : '' })} />} label={<Typography variant="body2">Vencidos</Typography>} />
              </Box>
            </Popover>
            {activos > 0 && (
              <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', mt: -1 }}>
                {FILTROS.filter((k) => k !== 'q' && consulta.get(k)).map((k) => (
                  <Chip key={k} size="small" label={textoDe(k, consulta.get(k)!)} onDelete={() => poner({ [k]: '' })} />
                ))}
              </Box>
            )}
            {!datos && <LinearProgress />}
            {datos && (
              <>
                {/* Los indicadores, en teselas (el mosaico, 2026-12-13): «Documentos», el universo, en tinta; las que tienen
                    filtro se tocan y lo ponen (otra vez, lo quitan); lo vencido y lo incompleto, con su número en color. */}
                <Box role="group" aria-label="Indicadores" sx={{ display: 'grid', gap: { xs: 1, md: 1.5 }, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', sm: 'repeat(auto-fill, minmax(150px, 1fr))' } }}>
                  {INDICADORES.map(([k, t, tono], i) => {
                    const v = datos.indicadores[k] as number | null
                    const f = FILTRO_DE[k]
                    return <Tesela key={k} etiqueta={t} n={v ?? undefined} valor="—" tinta={k === 'recibidos'} orden={i}
                      alerta={tono === 'error' && Boolean(v)} activa={filtroActivo(f)} alPulsar={f ? alternarFiltro(f) : undefined}
                      titulo={f ? (filtroActivo(f) ? 'Quitar este filtro' : 'Ver solo estos') : undefined}
                      sx={{ minHeight: { xs: 64, md: 76 }, ...(tono === 'aviso' && v ? { '& > :nth-of-type(2)': { color: PALETA.avisoOscuro } } : {}) }} />
                  })}
                </Box>
                <Box sx={{ display: 'grid', gap: { xs: 1.5, md: 2 }, gridTemplateColumns: { xs: 'minmax(0, 1fr)', lg: 'minmax(0, 1fr) minmax(0, 1fr)' } }}>
                  <Box sx={{ ...FICHA, p: { xs: 1.5, sm: 2.5 } }}>
                    <TextField select size="small" label="Gráfico por" value={dimension} onChange={(e) => poner({ dimension: e.target.value })} sx={{ mb: 1, minWidth: 220 }}>
                      {Object.entries(dimensiones).map(([k, t]) => <MenuItem key={k} value={k}>{t}</MenuItem>)}
                    </TextField>
                    <GraficoBarras datos={datos.cuadro} titulo={`Documentos por ${(dimensiones[dimension] ?? dimension).toLowerCase()}`}
                      alElegir={(b) => { if (['tipo_documental', 'categoria', 'via', 'estado', 'pedido', 'provincia', 'distrito', 'departamento', 'caso_tipo'].includes(dimension) && b.valor) poner({ [dimension]: b.valor }) }} />
                  </Box>
                  <Box sx={{ ...FICHA, p: { xs: 1.5, sm: 2.5 }, overflowX: 'auto' }}>
                    <Box sx={{ display: 'flex', gap: 1, mb: 1, flexWrap: 'wrap' }}>
                      <TextField select size="small" label="Filas" value={filasPor} onChange={(e) => poner({ filas_por: e.target.value })} sx={{ minWidth: 170 }}>
                        {Object.entries(dimensiones).map(([k, t]) => <MenuItem key={k} value={k}>{t}</MenuItem>)}
                      </TextField>
                      <TextField select size="small" label="Columnas" value={columnasPor} onChange={(e) => poner({ columnas_por: e.target.value })} sx={{ minWidth: 170 }}>
                        {Object.entries(dimensiones).map(([k, t]) => <MenuItem key={k} value={k}>{t}</MenuItem>)}
                      </TextField>
                    </Box>
                    {datos.cruce && (
                      <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                        <MenuTabla alAvisar={(x, err) => setError(err ? x : '')} tabla={() => ({
                          nombre: `cruce-${filasPor}-por-${columnasPor}`, titulo: `Documentos: ${filasPor} por ${columnasPor}`, nota: `Filtros: ${params.toString() || 'ninguno'}`,
                          cabecera: [dimensiones[filasPor] ?? filasPor, ...datos.cruce!.columnas.map((c) => c.etiqueta), 'Total'],
                          filas: datos.cruce!.filas.map((f) => [f.etiqueta, ...datos.cruce!.columnas.map((c) => datos.cruce!.celdas[f.valor]?.[c.valor] ?? 0), datos.cruce!.totales_filas[f.valor] ?? 0]),
                        })} />
                      </Box>
                    )}
                    {datos.cruce && (
                      <Box component="table" sx={{ borderCollapse: 'collapse', fontSize: 13, '& td, & th': { border: '1px solid', borderColor: 'divider', px: 0.75, py: 0.4 }, '& th': { bgcolor: PALETA.superficieTenue, fontWeight: 600 } }}>
                        <thead><tr><th />{datos.cruce.columnas.map((c) => <th key={c.valor}>{c.etiqueta}</th>)}<th>Total</th></tr></thead>
                        <tbody>
                          {datos.cruce.filas.map((f) => (
                            <tr key={f.valor}><th style={{ textAlign: 'left' }}>{f.etiqueta}</th>
                              {datos.cruce!.columnas.map((c) => <td key={c.valor} style={{ textAlign: 'right' }}>{datos.cruce!.celdas[f.valor]?.[c.valor] ?? ''}</td>)}
                              <td style={{ textAlign: 'right', fontWeight: 600 }}>{datos.cruce!.totales_filas[f.valor]}</td></tr>
                          ))}
                        </tbody>
                      </Box>
                    )}
                  </Box>
                </Box>
                <Box sx={{ ...FICHA, p: { xs: 1.5, sm: 2.5 } }}>
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1, flexWrap: 'wrap' }}>
                    <Typography sx={{ flex: 1, fontWeight: 600 }}>{registros?.total ?? 0} documentos{(registros?.total ?? 0) > 200 ? <Typography component="span" variant="caption" color="text.secondary"> · se ven 200; la descarga trae todos</Typography> : ''}</Typography>
                    <Button size="small" variant="outlined" startIcon={<DownloadIcon fontSize="small" />} onClick={() => descargar('/api/entradas/analitica/registros', 'xlsx', params)}>Excel</Button>
                    <Button size="small" startIcon={<DownloadIcon fontSize="small" />} onClick={() => descargar('/api/entradas/analitica/registros', 'csv', params)}>CSV</Button>
                  </Box>
                  {/* En el celular, una fila por documento con lo que importa (2026-11-13, Edison: la tabla de siete columnas dejaba
                      el asunto en una columna angosta y muy larga hacia abajo). Toda la tabla sigue en Excel y CSV. */}
                  <Box sx={{ display: { xs: 'block', sm: 'none' } }}>
                    {registros?.items.map((r) => (
                      <Box key={r.id} component="button" data-ruta={`/recibidos?ver=${r.id}`} onClick={() => navegar(`/recibidos?ver=${r.id}`)}
                        sx={{ all: 'unset', boxSizing: 'border-box', display: 'block', width: '100%', cursor: 'pointer', py: 1.25, borderBottom: '1px solid', borderColor: 'divider', '&:last-of-type': { borderBottom: 0 } }}>
                        <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
                          <Typography sx={{ flex: 1, minWidth: 0, fontWeight: 600, fontSize: 14, overflowWrap: 'anywhere' }}>{r.entidad || 'Sin remitente'}</Typography>
                          <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap' }}>{r.fecha_recepcion}</Typography>
                        </Box>
                        <Typography variant="body2" sx={{ mt: 0.25, display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{r.asunto || r.documento}</Typography>
                        <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5 }}>
                          {[r.tipo_documental_etiqueta, r.pedido_etiqueta, [r.distrito, r.provincia].filter(Boolean).join(', '), ...r.cui.map((c) => `CUI ${c}`)].filter(Boolean).join(' · ')}
                          {' · '}<Box component="span" sx={{ color: r.vencida ? PALETA.error : undefined, fontWeight: r.vencida ? 600 : undefined }}>{r.estado_etiqueta}{r.vencida ? ' (vencido)' : ''}</Box>
                        </Typography>
                      </Box>
                    ))}
                  </Box>
                  <TablaDesplazable soloHorizontal etiqueta="Registros" sx={{ display: { xs: 'none', sm: 'flex' } }}>
                    <Box component="table" sx={{ borderCollapse: 'collapse', fontSize: 13, width: '100%', '& td, & th': { borderBottom: '1px solid', borderColor: 'divider', px: 0.75, py: 0.5, textAlign: 'left', verticalAlign: 'top' }, '& th': { color: 'text.secondary', fontWeight: 600 },
                      // El asunto y el remitente con un ancho que se lee (antes el asunto quedaba en ~120 px).
                      '& td:nth-of-type(2)': { minWidth: 160 }, '& td:nth-of-type(3)': { minWidth: 280 } }}>
                      <thead><tr><th>Recibido</th><th>Remitente</th><th>Asunto</th><th>Tipo</th><th>Estado</th><th>Lugar</th><th>CUI · casos</th></tr></thead>
                      <tbody>
                        {registros?.items.map((r) => (
                          <tr key={r.id} style={{ cursor: 'pointer' }} data-ruta={`/recibidos?ver=${r.id}`} onClick={() => navegar(`/recibidos?ver=${r.id}`)}>
                            <td style={{ whiteSpace: 'nowrap' }}>{r.fecha_recepcion}<br /><span style={{ opacity: 0.6 }}>{r.registro}</span></td>
                            <td>{r.entidad}</td>
                            <td>{r.asunto || r.documento}</td>
                            <td>{r.tipo_documental_etiqueta}{r.pedido_etiqueta ? <><br /><span style={{ opacity: 0.7 }}>{r.pedido_etiqueta}</span></> : null}</td>
                            <td style={{ color: r.vencida ? PALETA.error : undefined }}>{r.estado_etiqueta}{r.vencida ? ' (vencido)' : ''}</td>
                            <td>{[r.distrito, r.provincia].filter(Boolean).join(', ')}</td>
                            <td>{[...r.cui.map((c) => `CUI ${c}`), ...r.casos].join(' · ')}</td>
                          </tr>
                        ))}
                      </tbody>
                    </Box>
                  </TablaDesplazable>
                </Box>
              </>
            )}
            {/* Lo que ocupa lo recibido, al pie de los cuadros (2026-11-30): se mide a pedido, no al abrir la página. */}
            <Almacenamiento />
            {/* Y qué de eso dejó de servir y cuándo se va solo (2026-12-03): esto sí se lee al abrir, que es barato. */}
            <Caducidad />
          </>
        )}
        {vista === 'seguimiento' && (
          <>
            <FranjaTitulo titulo="Seguimiento de enviados" vacio={enviados ? 'Ningún oficio enviado espera respuesta' : ' '}
              contexto={enviados ? [
                { n: Object.values(enviados.situaciones).reduce((a, b) => a + b.total, 0), texto: 'oficios enviados', uno: 'oficio enviado' },
                // Las situaciones, con su cuenta, ya están en el selector de abajo: aquí solo lo que urge y a cuántas entidades se espera.
                { n: enviados.situaciones.vencido?.total ?? 0, texto: 'vencidos sin respuesta', uno: 'vencido sin respuesta', alerta: true, alPulsar: () => poner({ situacion: situacion === 'vencido' ? '' : 'vencido' }) },
                { n: enviados.entidades_pendientes.length, texto: 'entidades por responder', uno: 'entidad por responder' },
              ] : []}>
              <Buscador valor={consulta.get('entidad') ?? ''} alCambiar={(v) => poner({ entidad: v })} placeholder="Entidad" sx={{ flex: { xs: '1 1 150px', md: '0 1 auto' }, width: { md: 260, lg: 320 } }} />
              <BotonRedondo titulo="Descargar en Excel" alPulsar={() => descargar('/api/entradas/analitica/seguimiento', 'xlsx', new URLSearchParams(situacion ? { situacion } : {}))} sx={{ color: 'text.secondary' }}><DownloadIcon /></BotonRedondo>
              <BotonRedondo titulo="Actualizar" alPulsar={() => void cargar()} sx={{ color: 'text.secondary' }}><RefreshIcon /></BotonRedondo>
            </FranjaTitulo>
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
              <Box sx={{ overflowX: 'auto', maxWidth: '100%', scrollbarWidth: 'none' }}>
                <Segmentado etiqueta="Situación" valor={situacion} alElegir={(v) => poner({ situacion: v })}
                  opciones={[{ v: '', t: `Todos · ${Object.values(enviados?.situaciones ?? {}).reduce((a, b) => a + b.total, 0)}` },
                    ...Object.entries(enviados?.situaciones ?? {}).map(([k, v]) => ({ v: k, t: `${v.etiqueta} · ${v.total}` }))]} />
              </Box>
            </Box>
            <Typography variant="body2" color="text.secondary" title="La ruta dentro de cada entidad (recepción, derivación, oficina, funcionario) se registra en «Seguimiento» del documento, con su fuente; aquí no se supone nada.">
              Los oficios enviados que esperan respuesta y lo que ya llegó a la Mesa de Partes.
            </Typography>
            {!enviados && <LinearProgress />}
            {enviados && enviados.entidades_pendientes.length > 0 && (
              <Box sx={{ ...FICHA, p: { xs: 1.5, sm: 2.5 } }}>
                <GraficoBarras titulo="Entidades con más respuestas pendientes" datos={enviados.entidades_pendientes.map((e) => ({ valor: e.entidad, etiqueta: e.entidad, total: e.total }))}
                  alElegir={(b) => poner({ entidad: b.valor })} />
              </Box>
            )}
            {enviados && (
              <TablaDesplazable soloHorizontal etiqueta="Enviados y respuestas" sx={{ ...FICHA, p: { xs: 1.5, sm: 2.5 } }}>
                <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                  <MenuTabla alAvisar={(x, err) => setError(err ? x : '')} tabla={() => ({
                    nombre: 'seguimiento-enviados', titulo: 'Documentos enviados que esperan respuesta', nota: situacion ? `Situación: ${situacion}` : 'Todas las situaciones',
                    cabecera: ['Documento', 'Asunto', 'Entidad', 'Situación', 'Vence', 'Días', 'Respuestas'],
                    filas: enviados.items.map((d) => [d.numero, d.asunto, d.entidad, d.situacion_etiqueta, d.vence ?? '', d.dias_para_vencer ?? '', d.respuestas.map((r) => `${r.fecha} ${r.documento || 'respuesta'}`).join('; ')]),
                  })} />
                </Box>
                {/* En el celular, una tarjeta por oficio (la tabla de cinco columnas no cabe en 375 px). */}
                <Box sx={{ display: { xs: 'grid', sm: 'none' }, gap: 1, mt: 1 }}>
                  {enviados.items.map((d) => {
                    const tono = d.situacion === 'vencido' ? PALETA.error : d.situacion === 'por_vencer' ? PALETA.avisoOscuro : undefined
                    return (
                      <Box key={d.id} sx={{ ...FICHA_MENOR, p: 1.5 }}>
                        <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
                          <Typography component="button" onClick={() => { const r = rutaDe(`doc:${d.id}`); if (r) navegar(r) }}
                            sx={{ all: 'unset', cursor: 'pointer', flex: 1, minWidth: 0, fontWeight: 600, fontSize: 14, overflowWrap: 'anywhere' }}>{d.numero}</Typography>
                          <Typography variant="caption" sx={{ fontWeight: 600, color: tono ?? 'text.secondary', whiteSpace: 'nowrap' }}>{d.situacion_etiqueta}</Typography>
                        </Box>
                        <Typography variant="body2" sx={{ mt: 0.25 }}>{d.asunto}</Typography>
                        <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5 }}>
                          {[d.entidad, d.vence ? `vence ${d.vence}` : '', d.dias_para_vencer !== null && d.situacion !== 'respondido' ? (d.dias_para_vencer < 0 ? `hace ${-d.dias_para_vencer} días` : `en ${d.dias_para_vencer} días`) : ''].filter(Boolean).join(' · ')}
                        </Typography>
                        {d.n_respuestas > 0 && d.respuestas.map((r) => (
                          <Button key={r.entrada_id} size="small" sx={{ mt: 0.5, px: 0, minWidth: 0, textAlign: 'left' }} data-ruta={`/recibidos?ver=${r.entrada_id}`} onClick={() => navegar(`/recibidos?ver=${r.entrada_id}`)}>Respuesta: {r.fecha} · {r.documento || 'sin número'}</Button>
                        ))}
                      </Box>
                    )
                  })}
                </Box>
                <Box component="table" sx={{ display: { xs: 'none', sm: 'table' }, borderCollapse: 'collapse', fontSize: 13, width: '100%', '& td, & th': { borderBottom: '1px solid', borderColor: 'divider', px: 0.75, py: 0.5, textAlign: 'left', verticalAlign: 'top' }, '& th': { color: 'text.secondary', fontWeight: 600 } }}>
                  <thead><tr><th>Documento</th><th>Entidad</th><th>Situación</th><th>Vence</th><th>Respuestas</th></tr></thead>
                  <tbody>
                    {enviados.items.map((d) => (
                      <tr key={d.id}>
                        <td style={{ cursor: 'pointer' }} onClick={() => { const r = rutaDe(`doc:${d.id}`); if (r) navegar(r) }}><b>{d.numero}</b><br />{d.asunto}</td>
                        <td>{d.entidad}</td>
                        <td style={{ color: d.situacion === 'vencido' ? PALETA.error : d.situacion === 'por_vencer' ? PALETA.avisoOscuro : undefined, fontWeight: 600 }}>{d.situacion_etiqueta}</td>
                        <td style={{ whiteSpace: 'nowrap' }}>{d.vence}{d.dias_para_vencer !== null && d.situacion !== 'respondido' ? <><br /><span style={{ opacity: 0.7 }}>{d.dias_para_vencer < 0 ? `hace ${-d.dias_para_vencer} días` : `en ${d.dias_para_vencer} días`}</span></> : null}</td>
                        <td>{d.n_respuestas ? d.respuestas.map((r) => (
                          <Button key={r.entrada_id} size="small" sx={{ p: 0, minWidth: 0, minHeight: 24, display: 'block', textAlign: 'left' }} data-ruta={`/recibidos?ver=${r.entrada_id}`} onClick={() => navegar(`/recibidos?ver=${r.entrada_id}`)}>{r.fecha} · {r.documento || 'respuesta'}</Button>
                        )) : <span style={{ opacity: 0.6 }}>sin respuesta</span>}{d.ultima_respuesta_tipo ? <><br /><span style={{ opacity: 0.7 }}>{d.ultima_respuesta_tipo}</span></> : null}</td>
                      </tr>
                    ))}
                  </tbody>
                </Box>
                {enviados.items.length === 0 && <Typography variant="body2" color="text.secondary">Nada con estos filtros.</Typography>}
              </TablaDesplazable>
            )}
          </>
        )}
      </Box>
  )

  return (
    <Marco modulo="recibidos" fondo={PALETA.fondo} opciones={opcionesMesa(vista, ir)}>
      {/* En la PC, la vista ocupa justo la ventana y se desplaza con su propia barra sutil (2026-11-09); en el celular, la
          página entera. */}
      {ancha ? (
        <Box ref={altoVentana.ref} sx={{ height: altoVentana.alto, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
          <Desplazable sx={{ flex: 1 }}>{contenido}</Desplazable>
        </Box>
      ) : contenido}
    </Marco>
  )
}
