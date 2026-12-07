/**
 * UN OFICIO CON VARIOS CUI (2026-11-09; `POST /api/entradas/casos/modelos-oficio-varios`, `POST …/oficio-varios`).
 *
 * Edison, con un oficio de otro despacho que pide financiar decenas de proyectos de una región en el crédito suplementario:
 * «¿eso sería seleccionando los proyectos con CUI?… implementar esto similar o mejor». Tres pasos en una ventana:
 *   1. los CUI: la lista que trae la tabla (en su orden de prioridad), todos marcados; se quitan los que no van. LOS
 *      FILTROS SON LOS DE LA IZQUIERDA (2026-11-12, Edison: «deben fusionarse por completo con el panel de filtros de la
 *      izquierda (uno solo, no dos lugares)»): la tabla ya trae solo los CUI que dejan, con la jerarquía y los nombres de
 *      la ficha del SSI del MEF (punku/catalogo_mef.py); aquí no se filtra otra vez, solo se desmarca a mano (antes, del
 *      2026-11-10 al 11, el diálogo tenía su propio panel);
 *   2. el modelo (financiamiento en el crédito suplementario, priorización en el Presupuesto, pedido de información);
 *   3. el oficio armado para revisar: los párrafos de antes y de después del CUADRO, que arma el sistema con las fichas
 *      (N°, distrito, proyecto, CUI, monto y el total).
 * «Crear el borrador» lo deja en Gestión documental, vinculado a cada caso: nada se numera aquí. Desde el 2026-11-12 el
 * anfitrión recibe las fichas y las columnas del cuadro (`alCrear`) y vincula la tabla al consolidado de donde salió.
 */
import { useEffect, useMemo, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import { ListaCatalogo, api } from '@qillqa/tiqsi'
import { rutaDe } from '../entradas/apoyo'
import { CuadroColumnas, ElegirDestino, type ColumnaCuadro, type Destino } from './piezasOficio'
import { conAccion } from './filtrosCui'

/** Un CUI de la tabla: su ficha, su clave y lo que se lee de él. */
export interface CuiElegible { id: number; clave: string; titulo: string; detalle?: string }

interface ModeloVarios {
  clave: string; nombre: string; descripcion: string; asunto: string; referencia: string; destinatario: string; cargo: string
  entidad: string; con_copia: string; antes: string[]; despues: string[]; destino?: string; destinos?: Destino[]
}
interface Respuesta {
  casos: { id: number; clave: string; titulo: string; distrito: string; monto: number | null }[]; modelos: ModeloVarios[]
  columnas?: ColumnaCuadro[]; predeterminadas?: string[]; vista?: Record<string, string | number | null>[]
}
interface Borrador extends Omit<ModeloVarios, 'antes' | 'despues'> { antes: string; despues: string }

const soles = new Intl.NumberFormat('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export default function OficioVariosCui({ cuis, filtros = '', abierto, alCerrar, alCrear, alAvisar }: {
  /** Los CUI de la tabla, ya con los filtros de la izquierda, en su orden. */
  cuis: CuiElegible[]
  /** Lo que filtran los de la izquierda, en una línea («Estado de la inversión: Activo · …»); vacío: ninguno. */
  filtros?: string
  abierto: boolean
  alCerrar: () => void
  /** El borrador creado; `cuadro` dice qué fichas van y con qué columnas (2026-11-12: el anfitrión vincula la tabla del oficio
   *  al consolidado de donde salió, y desde entonces se pone al día sola). */
  alCrear: (documentoId: number, ruta: string | null, cuadro: { ids: number[]; columnas: string[] }) => void
  alAvisar: (texto: string, error?: boolean) => void
}) {
  const tema = useTheme()
  const celular = useMediaQuery(tema.breakpoints.down('sm'))
  const [paso, setPaso] = useState<1 | 2 | 3>(1)
  const [elegidos, setElegidos] = useState<Set<number>>(new Set())
  const [datos, setDatos] = useState<Respuesta | null>(null)
  const [borrador, setBorrador] = useState<Borrador | null>(null)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)
  // Las columnas del cuadro (2026-11-10): por defecto las de siempre; la persona suma o quita.
  const [columnas, setColumnas] = useState<string[]>([])

  // Se reinicia al ABRIRSE (no cada vez que el anfitrión vuelve a calcular la lista de la tabla).
  useEffect(() => {
    if (!abierto) return
    setPaso(1); setElegidos(new Set(cuis.map((c) => c.id))); setDatos(null); setBorrador(null); setError('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto])

  const total = useMemo(() => (datos?.casos ?? []).reduce((a, c) => a + (c.monto ?? 0), 0), [datos])
  // LO QUE VA AL OFICIO: los CUI de la tabla (ya filtrados a la izquierda) que siguen marcados, en su orden.
  const ids = useMemo(() => cuis.map((c) => c.id).filter((i) => elegidos.has(i)), [cuis, elegidos])
  const desmarcados = cuis.length - ids.length
  const alternar = (id: number) => setElegidos((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n })

  const verModelos = async () => {
    setOcupado(true); setError('')
    try {
      const r = await api<Respuesta>('/api/entradas/casos/modelos-oficio-varios', { method: 'POST', body: JSON.stringify({ ids }) })
      setDatos(r)
      setColumnas((c) => (c.length ? c : r.predeterminadas ?? []))
      setPaso(2)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudieron leer los modelos.')
    } finally {
      setOcupado(false)
    }
  }
  const elegirModelo = (clave: string) => {
    const m = datos?.modelos.find((x) => x.clave === clave)
    if (!m) return
    setBorrador({ ...m, antes: m.antes.join('\n\n'), despues: m.despues.join('\n\n') })
    setPaso(3)
  }
  const crear = async () => {
    if (!borrador) return
    setOcupado(true)
    const partes = (t: string) => t.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean)
    try {
      const r = await api<{ id: number }>('/api/entradas/casos/oficio-varios', { method: 'POST', body: JSON.stringify({
        ids, modelo: borrador.clave, asunto: borrador.asunto, destinatario: borrador.destinatario, cargo: borrador.cargo, entidad: borrador.entidad,
        referencia: borrador.referencia, con_copia: borrador.con_copia, antes: partes(borrador.antes), despues: partes(borrador.despues), columnas }) })
      alAvisar(`Borrador creado con ${ids.length} CUI y vinculado a cada caso. Revíselo antes de generarlo.`)
      alCrear(r.id, rutaDe(`doc:${r.id}`), { ids, columnas })
    } catch (e) {
      alAvisar(e instanceof Error ? e.message : 'No se pudo crear el borrador.', true)
    } finally {
      setOcupado(false)
    }
  }
  const campo = (clave: keyof Borrador, etiqueta: string, extra: Record<string, unknown> = {}) => borrador && (
    <TextField size="small" label={etiqueta} value={String(borrador[clave] ?? '')} fullWidth onChange={(e) => setBorrador({ ...borrador, [clave]: e.target.value })} {...extra} />
  )

  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm" fullScreen={celular}>
      <DialogTitle sx={{ pb: 0.5 }}>
        {paso === 3 && borrador ? borrador.nombre : 'Oficio con varios CUI'}
        <Typography variant="body2" color="text.secondary">
          {paso === 1 ? `Paso 1 de 3 · van ${ids.length} de ${cuis.length} CUI` : paso === 2 ? `Paso 2 de 3 · el modelo para ${ids.length} CUI`
            : `Paso 3 de 3 · ${ids.length} CUI${total ? `, S/ ${soles.format(total)}` : ''}`}
        </Typography>
      </DialogTitle>
      {/* Nada se encoge: en el celular (pantalla completa) la columna flexible aplastaba lo de arriba sobre la lista. */}
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, pt: '8px !important', '& > *': { flexShrink: 0 } }}>
        {ocupado && <LinearProgress />}
        {error && <Alert severity="error">{error}</Alert>}
        {paso === 1 && (
          <>
            <Typography variant="body2" color="text.secondary">
              Van los CUI de la tabla, con los filtros de la izquierda y en su orden. Desmarque los que no van.
            </Typography>
            {/* Lo que filtran los de la izquierda, en una línea tenue: se cambia allí, no aquí. */}
            <Typography variant="caption" color="text.secondary" component="div" sx={{ lineHeight: 1.4 }}>
              {filtros ? `Filtros de la izquierda: ${filtros}` : 'Sin filtros a la izquierda: van todos los CUI de la tabla.'}
            </Typography>
            <Box sx={{ display: 'flex', gap: 0.5, alignItems: 'center', flexWrap: 'wrap' }}>
              <Typography variant="caption" color="text.secondary" sx={{ flex: '1 1 auto', mr: 1 }}>
                {`${cuis.length} CUI en la tabla`}{desmarcados > 0 ? ` · ${desmarcados} desmarcado${desmarcados === 1 ? '' : 's'}` : ''}
              </Typography>
              <Button size="small" onClick={() => setElegidos(conAccion(elegidos, cuis.map((c) => c.id), 'sumar'))}>Marcar todos</Button>
              <Button size="small" onClick={() => setElegidos(conAccion(elegidos, cuis.map((c) => c.id), 'quitar'))}>Ninguno</Button>
            </Box>
            <List dense disablePadding sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1 }}>
              {!cuis.length && <Typography variant="body2" color="text.secondary" sx={{ p: 1.5 }}>Ningún CUI con los filtros de la izquierda.</Typography>}
              {cuis.map((c) => (
                <ListItemButton key={c.id} onClick={() => alternar(c.id)} sx={{ py: 0.25 }}>
                  <ListItemIcon sx={{ minWidth: 36 }}><Checkbox edge="start" size="small" checked={elegidos.has(c.id)} tabIndex={-1} disableRipple /></ListItemIcon>
                  <ListItemText primary={`${c.clave} · ${c.titulo}`} secondary={c.detalle}
                    primaryTypographyProps={{ variant: 'body2', noWrap: true }} secondaryTypographyProps={{ variant: 'caption', noWrap: true }} />
                </ListItemButton>
              ))}
            </List>
          </>
        )}
        {paso === 2 && datos && (
          <>
            <Typography variant="body2" color="text.secondary">El oficio sale armado y el cuadro de los proyectos, con su total, lo pone el sistema con las fichas.</Typography>
            <ListaCatalogo items={datos.modelos.map((m) => ({ clave: m.clave, titulo: m.nombre, descripcion: m.descripcion }))} alElegir={(i) => elegirModelo(i.clave)} buscar={false} />
          </>
        )}
        {paso === 3 && borrador && (
          <>
            <Typography variant="body2" color="text.secondary">Se crea en Gestión documental como borrador, vinculado a cada caso: nada se numera aquí. El nombre del destinatario se elige del Directorio en el editor.</Typography>
            <ElegirDestino destinos={borrador.destinos ?? []} entidad={borrador.entidad} alElegir={(entidad, cargo) => setBorrador({ ...borrador, entidad, cargo })} />
            {campo('asunto', 'Asunto', { multiline: true })}
            {campo('entidad', 'Entidad')}
            <Box sx={{ display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
              {campo('destinatario', 'Destinatario')}
              {campo('cargo', 'Cargo')}
            </Box>
            {campo('referencia', 'Referencia (opcional)')}
            {campo('antes', 'Antes del cuadro (un párrafo por línea en blanco)', { multiline: true, minRows: celular ? 7 : 5 })}
            {datos?.columnas && datos.vista
              ? <CuadroColumnas columnas={datos.columnas} elegidas={columnas} vista={datos.vista} alCambiar={setColumnas} />
              : (
                <Box sx={{ px: 1.5, py: 1, border: '1px dashed', borderColor: 'divider', borderRadius: 1 }}>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>Cuadro de los proyectos</Typography>
                  <Typography variant="caption" color="text.secondary">
                    {ids.length} filas (N°, distrito, proyecto de inversión, CUI y monto){total ? ` y el total, S/ ${soles.format(total)}` : ''}. Lo arma el sistema con las fichas.
                  </Typography>
                </Box>
              )}
            {campo('despues', 'Después del cuadro', { multiline: true, minRows: celular ? 6 : 4 })}
          </>
        )}
      </DialogContent>
      <DialogActions>
        {paso === 1 && <Button onClick={alCerrar}>Cancelar</Button>}
        {paso === 1 && <Button variant="contained" disableElevation disabled={!ids.length || ocupado} onClick={() => void verModelos()}>Elegir el modelo</Button>}
        {paso === 2 && <Button onClick={() => setPaso(1)}>Volver a los CUI</Button>}
        {paso === 3 && <Button onClick={() => setPaso(2)}>Otros modelos</Button>}
        {paso === 3 && borrador && (
          <Button variant="contained" disableElevation disabled={ocupado || borrador.asunto.trim().length < 3} onClick={() => void crear()}>Crear el borrador</Button>
        )}
      </DialogActions>
    </Dialog>
  )
}
