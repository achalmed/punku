/**
 * EL LABORATORIO DE UNA INVERSIÓN (2026-11-11; etapa 1 del plan que aprobó Edison: «no una ficha estática, sino un
 * laboratorio que permita comprender qué está ocurriendo realmente con cada inversión… gráficos, indicadores, líneas de
 * tiempo… mostrarse progresivamente, sin saturar la pantalla»). `GET /api/entradas/casos/{id}/laboratorio`
 * (punku/laboratorio_cui.py, punku/mef_detalle.py). Celular primero:
 *  - arriba, los INDICADORES en tarjetas (los montos abreviados, los porcentajes con su barra), cada uno con su fuente;
 *  - las ALERTAS: un punto de color por nivel y su motivo (las de Qillqa dicen el dato y el umbral);
 *  - las PESTAÑAS: la ejecución (PIM frente a devengado por año, el devengado por mes y las fuentes de financiamiento),
 *    los contratos del SEACE, las obras de INFOBRAS, la línea de tiempo, la brecha y los grupos a los que pertenece, que
 *    llevan al Generador de consolidados con ese filtro puesto (servicio del anfitrión `consolidados.ruta`);
 *  - al pie, de dónde salen los datos y cuándo se consultaron.
 * Nada se consulta aquí: es lo que guardó el último «Actualizar del MEF».
 */
import { useEffect, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import LinearProgress from '@mui/material/LinearProgress'
import Link from '@mui/material/Link'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import Typography from '@mui/material/Typography'
import OpenInNewIcon from '@mui/icons-material/OpenInNew'
import { PALETA, api, servicio } from '@qillqa/tiqsi'

interface Indicador { clave: string; etiqueta: string; valor: number; formato: 'monto' | 'porcentaje'; detalle: string; fuente: string }
interface AlertaLab { nivel: 'alta' | 'media' | 'informativa'; texto: string; motivo: string; fuente: string }
interface Hito { fecha: string; que: string; tipo: string; detalle: string; enlace: string }
interface Grupo { campo: string; etiqueta: string; valor: string; cuantos: number }
interface Anual { anio: number; pia: number; pim: number; certificado: number; comprometido: number; devengado: number; girado: number }
interface Contrato { objeto: string; nomenclatura: string; descripcion: string; procedimiento: string; contratista: string; ruc: string; contrato: string
  fecha_convocatoria: string; fecha_buena_pro: string; fecha_contrato: string; monto_referencial: number | null; monto_contratado: number | null; estado: string; enlace: string }
interface Obra { codigo_infobras: string; nombre: string; entidad: string; modalidad: string; naturaleza: string; fecha_inicio: string; monto: number | null; supervision: number | null; lugar: string; enlace: string }
export interface Laboratorio {
  id: number; cui: string; titulo: string; consultado: string; enlace: string; con_detalle: boolean
  /** La consulta del MEF de este CUI como referencia APA 7 (2026-11-16); falta si la API es anterior. */
  fuente?: string
  indicadores: Indicador[]; alertas: AlertaLab[]; linea: Hito[]; grupos: Grupo[]; sin_respuesta: string[]
  detalle: { anual: Anual[]; mensual: { anio: number; mes: number; devengado: number }[]; fuentes: { anio: number | null; fuente: string; unidad_ejecutora: string; pim: number; devengado: number }[]
    contratos: Contrato[]; obras: Obra[]; control: { tipo: string; numero: string; asunto: string; fecha: string; enlace: string }[]
    brechas: { indicador: string; unidad: string; contribucion: number | null; etapa: string; estado: string }[]; paralizaciones: Record<string, unknown>[] }
}

const SOLES = new Intl.NumberFormat('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const MESES = ['ene.', 'feb.', 'mar.', 'abr.', 'may.', 'jun.', 'jul.', 'ago.', 'set.', 'oct.', 'nov.', 'dic.']
/** «S/ 69.2 M», «S/ 386 mil»: un monto que se lee de un vistazo (el exacto, al pasar el ratón). */
export function montoCorto(n: number): string {
  const a = Math.abs(n)
  if (a >= 1e6) return `S/ ${(n / 1e6).toLocaleString('es-PE', { maximumFractionDigits: 1 })} M`
  if (a >= 1e3) return `S/ ${(n / 1e3).toLocaleString('es-PE', { maximumFractionDigits: 0 })} mil`
  return `S/ ${n.toLocaleString('es-PE', { maximumFractionDigits: 0 })}`
}
const fechaCorta = (iso: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso); return m ? `${m[3]}/${m[2]}/${m[1]}` : iso }
const COLOR_NIVEL: Record<string, string> = { alta: PALETA.error, media: PALETA.avisoOscuro, informativa: PALETA.acento }
// Roles de la paleta en vez de hex a mano (2026-11-13): en oscuro tres puntos no llegaban a 3:1 (WCAG 1.4.11).
const COLOR_HITO: Record<string, string> = { mef: PALETA.acento, contrato: PALETA.firmado, obra: PALETA.exito, seguimiento: PALETA.aviso, documento: PALETA.apagado }
// En el Generador, la fuente «casos» lleva los datos de la ficha como `datos_<campo>` (punku/consolidados.py).
const CAMPO_EN_CONSOLIDADO = (c: string) => (c === 'provincia' || c === 'distrito' ? c : `datos_${c}`)

type Pestana = 'ejecucion' | 'contratos' | 'obras' | 'linea' | 'brecha' | 'grupos'

export default function LaboratorioCui({ id }: { id: number }) {
  const navegar = useNavigate()
  const [lab, setLab] = useState<Laboratorio | null>(null)
  const [error, setError] = useState('')
  const [pestana, setPestana] = useState<Pestana>('ejecucion')
  useEffect(() => {
    setLab(null); setError('')
    api<Laboratorio>(`/api/entradas/casos/${id}/laboratorio`).then(setLab).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo abrir el laboratorio.'))
  }, [id])
  if (error) return <Alert severity="warning">{error}</Alert>
  if (!lab) return <LinearProgress />
  const d = lab.detalle
  const rutaConsolidado = servicio<(c: object, nombre?: string) => string>('consolidados.ruta')
  const abrirGrupo = (g: Grupo) => {
    if (!rutaConsolidado) return
    const campo = CAMPO_EN_CONSOLIDADO(g.campo)
    navegar(rutaConsolidado({
      fuente: 'casos', filtros: [{ campo: 'tipo', op: 'igual', valor: 'proyecto_inversion' }],
      columnas: ['clave', 'titulo', 'datos_estado_inversion', 'datos_fase_ciclo', 'distrito', 'provincia', 'datos_costo_actualizado', 'datos_pim_anio', 'datos_devengado_anio', 'datos_avance_financiero_pct', 'datos_avance_fisico_pct'],
      facetas: { [campo]: { valores: [g.valor] } },
    }, `Proyectos de inversión: ${g.etiqueta.toLowerCase()} (${g.valor})`))
  }
  const pestanas: [Pestana, string, number | null][] = [
    ['ejecucion', 'Ejecución', null], ['contratos', 'Contratos', d.contratos.length], ['obras', 'Obras', d.obras.length],
    ['linea', 'Línea de tiempo', lab.linea.length], ['brecha', 'Brecha', d.brechas.length], ['grupos', 'Grupos', lab.grupos.length],
  ]

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {!lab.con_detalle && (
        <Alert severity="info" sx={{ py: 0.25 }}>Para ver la ejecución, los contratos y las obras, actualice este proyecto del MEF («Consultar en el MEF»).</Alert>
      )}
      {/* Los indicadores clave: una tarjeta por número; los porcentajes con su barra. */}
      {lab.indicadores.length > 0 && (
        <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', sm: 'repeat(3, minmax(0, 1fr))', lg: 'repeat(4, minmax(0, 1fr))' } }}>
          {lab.indicadores.map((i) => (
            <Box key={i.clave} title={`${i.formato === 'monto' ? `S/ ${SOLES.format(i.valor)}` : `${i.valor} %`} · Fuente: ${i.fuente}`}
              sx={{ p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', minWidth: 0 }}>
              <Typography variant="caption" color="text.secondary" noWrap component="div">{i.etiqueta}</Typography>
              <Typography sx={{ fontSize: 20, fontWeight: 700, lineHeight: 1.25, fontVariantNumeric: 'tabular-nums' }}>
                {i.formato === 'monto' ? montoCorto(i.valor) : `${i.valor.toLocaleString('es-PE', { maximumFractionDigits: 1 })} %`}
              </Typography>
              {i.formato === 'porcentaje' && (
                <LinearProgress variant="determinate" value={Math.max(0, Math.min(100, i.valor))} sx={{ mt: 0.5, height: 5, borderRadius: 3, bgcolor: 'action.hover' }} />
              )}
              {i.detalle && <Typography variant="caption" color="text.secondary" noWrap component="div" sx={{ mt: 0.25 }}>{i.detalle}</Typography>}
            </Box>
          ))}
        </Box>
      )}
      {/* Las alertas: las del MEF y las reglas de Qillqa, cada una con el dato que la dispara. */}
      <Box sx={{ borderRadius: 2, border: '1px solid', borderColor: 'divider', p: 1.25 }}>
        <Typography variant="body2" sx={{ fontWeight: 600, mb: lab.alertas.length ? 0.75 : 0 }}>
          {lab.alertas.length ? `Alertas (${lab.alertas.length})` : 'Sin alertas con los datos del MEF'}
        </Typography>
        {lab.alertas.map((a, i) => (
          <Box key={i} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', py: 0.5, borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
            <Box sx={{ width: 9, height: 9, borderRadius: '50%', bgcolor: COLOR_NIVEL[a.nivel], mt: 0.75, flexShrink: 0 }} />
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>{a.texto}</Typography>
              {/* La fuente en APA 7 (2026-11-16) es larga: al pasar por encima; a la vista, el motivo. */}
              <Typography variant="caption" color="text.secondary" component="div" title={`Fuente: ${a.fuente}`}>{a.motivo}</Typography>
            </Box>
          </Box>
        ))}
      </Box>
      <Tabs value={pestana} onChange={(_, v) => setPestana(v)} variant="scrollable" allowScrollButtonsMobile
        sx={{ minHeight: 36, borderBottom: '1px solid', borderColor: 'divider', '& .MuiTab-root': { minHeight: 36, textTransform: 'none', px: 1.25, minWidth: 0 } }}>
        {pestanas.map(([k, t, n]) => <Tab key={k} value={k} label={n === null ? t : `${t} (${n})`} />)}
      </Tabs>
      {pestana === 'ejecucion' && <Ejecucion d={d} />}
      {pestana === 'contratos' && (d.contratos.length ? d.contratos.map((c, i) => (
        <Tarjeta key={i} titulo={c.objeto || 'Contratación'} subtitulo={c.nomenclatura} enlace={c.enlace} textoEnlace="Contrato (PDF)">
          {c.descripcion && <Typography variant="body2" sx={{ display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{c.descripcion}</Typography>}
          <Datos filas={[['Contratista', [c.contratista, c.ruc && `RUC ${c.ruc}`].filter(Boolean).join(' · ')], ['Contrato', c.contrato],
            ['Monto contratado', c.monto_contratado ? `S/ ${SOLES.format(c.monto_contratado)}` : ''], ['Convocatoria', c.fecha_convocatoria && fechaCorta(c.fecha_convocatoria)],
            ['Firma', c.fecha_contrato && fechaCorta(c.fecha_contrato)], ['Estado', c.estado]]} />
        </Tarjeta>
      )) : <Vacio texto="El MEF no registra contratos del SEACE para este CUI." />)}
      {pestana === 'obras' && (d.obras.length ? d.obras.map((o, i) => (
        <Tarjeta key={i} titulo={`Obra ${o.codigo_infobras}`} subtitulo={o.lugar} enlace={o.enlace} textoEnlace="Ver en INFOBRAS">
          <Typography variant="body2" sx={{ display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{o.nombre}</Typography>
          <Datos filas={[['Entidad', o.entidad], ['Modalidad', o.modalidad], ['Inicio', o.fecha_inicio && fechaCorta(o.fecha_inicio)],
            ['Monto', o.monto ? `S/ ${SOLES.format(o.monto)}` : ''], ['Supervisión', o.supervision ? `S/ ${SOLES.format(o.supervision)}` : '']]} />
        </Tarjeta>
      )) : <Vacio texto="No hay obras de este CUI en INFOBRAS (no toda inversión es una obra)." />)}
      {pestana === 'linea' && (lab.linea.length ? <Linea hitos={lab.linea} /> : <Vacio texto="Aún no hay fechas que mostrar." />)}
      {pestana === 'brecha' && (d.brechas.length ? d.brechas.map((b, i) => (
        <Tarjeta key={i} titulo={b.indicador} subtitulo={b.unidad}>
          <Datos filas={[['Contribución al cierre', b.contribucion !== null ? `${b.contribucion} ${b.unidad.toLowerCase()}` : ''], ['Etapa', b.etapa], ['Estado', b.estado]]} />
        </Tarjeta>
      )) : <Vacio texto="El MEF no registra el indicador de brecha de este CUI." />)}
      {pestana === 'grupos' && (lab.grupos.length ? (
        <Box sx={{ borderRadius: 2, border: '1px solid', borderColor: 'divider', overflow: 'hidden' }}>
          {lab.grupos.map((g, i) => (
            <Box key={g.campo} sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1.25, py: 1, borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap>{g.valor}</Typography>
                <Typography variant="caption" color="text.secondary">{g.etiqueta} · {g.cuantos} CUI</Typography>
              </Box>
              {rutaConsolidado && <Button size="small" onClick={() => abrirGrupo(g)} sx={{ flexShrink: 0, textTransform: 'none' }}>Consolidar</Button>}
            </Box>
          ))}
        </Box>
      ) : <Vacio texto="No comparte provincia, función ni fase con otro CUI registrado." />)}
      <Typography variant="caption" color="text.secondary">
        {/* La fuente en APA 7, con la URL entera (2026-11-16); SEACE e INFOBRAS llegan en la misma consulta. */}
        {lab.fuente ? (
          <Box component="span" sx={{ overflowWrap: 'anywhere' }}>
            Fuente: {lab.fuente.split(/(https?:\/\/\S+)/).map((t, i) => (i % 2 ? <Link key={i} href={t} target="_blank" rel="noopener noreferrer">{t}</Link> : t))}
            {' '}(SSI, SEACE e INFOBRAS en la misma consulta).
          </Box>
        ) : (
          <>
            Datos de la consulta de inversiones del MEF{lab.consultado ? ` del ${fechaCorta(lab.consultado)}` : ''} (SSI, SEACE e INFOBRAS en la misma consulta).{' '}
            {lab.enlace && <Link href={lab.enlace} target="_blank" rel="noopener noreferrer">Ver en el SSI <OpenInNewIcon sx={{ fontSize: 12, verticalAlign: 'middle' }} /></Link>}
          </>
        )}
        {lab.sin_respuesta.length > 0 && ` · No respondió: ${lab.sin_respuesta.join(', ')}.`}
      </Typography>
    </Box>
  )
}

/** La ejecución: PIM frente a devengado por año (barras pareadas), el devengado por mes y las fuentes de financiamiento. */
function Ejecucion({ d }: { d: Laboratorio['detalle'] }) {
  if (!d.anual.length && !d.mensual.length) return <Vacio texto="El MEF no registra ejecución presupuestal de este CUI." />
  const max = Math.max(1, ...d.anual.flatMap((a) => [a.pim, a.devengado]))
  const pim = PALETA.acento
  const dev = PALETA.exito
  const meses = d.mensual.slice(-18)
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      {d.anual.length > 0 && (
        <Box>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, mb: 0.75, flexWrap: 'wrap' }}>
            <Typography variant="body2" sx={{ fontWeight: 600, flex: 1 }}>PIM y devengado por año</Typography>
            <Leyenda color={pim} texto="PIM" /><Leyenda color={dev} texto="Devengado" />
          </Box>
          {d.anual.map((a) => (
            <Box key={a.anio} sx={{ display: 'grid', gridTemplateColumns: '44px minmax(0, 1fr)', alignItems: 'center', gap: 1, py: 0.5 }}
              title={`PIM S/ ${SOLES.format(a.pim)} · devengado S/ ${SOLES.format(a.devengado)}${a.pim ? ` (${(a.devengado / a.pim * 100).toFixed(1)} %)` : ''}`}>
              <Typography variant="caption" sx={{ fontWeight: 600, fontVariantNumeric: 'tabular-nums' }}>{a.anio}</Typography>
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.35 }}>
                {[[a.pim, pim], [a.devengado, dev]].map(([v, c], j) => (
                  <Box key={j} sx={{ display: 'flex', alignItems: 'center', gap: 0.75 }}>
                    <Box sx={{ height: 9, borderRadius: 2, bgcolor: c as string, width: `${Math.max(0.5, ((v as number) / max) * 100)}%`, transition: 'width .3s' }} />
                    <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>{montoCorto(v as number)}</Typography>
                  </Box>
                ))}
              </Box>
            </Box>
          ))}
        </Box>
      )}
      {meses.length > 0 && <Meses meses={meses} color={dev} />}
      {d.fuentes.length > 0 && (
        <Box>
          <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>Fuentes de financiamiento</Typography>
          {d.fuentes.map((f, i) => (
            <Box key={i} sx={{ display: 'flex', gap: 1, py: 0.5, borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
              <Typography variant="caption" sx={{ width: 36, flexShrink: 0, fontWeight: 600 }}>{f.anio ?? ''}</Typography>
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography variant="body2">{f.fuente}</Typography>
                <Typography variant="caption" color="text.secondary">{f.unidad_ejecutora} · PIM {montoCorto(f.pim)} · devengado {montoCorto(f.devengado)}</Typography>
              </Box>
            </Box>
          ))}
        </Box>
      )}
    </Box>
  )
}

/** El devengado por mes (los últimos 18): una columna por mes, con el monto abreviado al pasar el ratón; un mes negativo (una
 *  reversión) no dibuja columna y se marca aparte, para que no descuadre el gráfico. */
function Meses({ meses, color }: { meses: { anio: number; mes: number; devengado: number }[]; color: string }) {
  const max = Math.max(1, ...meses.map((m) => m.devengado))
  const negativos = meses.filter((m) => m.devengado < 0)
  return (
    <Box>
      <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.75 }}>Devengado por mes{meses.length > 1 ? ` (${MESES[meses[0].mes - 1]} ${meses[0].anio} a ${MESES[meses[meses.length - 1].mes - 1]} ${meses[meses.length - 1].anio})` : ''}</Typography>
      <Box sx={{ display: 'flex', alignItems: 'flex-end', gap: '3px', height: 110, borderBottom: '1px solid', borderColor: 'divider' }}>
        {meses.map((m) => (
          <Box key={`${m.anio}-${m.mes}`} title={`${MESES[m.mes - 1]} ${m.anio}: S/ ${SOLES.format(m.devengado)}`}
            sx={{ flex: 1, minWidth: 0, height: `${Math.max(0, (m.devengado / max) * 100)}%`, bgcolor: m.devengado < 0 ? 'transparent' : color, borderRadius: '3px 3px 0 0', opacity: 0.85, '&:hover': { opacity: 1 } }} />
        ))}
      </Box>
      <Box sx={{ display: 'flex', gap: '3px', mt: 0.25 }}>
        {meses.map((m, i) => (
          <Typography key={`${m.anio}-${m.mes}`} variant="caption" color="text.secondary" sx={{ flex: 1, minWidth: 0, textAlign: 'center', fontSize: 11, overflow: 'hidden' }}>
            {i % 3 === 0 || i === meses.length - 1 ? `${MESES[m.mes - 1].slice(0, 3)}${m.mes === 1 || i === 0 ? ` ${String(m.anio).slice(2)}` : ''}` : ''}
          </Typography>
        ))}
      </Box>
      <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5 }}>
        Mayor mes: {montoCorto(max)}{negativos.length ? ` · ${negativos.length} mes(es) con devengado negativo (reversión), sin columna` : ''}
      </Typography>
    </Box>
  )
}

/** La línea de tiempo: un punto por hito, de color según su origen (MEF, contrato, obra, seguimiento, documento). */
function Linea({ hitos }: { hitos: Hito[] }) {
  return (
    <Box sx={{ position: 'relative', pl: 2.5 }}>
      <Box sx={{ position: 'absolute', left: 7, top: 6, bottom: 6, width: 2, bgcolor: 'divider' }} />
      {hitos.map((h, i) => (
        <Box key={i} sx={{ position: 'relative', pb: 1.25 }}>
          <Box sx={{ position: 'absolute', left: -21, top: 5, width: 12, height: 12, borderRadius: '50%', bgcolor: COLOR_HITO[h.tipo] ?? PALETA.apagado, border: '2px solid', borderColor: 'background.paper' }} />
          <Typography variant="caption" color="text.secondary" sx={{ fontVariantNumeric: 'tabular-nums' }}>{fechaCorta(h.fecha)}</Typography>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>
            {h.enlace ? <Link href={h.enlace} target="_blank" rel="noopener noreferrer" underline="hover">{h.que}</Link> : h.que}
          </Typography>
          {h.detalle && <Typography variant="caption" color="text.secondary" component="div">{h.detalle}</Typography>}
        </Box>
      ))}
    </Box>
  )
}

function Tarjeta({ titulo, subtitulo, enlace, textoEnlace, children }: { titulo: string; subtitulo?: string; enlace?: string; textoEnlace?: string; children: ReactNode }) {
  return (
    <Box sx={{ p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider', display: 'flex', flexDirection: 'column', gap: 0.75 }}>
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>{titulo}</Typography>
          {subtitulo && <Typography variant="caption" color="text.secondary" noWrap component="div">{subtitulo}</Typography>}
        </Box>
        {enlace && <Link href={enlace} target="_blank" rel="noopener noreferrer" variant="caption" sx={{ flexShrink: 0 }}>{textoEnlace ?? 'Abrir'} <OpenInNewIcon sx={{ fontSize: 12, verticalAlign: 'middle' }} /></Link>}
      </Box>
      {children}
    </Box>
  )
}

function Datos({ filas }: { filas: [string, string | false | undefined][] }) {
  const llenas = filas.filter(([, v]) => v)
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'minmax(100px, auto) minmax(0, 1fr)', columnGap: 1.25, rowGap: 0.25 }}>
      {llenas.map(([k, v]) => [
        <Typography key={`${k}-k`} variant="caption" color="text.secondary">{k}</Typography>,
        <Typography key={`${k}-v`} variant="caption" sx={{ fontVariantNumeric: 'tabular-nums' }}>{v}</Typography>,
      ])}
    </Box>
  )
}

const Leyenda = ({ color, texto }: { color: string; texto: string }) => (
  <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
    <Box sx={{ width: 10, height: 10, borderRadius: 0.5, bgcolor: color }} />
    <Typography variant="caption" color="text.secondary">{texto}</Typography>
  </Box>
)
const Vacio = ({ texto }: { texto: string }) => <Typography variant="body2" color="text.secondary" sx={{ py: 1 }}>{texto}</Typography>
