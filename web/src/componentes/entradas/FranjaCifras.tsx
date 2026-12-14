/**
 * LAS CIFRAS DE LA MESA DE PARTES (2026-10-28; `GET /api/entradas/estadisticas`).
 *
 * La secretaria, por Edison: «un panel pequeño para ver cómo van los recibidos… breve, que no le quite espacio a la
 * lista; en el celular, que no estorbe». Una sola fila de pastillas sobre la lista (se desliza de lado en el celular):
 * el periodo (hoy, 7 o 30 días, o todo el historial desde el 2026-11-09), lo recibido, por atender (lo abierto que requiere
 * atención: una respuesta que no pide nada al despacho no cuenta, punku/atencion.py), vencidos, las respuestas a documentos nuestros, las que
 * faltan y las vinculaciones por confirmar. Cada pastilla filtra la lista; «Más» abre el detalle por día, por tipo, por
 * entidad y los documentos con respuestas que faltan, y la pasada que vincula lo ya registrado (simula primero).
 *
 * 2026-12-07 (Edison: «aquí en este cuadro deben ser dos grupos creo: primero nuestras acciones o de nosotros, segundo
 * las acciones de otros, para que sea más ordenado»): las cifras van en DOS grupos con su rótulo —«Nos toca», lo que el
 * despacho tiene pendiente, y «De otros», lo que esperamos de ellos—, con lo recibido delante como el universo del que
 * salen. Tres cifras nuevas de lo nuestro («agregar una sección que diga por agendar, para ver las que faltan agendar;
 * y otro también para conocimiento, otro atendidos»): por agendar, para conocimiento y atendidos.
 *
 * 2026-12-13: delante de todo, «Ahora»: nuevas, en atención, vencidas y a mi cargo, que no dependen del periodo. Cada una
 * se cuenta con la MISMA consulta que pinta la lista (`GET /api/entradas`, su `total`), así la cifra y las filas cuadran;
 * tocarla deja solo ese filtro (quita los del panel) y tocarla otra vez lo quita. Las cifras llegan contando.
 *
 * 2026-12-13, el mosaico (Edison: el lenguaje del Inicio nuevo en cada módulo, «de acuerdo a la realidad de cada módulo»):
 * lo de ahora va en teselas, con «por atender» en tinta (la cifra que manda en la bandeja, que también filtra); el
 * periodo y sus cifras, en una ficha al lado. Ninguna cifra ni filtro se fue.
 */
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Tooltip from '@mui/material/Tooltip'
import InsightsOutlinedIcon from '@mui/icons-material/InsightsOutlined'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { BotonRedondo, Cuenta, FICHA_MENOR, PALETA, Tesela, api, entrada } from '@qillqa/tiqsi'
import { DIAS_NUEVA, desdeNuevas, rutaDe } from './apoyo'
import { Segmentado } from './estilo'
import { claseDe, fechaCorta, type DocBreve, type EstadisticasRecibidos } from './modelo'


type Avisar = (tipo: 'success' | 'error' | 'info', texto: string) => void
type Periodo = 'dia' | 'semana' | 'mes' | 'todo'
const PERIODOS: { v: Periodo; t: string }[] = [{ v: 'dia', t: 'Hoy' }, { v: 'semana', t: '7 días' }, { v: 'mes', t: '30 días' }, { v: 'todo', t: 'Todo' }]
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic']
/** «2026-10» → «oct 2026». */
const mesCorto = (am: string) => `${MESES[Number(am.slice(5, 7)) - 1] ?? ''} ${am.slice(0, 4)}`
const esAdmin = () => localStorage.getItem('qillqa_rol') === 'administrador'

/** Lo de AHORA (2026-12-13): cuántos hay en cada situación, sin periodo. Cada clave es un filtro de la lista. */
export interface CifrasAhora { por_atender: number; nuevas: number; en_atencion: number; vencidas: number; mias: number }
/** La consulta de cada cifra de ahora: la misma que la lista manda al tocarla (los cambios de `FILTRO_AHORA`). */
export const FILTRO_AHORA: Record<keyof CifrasAhora, Record<string, string>> = {
  por_atender: { estado: 'abiertas' },
  // NUEVA no es el estado a secas (2026-12-13, Edison: «¿cuándo un recibido deja de ser nueva? Está considerando muchos
  // nuevos»): nadie la tomó Y llegó en los últimos días. Lo viejo sin tomar sigue en «por atender», no aquí.
  get nuevas() { return { estado: 'nueva', desde: desdeNuevas() } },
  en_atencion: { estado: 'en_atencion' },
  vencidas: { vencidas: '1' }, mias: { estado: 'abiertas', responsable: 'yo' },
}
/** Lo que una cifra quita antes de poner lo suyo: los filtros de enlace, los del panel (`f`) y el responsable. */
export const SIN_FILTROS: Record<string, string> = { desde: '', hasta: '', estado: '', atencion: '', sin_agendar: '', vencidas: '', demoradas: '', responde: '', propuesta: '', responsable: '', f: '' }
/** Lo abierto, requiera o no atención, dicho con el panel de filtros (2026-12-13): «por agendar» y «para conocimiento» se
 *  cuentan así en el servidor (`estadisticas`), y `estado=abiertas` deja fuera lo que no pide nada al despacho: con él la
 *  lista quedaba con menos filas que la cifra (30 para conocimiento, 12 en la lista). */
const F_ABIERTOS = JSON.stringify({ estado_etiqueta: { valores: ['Nueva', 'En atención'] } })
/** Las cifras de ahora, contadas con la consulta de la lista; se piden otra vez cuando cambia `version`. */
export function useCifrasAhora(version: number): CifrasAhora | null {
  const [c, setC] = useState<CifrasAhora | null>(null)
  useEffect(() => {
    let vivo = true
    const claves = Object.keys(FILTRO_AHORA) as (keyof CifrasAhora)[]
    // Cada cifra por su cuenta: si una consulta falla, las demás se pintan igual y esa se queda con lo que tenía.
    Promise.allSettled(claves.map((k) => {
      const p = new URLSearchParams({ ...FILTRO_AHORA[k], limite: '1' })
      if (p.get('vencidas')) p.set('vencidas', 'true')
      // Con `signal`, el anfitrión no responde con la copia guardada en el equipo: una cifra se lee siempre del servidor.
      return api<{ total: number }>(`/api/entradas?${p}`, { signal: new AbortController().signal }).then((r) => r.total)
    })).then((r) => {
      if (!vivo) return
      setC((antes) => {
        const n = { ...(antes ?? { por_atender: 0, nuevas: 0, en_atencion: 0, vencidas: 0, mias: 0 }) }
        r.forEach((x, i) => { if (x.status === 'fulfilled') n[claves[i]] = x.value })
        return antes || r.some((x) => x.status === 'fulfilled') ? n : null
      })
    })
    return () => { vivo = false }
  }, [version])
  return c
}

/** Lo que la franja lee de la consulta de la página y cómo la cambia. */
export interface FiltrosCifras {
  desde: string
  /** El otro extremo del rango de recepción (2026-12-07): con él, «recibidos» no se da por activa. */
  hasta?: string
  estado: string
  atencion?: string
  sinAgendar?: boolean
  vencidas: boolean
  demoradas?: boolean
  responde: boolean
  propuesta: boolean
  responsable?: string
}

export default function FranjaCifras({ filtros, ahora, version, poner, alCambiar, alAvisar }: {
  filtros: FiltrosCifras
  /** Las cifras de ahora (`useCifrasAhora`); null mientras llegan. */
  ahora?: CifrasAhora | null
  /** Cambia cuando la lista se recarga: las cifras se piden otra vez. */
  version: number
  poner: (cambios: Record<string, string>) => void
  alCambiar: () => void
  alAvisar: Avisar
}) {
  const [periodo, setPeriodo] = useState<Periodo>(() => {
    try { return (localStorage.getItem('punku_periodo_cifras') as Periodo) || 'semana' } catch { return 'semana' }
  })
  const [c, setC] = useState<EstadisticasRecibidos | null>(null)
  const [mas, setMas] = useState(false)
  useEffect(() => {
    api<EstadisticasRecibidos>(`/api/entradas/estadisticas?periodo=${periodo}`).then(setC).catch(() => setC(null))
  }, [periodo, version])
  const elegirPeriodo = (p: Periodo) => {
    setPeriodo(p)
    try { localStorage.setItem('punku_periodo_cifras', p) } catch { /* sin almacenamiento */ }
    if (filtros.desde) poner({ desde: '' })
  }
  // Cada pastilla es un filtro de la lista: tocarla otra vez lo quita.
  // Una cifra deja SOLO su filtro: quita también los del panel (`f`) y el responsable, o no cuadraría con las filas.
  const base = SIN_FILTROS
  const sinMas = !filtros.estado && !filtros.atencion && !filtros.sinAgendar && !filtros.vencidas && !filtros.demoradas && !filtros.responde
  const activa = {
    recibidos: Boolean(filtros.desde) && !filtros.hasta && sinMas,
    atender: Boolean(filtros.desde) && filtros.estado === 'abiertas' && !filtros.atencion,
    agendar: Boolean(filtros.sinAgendar) && filtros.atencion === 'agendar',
    conocimiento: filtros.atencion === 'conocimiento' && !filtros.sinAgendar,
    atendidos: Boolean(filtros.desde) && filtros.estado === 'atendidas',
    vencidos: Boolean(filtros.desde) && filtros.vencidas,
    demorados: Boolean(filtros.desde) && Boolean(filtros.demoradas),
    respuestas: Boolean(filtros.desde) && filtros.responde,
    confirmar: filtros.propuesta,
  }
  // Las de ahora: sin periodo (`desde` vacío) y sin nada más puesto.
  const soloAhora = !filtros.desde && !filtros.hasta && !filtros.atencion && !filtros.sinAgendar && !filtros.demoradas && !filtros.responde && !filtros.propuesta
  const activaAhora: Record<keyof CifrasAhora, boolean> = {
    por_atender: soloAhora && filtros.estado === 'abiertas' && !filtros.responsable && !filtros.vencidas,
    nuevas: filtros.estado === 'nueva' && filtros.desde === desdeNuevas() && !filtros.hasta && !filtros.atencion && !filtros.sinAgendar && !filtros.demoradas
      && !filtros.responde && !filtros.propuesta && !filtros.responsable && !filtros.vencidas,
    en_atencion: soloAhora && filtros.estado === 'en_atencion' && !filtros.responsable && !filtros.vencidas,
    vencidas: soloAhora && filtros.vencidas && !filtros.estado && !filtros.responsable,
    mias: soloAhora && filtros.estado === 'abiertas' && filtros.responsable === 'yo' && !filtros.vencidas,
  }
  const alternarAhora = (clave: keyof CifrasAhora) => poner(activaAhora[clave] ? base : { ...base, ...FILTRO_AHORA[clave] })
  /** Una tesela de ahora: filtra la lista con la misma consulta con que se contó; otra vez, quita el filtro. */
  const teselaAhora = (clave: keyof CifrasAhora, etiqueta: string, orden: number, extra: { tinta?: boolean; alerta?: boolean; que?: string } = {}) => (
    // Mientras llegan, la tesela ya ocupa su sitio (con «…»): la franja no salta al cargarse.
    <Tesela key={clave} etiqueta={etiqueta} n={ahora?.[clave]} valor="…" tinta={extra.tinta} alerta={extra.alerta && (ahora?.[clave] ?? 0) > 0} activa={activaAhora[clave]} orden={orden}
      alPulsar={ahora ? () => alternarAhora(clave) : undefined} titulo={activaAhora[clave] ? 'Quitar este filtro' : extra.que ?? 'Ver solo estos'}
      sx={{ flex: { xs: '0 0 auto', sm: '1 1 0', lg: '0 0 auto' }, minWidth: extra.tinta ? { xs: 116, sm: 128, lg: 136 } : { xs: 92, sm: 104, lg: 94 }, minHeight: { xs: 68, md: 72 }, gap: 0.5, py: { xs: 1, md: 1.25 } }} />
  )
  const alternar = (clave: keyof typeof activa, cambios: Record<string, string>) =>
    poner(activa[clave] ? base : { ...base, ...cambios, ...(clave === 'confirmar' ? {} : { desde: c?.desde ?? '' }) })
  const cifra = (clave: string, valor: number, etiqueta: string, on: boolean, al: () => void, color?: string) => (
    <CifraFina key={clave} n={valor} etiqueta={etiqueta} activa={on} alPulsar={al} color={color} titulo={on ? 'Quitar este filtro' : 'Ver solo estos'} />
  )
  /** El rótulo de un grupo de cifras: tenue y pequeño, pegado a las suyas; una raya tenue lo separa del anterior. */
  const rotulo = (texto: string) => (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexShrink: 0, pl: 0.5 }}>
      <Box sx={{ width: '1px', height: 28, bgcolor: 'divider' }} />
      <Typography sx={{ fontSize: 11, fontWeight: 600, letterSpacing: '.06em', textTransform: 'uppercase', color: 'text.secondary', whiteSpace: 'nowrap' }}>
        {texto}
      </Typography>
    </Box>
  )
  // El mosaico (2026-12-13): lo de AHORA en teselas, con «por atender» en tinta (la cifra que manda en la bandeja) y las
  // demás claras; al lado (debajo, donde no cabe), la ficha del PERIODO con su selector y sus cifras en línea, que se
  // desliza de lado si no entra; «Más» queda fijo a su derecha. Todas filtran igual que antes.
  return (
    <Box sx={{ display: 'flex', flexDirection: { xs: 'column', lg: 'row' }, alignItems: 'stretch', gap: { xs: 1, md: 1.5 }, minWidth: 0, flexShrink: 0 }}>
      {ahora !== undefined && (
        <Box role="group" aria-label="Ahora"
          sx={{ display: 'flex', gap: 1, flexShrink: 0, minWidth: 0, overflowX: { xs: 'auto', sm: 'visible' }, scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' },
            // El anillo del filtro puesto y la sombra al levantarse no se recortan al deslizar.
            p: { xs: '4px', sm: 0 }, m: { xs: '-4px', sm: 0 } }}>
          {teselaAhora('por_atender', 'Por atender', 1, { tinta: true, que: 'Lo abierto que espera atención, de cualquier fecha' })}
          {teselaAhora('nuevas', ahora?.nuevas === 1 ? 'Nueva' : 'Nuevas', 2, { que: `Llegaron en los últimos ${DIAS_NUEVA} días y nadie las ha tomado` })}
          {teselaAhora('en_atencion', 'En atención', 3)}
          {teselaAhora('vencidas', ahora?.vencidas === 1 ? 'Vencida' : 'Vencidas', 4, { alerta: true })}
          {teselaAhora('mias', 'A mi cargo', 5)}
        </Box>
      )}
      <Box role="group" aria-label="Cifras del periodo"
        sx={{ ...FICHA_MENOR, flex: 1, display: 'flex', alignItems: 'center', gap: 0.5, pl: { xs: 1, sm: 1.5 }, pr: 0.75, py: 0.75, ...entrada(6) }}>
        {/* Si no caben, se deslizan de lado: el borde derecho se desvanece para decirlo y la rueda del ratón las mueve. */}
        <Box onWheel={(e) => { const el = e.currentTarget; if (el.scrollWidth > el.clientWidth && Math.abs(e.deltaY) > Math.abs(e.deltaX)) el.scrollLeft += e.deltaY }}
          sx={{ flex: 1, minWidth: 0, display: 'flex', gap: 0.5, alignItems: 'center', overflowX: 'auto', scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' }, pr: 2,
            maskImage: 'linear-gradient(to right, #000 calc(100% - 20px), transparent)' }}>
          <Segmentado valor={periodo} opciones={PERIODOS} alElegir={elegirPeriodo} etiqueta="Periodo de las cifras" />
          {!c ? <Typography variant="caption" color="text.secondary" sx={{ px: 1 }}>…</Typography> : (
            <>
              {cifra('r', c.recibidos, c.recibidos === 1 ? 'recibido' : 'recibidos', activa.recibidos, () => alternar('recibidos', {}))}
              {/* LO NUESTRO: lo que el despacho tiene pendiente con lo que llegó. */}
              {rotulo('Nos toca')}
              {cifra('a', c.por_atender, 'por atender', activa.atender, () => alternar('atender', { estado: 'abiertas' }))}
              {c.vencidos > 0 && cifra('v', c.vencidos, c.vencidos === 1 ? 'vencido' : 'vencidos', activa.vencidos, () => alternar('vencidos', { vencidas: '1', estado: '' }), 'error.main')}
              {/* Lo demorado (2026-11-25): pasó un plazo que puso la regla; sin color, porque nadie fijó esa fecha. */}
              {(c.demorados ?? 0) > 0 && cifra('d', c.demorados ?? 0, c.demorados === 1 ? 'demorado' : 'demorados', activa.demorados, () => alternar('demorados', { demoradas: '1', estado: '' }))}
              {/* Pide fecha en la Agenda y no la tiene (2026-12-07): no depende del periodo, es lo abierto de siempre. */}
              {(c.por_agendar ?? 0) > 0 && cifra('g', c.por_agendar ?? 0, 'por agendar', activa.agendar,
                () => alternar('agendar', { f: F_ABIERTOS, atencion: 'agendar', sin_agendar: '1' }), PALETA.avisoOscuro)}
              {(c.para_conocimiento ?? 0) > 0 && cifra('c', c.para_conocimiento ?? 0, 'para conocimiento', activa.conocimiento,
                () => alternar('conocimiento', { f: F_ABIERTOS, atencion: 'conocimiento' }))}
              {c.por_confirmar > 0 && cifra('p', c.por_confirmar, 'por confirmar', activa.confirmar, () => alternar('confirmar', { propuesta: '1' }), PALETA.avisoOscuro)}
              {c.atendidos > 0 && cifra('t', c.atendidos, 'atendidos', activa.atendidos, () => alternar('atendidos', { estado: 'atendidas' }))}
              {/* DE OTROS: lo que esperamos de quien nos escribe o de quien nos debe respuesta. */}
              {rotulo('De otros')}
              {cifra('s', c.respuestas, c.respuestas === 1 ? 'respuesta' : 'respuestas', activa.respuestas, () => alternar('respuestas', { responde: '1' }))}
              {/* «Faltan» no depende del periodo: los destinatarios de TODOS los documentos enviados con plazo que no respondieron. */}
              {c.faltan > 0 && (
                <CifraFina key="f" n={c.faltan} etiqueta={c.faltan === 1 ? 'respuesta falta' : 'respuestas faltan'} alPulsar={() => setMas(true)}
                  color={PALETA.avisoOscuro} titulo="De todos los documentos enviados con plazo, en cualquier periodo" />
              )}
            </>
          )}
        </Box>
        <BotonRedondo titulo="Cómo van los recibidos: por día, por tipo y por entidad" alPulsar={() => setMas(true)} tamano={36} sx={{ color: 'text.secondary' }}>
          <InsightsOutlinedIcon />
        </BotonRedondo>
      </Box>
      <DialogoCifras abierto={mas} c={c} alCerrar={() => setMas(false)} alCambiar={alCambiar} alAvisar={alAvisar} />
    </Box>
  )
}

/** Una cifra del periodo: el número arriba y su rótulo abajo, en línea con las demás; se toca para filtrar y, con el
 *  filtro puesto, lleva su contorno en tinta. El color solo cuando dice algo (vencido, por confirmar). */
function CifraFina({ n, etiqueta, activa, alPulsar, color, titulo }: { n: number; etiqueta: string; activa?: boolean; alPulsar: () => void; color?: string; titulo: string }) {
  return (
    // En un Tooltip y no en `title` (2026-11-13, celular): `title` no sale nunca al tocar.
    <Tooltip title={titulo} describeChild enterTouchDelay={0} leaveTouchDelay={4000} disableInteractive>
      <ButtonBase onClick={alPulsar} focusRipple aria-pressed={Boolean(activa)}
        sx={{ flexShrink: 0, flexDirection: 'column', alignItems: 'flex-start', textAlign: 'left', px: 1, py: 0.5, minHeight: 44, minWidth: 52, borderRadius: '12px', color: 'inherit',
          border: '1px solid', borderColor: activa ? 'text.primary' : 'transparent', bgcolor: activa ? 'action.hover' : 'transparent', '&:hover': { bgcolor: 'action.hover' } }}>
        <Box component="span" sx={{ fontSize: 17, fontWeight: 600, lineHeight: 1.2, letterSpacing: '-0.02em', fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap', color: n > 0 && color ? color : 'inherit' }}><Cuenta n={n} /></Box>
        <Box component="span" sx={{ fontSize: 12, lineHeight: 1.25, color: 'text.secondary', maxWidth: 78, fontWeight: activa ? 600 : 400 }}>{etiqueta}</Box>
      </ButtonBase>
    </Tooltip>
  )
}

interface Cambio { id: number; asunto: string; remitente: string; fecha_recepcion: string; documento: DocBreve; segura: boolean; motivo: string }
interface Pasada { aplicado: boolean; revisados: number; cambios: Cambio[]; seguras: number; dudosas: number }

function DialogoCifras({ abierto, c, alCerrar, alCambiar, alAvisar }: {
  abierto: boolean
  c: EstadisticasRecibidos | null
  alCerrar: () => void
  alCambiar: () => void
  alAvisar: Avisar
}) {
  const navegar = useNavigate()
  const celular = useMediaQuery('(max-width:600px)')
  const [sim, setSim] = useState<Pasada | null>(null)
  const [simulando, setSimulando] = useState(false)
  const [ultima, setUltima] = useState<{ en: string; cambios: number } | null>(null)
  useEffect(() => {
    if (!abierto) return
    setSim(null)
    api<{ en?: string; cambios?: number }>('/api/entradas/respuestas/ultima-pasada')
      .then((u) => setUltima(u.en ? { en: u.en, cambios: u.cambios ?? 0 } : null)).catch(() => setUltima(null))
  }, [abierto])
  const pasada = async (aplicar: boolean) => {
    setSimulando(true)
    try {
      const r = await api<Pasada>('/api/entradas/respuestas/vincular', { method: 'POST', body: JSON.stringify({ aplicar }) })
      if (aplicar) {
        alAvisar('success', `${r.seguras} vinculado(s) y ${r.dudosas} por confirmar.`)
        alCambiar()
        alCerrar()
      } else setSim(r)
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo.')
    } finally {
      setSimulando(false)
    }
  }
  const deshacer = async () => {
    try {
      const r = await api<{ restaurados: number }>('/api/entradas/respuestas/deshacer', { method: 'POST', body: '{}' })
      alAvisar('success', `Vinculación deshecha: ${r.restaurados} recibido(s) como estaban.`)
      alCambiar()
      alCerrar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo deshacer.')
    }
  }
  const maxDia = Math.max(1, ...(c?.por_dia ?? []).map((d) => d.total))
  const lista = (titulo: string, filas: { t: string; n: number }[]) => filas.length > 0 && (
    <Box sx={{ mb: 1.5 }}>
      <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>{titulo}</Typography>
      {filas.map((f) => (
        <Box key={f.t} sx={{ display: 'flex', gap: 1, py: 0.3 }}>
          <Typography variant="body2" sx={{ flex: 1, minWidth: 0 }} noWrap>{f.t}</Typography>
          <Typography variant="body2" sx={{ fontVariantNumeric: 'tabular-nums' }}>{f.n}</Typography>
        </Box>
      ))}
    </Box>
  )
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm" fullScreen={celular}>
      <DialogTitle>Cómo van los recibidos</DialogTitle>
      <DialogContent dividers>
        {!c ? <LinearProgress /> : (
          <>
            {c.por_dia.length > 1 && (
              <Box sx={{ mb: 1.5 }}>
                <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>{c.unidad === 'mes' ? 'Por mes' : 'Por día'}</Typography>
                <Box sx={{ display: 'flex', alignItems: 'flex-end', gap: '2px', height: 56 }}>
                  {c.por_dia.map((d) => (
                    <Box key={d.fecha} title={`${c.unidad === 'mes' ? mesCorto(d.fecha) : fechaCorta(d.fecha)}: ${d.total}`}
                      sx={{ flex: 1, minWidth: 2, height: `${Math.max(2, (d.total / maxDia) * 100)}%`, bgcolor: d.total ? 'text.primary' : 'divider', borderRadius: '2px 2px 0 0', opacity: d.total ? 0.75 : 1 }} />
                  ))}
                </Box>
              </Box>
            )}
            {lista('Por tipo', c.por_clase.map((x) => ({ t: claseDe(x.clase), n: x.total })))}
            {lista('Por entidad', c.por_entidad.map((x) => ({ t: x.nombre, n: x.total })))}
            {c.documentos_con_faltas.length > 0 && (
              <Box sx={{ mb: 1.5 }}>
                <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>Respuestas que faltan</Typography>
                {c.documentos_con_faltas.map((d) => (
                  <Box key={d.id} sx={{ py: 0.6, borderTop: '1px solid', borderColor: 'divider', cursor: 'pointer' }}
                    onClick={() => { const r = rutaDe(`doc:${d.id}`); if (r) { alCerrar(); navegar(r) } }}>
                    <Box sx={{ display: 'flex', gap: 1 }}>
                      <Typography variant="body2" sx={{ fontWeight: 600, flex: 1, minWidth: 0 }} noWrap>{d.numero}</Typography>
                      <Typography variant="caption" sx={{ color: d.situacion === 'vencido' ? PALETA.error : 'text.secondary' }}>
                        {d.n} falta{d.n === 1 ? '' : 'n'}{d.vence ? ` · vence ${fechaCorta(d.vence)}` : ''}
                      </Typography>
                    </Box>
                    <Typography variant="caption" color="text.secondary" component="div" noWrap>
                      {d.faltan.length ? d.faltan.join(', ') : d.asunto}
                    </Typography>
                  </Box>
                ))}
              </Box>
            )}
            <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6 }}>Vincular lo ya registrado</Typography>
            {!sim ? (
              <Typography variant="body2" color="text.secondary">
                Busca en las referencias de los recibidos los documentos nuestros que responden: lo seguro se vincula y lo dudoso
                queda por confirmar en cada ficha. Primero muestra qué haría.
              </Typography>
            ) : (
              <>
                <Typography variant="body2" sx={{ mb: 0.5 }}>
                  {sim.cambios.length ? `De ${sim.revisados} sin vincular: ${sim.seguras} se vincularían y ${sim.dudosas} quedarían por confirmar.` : `Revisados ${sim.revisados}: nada que vincular.`}
                </Typography>
                {sim.cambios.map((x) => (
                  <Box key={x.id} sx={{ py: 0.5, borderTop: '1px solid', borderColor: 'divider' }}>
                    <Typography variant="body2" noWrap>{x.remitente || 'Sin remitente'} · {fechaCorta(x.fecha_recepcion)}</Typography>
                    <Typography variant="caption" component="div" noWrap sx={{ color: x.segura ? 'text.primary' : PALETA.avisoOscuro }}>
                      {x.segura ? 'Responde a' : '¿Responde a?'} {x.documento.numero} · {x.motivo}
                    </Typography>
                  </Box>
                ))}
              </>
            )}
          </>
        )}
      </DialogContent>
      <DialogActions sx={{ flexWrap: 'wrap', gap: 0.5 }}>
        {ultima && esAdmin() && <Button color="inherit" onClick={() => void deshacer()} sx={{ mr: 'auto' }}>Deshacer la última ({ultima.cambios})</Button>}
        {!sim
          ? <Button variant="outlined" disabled={simulando} onClick={() => void pasada(false)}>Ver qué vincularía</Button>
          : <Button variant="contained" disabled={simulando || !sim.cambios.length || !esAdmin()} onClick={() => void pasada(true)}>
              {esAdmin() ? 'Aplicar' : 'Aplica un administrador'}
            </Button>}
      </DialogActions>
    </Dialog>
  )
}
