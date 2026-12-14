/**
 * EL CASO COMPLETO de un recibido (2026-11-14; `GET /api/entradas/{id}/hilo`, punku/api_hilo.py).
 *
 * Edison: tras una Semana de representación, una institución pidió ayuda; el despacho ofició a las entidades competentes y
 * estas respondieron. Al volver a la institución, desde el celular, costó encontrar la respuesta. Aquí, de un vistazo y en
 * una sola columna: quién lo pidió y qué, de dónde vino (el caso, la Semana), lo que hicimos (nuestros oficios) y lo que
 * respondieron, cada respuesta con lo sistematizado (su resumen, sus compromisos con plazo) y su «Compartir»; y lo ya
 * compartido. Se abre igual desde el pedido o desde cualquiera de sus respuestas.
 */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import LinearProgress from '@mui/material/LinearProgress'
import Link from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import ShareOutlinedIcon from '@mui/icons-material/ShareOutlined'
import { PALETA, api } from '@qillqa/tiqsi'
import { rutaDe } from './apoyo'
import CompartirRespuesta from './CompartirRespuesta'
import { fechaCorta, respuestasDe, textoRol, type CasoCompleto as Caso, type RespuestaDelCaso } from './casoCompleto'

const tarjeta = { p: 1.5, border: '1px solid', borderColor: 'divider', borderRadius: 2, display: 'flex', flexDirection: 'column', gap: 0.5 } as const

/** Una respuesta: de quién, lo que dice, lo que se comprometió y sus acciones. */
function Respuesta({ r, a, esEsta, alCompartir, alAbrir }: {
  r: RespuestaDelCaso; a: string; esEsta: boolean; alCompartir: () => void; alAbrir: (pestana?: string) => void
}) {
  const compromisos = r.compromisos ?? []
  return (
    <Box sx={{ ...tarjeta, borderColor: esEsta ? 'text.primary' : 'divider' }}>
      <Typography variant="body2" sx={{ fontWeight: 600 }}>{r.remitente || a || 'Respuesta'}</Typography>
      <Typography variant="caption" color="text.secondary" component="div">
        {[r.documento, r.fecha_recepcion ? `recibido el ${fechaCorta(r.fecha_recepcion)}` : ''].filter(Boolean).join(' · ')}
      </Typography>
      {(r.resumen || r.asunto) && (
        <Typography variant="body2" sx={{ display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
          {r.resumen || r.asunto}
        </Typography>
      )}
      {compromisos.map((c) => (
        <Typography key={c.id} variant="body2" color="text.secondary">
          {c.descripcion}{c.plazo ? `, plazo ${fechaCorta(c.plazo)}` : ''}{c.estado !== 'pendiente' ? ` (${c.estado})` : ''}
        </Typography>
      ))}
      {(r.compartida ?? 0) > 0 && (
        <Typography variant="caption" color="text.secondary">{r.compartida === 1 ? 'Compartida una vez' : `Compartida ${r.compartida} veces`}</Typography>
      )}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', mt: 0.5 }}>
        <Button variant="outlined" size="small" startIcon={<ShareOutlinedIcon />} onClick={alCompartir} sx={{ minHeight: 36 }}>Compartir</Button>
        {!esEsta && <Button size="small" onClick={() => alAbrir()} sx={{ minHeight: 36 }}>Ver</Button>}
        {!r.estudiada && (
          <Button size="small" onClick={() => alAbrir('analisis')} sx={{ minHeight: 36, color: PALETA.textoSecundario }}>Estudiarla</Button>
        )}
      </Box>
    </Box>
  )
}

export default function CasoCompleto({ entradaId, alAvisar }: {
  entradaId: number
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
}) {
  const navegar = useNavigate()
  const [caso, setCaso] = useState<Caso | null>(null)
  const [error, setError] = useState('')
  const [compartir, setCompartir] = useState<RespuestaDelCaso | null>(null)

  const cargar = useCallback(() => {
    api<Caso>(`/api/entradas/${entradaId}/hilo`).then((c) => { setCaso(c); setError('') })
      .catch((e: Error) => setError(e.message || 'No se pudo armar el caso.'))
  }, [entradaId])
  useEffect(() => { setCaso(null); cargar() }, [cargar])

  const abrir = (id: number, pestana?: string) => navegar(`/recibidos?ver=${id}${pestana ? `&pestana=${pestana}` : ''}`)

  if (error) return <Alert severity="error">{error}</Alert>
  if (!caso) return <LinearProgress />
  const { pedido, beneficiario: b } = caso
  const respuestas = respuestasDe(caso.oficios)
  const titulo = (r: RespuestaDelCaso) => [r.documento, r.remitente].filter(Boolean).join(', ') || r.asunto

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, maxWidth: 720 }}>
      {/* Lo pidió */}
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
        <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.6 }}>Lo pidió</Typography>
        {!pedido && (
          <Typography variant="body2" color="text.secondary">
            Nuestro oficio no está ligado al recibido que lo motivó: al compartir, elija a quién. Para ligarlo, abra el pedido
            y vincule el oficio en «Relaciones».
          </Typography>
        )}
        {pedido && (
          <>
            <Typography variant="body1" sx={{ fontWeight: 600 }}>{b.nombre || pedido.remitente || 'Sin remitente'}</Typography>
            {(b.cargo || b.institucion) && <Typography variant="body2" color="text.secondary">{[b.cargo, b.institucion].filter(Boolean).join(' · ')}</Typography>}
            <Typography variant="body2">{pedido.asunto}</Typography>
            <Typography variant="caption" color="text.secondary" component="div">
              {[pedido.documento, pedido.fecha_recepcion ? `recibido el ${fechaCorta(pedido.fecha_recepcion)}` : ''].filter(Boolean).join(' · ')}
              {!pedido.es_este && <> · <Link component="button" variant="caption" onClick={() => abrir(pedido.id)}>Ver el pedido</Link></>}
            </Typography>
          </>
        )}
        {(caso.casos.length > 0 || caso.semanas.length > 0) && (
          <Typography variant="caption" color="text.secondary" component="div">
            {caso.casos.map((c, i) => (
              <span key={c.id}>{i > 0 && ' · '}<Link component="button" variant="caption" data-ruta={`/recibidos?vista=casos&caso=${c.id}`} onClick={() => navegar(`/recibidos?vista=casos&caso=${c.id}`)}>{c.titulo}</Link></span>
            ))}
            {caso.semanas.map((s, i) => {
              const ruta = rutaDe(`sr:${s}`)
              return (
                <span key={`sr-${s}`}>{(i > 0 || caso.casos.length > 0) && ' · '}
                  {ruta ? <Link component="button" variant="caption" onClick={() => navegar(ruta)}>Semana de representación</Link> : 'Semana de representación'}
                </span>
              )
            })}
          </Typography>
        )}
      </Box>

      {/* Lo que hicimos y lo que respondieron */}
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
        <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.6 }}>
          Lo que hicimos{caso.cuentas.respuestas ? ` y ${caso.cuentas.respuestas === 1 ? 'una respuesta' : `${caso.cuentas.respuestas} respuestas`}` : ''}
        </Typography>
        {caso.oficios.length === 0 && (
          <Typography variant="body2" color="text.secondary">
            Ningún oficio nuestro todavía. Se vinculan en «Relaciones» o al citar este recibido en la Referencia.
          </Typography>
        )}
        {caso.oficios.map((o) => {
          const ruta = rutaDe(`doc:${o.id}`)
          const destinos = [...o.destinatarios, ...o.copias.filter((c) => c.respuestas.length)]
          return (
            <Box key={o.id} sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
              <Box>
                {ruta
                  ? <Link component="button" variant="body2" onClick={() => navegar(ruta)} sx={{ fontWeight: 600, textAlign: 'left' }}>{o.numero}</Link>
                  : <Typography variant="body2" sx={{ fontWeight: 600 }}>{o.numero}</Typography>}
                <Typography variant="caption" color="text.secondary" component="div">
                  {[textoRol(o.rol), (o.estado ?? '').toLowerCase(), o.faltan ? `falta${o.faltan === 1 ? '' : 'n'} ${o.faltan}` : ''].filter(Boolean).join(' · ')}
                </Typography>
              </Box>
              {destinos.map((d) => (
                <Box key={d.linea} sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, pl: 1.25, borderLeft: '2px solid', borderColor: 'divider' }}>
                  <Typography variant="caption" color="text.secondary">{d.nombre}</Typography>
                  {d.respuestas.length === 0 && <Typography variant="body2" color="text.secondary">Aún no responde.</Typography>}
                  {d.respuestas.map((r) => (
                    <Respuesta key={r.id} r={r} a={d.nombre} esEsta={r.id === caso.entrada_id} alCompartir={() => setCompartir(r)}
                      alAbrir={(p) => abrir(r.id, p)} />
                  ))}
                </Box>
              ))}
              {o.sin_asignar.map((r) => (
                <Respuesta key={r.id} r={r} a="" esEsta={r.id === caso.entrada_id} alCompartir={() => setCompartir(r)} alAbrir={(p) => abrir(r.id, p)} />
              ))}
            </Box>
          )
        })}
      </Box>

      {/* Lo ya compartido */}
      {caso.compartidos.length > 0 && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
          <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.6 }}>Compartido</Typography>
          {caso.compartidos.map((c) => (
            <Typography key={c.id} variant="body2" color="text.secondary">
              {[c.destinatario || c.contacto, c.via_texto, c.por, c.en ? fechaCorta(c.en.slice(0, 10)) : ''].filter(Boolean).join(' · ')}
            </Typography>
          ))}
        </Box>
      )}

      {compartir && (
        <CompartirRespuesta abierto entradaId={compartir.id} titulo={titulo(compartir)} pedidoId={pedido && !(pedido.es_este && respuestas.length === 0) ? pedido.id : null}
          beneficiario={b} alCerrar={() => setCompartir(null)} alCompartido={cargar} alAvisar={alAvisar} />
      )}
    </Box>
  )
}
