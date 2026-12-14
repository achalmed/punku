/**
 * EL TABLERO DE LO RECIBIDO (2026-12-13): una columna por estado (Nueva · En atención · Respondida · Archivada) con los
 * mismos recibidos de la lista, filtros incluidos. Una tarjeta se arrastra a otra columna para cambiar su estado
 * (`PUT /api/entradas/{id}`); solo se resaltan las columnas a las que puede pasar (`tablero.ts`). Mientras se arrastra,
 * la tarjeta va un poco inclinada y la columna de destino se marca; al soltar, quien usa el tablero avisa con «Deshacer».
 *
 * Como el tablero de Tareas de Minka, se arrastra solo con puntero fino: con el dedo, arrastrar compite con el
 * desplazamiento y con la pulsación larga, así que cada tarjeta trae «⋮ Mover a…». En el celular las columnas se
 * deslizan de lado.
 */
import { useState, type DragEvent, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import IconButton from '@mui/material/IconButton'
import ListSubheader from '@mui/material/ListSubheader'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Typography from '@mui/material/Typography'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import { Desplazable, FICHA_MENOR, PALETA, entrada } from '@qillqa/tiqsi'
import { hoyIso, usePunteroFino } from './apoyo'
import { ESTADOS, estadoDe, sinGritos, type Entrada, type EstadoEntrada } from './modelo'
import { quienDe } from './orden'
import { lecturaPlazo } from './plazo'
import { BarraPlazo, colorTramo } from './Plazo'
import { COLUMNAS_TABLERO, destinosDe, motivoDeNoMover } from './tablero'

const TIPO = 'text/x-recibido'

/** La imagen que sigue al cursor: una copia de la tarjeta, un poco inclinada (el navegador la fotografía al empezar). */
function imagenInclinada(ev: DragEvent<HTMLElement>) {
  const el = ev.currentTarget
  const caja = el.getBoundingClientRect()
  const marco = document.createElement('div')
  // Fuera de la vista y con aire alrededor: la inclinación no se recorta.
  marco.style.cssText = `position:fixed;top:-2000px;left:-2000px;padding:16px;width:${caja.width + 32}px;pointer-events:none;`
  const copia = el.cloneNode(true) as HTMLElement
  copia.style.transform = 'rotate(2.5deg)'
  copia.style.boxShadow = '0 12px 28px rgba(0,0,0,.22)'
  copia.style.opacity = '1'
  marco.appendChild(copia)
  document.body.appendChild(marco)
  ev.dataTransfer.setDragImage(marco, ev.clientX - caja.left + 16, ev.clientY - caja.top + 16)
  setTimeout(() => marco.remove(), 0)
}

function Tarjeta({ e, hoy, orden, activa, arrastrable, arrastrada, destinos, alAbrir, alMover, alEmpezar, alTerminar }: {
  e: Entrada; hoy: string; orden: number; activa: boolean; arrastrable: boolean; arrastrada: boolean
  destinos: EstadoEntrada[]
  alAbrir: () => void; alMover: (d: EstadoEntrada) => void; alEmpezar: () => void; alTerminar: () => void
}) {
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const abierta = e.estado === 'nueva' || e.estado === 'en_atencion'
  const plazo = abierta && e.requiere_atencion !== false && !e.evento_pasado ? lecturaPlazo(e, hoy) : null
  const nueva = e.estado === 'nueva' && !e.evento_pasado
  return (
    // La entrada va en la caja de fuera: su animación deja fijos la opacidad y el desplazamiento, y dentro la tarjeta
    // tiene que poder atenuarse al arrastrarla y levantarse al pasar el cursor.
    <Box sx={entrada(orden)}>
    <Box
      data-recibido={e.id}
      draggable={arrastrable && destinos.length > 0}
      onDragStart={(ev) => {
        ev.dataTransfer.setData(TIPO, String(e.id))
        ev.dataTransfer.effectAllowed = 'move'
        if (!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) imagenInclinada(ev)
        alEmpezar()
      }}
      onDragEnd={alTerminar}
      sx={{
        // La tarjeta del mosaico (2026-12-13): radio 16; la que tiene la ficha abierta, con su contorno en tinta.
        ...FICHA_MENOR, position: 'relative', borderColor: activa ? 'text.primary' : 'divider', boxShadow: activa ? '0 0 0 1px currentColor' : 'none', opacity: arrastrada ? 0.35 : 1,
        cursor: arrastrable && destinos.length > 0 ? 'grab' : 'default',
        transition: 'box-shadow 180ms, border-color 180ms, transform 180ms, opacity 120ms',
        '&:hover': { boxShadow: activa ? '0 0 0 1px currentColor' : PALETA.sombra, borderColor: activa ? 'text.primary' : PALETA.bordeFuerte, transform: 'translateY(-2px)' },
        '@media (prefers-reduced-motion: reduce)': { transition: 'none', '&:hover': { transform: 'none' } },
      }}
    >
      <ButtonBase onClick={alAbrir} focusRipple
        sx={{ display: 'block', width: '100%', textAlign: 'left', borderRadius: '16px', pl: 1.75, pr: destinos.length ? 4.5 : 1.5, py: 1.25, cursor: 'inherit' }}>
        <Typography sx={{ fontSize: 13, fontWeight: nueva ? 700 : 600, lineHeight: 1.35, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden', overflowWrap: 'anywhere' }}>
          {quienDe(e)}
        </Typography>
        <Typography sx={{ mt: 0.25, fontSize: 13, lineHeight: 1.4, color: 'text.secondary', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden', overflowWrap: 'anywhere' }}>
          {e.asunto || e.documento ? sinGritos(e.asunto || e.documento) : <Box component="span" sx={{ fontStyle: 'italic' }}>Sin asunto, por completar</Box>}
        </Typography>
        {/* Una línea tenue con lo demás; solo el plazo vencido o por vencer lleva color. */}
        <Typography component="div" sx={{ mt: 0.75, fontSize: 12, lineHeight: 1.35, color: 'text.secondary', display: 'flex', gap: 0.75, flexWrap: 'wrap', alignItems: 'baseline' }}>
          {plazo
            ? <Box component="span" sx={{ color: colorTramo(plazo.tramo), fontWeight: plazo.tramo === 'vencido' || plazo.tramo === 'pronto' ? 600 : 400 }}>{plazo.texto}</Box>
            : <span>{e.evento_pasado ? 'evento pasado' : abierta ? (e.requiere_atencion === false ? 'sin acción' : 'sin plazo') : estadoDe(e.estado).t.toLowerCase()}</span>}
          {e.responsable && <><Box component="span" sx={{ opacity: 0.5 }}>·</Box><span>{e.responsable}</span></>}
          {e.falta_agendar && <><Box component="span" sx={{ opacity: 0.5 }}>·</Box><Box component="span" sx={{ color: PALETA.avisoOscuro, fontWeight: 600 }}>falta agendar</Box></>}
        </Typography>
        {plazo && <BarraPlazo lectura={plazo} sx={{ mt: 0.75 }} />}
      </ButtonBase>
      {destinos.length > 0 && (
        <>
          <IconButton size="small" aria-label="Mover a otra columna" onClick={(ev) => setAncla(ev.currentTarget)}
            sx={{ position: 'absolute', top: 4, right: 4, width: 28, height: 28, color: 'text.secondary', '@media (pointer: coarse)': { width: 40, height: 40, top: 0, right: 0 } }}>
            <MoreVertIcon sx={{ fontSize: 18 }} />
          </IconButton>
          <Menu anchorEl={ancla} open={ancla !== null} onClose={() => setAncla(null)} slotProps={{ paper: { sx: { borderRadius: 2.5, minWidth: 200 } } }}>
            <ListSubheader sx={{ lineHeight: '32px', fontSize: 12, bgcolor: 'transparent' }}>Mover a</ListSubheader>
            {destinos.map((d) => (
              <MenuItem key={d} dense onClick={() => { setAncla(null); alMover(d) }} sx={{ gap: 1 }}>
                <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: estadoDe(d).color, flexShrink: 0 }} />{estadoDe(d).t}
              </MenuItem>
            ))}
          </Menu>
        </>
      )}
    </Box>
    </Box>
  )
}

function Columna({ nombre, color, n, parcial, estado, children, ...zona }: {
  nombre: string; color: string; n: number; parcial?: boolean; estado: 'reposo' | 'destino' | 'sobre' | 'cerrada'; children: ReactNode
  onDragOver?: (e: DragEvent) => void; onDragLeave?: (e: DragEvent) => void; onDrop?: (e: DragEvent) => void
}) {
  return (
    <Box {...zona} data-columna={nombre}
      sx={{
        // La columna, una ficha menor de fondo tenue (el mosaico, 2026-12-13): las tarjetas de papel resaltan sobre ella.
        ...FICHA_MENOR, scrollSnapAlign: 'start', display: 'flex', flexDirection: 'column', minHeight: 0, height: '100%', overflow: 'hidden',
        bgcolor: estado === 'sobre' ? PALETA.velo : `color-mix(in srgb, ${PALETA.superficieTenue} 74%, transparent)`,
        borderStyle: estado === 'destino' ? 'dashed' : 'solid',
        borderColor: estado === 'sobre' || estado === 'destino' ? PALETA.bordeFuerte : 'divider',
        opacity: estado === 'cerrada' ? 0.5 : 1, transition: 'background-color 120ms, border-color 120ms, opacity 120ms',
      }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, px: 1.75, pt: 1.5, pb: 1, flexShrink: 0 }}>
        <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: color, flexShrink: 0 }} />
        <Typography sx={{ fontWeight: 600, fontSize: 14, letterSpacing: '-0.01em', flex: 1, minWidth: 0 }} noWrap>{nombre}</Typography>
        <Typography sx={{ fontSize: 12, fontWeight: 600, color: 'text.secondary', fontVariantNumeric: 'tabular-nums', px: 0.75, minWidth: 24, textAlign: 'center', borderRadius: 999, bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider', lineHeight: '20px' }} title={parcial ? 'Faltan documentos por cargar: «Cargar más», al pie' : undefined}>{n}{parcial ? '+' : ''}</Typography>
      </Box>
      <Desplazable sx={{ flex: 1, minHeight: 0 }} sxContenido={{ display: 'grid', gap: 1, px: 1, pb: 1.25, minHeight: '100%', alignContent: 'start' }}>
        {children}
      </Desplazable>
    </Box>
  )
}

export default function TableroRecibidos({ lista, activa, parcial, soloLectura, alAbrir, alMover, pie }: {
  /** Los recibidos de la lista (los ya cargados, con sus filtros). */
  lista: Entrada[]
  /** El que tiene la ficha abierta. */
  activa: number | null
  /** Quedan documentos por cargar: la cuenta de cada columna es de lo cargado y lo dice con un «+». */
  parcial?: boolean
  soloLectura: boolean
  alAbrir: (e: Entrada) => void
  alMover: (e: Entrada, destino: EstadoEntrada) => void
  /** Lo que va debajo de las columnas («Cargar más»). */
  pie?: ReactNode
}) {
  const fino = usePunteroFino()
  const arrastrable = !soloLectura && fino
  const hoy = hoyIso()
  // El que se está arrastrando y la columna sobre la que pasa.
  const [arrastrado, setArrastrado] = useState<Entrada | null>(null)
  const [sobre, setSobre] = useState<EstadoEntrada | null>(null)
  const terminar = () => { setArrastrado(null); setSobre(null) }

  return (
    <Box sx={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Box sx={{
        flex: 1, minHeight: { xs: 420, md: 0 }, display: 'grid', gridAutoFlow: 'column', gridAutoColumns: { xs: '86%', sm: 'minmax(232px, 1fr)' }, gap: 1.5,
        overflowX: 'auto', scrollSnapType: { xs: 'x mandatory', sm: 'none' }, alignItems: 'stretch',
      }}>
        {COLUMNAS_TABLERO.map((c) => {
          const suyas = lista.filter((e) => e.estado === c)
          const admite = arrastrado ? !motivoDeNoMover(arrastrado, c) : false
          const estado = !arrastrado ? 'reposo' : arrastrado.estado === c ? 'reposo' : !admite ? 'cerrada' : sobre === c ? 'sobre' : 'destino'
          return (
            <Columna key={c} nombre={ESTADOS.find((x) => x.v === c)?.t ?? c} color={estadoDe(c).color} n={suyas.length} parcial={parcial} estado={estado}
              onDragOver={(ev) => {
                if (!arrastrable || !admite) return
                ev.preventDefault()
                ev.dataTransfer.dropEffect = 'move'
                if (sobre !== c) setSobre(c)
              }}
              onDragLeave={(ev) => { if (!(ev.currentTarget as HTMLElement).contains(ev.relatedTarget as Node | null)) setSobre((s) => (s === c ? null : s)) }}
              onDrop={(ev) => {
                ev.preventDefault()
                ev.stopPropagation()   // la página entera recibe archivos soltados: esto no es un archivo
                const e = lista.find((x) => x.id === Number(ev.dataTransfer.getData(TIPO)))
                terminar()
                if (e && !motivoDeNoMover(e, c)) alMover(e, c)
              }}>
              {suyas.map((e, i) => (
                <Tarjeta key={e.id} e={e} hoy={hoy} orden={i} activa={e.id === activa} arrastrable={arrastrable} arrastrada={arrastrado?.id === e.id}
                  destinos={soloLectura ? [] : destinosDe(e)} alAbrir={() => alAbrir(e)} alMover={(d) => alMover(e, d)}
                  alEmpezar={() => setArrastrado(e)} alTerminar={terminar} />
              ))}
              {suyas.length === 0 && (
                <Typography sx={{ fontSize: 12, color: 'text.disabled', textAlign: 'center', py: 3, px: 1 }}>
                  {soloLectura ? 'Nada aquí' : c === 'archivada' ? (fino ? 'Arrastre aquí para archivar' : 'Use ⋮ para archivar') : fino ? 'Arrastre un documento aquí' : 'Use ⋮ para mover un documento aquí'}
                </Typography>
              )}
            </Columna>
          )
        })}
      </Box>
      {pie}
    </Box>
  )
}
