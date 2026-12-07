/**
 * Lo que hay de las INVERSIONES DEL TERRITORIO (2026-11-11; etapa 3 del laboratorio; punku/mef_abiertos.py): una línea con
 * cuántas inversiones del departamento trae el archivo de datos abiertos del MEF y de qué fecha es, con «Actualizar». La
 * descarga corre en el servidor (unos minutos); mientras, la línea dice cuántas filas del archivo lleva leídas y, al
 * terminar, pide al Generador que vuelva a calcular (`alActualizado`). Con la puesta al día automática encendida
 * (DATOS_ABIERTOS_DIARIO, por omisión sí), lo dice: lo automático se muestra.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Alert, Box, Button, LinearProgress, Link, Typography } from '@mui/material'
import RefreshIcon from '@mui/icons-material/Refresh'
import { api } from '@qillqa/tiqsi'

type Resumen = { departamento: string; total: number; fecha_archivo: string; actualizado_en: string; portal: string; en_curso: boolean; leidas: number; error: string; automatico?: boolean }

const fecha = (iso: string) => (iso ? new Date(iso).toLocaleDateString('es-PE', { day: 'numeric', month: 'long', year: 'numeric' }) : '')

export default function EstadoTerritorio({ alActualizado }: { alActualizado?: () => void }) {
  const [r, setR] = useState<Resumen | null>(null)
  const [fallo, setFallo] = useState('')
  const enCurso = useRef(false)

  const leer = useCallback(async () => {
    try {
      const x = await api<Resumen>('/api/entradas/casos/territorio')
      // Terminó la descarga que se estaba esperando: el Generador vuelve a calcular con lo nuevo.
      if (enCurso.current && !x.en_curso && !x.error) alActualizado?.()
      enCurso.current = x.en_curso
      setR(x)
    } catch (e) {
      setFallo(e instanceof Error ? e.message : 'No se pudo leer el estado de los datos abiertos.')
    }
  }, [alActualizado])

  useEffect(() => { void leer() }, [leer])
  useEffect(() => {
    if (!r?.en_curso) return
    // Con la pestaña oculta (otra app en el celular, la pantalla apagada) no se consulta; al volver, se lee enseguida
    // (2026-11-13: la consulta cada 3 s seguía gastando datos y batería en segundo plano).
    const t = setInterval(() => { if (!document.hidden) void leer() }, 3000)
    const alVolver = () => { if (!document.hidden) void leer() }
    document.addEventListener('visibilitychange', alVolver)
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', alVolver) }
  }, [r?.en_curso, leer])

  const actualizar = async () => {
    try {
      const x = await api<Resumen>('/api/entradas/casos/territorio/actualizar', { method: 'POST' })
      enCurso.current = true
      setR(x)
    } catch (e) {
      setFallo(e instanceof Error ? e.message : 'No se pudo empezar la descarga.')
    }
  }

  if (fallo) return <Alert severity="warning" onClose={() => setFallo('')}>{fallo}</Alert>
  if (!r) return null
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
        <Typography variant="body2" color="text.secondary" sx={{ flex: 1, minWidth: 220 }}>
          {r.en_curso
            ? `Leyendo el archivo del MEF… ${r.leidas.toLocaleString('es-PE')} inversiones del país revisadas`
            : r.total
              ? <>{r.total.toLocaleString('es-PE')} inversiones activas de {r.departamento} · archivo del MEF del {fecha(r.fecha_archivo)} · <Link href={r.portal} target="_blank" rel="noopener">datos abiertos</Link>{r.automatico ? ' · se pone al día sola cuando el MEF publica uno nuevo' : ''}</>
              : `Aún no se han traído las inversiones de ${r.departamento || 'su departamento'} desde los datos abiertos del MEF.`}
        </Typography>
        <Button size="small" startIcon={<RefreshIcon fontSize="small" />} disabled={r.en_curso} onClick={() => void actualizar()}>
          {r.total ? 'Actualizar' : 'Traer ahora'}
        </Button>
      </Box>
      {r.en_curso && <LinearProgress sx={{ height: 2, borderRadius: 1 }} />}
      {r.error && !r.en_curso && <Alert severity="warning">{r.error}</Alert>}
    </Box>
  )
}
