/**
 * Tarjeta del INICIO: lo recibido que espera y lo más urgente. Sin nada abierto no se muestra.
 *
 * Compacta desde el 2026-11-09 (Edison: ocupaba tanto que la cuadrícula de módulos quedaba oculta): las cifras en una
 * línea de texto tenue junto al título (sin cajas), tres recibidos de una línea con su plazo y «Ver todo» a la lista.
 *
 * Desde el 2026-11-14 vive en la columna lateral del Inicio (≈ 360 px), con la gramática común de esa columna (la
 * definen PanelHoy de Minka y FechasProximas de Qillqa): tarjeta con encabezado de 44 px, ícono de 20, título de 14 en
 * 600 y la cifra a la derecha (el encabezado entero lleva a la lista: ya no hay «Ver todo»); las cifras, una línea
 * tenue; cada recibido, su asunto en una línea con «…» y debajo, tenue, el plazo y el remitente (el plazo ya no se
 * monta sobre el asunto).
 */
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import ButtonBase from '@mui/material/ButtonBase'
import MoveToInboxOutlinedIcon from '@mui/icons-material/MoveToInboxOutlined'
import ChevronRightIcon from '@mui/icons-material/ChevronRight'
import { PALETA, api } from '@qillqa/tiqsi'
import { desdeNuevas, hoyIso } from './apoyo'
import { type ResumenEntradas } from './modelo'
import { textoLimite } from './plazo'

/** Cuántos recibidos urgentes se listan; el resto, en «Ver todo». */
const FILAS = 3

export default function ResumenRecibidos() {
  const navegar = useNavigate()
  const [r, setR] = useState<ResumenEntradas | null>(null)
  const [nuevas, setNuevas] = useState<number | null>(null)
  useEffect(() => {
    api<ResumenEntradas>('/api/entradas/resumen').then(setR).catch(() => {})
    // Las nuevas, como en la Mesa de Partes: sin tomar y llegadas en los últimos días (la misma consulta de su lista).
    api<{ total: number }>(`/api/entradas?estado=nueva&desde=${desdeNuevas()}&limite=1`).then((x) => setNuevas(x.total)).catch(() => {})
  }, [])
  if (!r || r.nuevas + r.en_atencion === 0) return null
  const hoy = hoyIso()
  // «Nuevas» y «a mi cargo» siempre; lo que vence, solo si hay (un cero no avisa nada). Lo demorado (pasó un plazo que puso la
  // regla y nadie fijó) se dice sin color: no es un vencimiento (2026-11-25).
  const cifras = [
    { t: nuevas === 1 ? 'nueva' : 'nuevas', n: nuevas ?? 0, ruta: `/recibidos?estado=nueva&desde=${desdeNuevas()}`, oculta: nuevas === null },
    { t: 'por vencer', n: r.por_vencer, ruta: '/recibidos?por_vencer=1', color: PALETA.avisoOscuro, oculta: !r.por_vencer },
    { t: r.vencidas === 1 ? 'vencida' : 'vencidas', n: r.vencidas, ruta: '/recibidos?vencidas=1', color: PALETA.error, oculta: !r.vencidas },
    { t: r.demoradas === 1 ? 'demorada' : 'demoradas', n: r.demoradas ?? 0, ruta: '/recibidos?demoradas=1', oculta: !r.demoradas },
    { t: 'a mi cargo', n: r.mias, ruta: '/recibidos?responsable=yo' },
  ].filter((c) => !c.oculta)
  // 24 px con ratón (WCAG 2.5.8); 36 px con el dedo (2026-11-13, un día solo con el celular: los toques no respondían).
  const alto = { minHeight: 24, '@media (pointer: coarse)': { minHeight: 36 } }
  const enlace = { fontSize: 'inherit', fontFamily: 'inherit', color: 'inherit', borderRadius: 1, ...alto, '&:hover': { color: 'text.primary', textDecoration: 'underline' } }
  const total = r.nuevas + r.en_atencion
  const unaLinea = { minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } as const
  return (
    <Box component="section" aria-label="Mesa de Partes: por atender"
      sx={{ border: '1px solid', borderColor: PALETA.borde, borderRadius: '10px', bgcolor: 'background.paper', overflow: 'hidden', pb: 0.5 }}>
      <Box component="h3" sx={{ m: 0 }}>
        <ButtonBase onClick={() => navegar('/recibidos')}
          sx={{ display: 'flex', width: '100%', justifyContent: 'flex-start', alignItems: 'center', gap: 1, px: 2, minHeight: 44, '&:hover': { bgcolor: 'action.hover' } }}>
          <MoveToInboxOutlinedIcon sx={{ fontSize: 20, color: 'text.secondary' }} />
          <Typography component="span" sx={{ ...unaLinea, flex: 1, fontSize: 14, fontWeight: 600, textAlign: 'left' }}>Mesa de Partes: por atender</Typography>
          <Typography component="span" sx={{ fontSize: 12, color: 'text.secondary', fontVariantNumeric: 'tabular-nums', minWidth: 20, textAlign: 'right' }}>{total}</Typography>
          <ChevronRightIcon sx={{ color: 'text.disabled', fontSize: 20 }} />
        </ButtonBase>
      </Box>
      {/* Las cifras, una línea tenue bajo el título; lo que vence, con su color. */}
      <Typography component="div" sx={{ display: 'flex', flexWrap: 'wrap', columnGap: 0.75, px: 2, pb: 0.5, fontSize: 12, color: 'text.secondary' }}>
        {cifras.map((c, i) => (
          <Box key={c.t} component="span" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75 }}>
            {i > 0 && <span aria-hidden>·</span>}
            <ButtonBase onClick={() => navegar(c.ruta)} sx={{ ...enlace, ...(c.color ? { color: c.color, fontWeight: 600 } : {}) }}>
              {c.n} {c.t}
            </ButtonBase>
          </Box>
        ))}
      </Typography>
      {r.urgentes.slice(0, FILAS).map((e) => {
        const plazo = textoLimite(e, hoy)
        const asunto = e.asunto || e.documento || 'Documento recibido'
        return (
          <ButtonBase key={e.id} data-ruta={`/recibidos?ver=${e.id}`} onClick={() => navegar(`/recibidos?ver=${e.id}`)} title={[asunto, e.remitente].filter(Boolean).join(' · ')}
            sx={{ display: 'block', width: '100%', textAlign: 'left', px: 2, py: 0.75, minHeight: 44, '&:hover': { bgcolor: 'action.hover' } }}>
            <Typography component="span" sx={{ minWidth: 0, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflowWrap: 'anywhere', fontSize: 14, lineHeight: 1.4 }}>{asunto}</Typography>
            {/* El plazo en una columna de ancho fijo y el remitente en la suya (Edison 2026-11-14, «alinear esos datos»):
                con el «·» a continuación, el nombre empezaba donde acababa cada plazo. 112 px caben «venció hace 99 días». */}
            <Typography component="span" sx={{ display: 'grid', gridTemplateColumns: '112px minmax(0, 1fr)', columnGap: 1, fontSize: 12, lineHeight: 1.4, color: 'text.secondary' }}>
              <Box component="span" sx={{ ...unaLinea, fontVariantNumeric: 'tabular-nums', color: e.vencida ? PALETA.error : e.por_vencer ? PALETA.avisoOscuro : 'inherit' }}>{plazo}</Box>
              <Box component="span" sx={{ minWidth: 0, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflowWrap: 'anywhere' }}>{e.remitente}</Box>
            </Typography>
          </ButtonBase>
        )
      })}
    </Box>
  )
}
