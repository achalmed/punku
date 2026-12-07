/**
 * LA FICHA DE UN ARCHIVO DEL ENVÍO (2026-11-07; `PUT /api/entradas/{id}/archivos/{aid}/ficha`).
 *
 * Edison: «si abro el documento principal, la ficha muestra el principal; si selecciono el informe técnico dentro de la
 * misma ficha, los metadatos deben ser los del informe técnico». Cuando el visor muestra un anexo, la pestaña «Ficha»
 * muestra esto: lo que se sabe de ese archivo como documento (tipo, número, fecha, remitente, asunto, resumen…), que se
 * corrige aquí; lo de la recepción (registro, plazo, responsable) sigue siendo del recibido.
 */
import { useEffect, useMemo, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'
import { formatoLegible } from './ArchivosRecibido'
import { CLASES, tipologia, type ArchivoRecibido, type FichaDeArchivo, type Tipologia } from './modelo'

const CAMPOS: { k: keyof FichaDeArchivo; t: string; largo?: boolean; fecha?: boolean }[] = [
  { k: 'documento', t: 'Documento (tipo y número)' },
  { k: 'fecha_documento', t: 'Fecha del documento', fecha: true },
  { k: 'remitente', t: 'Quién lo firma' },
  { k: 'remitente_cargo', t: 'Cargo' },
  { k: 'asunto', t: 'Asunto', largo: true },
  { k: 'referencia', t: 'Referencia' },
  { k: 'resumen', t: 'Resumen', largo: true },
  { k: 'accion_requerida', t: 'Qué pide' },
]

export default function FichaArchivo({ entradaId, archivo, soloLectura, alGuardar, alAvisar, alVolver }: {
  entradaId: number
  archivo: ArchivoRecibido
  soloLectura?: boolean
  alGuardar: (lista: ArchivoRecibido[]) => void
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
  /** Volver a los datos del documento principal. */
  alVolver: () => void
}) {
  const [valor, setValor] = useState<FichaDeArchivo>(archivo.ficha ?? {})
  const [tipos, setTipos] = useState<Tipologia | null>(null)
  const [ocupado, setOcupado] = useState(false)
  useEffect(() => { setValor(archivo.ficha ?? {}) }, [archivo.id, archivo.ficha])
  useEffect(() => { tipologia().then(setTipos).catch(() => setTipos(null)) }, [])
  const sucio = useMemo(() => JSON.stringify(valor) !== JSON.stringify(archivo.ficha ?? {}), [valor, archivo.ficha])

  const guardar = async () => {
    setOcupado(true)
    try {
      // Lo vacío viaja vacío: quita el dato.
      const ficha = Object.fromEntries(CAMPOS.map((c) => [c.k, valor[c.k] ?? '']).concat([['tipo_documental', valor.tipo_documental ?? ''], ['clase', valor.clase ?? '']]))
      alGuardar(await api<ArchivoRecibido[]>(`/api/entradas/${entradaId}/archivos/${archivo.id}/ficha`, { method: 'PUT', body: JSON.stringify({ ficha }) }))
      alAvisar('success', 'Ficha del archivo guardada.')
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo guardar.')
    } finally {
      setOcupado(false)
    }
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
      <Alert severity="info" sx={{ py: 0.25 }} action={<Button size="small" color="inherit" onClick={alVolver}>Ver el principal</Button>}>
        Datos de <b>{archivo.descripcion || archivo.nombre}</b>{formatoLegible(archivo.formato) ? ` (${formatoLegible(archivo.formato)})` : ''}, anexo {archivo.orden} de este recibido.
      </Alert>
      {!Object.keys(archivo.ficha ?? {}).length && (
        <Typography variant="body2" color="text.secondary">
          Este archivo aún no tiene ficha propia. Escríbala aquí o pegue en el recibido el resultado del prompt de recepción: trae la
          ficha de cada anexo (`fichas_anexos`).
        </Typography>
      )}
      {/* El tipo documental (la forma) y la materia (de qué trata), como en la ficha del recibido (2026-11-08). */}
      <Box sx={{ display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
        <TextField select size="small" label="Tipo documental" value={valor.clase ?? ''} disabled={soloLectura}
          onChange={(e) => setValor({ ...valor, clase: e.target.value })}>
          <MenuItem value="">Sin tipo</MenuItem>
          {CLASES.map((c) => <MenuItem key={c.v} value={c.v}>{c.t}</MenuItem>)}
        </TextField>
        <TextField select size="small" label="Materia (de qué trata)" value={valor.tipo_documental ?? ''} disabled={soloLectura}
          onChange={(e) => setValor({ ...valor, tipo_documental: e.target.value })}>
          <MenuItem value="">Sin materia</MenuItem>
          {Object.entries(tipos?.materias ?? {}).map(([k, t]) => <MenuItem key={k} value={k}>{t}</MenuItem>)}
          {valor.tipo_documental && !(tipos?.materias ?? {})[valor.tipo_documental] && (
            <MenuItem value={valor.tipo_documental}><em>{tipos?.tipos[valor.tipo_documental]?.etiqueta ?? valor.tipo_documental} (anterior)</em></MenuItem>
          )}
        </TextField>
      </Box>
      {CAMPOS.map((c) => (
        <TextField key={c.k} size="small" label={c.t} value={valor[c.k] ?? ''} disabled={soloLectura} multiline={c.largo} minRows={c.largo ? 2 : undefined}
          type={c.fecha ? 'date' : 'text'} InputLabelProps={c.fecha ? { shrink: true } : undefined}
          onChange={(e) => setValor({ ...valor, [c.k]: e.target.value })} />
      ))}
      {!soloLectura && sucio && (
        <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end' }}>
          <Button color="inherit" onClick={() => setValor(archivo.ficha ?? {})} disabled={ocupado}>Descartar</Button>
          <Button variant="contained" disableElevation onClick={() => void guardar()} disabled={ocupado}>Guardar la ficha del archivo</Button>
        </Box>
      )}
    </Box>
  )
}
