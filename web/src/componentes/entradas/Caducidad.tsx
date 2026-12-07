/**
 * QUÉ DEJÓ DE SERVIR Y CUÁNDO SE VA (2026-12-03, Edison: «las invitaciones, que se eliminen automáticamente; archivos de
 * agendas y otros que no tiene relevancia mantener en Qillqa… sube una agenda con sus documentos, eso podemos mantener un
 * tiempo prudente y luego que se elimine automáticamente… solo mantener la información realmente importante»;
 * `GET /api/entradas/caducidad`, `POST …/caducidad/aplicar`, `punku/caducidad.py`).
 *
 * Caducar NO es borrar: lo caduco va a la papelera, donde se queda otros `papelera_dias` días y se restaura con su
 * número y sus archivos. Son dos puertas, y esta pantalla es la mirilla de la primera: lo que ya caducó, lo que caduca
 * en `aviso_dias` o menos (para conservarlo antes, con la etiqueta «Conservar») y lo que una regla alcanza pero una
 * ancla conserva, con el motivo de cada uno. La pasada diaria hace lo mismo sola; el botón solo la adelanta.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import LinearProgress from '@mui/material/LinearProgress'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import AutoDeleteIcon from '@mui/icons-material/AutoDelete'
import { PALETA, api } from '@qillqa/tiqsi'
import { Cifra } from './estilo'

interface Caduco {
  entrada_id: number
  etiqueta: string
  situacion: 'caducado' | 'por_caducar' | 'vigente' | 'conservado'
  regla: string
  etiqueta_regla: string
  razon: string
  desde: string
  caduca_el: string
  dias: number
  asunto: string
  tipo: string
  fecha_recepcion: string
  bytes: number
  peso: string
}
interface ReglaCad {
  clave: string
  etiqueta: string
  dias: number
  texto: string
  alcanza: number
  caducados: number
  bytes: number
  peso: string
}
export interface Caducidades {
  hoy: string
  revisados: number
  aviso_dias: number
  papelera_dias: number
  tope: number
  cuenta: { caducado: number; por_caducar: number; vigente: number; conservado: number }
  bytes: number
  peso: string
  reglas: ReglaCad[]
  caducados: Caduco[]
  por_caducar: Caduco[]
  conservados: Caduco[]
}

/** Una fila sobria: el número, lo que pesa, cuándo se va y por qué. */
function Fila({ x, cuando }: { x: Caduco; cuando: string }) {
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 72px', columnGap: 1, alignItems: 'baseline',
      px: 1, py: 0.6, borderTop: '1px solid', borderColor: 'divider' }}>
      <Box sx={{ minWidth: 0 }}>
        <Typography variant="body2" noWrap title={x.asunto}>
          <Box component="span" sx={{ fontVariantNumeric: 'tabular-nums', fontWeight: 600 }}>{x.etiqueta}</Box>
          {x.asunto ? ` · ${x.asunto}` : ''}
        </Typography>
        <Typography variant="caption" color="text.secondary" noWrap title={x.razon}>{cuando} · {x.razon}</Typography>
      </Box>
      <Typography variant="caption" sx={{ textAlign: 'right', whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>
        {x.peso}
      </Typography>
    </Box>
  )
}

function Lista({ titulo, filas, cuando }: { titulo: string; filas: Caduco[]; cuando: (x: Caduco) => string }) {
  if (!filas.length) return null
  return (
    <Box sx={{ mt: 2 }}>
      <Typography variant="overline" sx={{ color: 'text.secondary' }}>{titulo}</Typography>
      <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1.5, overflow: 'hidden' }}>
        {filas.map((x) => <Fila key={x.entrada_id} x={x} cuando={cuando(x)} />)}
      </Box>
    </Box>
  )
}

export function Caducidad() {
  const administra = (localStorage.getItem('qillqa_rol') ?? '') === 'administrador'
  const [datos, setDatos] = useState<Caducidades | null>(null)
  const [cargando, setCargando] = useState(true)
  const [aplicando, setAplicando] = useState(false)
  const [error, setError] = useState('')
  const [hecho, setHecho] = useState('')

  const mirar = async () => {
    setCargando(true)
    setError('')
    try {
      setDatos(await api<Caducidades>('/api/entradas/caducidad'))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo revisar la caducidad.')
    } finally {
      setCargando(false)
    }
  }
  useEffect(() => { void mirar() }, [])

  const aplicar = async () => {
    if (!datos) return
    setAplicando(true)
    setError('')
    setHecho('')
    try {
      const r = await api<{ idos: Caduco[]; restan: number; papelera_dias: number }>('/api/entradas/caducidad/aplicar', { method: 'POST' })
      setHecho(`${r.idos.length} recibido(s) pasaron a la papelera; se restauran durante ${r.papelera_dias} días.`
        + (r.restan ? ` Quedan ${r.restan} para la vuelta siguiente.` : ''))
      await mirar()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo aplicar.')
    } finally {
      setAplicando(false)
    }
  }

  const hay = datos && datos.cuenta.caducado > 0
  return (
    <Box sx={{ mt: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
        <Typography variant="overline" sx={{ color: 'text.secondary', flex: 1 }}>Qué deja de servir</Typography>
        {hay && administra && (
          <Tooltip title={`No borra: los manda a la papelera, donde se restauran durante ${datos.papelera_dias} días. Nunca más de ${datos.tope} de una vez.`}>
            <Button size="small" color="warning" startIcon={<AutoDeleteIcon fontSize="small" />} disabled={aplicando}
              onClick={() => void aplicar()}>
              Mandar a la papelera ({datos.cuenta.caducado})
            </Button>
          </Tooltip>
        )}
      </Box>
      {(cargando || aplicando) && <LinearProgress sx={{ mt: 1 }} />}
      {error && <Alert severity="error" sx={{ mt: 1 }}>{error}</Alert>}
      {hecho && <Alert severity="success" sx={{ mt: 1 }}>{hecho}</Alert>}
      {datos && (
        <>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            Una invitación a un acto que ya ocurrió, la agenda de una sesión que ya pasó o una distribución masiva que
            nadie tomó dejan de servir. Pasado su plazo van a la papelera, y de ahí se descartan solas a los{' '}
            {datos.papelera_dias} días. Lo que debe quedarse se marca con la etiqueta «Conservar».
          </Typography>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mt: 1 }}>
            <Cifra valor={String(datos.cuenta.caducado)} etiqueta="Ya caducaron" detalle={datos.peso}
              color={datos.cuenta.caducado ? PALETA.avisoOscuro : undefined}
              titulo="Esperan la pasada diaria o el botón: van a la papelera, no se borran" />
            <Cifra valor={String(datos.cuenta.por_caducar)} etiqueta="Por caducar"
              detalle={`en ${datos.aviso_dias} días o menos`} titulo="Márquelos «Conservar» si deben quedarse" />
            <Cifra valor={String(datos.cuenta.conservado)} etiqueta="Conservados"
              titulo="Una regla los alcanza, pero algo los ancla: tienen respuesta, responsable, caso o los tocó una persona" />
            <Cifra valor={String(datos.cuenta.vigente)} etiqueta="Vigentes aún"
              detalle={`de ${datos.revisados} revisados`} titulo="Caducarán, pero todavía no" />
          </Box>
          <Box sx={{ mt: 2 }}>
            <Typography variant="overline" sx={{ color: 'text.secondary' }}>La política</Typography>
            <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1.5, overflow: 'hidden' }}>
              {datos.reglas.map((r, i) => (
                <Box key={r.clave} sx={{ px: 1, py: 0.6, borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
                  <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline', flexWrap: 'wrap' }}>
                    <Typography variant="body2" sx={{ fontWeight: 600 }}>{r.etiqueta}</Typography>
                    <Typography variant="caption" color="text.secondary">{r.dias} días · alcanza {r.alcanza}, caducados {r.caducados} ({r.peso})</Typography>
                  </Box>
                  <Typography variant="caption" color="text.secondary" component="div">{r.texto}</Typography>
                </Box>
              ))}
            </Box>
          </Box>
          <Lista titulo="Ya caducaron" filas={datos.caducados} cuando={(x) => `caducó el ${x.caduca_el}`} />
          <Lista titulo={`Caducan en ${datos.aviso_dias} días o menos`} filas={datos.por_caducar}
            cuando={(x) => `caduca el ${x.caduca_el}, en ${x.dias} día(s)`} />
          <Lista titulo="Alcanzados por una regla, pero conservados" filas={datos.conservados} cuando={() => 'se queda'} />
          <Typography variant="caption" sx={{ color: 'text.disabled', display: 'block', mt: 1 }}>
            Medido al {datos.hoy} sobre {datos.revisados} recibidos. Nada llegado por la mesa de partes virtual caduca:
            su expediente es la constancia del remitente. Los plazos los fija el despacho en su configuración y la
            pasada diaria se puede apagar.
          </Typography>
        </>
      )}
    </Box>
  )
}
