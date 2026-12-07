/**
 * CREAR LA FICHA DE UN CUI desde un documento (2026-11-14, Edison: «cuando un CUI no está en el consolidado, poder
 * agregarlo desde la Mesa de Partes»). En línea, sin ventana: al pulsar, Qillqa consulta el MEF y dice qué creará
 * («El CUI 2312187 aún no tiene ficha. Se crea con los datos del MEF…»), con el lugar que el MEF no dice para revisarlo;
 * «Crear la ficha» la crea y le suma el documento. El mismo camino que «Agregar un CUI» del consolidado
 * (`POST /api/entradas/casos/cui/agregar` → `consolidados.agregar`).
 */
import { useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'

interface Respuesta { estado: 'listo' | 'confirmar' | 'error'; id?: string; mensaje: string; creado?: boolean; pedir?: { clave: string; etiqueta: string; valor: string }[] }

/** Lo que se revisa al crear desde un documento: el lugar (el monto y el Presupuesto se completan en la ficha). */
const LUGAR = ['departamento', 'provincia', 'distrito']

export default function CrearFichaCui({ cui, vincular, alCrear, alAvisar, etiqueta = 'Crear la ficha' }: {
  cui: string
  /** Los documentos que la ficha suma (entrada:N, doc:N). */
  vincular: string[]
  alCrear: (casoId: number) => void
  alAvisar: (tipo: 'success' | 'error', texto: string) => void
  etiqueta?: string
}) {
  const [ocupado, setOcupado] = useState(false)
  const [previa, setPrevia] = useState<Respuesta | null>(null)
  const [lugar, setLugar] = useState<Record<string, string>>({})

  const pedir = async (confirmar: boolean) => {
    setOcupado(true)
    try {
      const r = await api<Respuesta>('/api/entradas/casos/cui/agregar', { method: 'POST', body: JSON.stringify({ cui, confirmar, extra: lugar, vincular }) })
      if (r.estado === 'listo' && r.id) {
        setPrevia(null)
        alAvisar('success', r.mensaje)
        alCrear(Number(r.id))
      } else if (r.estado === 'confirmar') {
        setPrevia(r)
        if (!confirmar) setLugar(Object.fromEntries((r.pedir ?? []).filter((p) => LUGAR.includes(p.clave)).map((p) => [p.clave, p.valor])))
      } else {
        alAvisar('error', r.mensaje || 'No se pudo crear la ficha.')
      }
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo crear la ficha.')
    } finally {
      setOcupado(false)
    }
  }

  if (!previa) {
    return (
      <Button size="small" color="inherit" disabled={ocupado} onClick={() => void pedir(false)}
        startIcon={ocupado ? <CircularProgress size={14} color="inherit" /> : undefined}>
        {ocupado ? 'Consultando el MEF…' : etiqueta}
      </Button>
    )
  }
  const campos = (previa.pedir ?? []).filter((p) => LUGAR.includes(p.clave))
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, mt: 1, width: '100%' }}>
      <Typography variant="body2">{previa.mensaje}</Typography>
      {campos.length > 0 && (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: 'repeat(3, 1fr)' }, gap: 1 }}>
          {campos.map((p) => (
            <TextField key={p.clave} size="small" label={p.etiqueta} value={lugar[p.clave] ?? ''}
              onChange={(e) => setLugar({ ...lugar, [p.clave]: e.target.value })} />
          ))}
        </Box>
      )}
      <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end' }}>
        <Button size="small" color="inherit" disabled={ocupado} onClick={() => setPrevia(null)}>Cancelar</Button>
        <Button size="small" variant="contained" disabled={ocupado || (campos.length > 0 && !lugar.departamento?.trim())} onClick={() => void pedir(true)}>
          {ocupado ? 'Creando…' : 'Crear la ficha'}
        </Button>
      </Box>
    </Box>
  )
}
