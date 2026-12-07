/**
 * EL CONTRASTE de una agenda (2026-11-18; `GET /api/entradas/agendas/{id}/contraste`, `punku/agendas.py::contraste`).
 *
 * «Saber si estas autoridades o instituciones están considerando los pedidos de los ciudadanos»: las cifras (pedidos,
 * pronunciamientos, atendidos, sin pronunciamiento), por tipo de pedido en una línea que se lee («12 pedidos; 3 incluidos o
 * con compromiso; 5 sin pronunciamiento»), quién pide, la matriz autoridad × tipo con la postura que más dijo cada una, y
 * cada pedido con lo que dijo la autoridad que lo nombró. El Excel de lo que se ve; el PDF con gráficos, en Consolidados
 * (el anfitrión que tiene el motor ofrece «Abrir en Consolidados»).
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import LinearProgress from '@mui/material/LinearProgress'
import Typography from '@mui/material/Typography'
import { Cifra, Segmentado, Vacio } from '../entradas/estilo'
import { ListaCatalogo, PALETA, api, descargarExcel, servicio } from '@qillqa/tiqsi'
import { POSTURAS, TONO, dichoDe, lineaPedido, tablaContraste, tablaMatriz, type Contraste, type DetalleAgenda } from './agendas'

const COLOR_TONO: Record<string, string> = { exito: PALETA.exito, aviso: PALETA.avisoOscuro, error: PALETA.error, neutro: 'text.secondary' }

export default function ContrasteAgenda({ agenda, vuelta, alIrA }: { agenda: DetalleAgenda; vuelta: number; alIrA: (pestana: string) => void }) {
  const [c, setC] = useState<Contraste | null>(null)
  const [error, setError] = useState('')
  const [estado, setEstado] = useState('todos')
  const [tipo, setTipo] = useState('')
  const cadaPedido = useRef<HTMLDivElement>(null)
  const navegar = useNavigate()
  useEffect(() => {
    api<Contraste>(`/api/entradas/agendas/${agenda.id}/contraste`).then(setC).catch((e) => setError(String(e?.message ?? e)))
  }, [agenda.id, vuelta])
  const nombres = useMemo(() => Object.fromEntries(agenda.tipos_con_otros.map((t) => [t.clave, t.nombre])), [agenda])
  const rutaConsolidados = servicio<(c: Record<string, unknown>, nombre?: string) => string>('consolidados.ruta')
  if (error) return <Typography color="error">{error}</Typography>
  if (!c) return <LinearProgress />
  if (!c.n_pedidos) return <Vacio titulo="Sin pedidos incluidos" texto="En «Pedidos», «Buscar en lo recibido» reúne los de lo ya registrado." />
  const sin = c.por_estado.find((e) => e.estado === 'sin_pronunciamiento')?.n ?? 0
  const visibles = c.pedidos.filter((p) => (estado === 'todos' || p.contraste === estado) && (!tipo || p.tipos.includes(tipo)))
  const tiposMatriz = c.tipos.filter((t) => c.matriz.some((m) => m.dominante[t.clave]))
  const excel = (cual: 'pedidos' | 'matriz') => {
    const t = cual === 'pedidos' ? tablaContraste(c, nombres) : tablaMatriz(c)
    void descargarExcel({ nombre: `${agenda.nombre}-${cual === 'pedidos' ? 'contraste' : 'autoridades'}`.toLowerCase().replace(/\s+/g, '-'),
      titulo: `${agenda.nombre}: ${cual === 'pedidos' ? 'pedidos frente a lo que dijeron las autoridades' : 'lo que dijo cada autoridad por tipo de pedido'}`,
      cabecera: t.cabecera, filas: t.filas })
  }
  const abrirConsolidados = () => rutaConsolidados && navegar(rutaConsolidados({
    fuente: 'agenda_pedidos', columnas: ['registro', 'fecha', 'institucion', 'clase_remitente', 'asunto', 'tipos', 'contraste', 'autoridad', 'postura', 'cita'],
    filtros: [{ campo: 'agenda', op: 'igual', valor: agenda.nombre }, { campo: 'estado', op: 'igual', valor: 'Incluido' }],
    orden: [{ campo: 'tipo_principal' }, { campo: 'fecha', descendente: true }], agrupar: { campo: 'tipo_principal' },
    cruce: { filas: 'tipo_principal', columnas: 'contraste' },
  }, `${agenda.nombre}: pedidos y lo que dijeron las autoridades`))
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
        <Cifra valor={c.n_pedidos} etiqueta="Pedidos" />
        <Cifra valor={c.n_pronunciamientos} etiqueta="Pronunciamientos" alPulsar={() => alIrA('autoridades')} />
        <Cifra valor={c.atendidos} etiqueta="Atendidos" titulo="Una autoridad los incluye, se compromete o los condiciona" color={PALETA.exito} />
        <Cifra valor={c.por_estado.find((e) => e.estado === 'descartado')?.n ?? 0} etiqueta="Descartados" color={PALETA.error} />
        <Cifra valor={sin} etiqueta="Sin pronunciamiento" />
      </Box>
      {!c.n_pronunciamientos && (
        <Typography variant="body2" color="text.secondary">
          Aún no hay nada de las autoridades: cárguelo en «Autoridades» y este contraste se llena solo.
        </Typography>
      )}
      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
        <Button onClick={() => excel('pedidos')} sx={{ minHeight: 44 }}>Excel del contraste</Button>
        {c.matriz.length > 0 && <Button onClick={() => excel('matriz')} sx={{ minHeight: 44 }}>Excel por autoridad</Button>}
        {rutaConsolidados && <Button onClick={abrirConsolidados} sx={{ minHeight: 44 }}>Abrir en Consolidados (PDF y gráficos)</Button>}
      </Box>

      <Typography sx={{ fontWeight: 600 }}>Por tipo de pedido</Typography>
      <ListaCatalogo buscar={false} items={c.por_tipo.map((t) => ({ clave: t.clave, titulo: t.nombre, descripcion: t.lectura,
        meta: t.pedidos ? `${t.atendidos} de ${t.pedidos}` : undefined, deshabilitado: !t.pedidos }))}
        alElegir={(i) => { setTipo(i.clave); setEstado('todos'); cadaPedido.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }} />

      {c.por_clase.length > 0 && (
        <Typography variant="body2" color="text.secondary">
          Quién pide: {c.por_clase.map((x) => `${x.clase} ${x.n}`).join(' · ')}
        </Typography>
      )}

      {c.matriz.length > 0 && (
        <>
          <Typography sx={{ fontWeight: 600, mt: 0.5 }}>Lo que dijo cada autoridad, por tipo</Typography>
          <Box sx={{ overflowX: 'auto', border: '1px solid', borderColor: 'divider', borderRadius: 2, bgcolor: 'background.paper' }}>
            <Box component="table" sx={{ borderCollapse: 'collapse', width: '100%', fontSize: 13, '& th, & td': { p: 1, borderBottom: '1px solid', borderColor: 'divider', textAlign: 'left', verticalAlign: 'top' },
              '& th': { fontWeight: 600, color: 'text.secondary', whiteSpace: 'nowrap' } }}>
              <thead><tr><th>Autoridad</th>{tiposMatriz.map((t) => <th key={t.clave}>{t.nombre}</th>)}</tr></thead>
              <tbody>
                {c.matriz.map((m) => (
                  <tr key={m.autoridad}>
                    <td><Box sx={{ fontWeight: 600 }}>{m.autoridad}</Box><Box sx={{ color: 'text.secondary' }}>{m.cargo}{m.cargo ? ' · ' : ''}{m.n}</Box></td>
                    {tiposMatriz.map((t) => {
                      const d = m.dominante[t.clave]
                      return <td key={t.clave}><Box component="span" sx={{ color: d ? COLOR_TONO[TONO[d]] : 'text.disabled' }}>{d ? POSTURAS[d] : '·'}</Box></td>
                    })}
                  </tr>
                ))}
              </tbody>
            </Box>
          </Box>
        </>
      )}

      <Box ref={cadaPedido} sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 0.5, scrollMarginTop: 72 }}>
        <Typography sx={{ fontWeight: 600 }}>Cada pedido</Typography>
        {tipo && <Chip size="small" label={nombres[tipo] ?? tipo} onDelete={() => setTipo('')} />}
      </Box>
      <Segmentado valor={estado} alElegir={setEstado} etiqueta="Lo que dijeron" opciones={[
        { v: 'todos', t: `Todos ${c.n_pedidos}` }, ...c.por_estado.filter((e) => e.n).map((e) => ({ v: e.estado, t: `${corto(e.estado)} ${e.n}`, titulo: e.etiqueta })),
      ]} />
      <ListaCatalogo items={visibles.map((p) => ({
        clave: String(p.id), grupo: p.contraste_etiqueta, titulo: p.asunto || p.registro,
        descripcion: dichoDe(p) || lineaPedido(p),
        meta: p.tipos.map((t) => nombres[t] ?? t)[0],
      }))} alElegir={(i) => { const p = c.pedidos.find((x) => String(x.id) === i.clave); if (p) navegar(p.enlace) }} />
    </Box>
  )
}

function corto(estado: string): string {
  return { considerado: 'Incluidos', condicionado: 'Condicionados', descartado: 'Descartados', mencionado: 'Mencionados', solo_tema: 'Solo su tema',
    sin_pronunciamiento: 'Sin pronunciamiento' }[estado] ?? estado
}
