/**
 * GENERAR OFICIO de un proyecto de inversión (2026-11-08; `GET /api/entradas/casos/{id}/modelos-oficio`, `POST …/oficio`).
 *
 * Edison: «para cada CUI se debe poder generar un oficio… que al generar se me muestre una lista de opciones para producir un
 * oficio completo». Dos pasos: la LISTA de modelos (primero los que sugiere la situación del CUI, con su motivo; luego los
 * demás), y el oficio ya armado con la ficha para revisarlo. «Crear el borrador» lo deja en Gestión documental, vinculado al
 * caso, por el camino de siempre: nada se numera aquí. Lo usan la ficha del caso y las tablas de Consolidados (Qillqa).
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import { ListaCatalogo, api } from '@qillqa/tiqsi'
import { rutaDe } from '../entradas/apoyo'
import { ElegirDestino, type Destino } from './piezasOficio'

export interface ModeloOficio {
  clave: string; nombre: string; descripcion: string; sugerido: boolean; motivo: string
  asunto: string; referencia: string; destinatario: string; cargo: string; entidad: string; con_copia: string; parrafos: string[]
  destino?: string; destinos?: Destino[]
}
interface Borrador extends Omit<ModeloOficio, 'parrafos'> { parrafos: string }

const mayuscula = (t: string) => (t ? t[0].toUpperCase() + t.slice(1) : t)

/** Lo que se ve en la lista: los sugeridos con su motivo; los demás con su descripción (puro). */
export function itemsDeModelos(modelos: ModeloOficio[]) {
  return modelos.map((m) => ({
    clave: m.clave, titulo: m.nombre, grupo: m.sugerido ? 'Sugeridos por la situación del CUI' : 'Otros modelos',
    descripcion: m.sugerido && m.motivo ? `${mayuscula(m.motivo)}. ${m.descripcion}` : m.descripcion,
  }))
}

export default function OficioCui({ casoId, abierto, alCerrar, alCrear, alAvisar }: {
  casoId: number | null
  abierto: boolean
  alCerrar: () => void
  /** El borrador quedó creado: su id en Gestión documental y la ruta del editor (null si el anfitrión no la da). */
  alCrear: (documentoId: number, ruta: string | null) => void
  alAvisar: (texto: string, error?: boolean) => void
}) {
  const tema = useTheme()
  const celular = useMediaQuery(tema.breakpoints.down('sm'))
  const [datos, setDatos] = useState<{ caso: { id: number; clave: string; titulo: string }; modelos: ModeloOficio[] } | null>(null)
  const [error, setError] = useState('')
  const [borrador, setBorrador] = useState<Borrador | null>(null)
  const [ocupado, setOcupado] = useState(false)

  useEffect(() => {
    if (!abierto || !casoId) return
    setDatos(null); setBorrador(null); setError('')
    api<{ caso: { id: number; clave: string; titulo: string }; modelos: ModeloOficio[] }>(`/api/entradas/casos/${casoId}/modelos-oficio`)
      .then(setDatos).catch((e) => setError(e instanceof Error ? e.message : 'No se pudieron leer los modelos.'))
  }, [abierto, casoId])

  const elegir = (clave: string) => {
    const m = datos?.modelos.find((x) => x.clave === clave)
    if (m) setBorrador({ ...m, parrafos: m.parrafos.join('\n\n') })
  }
  const crear = async () => {
    if (!borrador || !casoId) return
    setOcupado(true)
    try {
      const r = await api<{ id: number }>(`/api/entradas/casos/${casoId}/oficio`, { method: 'POST', body: JSON.stringify({
        asunto: borrador.asunto, destinatario: borrador.destinatario, cargo: borrador.cargo, entidad: borrador.entidad,
        referencia: borrador.referencia, con_copia: borrador.con_copia, modelo: borrador.clave,
        parrafos: borrador.parrafos.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean) }) })
      alAvisar('Borrador creado y vinculado al caso. Revíselo antes de generarlo.')
      alCrear(r.id, rutaDe(`doc:${r.id}`))
    } catch (e) {
      alAvisar(e instanceof Error ? e.message : 'No se pudo crear el borrador.', true)
    } finally {
      setOcupado(false)
    }
  }
  const campo = (clave: keyof Borrador, etiqueta: string, extra: Record<string, unknown> = {}) => borrador && (
    <TextField size="small" label={etiqueta} value={String(borrador[clave] ?? '')} fullWidth
      onChange={(e) => setBorrador({ ...borrador, [clave]: e.target.value })} {...extra} />
  )

  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm" fullScreen={celular}>
      <DialogTitle sx={{ pb: 0.5 }}>
        {borrador ? borrador.nombre : 'Generar oficio'}
        {datos && <Typography variant="body2" color="text.secondary" noWrap>CUI {datos.caso.clave} · {datos.caso.titulo}</Typography>}
      </DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, pt: '8px !important' }}>
        {!datos && !error && <LinearProgress />}
        {error && <Alert severity="error">{error}</Alert>}
        {datos && !borrador && (
          <>
            <Typography variant="body2" color="text.secondary">Elija el modelo: el oficio sale armado con los datos de la ficha y lo revisa antes de crearlo.</Typography>
            <ListaCatalogo items={itemsDeModelos(datos.modelos)} alElegir={(i) => elegir(i.clave)} buscar={false} />
          </>
        )}
        {borrador && (
          <>
            <Typography variant="body2" color="text.secondary">Se crea en Gestión documental como borrador, vinculado al caso: nada se numera aquí. El destinatario se elige del Directorio en el editor.</Typography>
            {campo('asunto', 'Asunto', { multiline: true })}
            <ElegirDestino destinos={borrador.destinos ?? []} entidad={borrador.entidad} alElegir={(entidad, cargo) => setBorrador({ ...borrador, entidad, cargo })} />
            {campo('entidad', 'Entidad')}
            <Box sx={{ display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
              {campo('destinatario', 'Destinatario')}
              {campo('cargo', 'Cargo')}
            </Box>
            {campo('referencia', 'Referencia')}
            {(borrador.con_copia || borrador.clave === 'reactivacion') && campo('con_copia', 'Con copia a')}
            {campo('parrafos', 'Cuerpo (un párrafo por línea en blanco)', { multiline: true, minRows: celular ? 10 : 8 })}
          </>
        )}
      </DialogContent>
      <DialogActions>
        {borrador ? <Button onClick={() => setBorrador(null)}>Otros modelos</Button> : <Button onClick={alCerrar}>Cancelar</Button>}
        {borrador && (
          <Button variant="contained" disableElevation disabled={ocupado || borrador.asunto.trim().length < 3} onClick={() => void crear()}>
            Crear el borrador
          </Button>
        )}
      </DialogActions>
    </Dialog>
  )
}
