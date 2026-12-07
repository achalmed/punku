/**
 * EL LABORATORIO DE UNA FICHA QUE NO ES UN CUI (2026-11-11; etapa 4 del laboratorio: «el mismo patrón en otros casos»): un
 * pedido de información, una solicitud ciudadana, una fiscalización… `GET /api/entradas/casos/{id}/laboratorio-caso`
 * (punku/laboratorio_registros.py): sus acciones y compromisos, y los tableros de sus OFICIOS ENVIADOS (respondidos,
 * vencidos sin respuesta, por entidad) y de sus RECIBIDOS, con las mismas cuentas que el Generador.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'
import { COLOR_NIVEL, Tarjeta } from './TableroCuis'
import TableroRegistros, { type TableroDeRegistros } from './TableroRegistros'

interface Laboratorio {
  id: number
  oficios: TableroDeRegistros | null
  recibidos: TableroDeRegistros | null
  acciones: { total: number; pendientes: number; vencidas: number; hechas: number; vencidas_detalle: { id: number; texto: string; plazo: string }[] }
}

export default function LaboratorioCaso({ id, alAbrir, version }: { id: number; alAbrir?: (enlace: string) => void; version?: string }) {
  const [l, setL] = useState<Laboratorio | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    setError('')
    api<Laboratorio>(`/api/entradas/casos/${id}/laboratorio-caso`).then(setL).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo armar el laboratorio.'))
  }, [id, version])
  if (error) return <Alert severity="warning">{error}</Alert>
  if (!l) return <LinearProgress />
  const a = l.acciones
  if (!l.oficios && !l.recibidos && !a.total) return null
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      {a.total > 0 && (
        <Box>
          <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.75 }}>Acciones y compromisos</Typography>
          <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: { xs: 'repeat(3, minmax(0, 1fr))' } }}>
            <Tarjeta etiqueta="Pendientes" valor={String(a.pendientes)} detalle={`de ${a.total}`} />
            <Tarjeta etiqueta="Con el plazo pasado" valor={String(a.vencidas)} />
            <Tarjeta etiqueta="Hechas" valor={String(a.hechas)} />
          </Box>
          {a.vencidas_detalle.map((v) => (
            <Box key={v.id} sx={{ display: 'flex', gap: 1, alignItems: 'baseline', mt: 0.75 }}>
              <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: COLOR_NIVEL.alta, flexShrink: 0 }} />
              <Typography variant="body2" sx={{ flex: 1, minWidth: 0 }} noWrap>{v.texto}</Typography>
              <Typography variant="caption" color="text.secondary">venció el {v.plazo}</Typography>
            </Box>
          ))}
        </Box>
      )}
      {l.oficios && (
        <Box>
          <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.75 }}>Oficios enviados y sus respuestas</Typography>
          <TableroRegistros tablero={l.oficios} alAbrir={alAbrir} compacto />
        </Box>
      )}
      {l.recibidos && (
        <Box>
          <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.75 }}>Documentos recibidos</Typography>
          <TableroRegistros tablero={l.recibidos} alAbrir={alAbrir} compacto />
        </Box>
      )}
    </Box>
  )
}
