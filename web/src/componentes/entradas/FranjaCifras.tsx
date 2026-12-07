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
 */
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import InsightsOutlinedIcon from '@mui/icons-material/InsightsOutlined'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { PALETA, api } from '@qillqa/tiqsi'
import { rutaDe } from './apoyo'
import { Cifra, Segmentado } from './estilo'
import { claseDe, fechaCorta, type DocBreve, type EstadisticasRecibidos } from './modelo'


type Avisar = (tipo: 'success' | 'error' | 'info', texto: string) => void
type Periodo = 'dia' | 'semana' | 'mes' | 'todo'
const PERIODOS: { v: Periodo; t: string }[] = [{ v: 'dia', t: 'Hoy' }, { v: 'semana', t: '7 días' }, { v: 'mes', t: '30 días' }, { v: 'todo', t: 'Todo' }]
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic']
/** «2026-10» → «oct 2026». */
const mesCorto = (am: string) => `${MESES[Number(am.slice(5, 7)) - 1] ?? ''} ${am.slice(0, 4)}`
const esAdmin = () => localStorage.getItem('qillqa_rol') === 'administrador'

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
}

export default function FranjaCifras({ filtros, version, poner, alCambiar, alAvisar }: {
  filtros: FiltrosCifras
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
  const base = { desde: '', hasta: '', estado: '', atencion: '', sin_agendar: '', vencidas: '', demoradas: '', responde: '', propuesta: '' }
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
  const alternar = (clave: keyof typeof activa, cambios: Record<string, string>) =>
    poner(activa[clave] ? base : { ...base, ...cambios, ...(clave === 'confirmar' ? {} : { desde: c?.desde ?? '' }) })
  const cifra = (clave: string, valor: number, etiqueta: string, on: boolean, al: () => void, color?: string) => (
    <Cifra key={clave} valor={valor} etiqueta={etiqueta} activa={on} alPulsar={al} color={color} titulo={on ? 'Quitar este filtro' : 'Ver solo estos'} />
  )
  /** El rótulo de un grupo de cifras: tenue y pequeño, pegado a las suyas; una raya tenue lo separa del anterior. */
  const rotulo = (texto: string, primero = false) => (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, flexShrink: 0, pl: primero ? 0 : 0.75 }}>
      {!primero && <Box sx={{ width: '1px', height: 28, bgcolor: 'divider', mr: 0.25 }} />}
      <Typography sx={{ fontSize: 10.5, fontWeight: 700, letterSpacing: '.06em', textTransform: 'uppercase', color: 'text.secondary', whiteSpace: 'nowrap' }}>
        {texto}
      </Typography>
    </Box>
  )
  // El periodo como control segmentado y cada cifra como un contador que se toca para filtrar (2026-11-08, rediseño: sin
  // pastillas). Se desliza de lado en el celular; «Más» queda fijo a la derecha.
  return (
    <Box sx={{ borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', pl: { xs: 1.5, sm: 2 }, pr: { xs: 0.5, sm: 1 }, py: 0.75, display: 'flex', alignItems: 'center', gap: 1 }}>
      <Box sx={{ flex: 1, minWidth: 0, display: 'flex', gap: 0.5, alignItems: 'center', overflowX: 'auto', scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' } }}>
        <Segmentado valor={periodo} opciones={PERIODOS} alElegir={elegirPeriodo} etiqueta="Periodo de las cifras" />
        <Box sx={{ width: '1px', height: 28, bgcolor: 'divider', flexShrink: 0, mx: 0.75 }} />
        {!c ? <Typography variant="caption" color="text.secondary">…</Typography> : (
          <>
            {cifra('r', c.recibidos, c.recibidos === 1 ? 'recibido' : 'recibidos', activa.recibidos, () => alternar('recibidos', {}))}
            {/* LO NUESTRO: lo que el despacho tiene pendiente con lo que llegó. */}
            {rotulo('Nos toca')}
            {cifra('a', c.por_atender, 'por atender', activa.atender, () => alternar('atender', { estado: 'abiertas' }))}
            {c.vencidos > 0 && cifra('v', c.vencidos, c.vencidos === 1 ? 'vencido' : 'vencidos', activa.vencidos, () => alternar('vencidos', { vencidas: '1', estado: '' }), PALETA.error)}
            {/* Lo demorado (2026-11-25): pasó un plazo que puso la regla; sin color, porque nadie fijó esa fecha. */}
            {(c.demorados ?? 0) > 0 && cifra('d', c.demorados ?? 0, c.demorados === 1 ? 'demorado' : 'demorados', activa.demorados, () => alternar('demorados', { demoradas: '1', estado: '' }))}
            {/* Pide fecha en la Agenda y no la tiene (2026-12-07): no depende del periodo, es lo abierto de siempre. */}
            {(c.por_agendar ?? 0) > 0 && cifra('g', c.por_agendar ?? 0, 'por agendar', activa.agendar,
              () => alternar('agendar', { estado: 'abiertas', atencion: 'agendar', sin_agendar: '1' }), PALETA.avisoOscuro)}
            {(c.para_conocimiento ?? 0) > 0 && cifra('c', c.para_conocimiento ?? 0, 'para conocimiento', activa.conocimiento,
              () => alternar('conocimiento', { estado: 'abiertas', atencion: 'conocimiento' }))}
            {c.por_confirmar > 0 && cifra('p', c.por_confirmar, 'por confirmar', activa.confirmar, () => alternar('confirmar', { propuesta: '1' }), PALETA.avisoOscuro)}
            {c.atendidos > 0 && cifra('t', c.atendidos, 'atendidos', activa.atendidos, () => alternar('atendidos', { estado: 'atendidas' }))}
            {/* DE OTROS: lo que esperamos de quien nos escribe o de quien nos debe respuesta. */}
            {rotulo('De otros')}
            {cifra('s', c.respuestas, c.respuestas === 1 ? 'respuesta' : 'respuestas', activa.respuestas, () => alternar('respuestas', { responde: '1' }))}
            {/* «Faltan» no depende del periodo: los destinatarios de TODOS los documentos enviados con plazo que no respondieron. */}
            {c.faltan > 0 && (
              <Cifra key="f" valor={c.faltan} etiqueta={c.faltan === 1 ? 'respuesta falta' : 'respuestas faltan'} alPulsar={() => setMas(true)}
                color={PALETA.avisoOscuro} titulo="De todos los documentos enviados con plazo, en cualquier periodo" />
            )}
          </>
        )}
      </Box>
      <Tooltip title="Cómo van los recibidos: por día, por tipo y por entidad">
        <IconButton size="small" onClick={() => setMas(true)} aria-label="Ver más cifras" sx={{ flexShrink: 0 }}><InsightsOutlinedIcon fontSize="small" /></IconButton>
      </Tooltip>
      <DialogoCifras abierto={mas} c={c} alCerrar={() => setMas(false)} alCambiar={alCambiar} alAvisar={alAvisar} />
    </Box>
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
