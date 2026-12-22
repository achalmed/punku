/**
 * LOS ESCANEOS DEL TELÉFONO (2026-12-21, propuesta-app-android.md §2.5 de Qillqa): el botón que abre el escáner de la app y
 * el aviso de lo que quedó por revisar.
 *
 * El botón existe solo donde el anfitrión ofrece el servicio «telefono.escanear» (la app de Android); en el iPhone, la
 * computadora y el navegador suelto queda «Fotografiar páginas». El aviso sí sale en cualquier equipo de quien escaneó: lo
 * que esperó señal en el teléfono sube después, quizá con la ventana ya cerrada.
 */
import { useCallback, useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import DocumentScannerOutlinedIcon from '@mui/icons-material/DocumentScannerOutlined'
import { api, servicio } from '@qillqa/tiqsi'
import { lineaEscaneo, type Escaneo } from './escaneos'

/** «Escanear con el teléfono», junto a «Fotografiar páginas». Vuelve a esta ventana con el PDF ya leído. */
export function BotonEscanear() {
  const escanear = servicio<() => Promise<void>>('telefono.escanear')
  const [abriendo, setAbriendo] = useState(false)
  if (!escanear) return null
  return (
    <Button variant="outlined" startIcon={<DocumentScannerOutlinedIcon />} disabled={abriendo} sx={{ mt: 1 }}
      onClick={() => { setAbriendo(true); void escanear().finally(() => setAbriendo(false)) }}>
      Escanear con el teléfono
    </Button>
  )
}

/** Una línea con el escaneo más reciente por revisar. `version` cambia cuando algo pudo registrarse. */
export default function EscaneosPorRevisar({ version, alRegistrar }: { version: number; alRegistrar: (id: number) => void }) {
  const [lista, setLista] = useState<Escaneo[]>([])
  const [error, setError] = useState('')
  const cargar = useCallback(() => {
    // Con `signal`, el anfitrión no responde con la copia guardada en el equipo: podría ofrecer uno ya registrado.
    api<Escaneo[]>('/api/entradas/escaneos', { signal: new AbortController().signal }).then(setLista).catch(() => {})
  }, [])
  useEffect(() => {
    cargar()
    // Al volver a la página (del escáner, de otra app) pudo haber subido lo que esperaba señal.
    const alVolver = () => { if (document.visibilityState === 'visible') cargar() }
    document.addEventListener('visibilitychange', alVolver)
    return () => document.removeEventListener('visibilitychange', alVolver)
  }, [cargar, version])

  const e = lista[0]
  if (!e) return null
  const descartar = async () => {
    if (!window.confirm('¿Descartar este escaneo? El PDF se borra.')) return
    setError('')
    try {
      await api(`/api/entradas/escaneos/${e.id}`, { method: 'DELETE' })
    } catch (x) {
      setError(x instanceof Error ? x.message : 'No se pudo descartar.')
    }
    cargar()
  }
  return (
    <Alert severity={error ? 'error' : 'info'} icon={<DocumentScannerOutlinedIcon fontSize="inherit" />} sx={{ flexShrink: 0, py: 0.25, alignItems: 'center', '& .MuiAlert-action': { pt: 0 } }}
      action={(
        <Box sx={{ display: 'flex', gap: 0.5 }}>
          <Button size="small" color="inherit" onClick={() => void descartar()}>Descartar</Button>
          <Button size="small" color="inherit" onClick={() => alRegistrar(e.id)} sx={{ fontWeight: 600 }}>Registrar</Button>
        </Box>
      )}>
      {error || lineaEscaneo(lista)}
    </Alert>
  )
}
