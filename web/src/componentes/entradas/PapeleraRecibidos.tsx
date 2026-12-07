/**
 * LA PAPELERA DE LA MESA DE PARTES (2026-10-31; `GET /api/entradas/papelera`, `POST …/papelera/{id}/restaurar`): lo
 * eliminado para volver a subirlo se restaura durante `dias` días, con su número y sus archivos; después se descarta solo.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import { api } from '@qillqa/tiqsi'
import { fechaCorta, type EnPapelera } from './modelo'
import { cuando } from './PanelRecepcion'

/** Restaura uno de la papelera → el id y el número con que volvió. */
export const restaurar = (pid: number) => api<{ id: number; registro: string }>(`/api/entradas/papelera/${pid}/restaurar`, { method: 'POST' })

export default function PapeleraRecibidos({ abierto, soloLectura, alCerrar, alRestaurar }: {
  abierto: boolean
  soloLectura: boolean
  alCerrar: () => void
  /** Volvió a la Mesa de Partes: la página lo muestra. */
  alRestaurar: (id: number, registro: string) => void
}) {
  const tema = useTheme()
  const celular = useMediaQuery(tema.breakpoints.down('sm'))
  const [items, setItems] = useState<EnPapelera[] | null>(null)
  const [dias, setDias] = useState(30)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(0)

  useEffect(() => {
    if (!abierto) return
    setItems(null)
    setError('')
    api<{ dias: number; items: EnPapelera[] }>('/api/entradas/papelera')
      .then((r) => { setItems(r.items); setDias(r.dias) })
      .catch((e) => { setItems([]); setError(e instanceof Error ? e.message : 'No se pudo abrir la papelera.') })
  }, [abierto])

  const volver = async (x: EnPapelera) => {
    setOcupado(x.id)
    setError('')
    try {
      const r = await restaurar(x.id)
      setItems((l) => (l ?? []).filter((y) => y.id !== x.id))
      alRestaurar(r.id, r.registro || x.etiqueta)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo restaurar.')
    } finally {
      setOcupado(0)
    }
  }

  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm" fullScreen={celular}>
      <DialogTitle sx={{ pb: 0.5 }}>Papelera</DialogTitle>
      <DialogContent dividers sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
        <Typography variant="body2" color="text.secondary">
          Lo eliminado vuelve con su número y sus archivos durante {dias} días; después se descarta solo.
        </Typography>
        {items === null && <LinearProgress />}
        {error && <Alert severity="error" sx={{ py: 0 }}>{error}</Alert>}
        {items?.length === 0 && !error && <Typography variant="body2" color="text.secondary" sx={{ py: 2, textAlign: 'center' }}>La papelera está vacía.</Typography>}
        {items?.map((x) => (
          <Box key={x.id} sx={{ display: 'flex', alignItems: 'center', gap: 1, py: 0.75, borderTop: '1px solid', borderColor: 'divider' }}>
            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap title={x.asunto}>{x.etiqueta} · {x.asunto || x.documento || 'Sin asunto'}</Typography>
              <Typography variant="caption" color="text.secondary" component="div" noWrap>
                {[x.remitente, x.archivos ? `${x.archivos} archivo(s)` : '', `eliminado el ${cuando(x.eliminado_en)}`, x.eliminado_por && `por ${x.eliminado_por}`,
                  `hasta el ${fechaCorta(x.vence)}`].filter(Boolean).join(' · ')}
              </Typography>
            </Box>
            {!soloLectura && (
              <Button size="small" variant="outlined" disabled={ocupado !== 0} onClick={() => void volver(x)}>Restaurar</Button>
            )}
          </Box>
        ))}
      </DialogContent>
    </Dialog>
  )
}
