/**
 * ANÁLISIS ESPECIALIZADO DE UN RECIBIDO (2026-11-07; el segundo nivel de la IA: la colección de prompts especializados de
 * `prompts/06 legislativo/analisis/`, el catálogo de prompts de Qillqa y `punku/api_analisis.py`).
 *
 * Edison: «cuando la secretaria abra una ficha, Qillqa debe permitir identificar qué prompts especializados pueden
 * utilizarse… no mostrar todos indiscriminadamente… tampoco limitar el documento a una sola categoría: un mismo documento
 * puede analizarse con diferentes prompts, conservando los resultados». Qillqa no llama a ningún modelo.
 *
 * Tres pasos:
 *   1. elegir el ANÁLISIS: salen primero los recomendados para este documento (por su tipo documental y sus códigos) y,
 *      si se quiere otro, el catálogo entero por categorías; los de la Mesa de Partes se copian con el CONTEXTO que arma
 *      Qillqa (la ficha, sus códigos, el caso con su situación oficial, sus documentos, sus anexos, el pedido original,
 *      lo que sabe Yachay); los de Yachay llevan a su laboratorio con este documento;
 *   2. PEGAR lo que devolvió la IA: se lee y se muestra en lenguaje simple, separado lo que CONSTA de lo que la IA DEDUCE;
 *   3. marcar lo que va a la ficha del caso y GUARDAR: el análisis queda entero (trazabilidad) y cada cambio, en el
 *      historial del caso. La situación oficial nunca se toca.
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Chip from '@mui/material/Chip'
import Collapse from '@mui/material/Collapse'
import FormControlLabel from '@mui/material/FormControlLabel'
import ListSubheader from '@mui/material/ListSubheader'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import ScienceOutlinedIcon from '@mui/icons-material/ScienceOutlined'
import { ErrorApi, PALETA, api, ListaCatalogo } from '@qillqa/tiqsi'
import { rutaDe } from './apoyo'
import { copiarComo, textoAnalisis } from './exportarAnalisis'
import { sinPrefijo } from './CasosRecibido'
import type { ArchivoRecibido } from './modelo'

interface Contexto {
  perfil: string
  sugerido: string
  perfiles: Record<string, string>
  tipo_documental: string
  identificadores: string[]
  caso: { id: number; titulo: string; tipo: string; clave: string } | null
  contexto: string
}
export interface EntradaCatalogo {
  clave: string
  nombre: string
  categoria: string
  finalidad: string
  objeto: string
  formato: string
  variante: string
  prompt: string
  modulo: string
  version?: string
  disponible?: boolean
  necesita?: string[]
  tipos_documentales?: string[]
  tambien?: string[]
  establece?: string[]
  ruta?: string
  perfiles?: string[]
}
export interface Catalogo {
  categorias: { clave: string; nombre: string; descripcion: string; entradas: EntradaCatalogo[] }[]
  recomendadas: string[]
  total: number
}
interface Inteligencia {
  disponible: boolean
  acervo?: { id: number; titulo: string; ruta: string; ruta_estudiar: string } | null
  proyectos?: { valor: string; numero: string; titulo: string; estado: string; ruta: string; hallado: boolean }[]
  normas?: { clave: string; legible: string; vigencia: string; ruta: string }[]
  recomendadas?: string[]
}

interface Actualizacion { indice: number; campo: string; etiqueta: string; actual: string; propuesto: string; certeza: string; fuente: string; estado: string }
interface Accion { indice: number; tipo: string; descripcion: string; quien?: string; plazo?: string; fuente?: string }
export interface Valores {
  perfil?: string
  documento?: string
  naturaleza?: string
  resumen?: string
  extraido?: { dato: string; valor: string | null; pagina?: string | null; cita?: string | null }[]
  ya_registrado?: string[]
  nuevo?: string[]
  por_verificar?: string[]
  conclusiones?: string[]
  texto_para_ficha?: string
  oficio_propuesto?: { asunto?: string; destinatario?: string; cargo?: string; entidad?: string; referencia?: string; parrafos?: string[] } | null
  observaciones?: string[]
  tipo_documental?: string
  acciones?: { tipo: string; descripcion: string; quien?: string; plazo?: string; fuente?: string }[]
  actualizar?: { campo: string; valor: string; fuente?: string; certeza?: string }[]
}
interface Vista {
  valores?: Valores
  resultado?: Valores
  avisos?: string[]
  propuesta: { naturaleza: string; actualizaciones: Actualizacion[]; ajenas: unknown[]; acciones: Accion[]; identificadores: unknown[]; decision_formal: boolean }
  caso: { id: number; titulo: string; tipo_etiqueta: string; clave: string } | null
  crear_caso: { tipo: string; clave: string; etiqueta: string; titulo: string } | null
}
interface Guardado { id: number; perfil: string; perfil_etiqueta: string; estado: string; resumen: string; usuario: string; creado_en: string | null; archivo_id: number | null; caso_id: number | null; resultado: Valores }

const NATURALEZA: Record<string, string> = {
  informa: 'Informa', solicita: 'Solicita (no decide)', propone: 'Propone (no decide)', recomienda: 'Recomienda (no decide)',
  decide: 'Decide (verifique la competencia de quien firma)', responde: 'Responde', convoca: 'Convoca',
}
const ACCION: Record<string, string> = {
  accion: 'Acción de la entidad', compromiso: 'Compromiso', pedido: 'Pedido recibido', verificacion: 'Por verificar',
  solicitud_modificacion: 'Solicitud de modificación', solicitud_archivo: 'Solicitud de archivo', solicitud_continuidad: 'Solicitud de continuidad',
  observacion: 'Observación', reiterar: 'Reiterar el pedido', oficiar: 'Oficio por emitir',
}
const MESA = 'analisis-documental'
/** Una descripción en una frase y 110 caracteres como mucho (2026-11-08): la primera oración, sin lo que va entre paréntesis. */
const corta = (t?: string): string => {
  const f = (t ?? '').replace(/\s*\([^)]*\)/g, '').split(/(?<=[.;:])\s/)[0].trim()
  return f.length > 110 ? `${f.slice(0, 107).replace(/\s+\S*$/, '')}…` : f
}

function Lista({ titulo, items, color, alCopiar }: { titulo: string; items?: string[]; color?: string; alCopiar?: () => void }) {
  if (!items?.length) return null
  return (
    <Box>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
        <Typography variant="overline" sx={{ color: color ?? 'text.secondary', lineHeight: 1.6 }}>{titulo}</Typography>
        {alCopiar && <Tooltip title="Copiar esta sección"><Button size="small" sx={{ minWidth: 0, p: 0, minHeight: 24.25 }} onClick={alCopiar}><ContentCopyIcon sx={{ fontSize: 14 }} /></Button></Tooltip>}
      </Box>
      {items.map((x, i) => <Typography key={i} variant="body2" sx={{ pl: 1 }}>• {x}</Typography>)}
    </Box>
  )
}

const motivo = (e: unknown) => {
  const d = e instanceof ErrorApi ? (e.detalle as { codigo?: string; errores?: string[] } | null) : null
  if (d?.codigo === 'pegado_invalido') return `No se reconoció el resultado: ${d.errores?.[0] ?? 'no es el bloque analisis-documental'}.`
  return e instanceof Error ? e.message : 'No se pudo.'
}

export default function AnalisisRecibido({ entradaId, archivos, archivoId, soloLectura, alAvisar, alCambiar }: {
  entradaId: number
  archivos: ArchivoRecibido[]
  /** El archivo que se ve en el visor: el que se analiza por omisión. */
  archivoId: number
  soloLectura?: boolean
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
  alCambiar?: () => void
}) {
  const navegar = useNavigate()
  const [archivo, setArchivo] = useState(archivoId)
  const [ctx, setCtx] = useState<Contexto | null>(null)
  const [catalogo, setCatalogo] = useState<Catalogo | null>(null)
  const [intel, setIntel] = useState<Inteligencia | null>(null)
  const [elegida, setElegida] = useState('')
  const [verTodos, setVerTodos] = useState(false)
  const [verEstablece, setVerEstablece] = useState(false)
  const [texto, setTexto] = useState('')
  const [vista, setVista] = useState<Vista | null>(null)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [marcadas, setMarcadas] = useState<Set<number>>(new Set())
  const [acciones, setAcciones] = useState<Set<number>>(new Set())
  const [sumarTexto, setSumarTexto] = useState(true)
  const [crearCaso, setCrearCaso] = useState(true)
  const [verExtraido, setVerExtraido] = useState(false)
  const [historial, setHistorial] = useState<Guardado[]>([])
  const [abierto, setAbierto] = useState<number | null>(null)
  const [hecho, setHecho] = useState<{ casoId: number | null; oficio: Valores['oficio_propuesto'] } | null>(null)

  useEffect(() => { setArchivo(archivoId) }, [archivoId])

  const todas = useMemo(() => (catalogo?.categorias ?? []).flatMap((c) => c.entradas.map((e) => ({ ...e, categoria_nombre: c.nombre }))), [catalogo])
  const entrada = useMemo(() => todas.find((e) => e.clave === elegida) ?? null, [todas, elegida])
  const perfilElegido = entrada?.formato === MESA ? (entrada.variante || ctx?.sugerido || '') : (ctx?.sugerido || '')

  // El contexto depende del archivo y del perfil elegido; el catálogo, del tipo documental y de los códigos.
  const cargarContexto = useCallback(() => {
    const p = new URLSearchParams()
    if (perfilElegido) p.set('perfil', perfilElegido)
    if (archivo) p.set('archivo_id', String(archivo))
    return api<Contexto>(`/api/entradas/${entradaId}/analisis/contexto?${p}`).then((c) => { setCtx(c); return c }).catch(() => { setCtx(null); return null })
  }, [entradaId, archivo, perfilElegido])
  useEffect(() => { void cargarContexto() }, [cargarContexto])
  useEffect(() => {
    if (!ctx) return
    const p = new URLSearchParams({ tipo_documental: ctx.tipo_documental || '', identificadores: ctx.identificadores.join(','), perfil: ctx.sugerido })
    api<Catalogo>(`/api/pegar/catalogo?${p}`).then((c) => {
      setCatalogo(c)
      setElegida((actual) => actual || c.recomendadas[0] || `${MESA}:${ctx.sugerido}`)
    }).catch(() => setCatalogo(null))
  }, [ctx?.tipo_documental, ctx?.identificadores.join(','), ctx?.sugerido]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { api<Inteligencia>(`/api/entradas/${entradaId}/inteligencia`).then(setIntel).catch(() => setIntel(null)) }, [entradaId])
  const cargarHistorial = useCallback(() => api<Guardado[]>(`/api/entradas/${entradaId}/analisis`).then(setHistorial).catch(() => setHistorial([])), [entradaId])
  useEffect(() => { void cargarHistorial() }, [cargarHistorial])

  const recomendadas = useMemo(() => (catalogo?.recomendadas ?? []).map((k) => todas.find((e) => e.clave === k)).filter((e): e is NonNullable<typeof e> => Boolean(e)), [catalogo, todas])
  const yaHechos = useMemo(() => new Set(historial.map((h) => h.perfil)), [historial])

  const copiar = async () => {
    if (!entrada) return
    try {
      const q = entrada.variante ? `?variante=${encodeURIComponent(entrada.variante)}` : ''
      const p = await api<{ texto: string; disponible: boolean; ruta: string }>(`/api/pegar/prompt/${entrada.formato}${q}`)
      if (!p.disponible) return alAvisar('error', `El prompt no está en este equipo: ábralo en ${p.ruta}.`)
      const c = ctx ?? await cargarContexto()
      if (!c) return alAvisar('error', 'No se pudo armar el contexto del documento.')
      await navigator.clipboard.writeText(`${p.texto}\n${c.contexto}`)
      alAvisar('info', `Prompt «${entrada.nombre}» copiado con el contexto. Péguelo en su IA, adjunte el archivo y pegue aquí lo que responda.`)
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo copiar el prompt.')
    }
  }
  const estudiarEnInteligencia = () => {
    if (!entrada) return
    const pl = intel?.proyectos?.find((p) => p.hallado)
    if (entrada.formato === 'estudio-normativo' && pl) return navegar(pl.ruta)
    if (intel?.acervo) return navegar(`${intel.acervo.ruta_estudiar}&mirada=${encodeURIComponent(entrada.variante || 'doc_integral')}`)
    navegar(entrada.ruta || '/inteligencia/estudios')
  }

  const marcarPorOmision = (v: Vista) => {
    // Lo que CONSTA en el documento va marcado; lo que la IA deduce, no.
    setMarcadas(new Set(v.propuesta.actualizaciones.filter((f) => f.estado !== 'igual' && f.certeza === 'consta').map((f) => f.indice)))
    setAcciones(new Set(v.propuesta.acciones.map((a) => a.indice)))
  }
  const leer = async (t = texto) => {
    if (!t.trim()) return
    setError('')
    setVista(null)
    setHecho(null)
    try {
      const v = await api<Vista>(`/api/entradas/${entradaId}/analisis/leer`, { method: 'POST', body: JSON.stringify({ texto: t, archivo_id: archivo || null }) })
      setVista(v)
      marcarPorOmision(v)
    } catch (e) {
      setError(motivo(e))
    }
  }

  const guardar = async (aplicar: boolean) => {
    setOcupado(true)
    try {
      const g = await api<Guardado & Vista>(`/api/entradas/${entradaId}/analisis`, { method: 'POST', body: JSON.stringify({ texto, archivo_id: archivo || null }) })
      let casoId = g.caso?.id ?? null
      if (aplicar) {
        const r = await api<{ caso: { id: number } | null }>(`/api/entradas/analisis/${g.id}/aplicar`, {
          method: 'POST',
          body: JSON.stringify({
            campos: [...marcadas], acciones: [...acciones], identificadores: true, texto_para_ficha: sumarTexto, vincular: true,
            tipo_documental: true, resumen_documento: true,
            crear_caso: !g.caso && vista?.crear_caso && crearCaso ? vista.crear_caso : null,
          }),
        })
        casoId = r.caso?.id ?? null
      }
      setHecho({ casoId, oficio: (vista?.valores ?? vista?.resultado)?.oficio_propuesto ?? null })
      setTexto('')
      setVista(null)
      void cargarHistorial()
      alCambiar?.()
      alAvisar('success', aplicar ? (casoId ? 'Análisis guardado y llevado a la ficha del caso.' : 'Análisis guardado.') : 'Análisis guardado sin aplicar.')
    } catch (e) {
      alAvisar('error', motivo(e))
    } finally {
      setOcupado(false)
    }
  }

  const redactarOficio = async () => {
    if (!hecho?.casoId || !hecho.oficio) return
    const o = hecho.oficio
    setOcupado(true)
    try {
      const r = await api<{ id: number }>(`/api/entradas/casos/${hecho.casoId}/oficio`, {
        method: 'POST', body: JSON.stringify({ asunto: o.asunto || 'Oficio del caso', destinatario: o.destinatario || '', cargo: o.cargo || '', entidad: o.entidad || '', referencia: o.referencia || '', parrafos: o.parrafos || [] }),
      })
      alAvisar('success', 'Borrador del oficio creado: revíselo antes de generarlo.')
      const ruta = rutaDe(`doc:${r.id}`)
      if (ruta) navegar(ruta)
    } catch (e) {
      alAvisar('error', motivo(e))
    } finally {
      setOcupado(false)
    }
  }

  const copiarSeccion = (titulo: string, lineas?: string[]) => {
    if (!lineas?.length) return
    void copiarComo(`## ${titulo}\n\n${lineas.map((x) => `- ${x}`).join('\n')}\n`).then(() => alAvisar('info', `«${titulo}» copiado en Markdown.`)).catch(() => alAvisar('error', 'No se pudo copiar.'))
  }
  const copiarAnalisis = (valores: Valores, titulo: string) =>
    copiarComo(textoAnalisis(valores, titulo)).then(() => alAvisar('info', 'Análisis completo copiado en Markdown.')).catch(() => alAvisar('error', 'No se pudo copiar.'))

  const v = vista?.valores ?? vista?.resultado
  const elegido = useMemo(() => archivos.find((a) => a.id === archivo), [archivos, archivo])
  const esMesa = !entrada || entrada.formato === MESA
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {!soloLectura && (
        <>
          <Typography variant="subtitle2">1. Elegir el análisis y copiar el prompt con el contexto</Typography>
          {archivos.length > 1 && (
            <TextField select size="small" label="Documento que se analiza" value={archivo} onChange={(e) => setArchivo(Number(e.target.value))} sx={{ maxWidth: 360 }}>
              {archivos.filter((a) => a.id >= 0).map((a) => <MenuItem key={a.id} value={a.id}>{a.principal ? 'Principal' : a.descripcion || a.nombre}</MenuItem>)}
            </TextField>
          )}
          {recomendadas.length > 0 && (
            <Box>
              <Typography variant="caption" color="text.secondary">Recomendados para este documento{ctx?.tipo_documental ? ` (${ctx.tipo_documental.replace(/_/g, ' ')})` : ''}:</Typography>
              {/* Una lista, no una nube de pastillas (2026-11-08): nombre, finalidad y si ya se hizo. */}
              <Box sx={{ mt: 0.5 }}>
                <ListaCatalogo compacto={false} buscar={false} alElegir={(i) => setElegida(i.clave)}
                  items={recomendadas.slice(0, 7).map((e) => ({ clave: e.clave, titulo: e.nombre, descripcion: corta(e.finalidad), activo: e.clave === elegida,
                    meta: [e.formato !== MESA ? 'Yachay' : '', yaHechos.has(e.variante) ? 'ya hecho' : ''].filter(Boolean).join(' · ') || undefined }))} />
                <Button size="small" sx={{ mt: 0.5 }} onClick={() => setVerTodos(!verTodos)}>{verTodos ? 'Menos' : `Ver todos (${catalogo?.total ?? 0})`}</Button>
              </Box>
            </Box>
          )}
          <Collapse in={verTodos || recomendadas.length === 0}>
            <TextField select size="small" label="Todos los análisis del catálogo" value={elegida} onChange={(e) => setElegida(e.target.value)} sx={{ minWidth: 280, maxWidth: 560 }} fullWidth>
              {(catalogo?.categorias ?? []).filter((c) => c.entradas.length).flatMap((c) => [
                <ListSubheader key={`h-${c.clave}`}>{c.nombre}</ListSubheader>,
                ...c.entradas.map((e) => <MenuItem key={e.clave} value={e.clave}>{e.nombre}{e.modulo === 'inteligencia' ? ' · Yachay' : ''}</MenuItem>),
              ])}
            </TextField>
          </Collapse>
          {entrada && (
            <Box sx={{ p: 1.25, border: '1px dashed', borderColor: 'divider', borderRadius: 1.5 }}>
              <Typography variant="body2"><b>{entrada.nombre}</b>{entrada.version ? <Typography component="span" variant="caption" color="text.secondary"> · v{entrada.version}</Typography> : null}</Typography>
              <Typography variant="body2" color="text.secondary">{corta(entrada.finalidad)}</Typography>
              {!!entrada.establece?.length && (
                <Box>
                  <Button size="small" sx={{ p: 0, minWidth: 0, minHeight: 24, textTransform: 'none' }} onClick={() => setVerEstablece(!verEstablece)}>{verEstablece ? 'Ocultar' : 'Ver'} qué establece</Button>
                  <Collapse in={verEstablece}>{entrada.establece.map((x, i) => <Typography key={i} variant="caption" component="div" sx={{ pl: 1 }}>• {x}</Typography>)}</Collapse>
                </Box>
              )}
              <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mt: 1, alignItems: 'center' }}>
                {esMesa ? (
                  <Button variant="outlined" startIcon={<ContentCopyIcon fontSize="small" />} onClick={() => void copiar()} disabled={entrada.disponible === false}>Copiar el prompt con el contexto</Button>
                ) : (
                  <Button variant="outlined" startIcon={<ScienceOutlinedIcon fontSize="small" />} onClick={estudiarEnInteligencia}>
                    {entrada.formato === 'estudio-normativo' && intel?.proyectos?.some((p) => p.hallado) ? 'Abrir el proyecto en Yachay' : 'Estudiar en Yachay'}
                  </Button>
                )}
                {entrada.disponible === false && <Typography variant="caption" color="error">El prompt no está en este equipo ({entrada.prompt}).</Typography>}
              </Box>
              {/* Una línea breve (2026-11-08, Edison: «descripciones precisas, concisas, sin ser extensas»): con qué caso va y
                  qué archivo se analiza; el detalle, al pasar el ratón. */}
              <Typography variant="caption" color="text.secondary" component="div" noWrap sx={{ mt: 0.5 }}
                title={[ctx?.caso?.titulo, elegido && !elegido.principal ? elegido.descripcion || elegido.nombre : ''].filter(Boolean).join(' · ')}>
                {[esMesa ? (ctx?.caso ? `Con el caso ${ctx.caso.clave || ctx.caso.titulo}` : 'Aún sin caso') : (intel?.acervo ? 'Está en el acervo' : 'Aún no está en el acervo'),
                  elegido && !elegido.principal ? `analiza: ${elegido.descripcion || elegido.nombre}` : 'analiza el documento principal'].join(' · ')}
              </Typography>
            </Box>
          )}

          {esMesa && (
            <>
              <Typography variant="subtitle2" sx={{ mt: 1 }}>2. Pegar lo que respondió la IA</Typography>
              <TextField multiline minRows={3} maxRows={10} size="small" placeholder="Pegue aquí el resultado (el bloque «analisis-documental»)…" value={texto}
                onChange={(e) => setTexto(e.target.value)} onPaste={(e) => { const t = e.clipboardData.getData('text'); if (t) { e.preventDefault(); setTexto(t); void leer(t) } }} />
              {error && <Alert severity="error" sx={{ py: 0 }}>{error}</Alert>}
              {texto.trim() && !vista && <Box><Button size="small" variant="outlined" onClick={() => void leer()}>Leer el resultado</Button></Box>}
            </>
          )}
        </>
      )}

      {vista && v && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, p: 1.5, border: '1px solid', borderColor: 'divider', borderRadius: 2 }}>
          <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', alignItems: 'center' }}>
            <Typography variant="subtitle2" sx={{ flex: 1 }}>{v.documento}</Typography>
            {v.perfil && <Chip size="small" variant="outlined" label={ctx?.perfiles[v.perfil] ?? v.perfil} />}
            {v.naturaleza && <Chip size="small" label={NATURALEZA[v.naturaleza] ?? v.naturaleza} color={v.naturaleza === 'decide' ? 'warning' : 'default'} />}
            <Tooltip title="Copiar el análisis completo en Markdown"><Button size="small" sx={{ minWidth: 0 }} onClick={() => void copiarAnalisis(v, v.documento || 'Análisis')}><ContentCopyIcon fontSize="small" /></Button></Tooltip>
          </Box>
          {v.resumen && <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>{v.resumen}</Typography>}
          {['solicita', 'propone', 'recomienda'].includes(v.naturaleza ?? '') && (
            <Alert severity="info" sx={{ py: 0 }}>Es una {v.naturaleza === 'solicita' ? 'solicitud' : v.naturaleza === 'propone' ? 'propuesta' : 'recomendación'}: no cambia la situación oficial; queda como acción del caso.</Alert>
          )}
          {vista.caso ? (
            <Typography variant="body2">Va a la ficha: <b>{vista.caso.tipo_etiqueta} {vista.caso.clave}</b>
              {sinPrefijo(vista.caso.titulo, vista.caso.tipo_etiqueta, vista.caso.clave) ? `: ${sinPrefijo(vista.caso.titulo, vista.caso.tipo_etiqueta, vista.caso.clave)}` : ''}</Typography>
          ) : vista.crear_caso ? (
            <FormControlLabel control={<Checkbox size="small" checked={crearCaso} onChange={(e) => setCrearCaso(e.target.checked)} />}
              label={<Typography variant="body2">Crear la ficha <b>{vista.crear_caso.etiqueta} {vista.crear_caso.clave}</b> y llevar ahí el análisis</Typography>} />
          ) : (
            <Typography variant="body2" color="text.secondary">Sin ficha de caso: el análisis queda en el documento.</Typography>
          )}

          {vista.propuesta.actualizaciones.length > 0 && (
            <Box>
              <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>Para la ficha del caso (marque lo que acepta)</Typography>
              {vista.propuesta.actualizaciones.map((f) => (
                <Box key={f.indice} sx={{ display: 'flex', gap: 0.5, alignItems: 'flex-start', py: 0.25 }}>
                  <Checkbox size="small" sx={{ p: 0.5 }} disabled={f.estado === 'igual'} checked={marcadas.has(f.indice)}
                    onChange={(e) => { const s = new Set(marcadas); if (e.target.checked) s.add(f.indice); else s.delete(f.indice); setMarcadas(s) }} />
                  <Box sx={{ minWidth: 0, flex: 1 }}>
                    <Typography variant="body2"><b>{f.etiqueta}:</b> {f.propuesto}{f.estado === 'igual' ? ' (ya estaba así)' : ''}</Typography>
                    <Typography variant="caption" color="text.secondary" component="div">
                      {f.actual && f.estado !== 'igual' ? `Antes: ${f.actual} · ` : ''}
                      <Box component="span" sx={{ color: f.certeza === 'consta' ? PALETA.exito : PALETA.avisoOscuro, fontWeight: 600 }}>
                        {f.certeza === 'consta' ? 'consta en el documento' : 'lo deduce la IA'}
                      </Box>
                      {f.fuente ? ` · ${f.fuente}` : ''}
                    </Typography>
                  </Box>
                </Box>
              ))}
            </Box>
          )}
          {vista.propuesta.acciones.length > 0 && (
            <Box>
              <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>Acciones y compromisos</Typography>
              {vista.propuesta.acciones.map((a) => (
                <Box key={a.indice} sx={{ display: 'flex', gap: 0.5, alignItems: 'flex-start' }}>
                  <Checkbox size="small" sx={{ p: 0.5 }} checked={acciones.has(a.indice)}
                    onChange={(e) => { const s = new Set(acciones); if (e.target.checked) s.add(a.indice); else s.delete(a.indice); setAcciones(s) }} />
                  <Typography variant="body2" sx={{ pt: 0.5 }}>
                    <b>{ACCION[a.tipo] ?? a.tipo}:</b> {a.descripcion}{a.quien ? ` (${a.quien})` : ''}{a.plazo ? `, plazo ${a.plazo}` : ''}
                  </Typography>
                </Box>
              ))}
            </Box>
          )}
          <Lista titulo="Lo nuevo que aporta" items={v.nuevo} alCopiar={() => copiarSeccion('Lo nuevo que aporta', v.nuevo)} />
          <Lista titulo="Por verificar" items={v.por_verificar} color={PALETA.avisoOscuro} alCopiar={() => copiarSeccion('Por verificar', v.por_verificar)} />
          <Lista titulo="Conclusiones de la IA (no constan en el documento)" items={v.conclusiones} alCopiar={() => copiarSeccion('Conclusiones de la IA', v.conclusiones)} />
          <Lista titulo="Ya estaba registrado" items={v.ya_registrado} />
          {!!v.extraido?.length && (
            <Box>
              <Button size="small" onClick={() => setVerExtraido(!verExtraido)}>{verExtraido ? 'Ocultar' : 'Ver'} los {v.extraido.length} datos extraídos con su fuente</Button>
              <Button size="small" onClick={() => void copiarComo(textoAnalisis({ extraido: v.extraido }, 'Datos extraídos'), { tabla: (v.extraido ?? []).map((x) => [x.dato, x.valor ?? 'no consta', x.pagina ?? '', x.cita ?? '']), cabecera: ['Dato', 'Valor', 'Página', 'Cita'] }).then(() => alAvisar('info', 'Tabla de datos copiada: pegue en Excel, Calc o Word.'))}>Copiar la tabla</Button>
              <Collapse in={verExtraido}>
                {v.extraido.map((x, i) => (
                  <Typography key={i} variant="body2" sx={{ pl: 1 }}>• <b>{x.dato}:</b> {x.valor ?? <i>no consta</i>}{x.pagina ? ` (p. ${x.pagina})` : ''}{x.cita ? ` «${x.cita}»` : ''}</Typography>
                ))}
              </Collapse>
            </Box>
          )}
          {v.texto_para_ficha && (
            <FormControlLabel control={<Checkbox size="small" checked={sumarTexto} onChange={(e) => setSumarTexto(e.target.checked)} />}
              label={<Typography variant="body2">Sumar al resumen del caso: «{v.texto_para_ficha}»</Typography>} />
          )}
          {v.oficio_propuesto?.asunto && <Typography variant="body2" color="text.secondary">Propone un oficio: «{v.oficio_propuesto.asunto}» (se crea después de guardar).</Typography>}
          {!!vista.avisos?.length && <Typography variant="caption" color="text.secondary">{vista.avisos.join(' · ')}</Typography>}
          <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end', flexWrap: 'wrap' }}>
            <Button color="inherit" disabled={ocupado} onClick={() => { setVista(null); setTexto('') }}>Descartar</Button>
            <Button variant="outlined" disabled={ocupado} onClick={() => void guardar(false)}>Guardar sin aplicar</Button>
            <Button variant="contained" disableElevation disabled={ocupado} onClick={() => void guardar(true)}>Guardar y llevar a la ficha</Button>
          </Box>
        </Box>
      )}

      {hecho && (
        <Alert severity="success" action={
          <Box sx={{ display: 'flex', gap: 0.5 }}>
            {hecho.casoId && hecho.oficio?.asunto && <Button size="small" color="inherit" disabled={ocupado} onClick={() => void redactarOficio()}>Crear el oficio</Button>}
            {hecho.casoId && <Button size="small" color="inherit" data-ruta={`/recibidos?vista=casos&caso=${hecho.casoId}`} onClick={() => navegar(`/recibidos?vista=casos&caso=${hecho.casoId}`)}>Abrir el caso</Button>}
          </Box>
        }>Análisis guardado.</Alert>
      )}

      {historial.length > 0 && (
        <Box>
          <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>Análisis de este documento ({historial.length})</Typography>
          {historial.map((h) => (
            <Box key={h.id} sx={{ py: 0.75, borderTop: '1px solid', borderColor: 'divider' }}>
              <Box sx={{ display: 'flex', gap: 0.5, alignItems: 'center', flexWrap: 'wrap' }}>
                <Typography variant="body2" sx={{ flex: 1 }}><b>{h.perfil_etiqueta}</b> · {h.estado === 'aplicado' ? 'llevado a la ficha' : h.estado === 'descartado' ? 'descartado' : 'guardado'}
                  {h.creado_en ? ` · ${new Date(h.creado_en).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' })}` : ''}{h.usuario ? ` · ${h.usuario}` : ''}
                  {h.archivo_id ? ` · de un anexo` : ''}</Typography>
                <Button size="small" sx={{ p: 0, minWidth: 0, minHeight: 24 }} onClick={() => setAbierto(abierto === h.id ? null : h.id)}>{abierto === h.id ? 'Cerrar' : 'Ver'}</Button>
                <Tooltip title="Copiar este análisis en Markdown"><Button size="small" sx={{ p: 0, minWidth: 0, minHeight: 24 }} onClick={() => void copiarAnalisis(h.resultado, `${h.perfil_etiqueta} · ${h.resultado.documento ?? ''}`)}><ContentCopyIcon sx={{ fontSize: 16 }} /></Button></Tooltip>
                {h.caso_id && <Button size="small" sx={{ p: 0, minWidth: 0, minHeight: 24 }} data-ruta={`/recibidos?vista=casos&caso=${h.caso_id}`} onClick={() => navegar(`/recibidos?vista=casos&caso=${h.caso_id}`)}>Abrir el caso</Button>}
              </Box>
              {h.resumen && abierto !== h.id && <Typography variant="caption" color="text.secondary" sx={{ display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{h.resumen}</Typography>}
              <Collapse in={abierto === h.id}>
                <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, pl: 1, pt: 0.5 }}>
                  {h.resumen && <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>{h.resumen}</Typography>}
                  <Lista titulo="Lo nuevo que aporta" items={h.resultado.nuevo} alCopiar={() => copiarSeccion('Lo nuevo que aporta', h.resultado.nuevo)} />
                  <Lista titulo="Por verificar" items={h.resultado.por_verificar} color={PALETA.avisoOscuro} alCopiar={() => copiarSeccion('Por verificar', h.resultado.por_verificar)} />
                  <Lista titulo="Conclusiones de la IA" items={h.resultado.conclusiones} alCopiar={() => copiarSeccion('Conclusiones de la IA', h.resultado.conclusiones)} />
                  {!!h.resultado.acciones?.length && <Lista titulo="Acciones" items={h.resultado.acciones.map((a) => `${ACCION[a.tipo] ?? a.tipo}: ${a.descripcion}${a.quien ? ` (${a.quien})` : ''}${a.plazo ? `, plazo ${a.plazo}` : ''}`)} />}
                  {!!h.resultado.extraido?.length && (
                    <Box>
                      <Button size="small" onClick={() => void copiarComo(textoAnalisis({ extraido: h.resultado.extraido }, 'Datos extraídos'), { tabla: (h.resultado.extraido ?? []).map((x) => [x.dato, x.valor ?? 'no consta', x.pagina ?? '', x.cita ?? '']), cabecera: ['Dato', 'Valor', 'Página', 'Cita'] }).then(() => alAvisar('info', 'Tabla de datos copiada.'))}>Copiar la tabla de datos ({h.resultado.extraido.length})</Button>
                    </Box>
                  )}
                </Box>
              </Collapse>
            </Box>
          ))}
        </Box>
      )}
    </Box>
  )
}
