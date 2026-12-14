/**
 * A QUÉ DOCUMENTO PROPIO RESPONDE ESTE RECIBIDO, QUIÉN RESPONDIÓ Y QUIÉN FALTA (2026-10-28; `POST/DELETE
 * /api/entradas/{id}/responde-a`, `GET /api/entradas/control/{doc}`, `PUT /api/entradas/{id}/destinatario`).
 *
 * Edison: «que cada respuesta que llega por Mesa de Partes quede vinculada sola a nuestro documento enviado, con un
 * mapa de quién respondió y quién falta». La vinculación segura la hace el sistema al registrar; la dudosa se propone
 * aquí (`PropuestaRespondeA`) y la confirma o la descarta una persona. Una vez vinculado, el recibido aparece en la
 * pestaña «Respuesta» del documento enviado, como si se hubiera subido desde Gestión documental. El mapa es el de
 * siempre (`MapaLocal`, centrado en el documento enviado: ahí se ve quién respondió y con qué).
 */
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import Alert from '@mui/material/Alert'
import Autocomplete from '@mui/material/Autocomplete'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { MapaLocal, PALETA, api } from '@qillqa/tiqsi'
import { buscarDocumentos, hayDocumentos, rutaDe } from './apoyo'
import { RESPUESTA_TIPOS, fechaCorta, pedidoDe, type ControlRespuestas, type FichaCompleta } from './modelo'

type Avisar = (tipo: 'success' | 'error' | 'info', texto: string) => void

/** La vinculación dudosa, arriba de la ficha: confirmar o descartar con un toque. */
export function PropuestaRespondeA({ ficha, soloLectura, alCambiar, alAvisar }: {
  ficha: FichaCompleta
  soloLectura?: boolean
  alCambiar: () => void
  alAvisar: Avisar
}) {
  const [ocupado, setOcupado] = useState(false)
  const doc = ficha.responde_a_propuesto_doc
  if (!doc || ficha.responde_a) return null
  const decidir = async (vincular: boolean) => {
    setOcupado(true)
    try {
      await api(`/api/entradas/${ficha.id}/responde-a`, vincular
        ? { method: 'POST', body: JSON.stringify({ documento_id: doc.id }) }
        : { method: 'DELETE' })
      alAvisar('success', vincular ? `Vinculado como respuesta a ${doc.numero}.` : 'Propuesta descartada.')
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo guardar.')
    } finally {
      setOcupado(false)
    }
  }
  return (
    <Alert severity="info" sx={{ mb: 1.5, alignItems: 'center' }}
      action={!soloLectura && (
        <Box sx={{ display: 'flex', gap: 0.5 }}>
          <Button size="small" color="inherit" disabled={ocupado} onClick={() => void decidir(false)}>No es</Button>
          <Button size="small" variant="contained" disabled={ocupado} onClick={() => void decidir(true)}>Vincular</Button>
        </Box>
      )}>
      ¿Responde a nuestro {doc.numero}? <Box component="span" sx={{ color: 'text.secondary' }}>({ficha.responde_a_motivo || 'por confirmar'})</Box>
    </Alert>
  )
}

/** Quién respondió y quién falta de un documento propio; si viene `entradaId`, esa respuesta se puede asignar a mano. */
export function ControlDeRespuestas({ docId, entradaId, destinatarioFijado, soloLectura, alAvisar }: {
  docId: number
  entradaId?: number
  destinatarioFijado?: string
  soloLectura?: boolean
  alAvisar?: Avisar
}) {
  const navegar = useNavigate()
  const [c, setC] = useState<ControlRespuestas | null>(null)
  const cargar = () => api<ControlRespuestas>(`/api/entradas/control/${docId}`).then(setC).catch(() => setC(null))
  useEffect(() => { void cargar() }, [docId])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!c) return null
  const copias = c.copias ?? []
  const lineas = [...c.destinatarios, ...copias]
  const varios = lineas.length > 1
  const asignar = async (linea: string) => {
    try {
      await api(`/api/entradas/${entradaId}/destinatario`, { method: 'PUT', body: JSON.stringify({ linea }) })
      await cargar()
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo guardar.')
    }
  }
  const actual = entradaId ? lineas.find((d) => d.respuestas.some((r) => r.id === entradaId))?.linea ?? '' : ''
  // Cada respuesta en una línea corta (2026-11-08): la fecha y cómo atiende el pedido; el asunto, al pasar el ratón.
  const respuesta = (r: { id: number; asunto: string; fecha_recepcion: string; pedido?: string }) => (
    <Typography key={r.id} variant="caption" component="div" noWrap title={r.asunto}
      sx={{ cursor: 'pointer', color: r.id === entradaId ? 'text.primary' : 'text.secondary', fontWeight: r.id === entradaId ? 600 : 400 }}
      data-ruta={`/recibidos?ver=${r.id}`} onClick={() => navegar(`/recibidos?ver=${r.id}`)}>
      {fechaCorta(r.fecha_recepcion)}{r.pedido ? ` · ${pedidoDe(r.pedido)}` : ''}{r.id === entradaId ? ' · este documento' : ''}
    </Typography>
  )
  return (
    <Box>
      <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>
        {c.destinatarios.length
          ? `Respondieron ${c.respondieron} de ${c.destinatarios.length}${c.faltan ? ` · faltan ${c.faltan}` : ''}`
          : `${c.respondieron ? 'Respondido' : 'Sin respuesta'} (el documento no tiene destinatarios en sus campos)`}
      </Typography>
      {c.destinatarios.map((d) => (
        <Box key={d.linea} sx={{ display: 'flex', gap: 1, py: 0.6, borderTop: '1px solid', borderColor: 'divider', alignItems: 'baseline' }}>
          <Box sx={{ width: 8, height: 8, borderRadius: '50%', flexShrink: 0, bgcolor: d.respuestas.length ? PALETA.exito : PALETA.apagado }} />
          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography variant="body2" noWrap title={d.linea}>{d.nombre || d.linea}</Typography>
            {d.respuestas.length ? d.respuestas.map(respuesta) : <Typography variant="caption" color="text.secondary">Falta</Typography>}
          </Box>
        </Box>
      ))}
      {/* Las copias (c.c.) también pueden responder (2026-11-08); de ellas no se espera respuesta. */}
      {copias.length > 0 && (
        <Typography variant="caption" color="text.secondary" component="div" sx={{ pt: 0.75, pb: 0.25, borderTop: '1px solid', borderColor: 'divider' }}>
          Con copia (c.c.)
        </Typography>
      )}
      {copias.map((d) => (
        <Box key={`cc-${d.linea}`} sx={{ display: 'flex', gap: 1, py: 0.6, borderTop: '1px solid', borderColor: 'divider', alignItems: 'baseline' }}>
          <Box sx={{ width: 8, height: 8, borderRadius: '50%', flexShrink: 0, bgcolor: d.respuestas.length ? PALETA.exito : 'transparent', border: '1px solid', borderColor: d.respuestas.length ? PALETA.exito : PALETA.apagado }} />
          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography variant="body2" noWrap title={d.linea}>{d.nombre || d.linea}</Typography>
            {d.respuestas.length ? d.respuestas.map(respuesta) : <Typography variant="caption" color="text.secondary">Sin respuesta</Typography>}
          </Box>
        </Box>
      ))}
      {c.sin_asignar.length > 0 && (
        <Box sx={{ pt: 0.6, borderTop: '1px solid', borderColor: 'divider' }}>
          <Typography variant="caption" sx={{ color: PALETA.avisoOscuro, fontWeight: 600 }}>Sin destinatario reconocido</Typography>
          {c.sin_asignar.map(respuesta)}
        </Box>
      )}
      {entradaId && varios && !soloLectura && (
        <TextField size="small" select fullWidth sx={{ mt: 1 }} label="Esta respuesta es de"
          value={destinatarioFijado && lineas.some((d) => d.linea === destinatarioFijado) ? destinatarioFijado : actual}
          onChange={(e) => void asignar(e.target.value)}>
          <MenuItem value=""><em>Que lo reconozca el sistema</em></MenuItem>
          {c.destinatarios.map((d) => <MenuItem key={d.linea} value={d.linea}>{d.nombre || d.linea}</MenuItem>)}
          {copias.map((d) => <MenuItem key={`cc-${d.linea}`} value={d.linea}>{d.nombre || d.linea} (con copia)</MenuItem>)}
        </TextField>
      )}
    </Box>
  )
}

interface DocVinculo { id: number; numero_completo: string; asunto: string }

/** La sección de la pestaña «Respuestas y relaciones»: a qué documento propio responde este recibido. */
export default function RespondeA({ ficha, soloLectura, alCambiar, alAvisar }: {
  ficha: FichaCompleta
  soloLectura?: boolean
  alCambiar: () => void
  alAvisar: Avisar
}) {
  const navegar = useNavigate()
  const [opciones, setOpciones] = useState<DocVinculo[]>([])
  const doc = ficha.responde_a
  const cambiar = async (metodo: 'POST' | 'DELETE', documento_id?: number) => {
    try {
      await api(`/api/entradas/${ficha.id}/responde-a`, metodo === 'POST'
        ? { method: 'POST', body: JSON.stringify({ documento_id }) } : { method: 'DELETE' })
      alAvisar('success', metodo === 'POST' ? 'Vinculado: ya aparece en la pestaña «Respuesta» del documento.' : 'Vínculo quitado.')
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo guardar.')
    }
  }
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>Responde a nuestro documento</Typography>
      {doc ? (
        <>
          {/* Breve (2026-11-08, Edison: «mucha información… precisa y corta»): el número, y en una línea cómo atiende el
              pedido (si es respuesta a uno) y el estado del documento; el asunto lo dice el documento al abrirlo. */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, p: 1, border: '1px solid', borderColor: 'divider', borderRadius: 1.5 }}>
            <Box sx={{ minWidth: 0, flex: 1, cursor: 'pointer' }} onClick={() => { const r = rutaDe(`doc:${doc.id}`); if (r) navegar(r) }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>{doc.numero}</Typography>
              <Typography variant="caption" color="text.secondary" component="div" noWrap title={doc.asunto}>
                {[(ficha.ficha_extra?.respuesta_tipo ? RESPUESTA_TIPOS.find((r) => r.v === ficha.ficha_extra?.respuesta_tipo)?.t : '') || (ficha.pedido && pedidoDe(ficha.pedido)),
                  doc.estado.toLowerCase()].filter(Boolean).join(' · ')}
              </Typography>
              {/* La respuesta por delegación (2026-11-14, REC-2026-00204: lo dirigimos al rector y firma la decana). */}
              {ficha.delegacion && <Typography variant="caption" color="text.secondary" component="div">{ficha.delegacion}.</Typography>}
            </Box>
            {!soloLectura && <Button size="small" color="inherit" onClick={() => void cambiar('DELETE')}>Quitar</Button>}
          </Box>
          <ControlDeRespuestas docId={doc.id} entradaId={ficha.id} destinatarioFijado={ficha.responde_a_destinatario}
            soloLectura={soloLectura} alAvisar={alAvisar} />
          <MapaLocal foco={`doc:${doc.id}`} alto={220} titulo={`Quién respondió a ${doc.numero}`} />
          <Button size="small" sx={{ alignSelf: 'flex-start' }} onClick={() => navegar(`/mapa?foco=${encodeURIComponent(`doc:${doc.id}`)}`)}>
            Ver en el mapa
          </Button>
        </>
      ) : (
        <>
          <PropuestaRespondeA ficha={ficha} soloLectura={soloLectura} alCambiar={alCambiar} alAvisar={alAvisar} />
          {!ficha.responde_a_propuesto_doc && (
            <Typography variant="body2" color="text.secondary">No responde a un documento nuestro, o aún no se reconoció.</Typography>
          )}
          {!soloLectura && hayDocumentos() && (
            <Autocomplete
              options={opciones}
              getOptionLabel={(o) => `${o.numero_completo}: ${o.asunto}`}
              filterOptions={(x) => x}
              onInputChange={(_, v) => { if (v.trim().length >= 2) buscarDocumentos<DocVinculo>(v).then(setOpciones).catch(() => setOpciones([])) }}
              onChange={(_, o) => o && void cambiar('POST', o.id)}
              renderInput={(p) => <TextField {...p} size="small" label="Responde a un documento nuestro" placeholder="Número o asunto" />}
              noOptionsText="Escriba el número o parte del asunto"
            />
          )}
        </>
      )}
    </Box>
  )
}
