/**
 * RESPONDER CON IA (2026-11-16; Edison: «Responder» abría el borrador con relaciones y referencias, pero sin asunto ni
 * contenido adecuados; que la respuesta se redacte con la IA, con un prompt que lleve el contexto o pidiendo adjuntar los PDF).
 *
 * Al pulsar «Responder» se abre esta ventana. «Copiar el prompt y abrir el borrador» copia el `prompt_35` (variante
 * `respuesta` del formato `documento-administrativo`) con todo lo que la Mesa de partes sabe del recibido
 * (`GET /api/entradas/{id}/respuesta-ia`) y lo ya actuado en su seguimiento, crea el borrador como siempre (o abre el que ya
 * hay) y lo abre con la caja de pegado lista (`?pegar=skill`): el bloque que devuelva la IA se pega ahí y prellena el asunto
 * y el cuerpo con el lector de siempre. El número lo pone el sistema al generar. «Sin IA» abre el borrador como antes.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'
import { promptDeRespuesta, type ActuacionBreve } from './lectura'
import { copiarTexto } from '../mesa/modelo'

interface Contexto { texto: string; con_texto: boolean; respuesta_id: number | null }

export default function ResponderConIA({ abierto, entradaId, yaHay, alCerrar, alAbrirBorrador, alAvisar }: {
  abierto: boolean
  entradaId: number
  /** Ya tiene un oficio de respuesta: se abre ese en lugar de crear otro. */
  yaHay: boolean
  alCerrar: () => void
  /** Crea (o abre) el borrador; con `pegar`, llega con la caja de pegado abierta. */
  alAbrirBorrador: (pegar: boolean) => Promise<void>
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
}) {
  const [contexto, setContexto] = useState<Contexto | null>(null)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)

  useEffect(() => {
    if (!abierto) return
    setContexto(null)
    setError('')
    api<Contexto>(`/api/entradas/${entradaId}/respuesta-ia`)
      .then(setContexto)
      .catch((e) => setError(e instanceof Error ? e.message : 'No se pudo preparar el contexto del recibido.'))
  }, [abierto, entradaId])

  const copiarYAbrir = async () => {
    if (!contexto) return
    setOcupado(true)
    try {
      const [p, a] = await Promise.all([
        api<{ texto: string; disponible: boolean }>('/api/pegar/prompt/documento-administrativo?variante=respuesta'),
        // Lo actuado vive en el seguimiento de Gestión documental; sin él, el prompt va sin esa sección.
        api<{ actuaciones: ActuacionBreve[]; clases: { v: string; t: string }[] }>(`/api/actuaciones?entidad=${encodeURIComponent(`entrada:${entradaId}`)}`)
          .catch(() => null),
      ])
      if (!p.disponible) throw new Error('El prompt de respuesta no está en este equipo.')
      const etiquetas = Object.fromEntries((a?.clases ?? []).map((c) => [c.v, c.t]))
      if (!(await copiarTexto(promptDeRespuesta(p.texto, contexto.texto, a?.actuaciones ?? null, etiquetas))))
        throw new Error('El navegador no dejó copiar el prompt.')
      alAvisar('success', contexto.con_texto
        ? 'Prompt copiado con el recibido. Péguelo en la IA y pegue su respuesta en el borrador.'
        : 'Prompt copiado. Adjunte el PDF del recibido en la IA y pegue su respuesta en el borrador.')
      await alAbrirBorrador(true)
      alCerrar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo copiar el prompt.')
    } finally {
      setOcupado(false)
    }
  }

  const sinIA = async () => {
    setOcupado(true)
    try {
      await alAbrirBorrador(false)
      alCerrar()
    } finally {
      setOcupado(false)
    }
  }

  return (
    <Dialog open={abierto} onClose={ocupado ? undefined : alCerrar} fullWidth maxWidth="sm">
      <DialogTitle sx={{ pb: 0.5 }}>Responder</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
        <Typography variant="body2" color="text.secondary">
          Copie el prompt con todo lo que sabemos del recibido, péguelo en la IA que prefiera y traiga su respuesta: se pega en
          el {yaHay ? 'oficio de respuesta' : 'borrador'}, que se abre listo para pegar, y llena el asunto y el cuerpo. El número
          lo pone el sistema al generar.
        </Typography>
        {!contexto && !error && <LinearProgress />}
        {contexto && !contexto.con_texto && (
          <Alert severity="info" sx={{ py: 0 }}>
            Qillqa no pudo leer el texto de este documento: adjunte su PDF en el chat de la IA junto con el prompt.
          </Alert>
        )}
        {error && <Alert severity="error" sx={{ py: 0 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => void sinIA()} disabled={ocupado}>{yaHay ? 'Abrir sin IA' : 'Sin IA'}</Button>
        <Button variant="contained" disableElevation onClick={() => void copiarYAbrir()} disabled={ocupado || !contexto}>
          Copiar el prompt y abrir {yaHay ? 'la respuesta' : 'el borrador'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
