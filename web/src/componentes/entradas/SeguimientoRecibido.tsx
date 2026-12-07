/**
 * EL SEGUIMIENTO DE UN RECIBIDO CON SU PROMPT (2026-11-13; Edison: la pestaña Seguimiento «debe tener su prompt y su
 * ventana de seguimiento como la de Gestión documental, aunque aquí no es necesaria la ventana porque tenemos espacio hacia
 * abajo»).
 *
 * Sobre las actuaciones, dos botones: «Copiar el prompt» copia el `prompt_29` con la ficha del recibido y lo ya registrado
 * debajo (`contextoSeguimiento`), y «Pegar el resultado» abre, AQUÍ MISMO y sin ventana, la caja donde se pega el bloque
 * `seguimiento-recibido`. Al pegar se lee (`POST /api/actuaciones/pegar`, no escribe nada): cada actuación nueva queda marcada,
 * las ya registradas se ven atenuadas, y debajo van el resumen, qué falta y lo que no entró. «Registrar» crea las marcadas
 * (`POST /api/actuaciones/aplicar`: por confirmar, como todo lo que llega de un pegado) y, si se dejó marcada, la tarea de
 * revisión. El bloque también se puede pegar en cualquier parte de la ficha: la ficha lo trae aquí (`pegadoInicial`).
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import ContentPasteIcon from '@mui/icons-material/ContentPaste'
import { api } from '@qillqa/tiqsi'
import { Actuaciones } from './piezas'
import { contextoSeguimiento, type ActuacionBreve } from './lectura'
import type { FichaCompleta } from './modelo'

interface Propuesta {
  fecha: string; clase: string; texto: string; fuente?: string; destino?: string; oficina?: string; funcionario?: string; codigo?: string; enlace?: string
  estado: 'nuevo' | 'igual' | 'retirada'
}
interface Lectura {
  recibido: string; actuaciones: Propuesta[]; estado_propuesto: string; pendientes: string[]; resumen: string
  descartados: string[]; observaciones: string[]; tarea: { titulo: string; vence: string } | null
  lectura: { version?: number; fuente?: string; avisos?: string[] }
}

const ESTADO: Record<string, string> = {
  en_atencion: 'En atención', gestionado: 'Gestionado', atendido: 'Atendido', atendido_parcial: 'Atendido en parte',
  sin_gestion: 'Sin gestión', archivado: 'Archivado', desconocido: 'No se sabe',
}

/** El detalle de un error de la API como texto (el pegado inválido trae sus errores en una lista). */
function mensaje(e: unknown): string {
  const d = (e as { detalle?: { errores?: string[] } })?.detalle
  if (d?.errores?.length) return `No se pudo leer el bloque: ${d.errores.slice(0, 3).join('; ')}`
  return e instanceof Error ? e.message : 'No se pudo leer el bloque.'
}

export default function SeguimientoRecibido({ ficha, soloLectura, alAvisar, pegadoInicial = '' }: {
  ficha: FichaCompleta
  soloLectura?: boolean
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
  /** Un bloque pegado en otra parte de la ficha: se lee al abrir. */
  pegadoInicial?: string
}) {
  const entidad = `entrada:${ficha.id}`
  const [version, setVersion] = useState(0)
  const [abierta, setAbierta] = useState(Boolean(pegadoInicial))
  const [texto, setTexto] = useState(pegadoInicial)
  const [leyendo, setLeyendo] = useState(false)
  const [error, setError] = useState('')
  const [lectura, setLectura] = useState<Lectura | null>(null)
  const [marcadas, setMarcadas] = useState<Set<number>>(new Set())
  const [conTarea, setConTarea] = useState(true)
  const [guardando, setGuardando] = useState(false)

  const leer = async (t: string) => {
    if (!t.trim()) return
    setLeyendo(true)
    setError('')
    setLectura(null)
    try {
      const l = await api<Lectura>('/api/actuaciones/pegar', { method: 'POST', body: JSON.stringify({ entidad, texto: t }) })
      setLectura(l)
      setMarcadas(new Set(l.actuaciones.map((a, i) => (a.estado === 'nuevo' ? i : -1)).filter((i) => i >= 0)))
      setConTarea(Boolean(l.tarea))
    } catch (e) {
      setError(mensaje(e))
    } finally {
      setLeyendo(false)
    }
  }
  useEffect(() => { if (pegadoInicial) void leer(pegadoInicial) }, [pegadoInicial]) // eslint-disable-line react-hooks/exhaustive-deps

  const copiarPrompt = async () => {
    try {
      const [p, a] = await Promise.all([
        api<{ texto: string; disponible: boolean }>('/api/pegar/prompt/seguimiento-recibido'),
        api<{ actuaciones: ActuacionBreve[]; clases: { v: string; t: string }[] }>(`/api/actuaciones?entidad=${encodeURIComponent(entidad)}`),
      ])
      if (!p.disponible) throw new Error('El prompt no está en este equipo.')
      const etiquetas = Object.fromEntries(a.clases.map((c) => [c.v, c.t]))
      const remitente = [ficha.remitente_persona, ficha.remitente_institucion_nombre || ficha.remitente_institucion].filter(Boolean).join(', ')
      const hoy = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Lima' })
      await navigator.clipboard.writeText(p.texto + contextoSeguimiento(
        { registro: ficha.registro, documento: ficha.documento, remitente, asunto: ficha.asunto, fecha_recepcion: ficha.fecha_recepcion },
        a.actuaciones, etiquetas, hoy))
      alAvisar('success', 'Prompt copiado con la ficha del recibido. Péguelo en la IA junto con lo que se hizo.')
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo copiar el prompt.')
    }
  }

  const cerrar = () => {
    setAbierta(false)
    setTexto('')
    setLectura(null)
    setError('')
  }

  const registrar = async () => {
    if (!lectura) return
    setGuardando(true)
    try {
      const elegidas = lectura.actuaciones.filter((_, i) => marcadas.has(i)).map(({ estado: _e, ...a }) => (
        Object.fromEntries(Object.entries(a).map(([k, v]) => [k, v ?? ''])) as Omit<Propuesta, 'estado'>))
      const r = await api<{ actuaciones: number; tarea_id: number | null }>('/api/actuaciones/aplicar', {
        method: 'POST',
        body: JSON.stringify({
          entidad, actuaciones: elegidas, tarea: conTarea ? lectura.tarea : null,
          pegado: { texto, version: lectura.lectura.version ?? 1, fuente: lectura.lectura.fuente ?? 'yaml',
            campos_propuestos: { estado_propuesto: lectura.estado_propuesto, resumen: lectura.resumen, pendientes: lectura.pendientes } },
        }),
      })
      alAvisar('success', [
        r.actuaciones ? `${r.actuaciones} ${r.actuaciones === 1 ? 'actuación registrada' : 'actuaciones registradas'}, por confirmar` : 'Nada nuevo que registrar',
        r.tarea_id ? 'y la tarea de revisión' : '',
      ].filter(Boolean).join(' ') + '.')
      setVersion((v) => v + 1)
      cerrar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo registrar.')
    } finally {
      setGuardando(false)
    }
  }

  const botones = !soloLectura && (
    <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
      <Button size="small" startIcon={<ContentCopyIcon fontSize="small" />} onClick={() => void copiarPrompt()} sx={{ textTransform: 'none' }}>
        Copiar el prompt
      </Button>
      {!abierta && (
        <Button size="small" startIcon={<ContentPasteIcon fontSize="small" />} onClick={() => setAbierta(true)} sx={{ textTransform: 'none' }}>
          Pegar el resultado
        </Button>
      )}
    </Box>
  )

  const otro = lectura?.recibido && ficha.registro && !lectura.recibido.replace(/\s/g, '').toUpperCase().includes(ficha.registro.toUpperCase())
  const nuevas = lectura ? lectura.actuaciones.filter((a) => a.estado === 'nuevo').length : 0

  return (
    <Box sx={{ display: 'grid', gap: 1.5 }}>
      {abierta && !soloLectura && (
        <Box sx={{ p: 1.5, border: '1px solid', borderColor: 'divider', borderRadius: 3, bgcolor: 'background.paper', display: 'grid', gap: 1.25 }}>
          <Typography variant="body2" color="text.secondary">
            Pegue aquí lo que devolvió la IA. Se lee al pegar; nada se guarda hasta «Registrar».
          </Typography>
          <TextField size="small" multiline minRows={3} maxRows={8} fullWidth autoFocus={!pegadoInicial} value={texto}
            inputProps={{ 'data-pegado': '1' }}
            placeholder="El bloque que empieza por «tipo: seguimiento-recibido»"
            onChange={(e) => { setTexto(e.target.value); setLectura(null) }}
            onPaste={(e) => {
              const pegado = e.clipboardData.getData('text')
              if (!pegado.trim()) return
              const caja = e.target as HTMLTextAreaElement
              const nuevo = texto.slice(0, caja.selectionStart ?? texto.length) + pegado + texto.slice(caja.selectionEnd ?? texto.length)
              setTimeout(() => void leer(nuevo), 0)
            }} />
          {error && <Alert severity="error">{error}</Alert>}
          {leyendo && <Typography variant="caption" color="text.secondary">Leyendo…</Typography>}

          {lectura && (
            <>
              {otro && (
                <Alert severity="warning">El bloque es de {lectura.recibido} y este recibido es {ficha.registro}: compruebe que pegó el seguimiento correcto.</Alert>
              )}
              {lectura.resumen && <Typography variant="body2">{lectura.resumen}</Typography>}
              {lectura.estado_propuesto && (
                <Typography variant="caption" color="text.secondary">
                  Situación según la fuente: {ESTADO[lectura.estado_propuesto] ?? lectura.estado_propuesto} (solo se muestra; el estado lo cambia una persona).
                </Typography>
              )}

              {lectura.actuaciones.length > 0 && (
                <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 2.5, overflow: 'hidden' }}>
                  {lectura.actuaciones.map((a, i) => {
                    const ya = a.estado === 'igual'
                    return (
                      <Box key={i} component="label" sx={{ display: 'flex', gap: 0.5, alignItems: 'flex-start', px: 0.5, py: 0.75, cursor: ya ? 'default' : 'pointer',
                        borderTop: i ? '1px solid' : 0, borderColor: 'divider', opacity: ya ? 0.55 : 1 }}>
                        <Checkbox size="small" disabled={ya} checked={marcadas.has(i)} sx={{ mt: -0.5 }}
                          onChange={(e) => setMarcadas((m) => { const n = new Set(m); if (e.target.checked) n.add(i); else n.delete(i); return n })} />
                        <Box sx={{ minWidth: 0, flex: 1 }}>
                          <Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>{a.texto}</Typography>
                          <Typography variant="caption" color="text.secondary" component="div">
                            {[a.fecha, a.destino, a.fuente, ya ? 'ya registrada' : a.estado === 'retirada' ? 'alguien la retiró antes' : ''].filter(Boolean).join(' · ')}
                          </Typography>
                        </Box>
                      </Box>
                    )
                  })}
                </Box>
              )}

              {lectura.pendientes.length > 0 && (
                <Box>
                  <Typography variant="caption" color="text.secondary" component="div">Qué falta</Typography>
                  {lectura.pendientes.map((p, i) => <Typography key={i} variant="body2">· {p}</Typography>)}
                </Box>
              )}
              {[...lectura.descartados, ...lectura.observaciones].length > 0 && (
                <Box>
                  <Typography variant="caption" color="text.secondary" component="div">No entró o hay dudas</Typography>
                  {[...lectura.descartados, ...lectura.observaciones].map((p, i) => (
                    <Typography key={i} variant="caption" color="text.secondary" component="div">· {p}</Typography>
                  ))}
                </Box>
              )}
              {lectura.tarea && (
                <FormControlLabel sx={{ ml: -0.5 }} control={<Checkbox size="small" checked={conTarea} onChange={(e) => setConTarea(e.target.checked)} />}
                  label={<Typography variant="body2">Crear la tarea «{lectura.tarea.titulo}» para el {lectura.tarea.vence}</Typography>} />
              )}
            </>
          )}

          <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end', flexWrap: 'wrap' }}>
            <Button onClick={cerrar} disabled={guardando} sx={{ textTransform: 'none' }}>Cancelar</Button>
            {!lectura && (
              <Button variant="outlined" disabled={!texto.trim() || leyendo} onClick={() => void leer(texto)} sx={{ textTransform: 'none' }}>Leer</Button>
            )}
            {lectura && <Button variant="contained" disableElevation disabled={guardando || (!marcadas.size && !(conTarea && lectura.tarea))}
              onClick={() => void registrar()} sx={{ textTransform: 'none' }}>
              {marcadas.size ? `Registrar ${marcadas.size} ${marcadas.size === 1 ? 'actuación' : 'actuaciones'}` : 'Registrar'}
            </Button>}
          </Box>
          {lectura && !nuevas && !lectura.tarea && (
            <Typography variant="caption" color="text.secondary">No hay nada nuevo: todo ya estaba registrado.</Typography>
          )}
        </Box>
      )}
      <Actuaciones entidad={entidad} soloLectura={soloLectura} version={version} acciones={botones || undefined} />
    </Box>
  )
}
