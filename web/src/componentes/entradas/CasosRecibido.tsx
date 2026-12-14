/**
 * LOS CÓDIGOS Y LOS CASOS DE UN RECIBIDO (2026-11-07; `GET /api/entradas/{id}/casos`, `POST/DELETE …/identificadores`,
 * `POST /api/entradas/casos`, `POST /api/entradas/casos/{id}/vinculos`).
 *
 * Edison: «la secretaria debe poder identificar el CUI y acceder a la ficha correspondiente». Aquí se ven los códigos que
 * trae el documento (los que leyó la regla, los del prompt y los que puso una persona), las fichas de caso en que está y
 * las que se proponen: una que YA existe con la misma clave se suma con un toque; una que no existe se crea solo si alguien
 * lo pide. Nunca por un texto parecido.
 */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import CloseIcon from '@mui/icons-material/Close'
import FolderSpecialOutlinedIcon from '@mui/icons-material/FolderSpecialOutlined'
import ScienceOutlinedIcon from '@mui/icons-material/ScienceOutlined'
import { PALETA, api, ListaCatalogo } from '@qillqa/tiqsi'
import { tipologia, type Identificador, type Tipologia } from './modelo'
import CrearFichaCui from '../casos/CrearFichaCui'

export interface CasoBreve {
  id: number
  tipo: string
  tipo_etiqueta: string
  clave: string
  titulo: string
  estado: string
  semaforo?: string
  rol?: string
  origen?: string
  motivo?: string
  ref?: string
  n_documentos?: number
  n_pendientes?: number
}

interface CasosDeRecibido {
  casos: CasoBreve[]
  identificadores: Identificador[]
  por_vincular: (CasoBreve & { motivo: string })[]
  por_crear: { tipo: string; clave: string; etiqueta: string; motivo: string }[]
  /** El tipo de caso que propone la regla (2026-11-14; `casos.proponer_casos`): el principal primero. */
  propuestos?: Propuesto[]
}

export interface Propuesto {
  tipo: string
  etiqueta: string
  clave: string
  motivo: string
  fuente: string
  principal: boolean
  caso_id: number | null
  accion: 'crear' | 'vincular'
}

/** Las propuestas de la regla que no repiten lo que ya se ofrece por sus códigos (pura). */
export function propuestosNuevos(d: Pick<CasosDeRecibido, 'por_vincular' | 'por_crear' | 'propuestos'>): Propuesto[] {
  const ya = new Set([...d.por_vincular.map((c) => `${c.tipo}|${c.clave}`), ...d.por_crear.map((c) => `${c.tipo}|${c.clave}`)])
  return (d.propuestos ?? []).filter((p) => !ya.has(`${p.tipo}|${p.clave}`))
}

/** Lo que Yachay sabe del recibido (2026-11-07; `GET /api/entradas/{id}/inteligencia`). */
interface Inteligencia {
  disponible: boolean
  acervo?: { id: number; titulo: string; ruta: string; ruta_estudiar: string } | null
  clase_nombre?: string
  proyectos?: { valor: string; numero: string; titulo: string; estado: string; ruta: string; hallado: boolean }[]
  normas?: { clave: string; legible: string; titulo: string; vigencia: string; en_coleccion: boolean; ruta: string }[]
}

// Los roles de la paleta, que cambian con el modo y pasan su prueba de contraste (2026-11-13: el ámbar #ED6C02 daba 2,9:1
// sobre el fondo y el verde y el rojo, 2,8 y 2,6:1 en oscuro; un punto que informa pide ≥ 3:1, WCAG 1.4.11).
export const COLOR_SEMAFORO: Record<string, string> = { verde: PALETA.exito, ambar: PALETA.aviso, rojo: PALETA.error }

/** El título de un caso sin su «Tipo clave» delante (2026-11-08, Edison: «hay mucha duplicidad»): el título sugerido al
 *  crear la ficha empieza por «Proyecto de inversión 2519492: …», y el tipo y la clave ya se pintan aparte. */
export function sinPrefijo(titulo: string, etiqueta: string, clave: string): string {
  const prefijo = `${etiqueta} ${clave}`.trim()
  const t = (titulo || '').trim()
  if (!prefijo || !t.toLowerCase().startsWith(prefijo.toLowerCase())) return t
  return t.slice(prefijo.length).replace(/^[\s:·—-]+/, '').trim()
}

export default function CasosRecibido({ entradaId, soloLectura, alAvisar, alCambiar }: {
  entradaId: number
  soloLectura?: boolean
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
  alCambiar?: () => void
}) {
  const navegar = useNavigate()
  const [datos, setDatos] = useState<CasosDeRecibido | null>(null)
  const [tipos, setTipos] = useState<Tipologia | null>(null)
  const [nuevo, setNuevo] = useState({ tipo: 'cui', valor: '' })
  const [agregando, setAgregando] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [manual, setManual] = useState({ tipo: '', titulo: '' })
  const [intel, setIntel] = useState<Inteligencia | null>(null)
  useEffect(() => { api<Inteligencia>(`/api/entradas/${entradaId}/inteligencia`).then(setIntel).catch(() => setIntel(null)) }, [entradaId])
  const cargar = useCallback(() => api<CasosDeRecibido>(`/api/entradas/${entradaId}/casos`).then(setDatos).catch(() => setDatos(null)), [entradaId])
  useEffect(() => { void cargar() }, [cargar])
  useEffect(() => { tipologia().then(setTipos).catch(() => setTipos(null)) }, [])

  const hacer = async (f: () => Promise<unknown>, mensaje: string) => {
    setOcupado(true)
    try {
      await f()
      await cargar()
      alCambiar?.()
      alAvisar('success', mensaje)
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo.')
    } finally {
      setOcupado(false)
    }
  }
  const sumarCodigo = () => hacer(() => api(`/api/entradas/${entradaId}/identificadores`, { method: 'POST', body: JSON.stringify(nuevo) }).then(() => setNuevo({ ...nuevo, valor: '' })),
    'Código guardado.')
  const crear = (tipo: string, clave: string, titulo = '') => hacer(async () => {
    const c = await api<CasoBreve>('/api/entradas/casos', { method: 'POST', body: JSON.stringify({ tipo, clave, titulo, vincular: [`entrada:${entradaId}`] }) })
    navegar(`/recibidos?vista=casos&caso=${c.id}`)
  }, 'Ficha del caso lista.')
  const sumar = (casoId: number, motivo: string) => hacer(() => api(`/api/entradas/casos/${casoId}/vinculos`, {
    method: 'POST', body: JSON.stringify({ ref: `entrada:${entradaId}`, rol: 'documento', motivo }) }), 'Sumado a la ficha del caso.')

  if (!datos) return <Typography variant="body2" color="text.secondary">Cargando los códigos…</Typography>
  const codigos = datos.identificadores.filter((i) => i.tipo !== 'norma')
  const normas = datos.identificadores.filter((i) => i.tipo === 'norma')
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Box>
        <Typography variant="subtitle2" sx={{ mb: 0.5 }}>Fichas de caso</Typography>
        {datos.casos.length === 0 && <Typography variant="body2" color="text.secondary">Este documento aún no está en ninguna ficha de caso.</Typography>}
        {datos.casos.map((c) => (
          <Box key={c.id} data-ruta={`/recibidos?vista=casos&caso=${c.id}`} onClick={() => navegar(`/recibidos?vista=casos&caso=${c.id}`)}
            sx={{ display: 'flex', alignItems: 'center', gap: 1, p: 1, mb: 0.75, border: '1px solid', borderColor: 'divider', borderRadius: 1.5, cursor: 'pointer', '&:hover': { bgcolor: 'action.hover' } }}>
            <FolderSpecialOutlinedIcon fontSize="small" sx={{ color: COLOR_SEMAFORO[c.semaforo ?? ''] ?? PALETA.guinda }} />
            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap>
                {c.tipo_etiqueta}{c.clave ? ` ${c.clave}` : ''}{sinPrefijo(c.titulo, c.tipo_etiqueta, c.clave) ? `: ${sinPrefijo(c.titulo, c.tipo_etiqueta, c.clave)}` : ''}
              </Typography>
              {/* Solo lo que importa (2026-11-08): si entró por uno de sus anexos; cómo se vinculó no aporta. */}
              {c.ref?.startsWith('archivo:') && <Typography variant="caption" color="text.secondary">por uno de sus anexos</Typography>}
            </Box>
            <Button size="small">Abrir</Button>
          </Box>
        ))}
        {datos.por_vincular.map((c) => (
          <Alert key={`v${c.id}`} severity="info" sx={{ mb: 0.75, py: 0 }}
            action={!soloLectura && <Button size="small" color="inherit" disabled={ocupado} onClick={() => void sumar(c.id, c.motivo)}>Sumar</Button>}>
            Ya existe la ficha «{c.tipo_etiqueta} {c.clave}» ({c.motivo}): ¿sumar este documento?
          </Alert>
        ))}
        {datos.por_crear.map((p) => tipos?.casos[p.tipo]?.clave === 'cui'
          // Un CUI (2026-11-14): con los datos del MEF y el lugar a revisar, como «Agregar un CUI» del consolidado.
          ? (
            <Alert key={`c${p.tipo}${p.clave}`} severity="warning" sx={{ mb: 0.75, py: 0, '& .MuiAlert-message': { width: '100%' } }}>
              <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 1, flexWrap: 'wrap' }}>
                <span>El CUI {p.clave} no tiene ficha ({p.motivo}).</span>
                {!soloLectura && <CrearFichaCui cui={p.clave} vincular={[`entrada:${entradaId}`]} alAvisar={alAvisar}
                  alCrear={(id) => { alCambiar?.(); navegar(`/recibidos?vista=casos&caso=${id}`) }} />}
              </Box>
            </Alert>
          )
          : (
            <Alert key={`c${p.tipo}${p.clave}`} severity="warning" sx={{ mb: 0.75, py: 0 }}
              action={!soloLectura && <Button size="small" color="inherit" disabled={ocupado} onClick={() => void crear(p.tipo, p.clave)}>Crear la ficha</Button>}>
              No hay ficha de {p.etiqueta.toLowerCase()} {p.clave} ({p.motivo}).
            </Alert>
          ))}
        {/* El tipo de caso que propone la regla (2026-11-14): con su motivo; la persona lo crea o lo suma de un toque. */}
        {propuestosNuevos(datos).map((p) => (
          <Alert key={`p${p.tipo}${p.clave}`} severity="info" icon={false} sx={{ mb: 0.75, py: 0, '& .MuiAlert-message': { width: '100%' } }}>
            <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 1, flexWrap: 'wrap' }}>
              <Box sx={{ minWidth: 0 }}>
                <Typography variant="body2"><b>{p.principal && datos.casos.length === 0 ? 'Se propone' : 'También cabe'}:</b> {p.etiqueta}{p.clave ? ` ${p.clave}` : ''}</Typography>
                <Typography variant="caption" color="text.secondary">{p.motivo}</Typography>
              </Box>
              {!soloLectura && (p.caso_id
                ? <Button size="small" color="inherit" disabled={ocupado} onClick={() => void sumar(p.caso_id!, p.motivo)}>Sumar a la ficha</Button>
                : tipos?.casos[p.tipo]?.clave === 'cui'
                  ? <CrearFichaCui cui={p.clave} vincular={[`entrada:${entradaId}`]} alAvisar={alAvisar} alCrear={(id) => { alCambiar?.(); navegar(`/recibidos?vista=casos&caso=${id}`) }} />
                  : <Button size="small" color="inherit" disabled={ocupado} onClick={() => void crear(p.tipo, p.clave)}>Crear la ficha</Button>)}
            </Box>
          </Alert>
        ))}
        {!soloLectura && tipos && (
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center', mt: 1 }}>
            <TextField select size="small" label="Otra ficha de caso" value={manual.tipo} onChange={(e) => setManual({ ...manual, tipo: e.target.value })} sx={{ minWidth: 200 }}>
              {Object.entries(tipos.casos).filter(([, v]) => !v.clave).map(([k, v]) => <MenuItem key={k} value={k}>{v.etiqueta}</MenuItem>)}
            </TextField>
            {manual.tipo && (
              <>
                <TextField size="small" label="Título" value={manual.titulo} onChange={(e) => setManual({ ...manual, titulo: e.target.value })} sx={{ flex: '1 1 220px' }} />
                <Button size="small" variant="outlined" disabled={ocupado || manual.titulo.trim().length < 3} onClick={() => void crear(manual.tipo, '', manual.titulo)}>Crear con este documento</Button>
              </>
            )}
          </Box>
        )}
      </Box>

      {intel?.disponible && (
        <Box>
          <Typography variant="subtitle2" sx={{ mb: 0.5, display: 'flex', alignItems: 'center', gap: 0.5 }}><ScienceOutlinedIcon fontSize="small" /> En Yachay</Typography>
          {(intel.proyectos ?? []).map((p) => (
            <Alert key={p.valor} severity={p.hallado ? 'success' : 'info'} sx={{ mb: 0.75, py: 0 }}
              action={p.hallado ? <Button size="small" color="inherit" onClick={() => navegar(p.ruta)}>Abrir la ficha</Button> : undefined}>
              {p.hallado ? <>Proyecto de ley <b>{p.numero}</b>: {p.titulo}. Estado según el Congreso: <b>{p.estado || 'sin dato'}</b>. Es la ficha del Congreso; el caso de la Mesa de Partes es el expediente de la entidad.</>
                : <>El proyecto de ley <b>{p.valor}</b> todavía no está entre los proyectos del Congreso indexados.</>}
            </Alert>
          ))}
          {!!intel.normas?.length && (
            <Box sx={{ mb: 0.75 }}>
              <Typography variant="caption" color="text.secondary" component="div">Normas que cita, con su vigencia según el acervo:</Typography>
              <Box sx={{ mt: 0.5 }}>
                <ListaCatalogo compacto buscar={false} alElegir={(i) => { const n = intel.normas!.find((x) => x.clave === i.clave); if (n) navegar(n.ruta) }}
                  items={intel.normas.map((n) => ({ clave: n.clave, titulo: n.legible, descripcion: n.titulo, meta: n.vigencia || undefined }))} />
              </Box>
            </Box>
          )}
          {intel.acervo ? (
            <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
              <Button size="small" variant="outlined" onClick={() => navegar(intel.acervo!.ruta)}>Ver en el acervo</Button>
              <Button size="small" variant="outlined" onClick={() => navegar(intel.acervo!.ruta_estudiar)}>Estudiar este documento</Button>
              {intel.clase_nombre && <Typography variant="caption" color="text.secondary" sx={{ alignSelf: 'center' }}>Clase sugerida: {intel.clase_nombre.toLowerCase()}.</Typography>}
            </Box>
          ) : (
            <Typography variant="caption" color="text.secondary">Este recibido aún no está en el acervo (la sincronía corre cada seis horas).</Typography>
          )}
        </Box>
      )}

      {/* Los códigos, una línea por tipo (2026-11-08, Edison: «muy abrumador»): «CUI · 2519492», «Oficio · 000466-…»; las
          normas una sola vez; agregar otro, detrás de un botón. */}
      <Box>
        <Typography variant="subtitle2" sx={{ mb: 0.5 }}>Códigos del documento</Typography>
        {codigos.length === 0 && <Typography variant="body2" color="text.secondary">No se leyó ningún código (CUI, proyecto de ley, expediente…).</Typography>}
        {Object.entries(codigos.reduce<Record<string, typeof codigos>>((acc, i) => { (acc[i.tipo] ??= []).push(i); return acc }, {})).map(([tipo, lista]) => (
          // Rótulo en su columna y los valores en la suya, uno bajo otro (2026-11-08, Edison: «alinear verticalmente»).
          <Box key={tipo} sx={{ display: 'grid', gridTemplateColumns: '150px minmax(0, 1fr)', columnGap: 1, alignItems: 'baseline', py: 0.25 }}>
            <Typography variant="caption" color="text.secondary">{lista[0].etiqueta ?? tipo}</Typography>
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.25, minWidth: 0 }}>
            {lista.map((i) => (
              <Typography key={i.id} variant="body2" component="span" title={`${i.texto ?? ''}${i.archivo_id ? ' · en un anexo' : ''}`}
                sx={{ display: 'flex', alignItems: 'center', gap: 0.25, wordBreak: 'break-all', cursor: i.tipo === 'cui' || i.tipo === 'pl' ? 'pointer' : 'default', fontWeight: i.tipo === 'cui' || i.tipo === 'pl' ? 600 : 400 }}
                onClick={i.tipo === 'cui' || i.tipo === 'pl' ? () => navegar(`/recibidos?vista=casos&buscar=${i.tipo}:${encodeURIComponent(i.valor)}`) : undefined}>
                {i.valor}
                {!soloLectura && (
                  // Un botón de verdad (2026-11-13, un día solo con el celular): el «✕» de 12 px no se dejaba tocar; con
                  // `pointer: coarse` el tema le da su área de 44 px.
                  <IconButton size="small" aria-label={`Quitar el código ${i.valor}`} title="Quitar el código"
                    sx={{ p: 0.25, ml: 0.25, color: 'text.disabled', '&:hover': { color: 'error.main' } }}
                    onClick={(e) => { e.stopPropagation(); void hacer(() => api(`/api/entradas/${entradaId}/identificadores/${i.id}`, { method: 'DELETE' }), 'Código quitado.') }}>
                    <CloseIcon sx={{ fontSize: 14 }} />
                  </IconButton>
                )}
              </Typography>
            ))}
            </Box>
          </Box>
        ))}
        {normas.length > 0 && (
          <Box sx={{ display: 'grid', gridTemplateColumns: '150px minmax(0, 1fr)', columnGap: 1, alignItems: 'baseline', py: 0.25 }}>
            <Typography variant="caption" color="text.secondary">Normas que cita</Typography>
            <Typography variant="body2">{[...new Set(normas.map((n) => n.valor.replace(/^LEY\s+/i, 'Ley ')))].join(' · ')}</Typography>
          </Box>
        )}
        {!soloLectura && tipos && (
          agregando ? (
            <Box sx={{ display: 'flex', gap: 1, mt: 1, flexWrap: 'wrap' }}>
              <TextField select size="small" label="Código" value={nuevo.tipo} onChange={(e) => setNuevo({ ...nuevo, tipo: e.target.value })} sx={{ minWidth: 170 }}>
                {Object.entries(tipos.identificadores).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
              </TextField>
              <TextField size="small" label="Valor" autoFocus placeholder={nuevo.tipo === 'cui' ? '7 dígitos' : nuevo.tipo === 'pl' ? '1234/2025' : ''} value={nuevo.valor}
                onChange={(e) => setNuevo({ ...nuevo, valor: e.target.value })} onKeyDown={(e) => { if (e.key === 'Enter' && nuevo.valor.trim()) void sumarCodigo() }} />
              <Button size="small" startIcon={<AddIcon />} disabled={ocupado || !nuevo.valor.trim()} onClick={() => void sumarCodigo()}>Agregar</Button>
              <Button size="small" color="inherit" onClick={() => setAgregando(false)}>Cerrar</Button>
            </Box>
          ) : (
            <Button size="small" startIcon={<AddIcon />} sx={{ mt: 0.5 }} onClick={() => setAgregando(true)}>Agregar un código</Button>
          )
        )}
      </Box>
    </Box>
  )
}
