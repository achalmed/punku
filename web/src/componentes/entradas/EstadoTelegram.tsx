/**
 * LO QUE ESTE RECIBIDO TIENE EN TELEGRAM, GOBERNADO DESDE AQUÍ (2026-12-07).
 *
 * El 2026-12-07, al querer borrar UN aviso del bot desde Telegram Desktop, se marcó «Delete all from Qillqa»: la casilla de
 * moderación de Telegram borró TODOS los mensajes del bot en TODOS los temas. Ese menú es de Telegram y no se puede cambiar,
 * así que lo que Qillqa manda al grupo se gobierna desde la ficha (decisión de Edison) y nadie tiene que abrir ese menú.
 *
 * Una línea tenue, no una tarjeta: en qué tema está el aviso y desde cuándo (o que no hay ninguno), el envío programado si
 * lo hay, y sus dos acciones. «Quitar de Telegram» saca del grupo la copia de ese aviso y NO TOCA NADA DE QILLQA (el aviso
 * sigue en el chat, el documento sigue igual); «Enviar otro aviso» abre la verificación y manda uno NUEVO (`ReenviarAviso`;
 * el anterior no se edita). Si el
 * chat todavía no sabe quitar la copia, la acción se ve apagada con su motivo: nunca da error.
 * `GET /api/entradas/{id}/aviso/mensajes` · `POST /api/entradas/{id}/aviso/quitar`.
 */
import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'
import { cuando, frase, razonParaNoQuitar, type EstadoEnChat } from './estadoTelegram'

export default function EstadoTelegram({ entradaId, soloLectura = false, version = 0, alReenviar, alAvisar }: {
  entradaId: number
  soloLectura?: boolean
  /** Sube de uno para volver a leer el estado (tras enviar o programar un aviso). */
  version?: number
  alReenviar: () => void
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
}) {
  const [estado, setEstado] = useState<EstadoEnChat | null>(null)
  const [confirmar, setConfirmar] = useState(false)
  const [quitando, setQuitando] = useState(false)

  const leer = useCallback(() => {
    api<EstadoEnChat>(`/api/entradas/${entradaId}/aviso/mensajes`).then(setEstado).catch(() => setEstado(null))
  }, [entradaId])
  useEffect(leer, [leer, version])

  if (!estado) return null
  const ultimo = estado.mensajes[0]
  const porQueNo = razonParaNoQuitar(estado)
  const puedeQuitar = !porQueNo

  const quitar = async () => {
    setQuitando(true)
    try {
      const r = await api<{ quitado: boolean; motivo: string }>(`/api/entradas/${entradaId}/aviso/quitar`, {
        method: 'POST', body: JSON.stringify({ mensaje_id: ultimo.id }),
      })
      if (r.quitado) alAvisar('success', 'La copia salió del grupo de Telegram. El aviso sigue en el chat y el documento, igual.')
      else alAvisar('info', r.motivo || 'No se pudo quitar la copia del grupo.')
      setConfirmar(false)
      leer()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo quitar la copia del grupo.')
    } finally {
      setQuitando(false)
    }
  }

  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, flexWrap: 'wrap', mt: 1.25 }}>
      <Typography variant="caption" color="text.secondary">
        Telegram: {frase(estado)}
        {estado.programado && ` Envío programado para el ${cuando(estado.programado.para)}.`}
      </Typography>
      {!soloLectura && (
        <>
          <Tooltip title={puedeQuitar ? 'Saca del grupo la copia de este aviso; en Qillqa no cambia nada' : porQueNo}>
            <Box component="span">
              <Button size="small" color="inherit" disabled={!puedeQuitar} onClick={() => setConfirmar(true)}
                sx={{ textTransform: 'none', minWidth: 0, px: 0.75, fontWeight: 400, color: 'text.secondary' }}>
                Quitar de Telegram
              </Button>
            </Box>
          </Tooltip>
          {/* «Enviar otro aviso» y no «Volver a enviar» (2026-12-07, Edison: «no se entiende: se va a volver a enviar
              uno nuevo o solo va a editar uno existente»). Sale un mensaje NUEVO; el anterior no se edita ni se toca.
              El rótulo lo dice, y el globo lo dice entero. */}
          <Tooltip title="Manda al grupo un aviso NUEVO, revisado antes y a la hora que elija. El anterior no se edita ni se borra: se queda donde está">
            <Button size="small" color="inherit" onClick={alReenviar}
              sx={{ textTransform: 'none', minWidth: 0, px: 0.75, fontWeight: 400, color: 'text.secondary' }}>
              Enviar otro aviso
            </Button>
          </Tooltip>
        </>
      )}
      <Dialog open={confirmar} onClose={() => !quitando && setConfirmar(false)} fullWidth maxWidth="xs">
        <DialogTitle sx={{ pb: 0.5 }}>¿Quitar este aviso de Telegram?</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary">
            Sale del grupo la copia del aviso{ultimo?.tema ? ` de «${ultimo.tema}»` : ''} del {cuando(ultimo?.creado_en ?? null)}. En Qillqa no cambia
            nada: el aviso sigue en el chat y el documento, igual. Para que vuelva al grupo hay que enviar otro aviso.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button color="inherit" onClick={() => setConfirmar(false)} disabled={quitando}>Cancelar</Button>
          <Button variant="contained" disableElevation onClick={() => void quitar()} disabled={quitando}>
            {quitando ? 'Quitando…' : 'Quitar'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
