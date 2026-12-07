/**
 * LO QUE OCUPA LO RECIBIDO (2026-11-30, Edison: «que la mesa de partes me indique sutilmente el tamaño de todos los
 * archivos que entraron a Qillqa; necesitamos revisar para comprimir»; `GET /api/entradas/almacenamiento`).
 *
 * El tamaño de cada archivo ya va en su fila, en la ficha de su recibido. Esto es la otra mitad: todo junto, para
 * decidir qué comprimir sin abrir doscientas fichas. El peso es el de DISCO, no el que guardó la base (el OCR hace
 * crecer el PDF).
 *
 * Se mide a pedido, con el botón: recorre la carpeta de recibidos, y eso no se hace al abrir la página. SOLO LEE: no
 * comprime, no mueve y no borra nada; lo que dice que conviene comprimir es una sugerencia, la decisión es de Edison.
 */
import { useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import StraightenIcon from '@mui/icons-material/Straighten'
import { PALETA, api } from '@qillqa/tiqsi'
import { Cifra } from './estilo'
import { peso } from '../peso'

interface Grupo { archivos: number; bytes: number; peso: string }
interface PorAnio extends Grupo { anio: string }
interface Envio extends Grupo { envio: string; anio: string; mes: string }
interface Sugerencia extends Grupo {
  motivo: string
  texto: string
  ejemplos: { ruta: string; bytes: number; peso: string }[]
}
export interface Almacen {
  raiz: string
  medido_en: string
  bytes: number
  peso: string
  archivos: number
  enlazado: Grupo
  por_rol: Record<string, Grupo>
  por_anio: PorAnio[]
  envios: Envio[]
  envios_total: number
  para_comprimir: Sugerencia[]
}

const ROL = {
  principal: 'Documentos principales', anexo: 'Anexos', subsanacion: 'Subsanaciones',
  respuesta: 'Respuestas entregadas', version: 'Versiones', original: 'Originales tal como llegaron',
  papelera: 'En la papelera',
} as const

/** Una tabla sobria de dos o tres columnas, sin adornos: lo que importa es comparar los pesos. */
function Filas({ titulo, filas }: { titulo: string; filas: { clave: string; detalle?: string; archivos: number; peso: string }[] }) {
  if (!filas.length) return null
  return (
    <Box sx={{ minWidth: 260, flex: 1 }}>
      <Typography variant="overline" sx={{ color: 'text.secondary' }}>{titulo}</Typography>
      <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1.5, overflow: 'hidden' }}>
        {filas.map((f, i) => (
          <Box key={f.clave} sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 72px 72px', columnGap: 1, alignItems: 'center',
            px: 1, py: 0.6, borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" noWrap title={f.clave}>{f.clave}</Typography>
              {f.detalle && <Typography variant="caption" color="text.secondary" noWrap>{f.detalle}</Typography>}
            </Box>
            <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'right', whiteSpace: 'nowrap' }}>{f.archivos} arch.</Typography>
            <Typography variant="caption" sx={{ textAlign: 'right', whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>{f.peso}</Typography>
          </Box>
        ))}
      </Box>
    </Box>
  )
}

export function Almacenamiento() {
  const [datos, setDatos] = useState<Almacen | null>(null)
  const [midiendo, setMidiendo] = useState(false)
  const [error, setError] = useState('')
  const medir = async () => {
    setMidiendo(true)
    setError('')
    try {
      setDatos(await api<Almacen>('/api/entradas/almacenamiento'))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo medir.')
    } finally {
      setMidiendo(false)
    }
  }
  const original = datos?.por_rol.original
  const papelera = datos?.por_rol.papelera
  return (
    <Box sx={{ mt: 3 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
        <Typography variant="overline" sx={{ color: 'text.secondary', flex: 1 }}>Almacenamiento</Typography>
        <Button size="small" startIcon={<StraightenIcon fontSize="small" />} disabled={midiendo} onClick={() => void medir()}>
          {datos ? 'Medir otra vez' : 'Medir lo que ocupa'}
        </Button>
      </Box>
      {midiendo && <LinearProgress sx={{ mt: 1 }} />}
      {error && <Alert severity="error" sx={{ mt: 1 }}>{error}</Alert>}
      {!datos && !midiendo && !error && (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          Recorre la carpeta de lo recibido y dice cuánto ocupa cada año, cuáles son los envíos más pesados y qué
          conviene comprimir. Solo mide: no comprime ni borra nada.
        </Typography>
      )}
      {datos && (
        <>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mt: 1 }}>
            <Cifra valor={datos.peso} etiqueta="Ocupa lo recibido" detalle={`${datos.archivos} archivos`}
              titulo={`${datos.archivos} archivos en ${datos.envios_total} envíos, bajo ${datos.raiz}`} />
            {original && <Cifra valor={original.peso} etiqueta="Originales intactos" detalle={`${original.archivos} archivos`}
              color={PALETA.avisoOscuro} titulo={ROL.original} />}
            {papelera && <Cifra valor={papelera.peso} etiqueta="En la papelera" detalle={`${papelera.archivos} archivos`}
              titulo="Se borran solos a los 30 días" />}
            {datos.enlazado.archivos > 0 && <Cifra valor={datos.enlazado.peso} etiqueta="Enlazado, no ocupa"
              detalle={`${datos.enlazado.archivos} archivos`} titulo="Normas que ya estaban en la biblioteca: son los mismos bytes del libro" />}
          </Box>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 2, mt: 2 }}>
            <Filas titulo="Por año" filas={datos.por_anio.map((a) => ({ clave: a.anio, archivos: a.archivos, peso: a.peso }))} />
            <Filas titulo="Por tipo de archivo"
              filas={Object.entries(datos.por_rol).map(([rol, g]) => ({ clave: ROL[rol as keyof typeof ROL] ?? rol, archivos: g.archivos, peso: g.peso }))} />
            <Filas titulo={`Los envíos más pesados (de ${datos.envios_total})`}
              filas={datos.envios.map((e) => ({ clave: e.envio, detalle: e.anio && e.mes ? `${e.mes}/${e.anio}` : undefined, archivos: e.archivos, peso: e.peso }))} />
          </Box>
          {datos.para_comprimir.length > 0 && (
            <Box sx={{ mt: 2 }}>
              <Typography variant="overline" sx={{ color: 'text.secondary' }}>Qué conviene comprimir</Typography>
              {datos.para_comprimir.map((s) => (
                <Box key={s.motivo} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1.5, p: 1, mb: 1 }}>
                  <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline', flexWrap: 'wrap' }}>
                    <Typography variant="body2" sx={{ fontWeight: 600 }}>{s.peso}</Typography>
                    <Typography variant="caption" color="text.secondary">en {s.archivos} archivo(s)</Typography>
                  </Box>
                  <Typography variant="caption" color="text.secondary" component="div">{s.texto}</Typography>
                  {s.ejemplos.length > 0 && (
                    <Box sx={{ mt: 0.5 }}>
                      {s.ejemplos.slice(0, 5).map((x) => (
                        <Typography key={x.ruta} variant="caption" component="div" noWrap title={x.ruta}
                          sx={{ color: 'text.disabled', fontVariantNumeric: 'tabular-nums' }}>
                          {peso(x.bytes)} · {x.ruta}
                        </Typography>
                      ))}
                      {s.archivos > s.ejemplos.slice(0, 5).length && (
                        <Typography variant="caption" sx={{ color: 'text.disabled' }}>
                          y {s.archivos - s.ejemplos.slice(0, 5).length} más
                        </Typography>
                      )}
                    </Box>
                  )}
                </Box>
              ))}
            </Box>
          )}
          <Typography variant="caption" sx={{ color: 'text.disabled', display: 'block', mt: 1 }}>
            Medido en disco el {new Date(datos.medido_en).toLocaleString('es-PE')}: toda la carpeta de lo recibido,
            también lo que ninguna ficha nombra (los originales y la papelera). Por eso un envío puede pesar aquí más que
            en su ficha, que solo lista sus piezas. Cuál es huérfano lo dice «Datos y almacenamiento».
          </Typography>
        </>
      )}
    </Box>
  )
}
