/**
 * LOS PEDIDOS DE UNA AGENDA (2026-11-18; `GET/PUT /api/entradas/agendas/{id}/pedidos…`, `POST …/reconocer`).
 *
 * Por estado (incluidos, por revisar, excluidos) y, dentro, agrupados por su tipo principal en una lista ordenada. Tocar uno
 * abre su ficha: de dónde salió (la regla o una persona, y por qué), sus tipos para corregirlos, y las tres decisiones:
 * incluir, dejar por revisar o excluir con su motivo. «Buscar en lo recibido» aplica la regla a lo ya registrado: primero
 * dice lo que cambiaría y solo aplica cuando se confirma. Para sumar uno que la regla no vio, basta ponerle la etiqueta de
 * la agenda en la Mesa de Partes.
 */
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import LinearProgress from '@mui/material/LinearProgress'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { ListaCatalogo, api } from '@qillqa/tiqsi'
import { Buscador, Segmentado, Vacio } from '../entradas/estilo'
import { lineaPedido, porTipo, type DetalleAgenda, type Pedido } from './agendas'

type Estado = Pedido['estado']
interface Cambio { entrada_id: number; registro: string; asunto: string; accion: string; antes: string; despues: string; tipos: string[]; motivo: string }

export default function PedidosAgenda({ agenda, vuelta, alCambiar, avisar }: {
  agenda: DetalleAgenda; vuelta: number; alCambiar: () => void; avisar: (t: string, e?: boolean) => void
}) {
  const [pedidos, setPedidos] = useState<Pedido[] | null>(null)
  const [estado, setEstado] = useState<Estado>('incluido')
  const [q, setQ] = useState('')
  const [abierto, setAbierto] = useState<Pedido | null>(null)
  const [simulacion, setSimulacion] = useState<{ items: Cambio[]; entran: number; posibles: number } | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const navegar = useNavigate()
  useEffect(() => {
    api<{ pedidos: Pedido[] }>(`/api/entradas/agendas/${agenda.id}/pedidos`).then((r) => setPedidos(r.pedidos)).catch((e) => avisar(String(e?.message ?? e), true))
  }, [agenda.id, vuelta, avisar])
  const nombres = useMemo(() => Object.fromEntries(agenda.tipos_con_otros.map((t) => [t.clave, t.nombre])), [agenda])
  const cuenta = (e: Estado) => pedidos?.filter((p) => p.estado === e).length ?? 0
  const visibles = useMemo(() => {
    const qq = q.trim().toLowerCase()
    return (pedidos ?? []).filter((p) => p.estado === estado && (!qq || `${p.asunto} ${p.institucion} ${p.remitente} ${p.registro}`.toLowerCase().includes(qq)))
  }, [pedidos, estado, q])
  const grupos = porTipo(visibles, agenda.tipos_con_otros)

  const buscar = async (aplicar: boolean) => {
    setOcupado(true)
    try {
      const r = await api<{ items: Cambio[]; entran: number; posibles: number; total: number }>(`/api/entradas/agendas/${agenda.id}/reconocer${aplicar ? '?aplicar=true' : ''}`, { method: 'POST' })
      if (aplicar) { setSimulacion(null); avisar(`Listo: ${r.total} cambio(s) en la agenda.`); alCambiar() } else if (!r.total) avisar('Nada nuevo: lo ya recibido está al día con la regla.')
      else setSimulacion(r)
    } catch (e) { avisar(String((e as Error)?.message ?? e), true) } finally { setOcupado(false) }
  }

  if (!pedidos) return <LinearProgress />
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
        <Segmentado<Estado> valor={estado} alElegir={setEstado} etiqueta="Estado en la agenda" opciones={[
          { v: 'incluido', t: `Incluidos ${cuenta('incluido')}` }, { v: 'posible', t: `Por revisar ${cuenta('posible')}` }, { v: 'excluido', t: `Excluidos ${cuenta('excluido')}` },
        ]} />
        <Buscador valor={q} alCambiar={setQ} placeholder="Buscar por asunto, quién pide o registro" />
        <Button onClick={() => void buscar(false)} disabled={ocupado} sx={{ minHeight: 44 }}>Buscar en lo recibido</Button>
      </Box>
      {estado === 'posible' && cuenta('posible') > 0 && (
        <Typography variant="body2" color="text.secondary">La regla los vio solo dentro del documento: ábralos y decida si entran.</Typography>
      )}
      {grupos.length
        ? <ListaCatalogo buscar={false} items={grupos.flatMap((g) => g.filas.map((p) => ({
            clave: String(p.id), grupo: g.tipo.nombre, titulo: p.asunto || p.documento || p.registro,
            descripcion: lineaPedido(p), meta: p.tipos.length > 1 ? `+${p.tipos.slice(1).map((t) => nombres[t] ?? t).join(', ')}` : undefined,
          })))} alElegir={(i) => setAbierto(pedidos.find((p) => String(p.id) === i.clave) ?? null)} />
        : <Vacio titulo={q ? 'Nada con esa búsqueda' : 'Sin pedidos aquí'} texto={estado === 'incluido' ? '«Buscar en lo recibido» aplica la regla a lo ya registrado.' : undefined} />}
      <Typography variant="caption" color="text.secondary">
        ¿Falta uno? Póngale la etiqueta «{agenda.etiqueta}» en la Mesa de Partes y entra aquí.
      </Typography>

      {abierto && <FichaPedido agenda={agenda} pedido={abierto} nombres={nombres} alCerrar={() => setAbierto(null)} alAbrirRecibido={() => navegar(abierto.enlace)}
        alGuardar={() => { setAbierto(null); alCambiar() }} avisar={avisar} />}

      <Dialog open={Boolean(simulacion)} onClose={() => setSimulacion(null)} fullWidth maxWidth="md">
        <DialogTitle>Lo que cambiaría en lo ya recibido</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
            {simulacion?.entran ?? 0} entran a la agenda, {simulacion?.posibles ?? 0} quedan por revisar. Lo que decidió una persona no se toca.
          </Typography>
          <ListaCatalogo items={(simulacion?.items ?? []).map((c) => ({
            clave: String(c.entrada_id), grupo: c.accion === 'entra' ? (c.despues === 'posible' ? 'Por revisar' : 'Entran') : c.accion === 'sale' ? 'Salen' : 'Cambian',
            titulo: c.asunto || c.registro, descripcion: `${c.registro} · ${c.tipos.map((t) => nombres[t] ?? t).join(', ')}`, meta: c.antes ? `${c.antes} → ${c.despues}` : undefined,
          }))} alElegir={() => undefined} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setSimulacion(null)}>Cancelar</Button>
          <Button variant="contained" onClick={() => void buscar(true)} disabled={ocupado}>Aplicar {simulacion?.items.length ?? 0} cambio(s)</Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}

function FichaPedido({ agenda, pedido, nombres, alCerrar, alAbrirRecibido, alGuardar, avisar }: {
  agenda: DetalleAgenda; pedido: Pedido; nombres: Record<string, string>; alCerrar: () => void; alAbrirRecibido: () => void; alGuardar: () => void
  avisar: (t: string, e?: boolean) => void
}) {
  const [tipos, setTipos] = useState<string[]>(pedido.tipos)
  const [nota, setNota] = useState(pedido.nota)
  const [ocupado, setOcupado] = useState(false)
  const decidir = async (estado: Estado | null) => {
    if (estado === 'excluido' && !nota.trim()) { avisar('Diga por qué se excluye: queda anotado.', true); return }
    setOcupado(true)
    try {
      await api(`/api/entradas/agendas/${agenda.id}/pedidos/${pedido.entrada_id}`, { method: 'PUT', body: JSON.stringify({ estado, tipos, nota }) })
      avisar(estado === 'excluido' ? 'Excluido de la agenda (y sin su etiqueta).' : estado === 'incluido' ? 'En la agenda, con su etiqueta.' : 'Guardado.')
      alGuardar()
    } catch (e) { avisar(String((e as Error)?.message ?? e), true) } finally { setOcupado(false) }
  }
  const alternar = (c: string) => setTipos((t) => (t.includes(c) ? t.filter((x) => x !== c) : [...t, c]))
  const principal = pedido.estado !== 'incluido' ? 'incluido' : null
  return (
    <Dialog open onClose={alCerrar} fullWidth maxWidth="sm">
      <DialogTitle sx={{ pb: 0.5 }}>{pedido.asunto || pedido.documento || pedido.registro}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
        <Typography variant="body2" color="text.secondary">{lineaPedido(pedido)}</Typography>
        {pedido.resumen && <Typography variant="body2">{pedido.resumen}</Typography>}
        <Typography variant="caption" color="text.secondary">
          {pedido.origen === 'persona' ? 'Lo decidió una persona' : `La regla (${pedido.confianza})`}{pedido.motivo ? `: ${pedido.motivo}` : ''}
        </Typography>
        <Box>
          <Typography sx={{ fontWeight: 600, fontSize: 14, mb: 0.25 }}>Tipos de pedido</Typography>
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
            {agenda.tipos_con_otros.map((t) => (
              <FormControlLabel key={t.clave} sx={{ minHeight: 40, mr: 0 }} label={<Typography variant="body2">{t.nombre}</Typography>}
                control={<Checkbox size="small" checked={tipos.includes(t.clave)} onChange={() => alternar(t.clave)} />} />
            ))}
          </Box>
          {tipos.length > 1 && <Typography variant="caption" color="text.secondary">El primero marcado ({nombres[tipos[0]] ?? tipos[0]}) es el principal.</Typography>}
        </Box>
        <TextField size="small" label="Nota (obligatoria para excluir)" value={nota} onChange={(e) => setNota(e.target.value)} inputProps={{ maxLength: 400 }} />
        {pedido.estado === 'excluido' && <Alert severity="info">Excluido{pedido.nota ? `: ${pedido.nota}` : ''}.</Alert>}
      </DialogContent>
      <DialogActions sx={{ flexWrap: 'wrap', gap: 0.5 }}>
        <Button onClick={alAbrirRecibido}>Abrir el recibido</Button>
        <Box sx={{ flex: 1 }} />
        {pedido.estado !== 'excluido' && <Button color="error" onClick={() => void decidir('excluido')} disabled={ocupado}>Excluir</Button>}
        {pedido.estado === 'incluido' && <Button onClick={() => void decidir('posible')} disabled={ocupado}>Dejar por revisar</Button>}
        <Button variant="contained" onClick={() => void decidir(principal)} disabled={ocupado || !tipos.length}>{principal ? 'Incluir' : 'Guardar los tipos'}</Button>
      </DialogActions>
    </Dialog>
  )
}
