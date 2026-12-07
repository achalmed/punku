/**
 * «PROYECTO DE LEY» de un recibido (prompt 25, 2026-11-03; `/api/entradas/{id}/proyecto-ley`).
 *
 * Edison: «nos llegan varias proposiciones de proyectos de ley al correo, al STD o por WhatsApp; identificar los datos y
 * compartir a Telegram, y que la mesa de partes ya tenga esa capacidad». Se copia el prompt con la ficha del recibido
 * debajo, se pega lo que devuelve la IA (se lee solo, como en la subida), se revisa y «Guardar y compartir» deja la ficha
 * en el recibido y la cuenta en el canal Proyectos de ley y en el grupo de Telegram (las reglas de Qillqa). La lógica
 * pura vive en `proyectoLey.ts`.
 */
import { useEffect, useState, type ReactNode } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import LinearProgress from '@mui/material/LinearProgress'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import { ErrorApi, api } from '@qillqa/tiqsi'
import type { FichaCompleta, FichaProyectoLey, ProyectoLeyGuardado } from './modelo'
import { ORIGENES, PARTES, PEDIDOS, contextoDelRecibido, ddmm, mensajeDe } from './proyectoLey'

interface Lectura {
  ficha: FichaProyectoLey
  avisos: string[]
  mensaje: string
}

function motivo(e: unknown): string {
  const d = e instanceof ErrorApi ? (e.detalle as { codigo?: string; errores?: string[] } | null) : null
  if (d?.codigo === 'pegado_invalido') return d.errores?.join(' ') || 'No se reconoció el formato.'
  return e instanceof Error ? e.message : 'No se pudo leer.'
}

function Fila({ etiqueta, children }: { etiqueta: string; children: ReactNode }) {
  if (children === '' || children === undefined || children === null) return null
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '150px 1fr' }, gap: { xs: 0, sm: 1 } }}>
      <Typography variant="caption" color="text.secondary" sx={{ pt: 0.25 }}>{etiqueta}</Typography>
      <Typography variant="body2" component="div">{children}</Typography>
    </Box>
  )
}

/** La ficha del proyecto, leída o guardada. */
function VistaFicha({ f }: { f: FichaProyectoLey }) {
  const proponente = [f.proponente, f.proponente_cargo].filter(Boolean).join(', ') + (f.grupo_parlamentario ? ` (${f.grupo_parlamentario})` : '')
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
      <Typography variant="subtitle1" sx={{ fontWeight: 600, lineHeight: 1.3 }}>{f.titulo}</Typography>
      <Typography variant="body2" color="text.secondary">
        {f.pedido && <Box component="span" sx={{ fontWeight: 600, color: 'text.primary' }}>Pide: {PEDIDOS[f.pedido] ?? f.pedido} · </Box>}
        {f.plazo ? `Plazo ${ddmm(f.plazo)} · ` : ''}
        {f.prioridad && <Box component="span" sx={{ fontWeight: 600, color: f.prioridad === 'alta' ? 'error.main' : f.prioridad === 'media' ? 'warning.dark' : 'inherit' }}>Prioridad {f.prioridad} · </Box>}
        {f.numero || (f.situacion === 'presentado' ? 'presentado' : 'sin presentar')}
      </Typography>
      {f.resumen && <Typography variant="body2" color="text.secondary">{f.resumen}</Typography>}
      <Fila etiqueta="Propone">{proponente.trim() ? `${proponente.trim()}${f.origen ? ` · ${ORIGENES[f.origen] ?? f.origen}` : ''}` : ''}</Fila>
      <Fila etiqueta="Materia">{[f.materia, (f.sectores ?? []).join(', ')].filter(Boolean).join(' · ')}</Fila>
      <Fila etiqueta="Problema">{f.problema}</Fila>
      <Fila etiqueta="Qué propone">{(f.propuesta ?? []).length ? <Box component="ul" sx={{ m: 0, pl: 2.5 }}>{(f.propuesta ?? []).map((x) => <li key={x}>{x}</li>)}</Box> : ''}</Fila>
      <Fila etiqueta="Normas">{(f.normas ?? []).map((n) => `${n.norma}${n.articulos ? ` (art. ${n.articulos})` : ''}${n.efecto ? `: ${n.efecto}` : ''}`).join('; ')}</Fila>
      <Fila etiqueta="Partes">
        {f.partes ? (
          <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
            {PARTES.filter(([k]) => typeof f.partes?.[k as keyof typeof f.partes] === 'boolean').map(([k, nombre]) => (
              <Chip key={k} size="small" variant="outlined" color={f.partes?.[k as keyof typeof f.partes] ? 'success' : 'default'}
                label={`${f.partes?.[k as keyof typeof f.partes] ? '✓' : '✗'} ${nombre}`} />
            ))}
            {typeof f.partes.firmas === 'number' && <Chip size="small" variant="outlined" label={`${f.partes.firmas} firmas`} />}
          </Box>
        ) : ''}
      </Fila>
      <Fila etiqueta="Contacto">{f.contacto}</Fila>
      {(f.alertas ?? []).map((a) => <Alert key={a} severity="warning" sx={{ py: 0 }}>{a}</Alert>)}
      {(f.observaciones ?? []).map((o) => <Alert key={o} severity="info" sx={{ py: 0 }}>{o}</Alert>)}
    </Box>
  )
}

export default function ProyectoLey({ ficha, soloLectura, alGuardar, alAvisar, pegadoInicial = '' }: {
  ficha: FichaCompleta
  /** Lo que se pegó en otra parte del recibido (2026-11-03): se lee al abrir. */
  pegadoInicial?: string
  soloLectura: boolean
  /** Se guardó o se quitó: el detalle se vuelve a pedir. */
  alGuardar: () => void
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
}) {
  const guardado = (ficha.proyecto_ley_ficha && 'ficha' in ficha.proyecto_ley_ficha ? ficha.proyecto_ley_ficha : null) as ProyectoLeyGuardado | null
  const [editando, setEditando] = useState(!guardado || Boolean(pegadoInicial))
  const [texto, setTexto] = useState(pegadoInicial)
  const [lectura, setLectura] = useState<Lectura | null>(null)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)

  const copiar = async (que: string, aviso: string) => {
    try {
      await navigator.clipboard.writeText(que)
      alAvisar('success', aviso)
    } catch {
      alAvisar('error', 'No se pudo copiar.')
    }
  }
  const copiarPrompt = async () => {
    try {
      const p = await api<{ texto: string; disponible: boolean; ruta: string }>('/api/pegar/prompt/proyecto-ley-recibido')
      if (!p.disponible) return alAvisar('error', `El prompt no está en este equipo: ábralo en ${p.ruta}.`)
      await copiar(p.texto + '\n' + contextoDelRecibido(ficha), 'Prompt copiado con la ficha del recibido: péguelo en la IA junto con el PDF.')
    } catch (e) {
      alAvisar('error', motivo(e))
    }
  }
  const leer = async (t: string) => {
    if (!t.trim()) return
    setOcupado(true)
    setError('')
    try {
      setLectura(await api<Lectura>(`/api/entradas/${ficha.id}/proyecto-ley/leer`, { method: 'POST', body: JSON.stringify({ texto: t }) }))
    } catch (e) {
      setLectura(null)
      setError(motivo(e))
    } finally {
      setOcupado(false)
    }
  }
  useEffect(() => {
    if (pegadoInicial.trim()) void leer(pegadoInicial)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  const guardar = async (compartir: boolean) => {
    setOcupado(true)
    try {
      await api(`/api/entradas/${ficha.id}/proyecto-ley`, { method: 'PUT', body: JSON.stringify({ texto, compartir }) })
      alAvisar('success', compartir ? 'Proyecto guardado y compartido en Proyectos de ley y en Telegram.' : 'Proyecto guardado.')
      setTexto('')
      setLectura(null)
      setEditando(false)
      alGuardar()
    } catch (e) {
      alAvisar('error', motivo(e))
    } finally {
      setOcupado(false)
    }
  }
  const quitar = async () => {
    if (!window.confirm('¿Quitar la ficha del proyecto de ley de este recibido? Lo ya compartido en el chat queda.')) return
    setOcupado(true)
    try {
      await api(`/api/entradas/${ficha.id}/proyecto-ley`, { method: 'DELETE' })
      setEditando(true)
      alGuardar()
    } catch (e) {
      alAvisar('error', motivo(e))
    } finally {
      setOcupado(false)
    }
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {ocupado && <LinearProgress />}
      {guardado && !editando && (
        <>
          <VistaFicha f={guardado.ficha} />
          <Typography variant="caption" color="text.secondary">
            {guardado.compartido ? `Compartido ${guardado.compartido === 1 ? 'una vez' : `${guardado.compartido} veces`} en el chat y en Telegram.` : 'Guardado sin compartir.'}
          </Typography>
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
            <Button size="small" variant="contained" disableElevation startIcon={<ContentCopyIcon fontSize="small" />}
              onClick={() => void copiar(guardado.mensaje || mensajeDe(guardado.ficha, ficha.std_numero), 'Mensaje copiado: péguelo en WhatsApp o Telegram.')}>
              Copiar el mensaje
            </Button>
            {!soloLectura && <Button size="small" onClick={() => setEditando(true)}>Volver a pegar</Button>}
            {!soloLectura && <Button size="small" color="error" onClick={() => void quitar()}>Quitar</Button>}
          </Box>
        </>
      )}
      {editando && !soloLectura && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider' }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
            <Typography variant="subtitle2" sx={{ flex: 1, minWidth: 0 }}>¿Trae un proyecto de ley?</Typography>
            <Button size="small" startIcon={<ContentCopyIcon fontSize="small" />} onClick={() => void copiarPrompt()}>Copiar el prompt</Button>
          </Box>
          <Typography variant="caption" color="text.secondary">
            Dele a la IA el prompt (lleva la ficha del recibido) con el PDF o el texto de la propuesta, y pegue aquí lo que devuelva.
          </Typography>
          <TextField size="small" multiline minRows={3} maxRows={10} value={texto}
            placeholder="El bloque que empieza por «tipo: proyecto-ley-recibido» y el mensaje que sigue"
            onChange={(e) => setTexto(e.target.value)}
            onPaste={(e) => {
              const pegado = e.clipboardData.getData('text')
              if (!pegado.trim()) return
              const caja = e.target as HTMLTextAreaElement
              const nuevo = texto.slice(0, caja.selectionStart ?? texto.length) + pegado + texto.slice(caja.selectionEnd ?? texto.length)
              setTimeout(() => void leer(nuevo), 0)
            }} />
          {!lectura && texto.trim() && !ocupado && <Box><Button size="small" variant="outlined" onClick={() => void leer(texto)}>Leer</Button></Box>}
          {error && <Alert severity="error" sx={{ py: 0 }}>No se pudo leer: {error} Revise que pegó el bloque completo, desde «tipo: proyecto-ley-recibido».</Alert>}
          {guardado && <Box><Button size="small" color="inherit" onClick={() => { setEditando(false); setTexto(''); setLectura(null); setError('') }}>Cancelar</Button></Box>}
        </Box>
      )}
      {lectura && editando && (
        <>
          {lectura.avisos.map((a) => <Alert key={a} severity="info" sx={{ py: 0 }}>{a}</Alert>)}
          <VistaFicha f={lectura.ficha} />
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
            <Button size="small" color="inherit" disabled={ocupado} onClick={() => void guardar(false)}>Guardar sin compartir</Button>
            <Button size="small" variant="contained" disableElevation disabled={ocupado} onClick={() => void guardar(true)}>Guardar y compartir</Button>
          </Box>
        </>
      )}
    </Box>
  )
}
