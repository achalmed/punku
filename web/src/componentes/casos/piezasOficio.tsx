/**
 * Piezas de los oficios de CUI (2026-11-10, Edison):
 *  - `ElegirDestino`: a quién va, de una lista («me sale como destinatario MEF pero ellos quieren enviar a la Comisión de
 *    Presupuesto de la Cámara de Diputados… más opciones»). Elegir uno llena la entidad y el cargo, que siguen editables;
 *    «Otro» los deja en blanco para escribirlos.
 *  - `CuadroColumnas`: las columnas del cuadro de un oficio con varios CUI, de un selector de varios valores (por defecto
 *    N°, distrito, proyecto de inversión, código único de inversión y monto), con el cuadro a la vista tal como saldrá:
 *    las primeras filas y el total. En el PDF la cabecera se repite en cada página.
 */
import Box from '@mui/material/Box'
import Checkbox from '@mui/material/Checkbox'
import ListItemText from '@mui/material/ListItemText'
import MenuItem from '@mui/material/MenuItem'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { TablaDesplazable } from '@qillqa/tiqsi'

export interface Destino { clave: string; nombre: string; entidad: string; cargo: string }
export interface ColumnaCuadro { clave: string; etiqueta: string; alinear: 'left' | 'center' | 'right'; suma: boolean }

const OTRO = '__otro'

/** El destino que corresponde a una entidad escrita (para que la lista muestre el elegido). */
export function destinoDe(destinos: Destino[], entidad: string): string {
  return destinos.find((d) => d.entidad === entidad)?.clave ?? (entidad.trim() ? OTRO : '')
}

export function ElegirDestino({ destinos, entidad, alElegir }: {
  destinos: Destino[]
  entidad: string
  alElegir: (entidad: string, cargo: string) => void
}) {
  if (!destinos.length) return null
  return (
    <TextField select size="small" fullWidth label="Para" value={destinoDe(destinos, entidad)}
      onChange={(e) => {
        const d = destinos.find((x) => x.clave === e.target.value)
        alElegir(d?.entidad ?? '', d?.cargo ?? '')
      }}>
      {destinos.map((d) => <MenuItem key={d.clave} value={d.clave}>{d.nombre}</MenuItem>)}
      <MenuItem value={OTRO}>Otro (escribir la entidad y el cargo)</MenuItem>
    </TextField>
  )
}

/** Las columnas elegidas en el orden del catálogo. */
export function enOrden(columnas: ColumnaCuadro[], elegidas: string[]): string[] {
  return columnas.map((c) => c.clave).filter((c) => elegidas.includes(c))
}

const cifra = (t: string) => Number(String(t).replace(/,/g, '')) || 0
const soles = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

export function CuadroColumnas({ columnas, elegidas, vista, alCambiar }: {
  columnas: ColumnaCuadro[]
  elegidas: string[]
  /** Por CUI, el texto de cada columna posible (en el orden de los elegidos). */
  vista: Record<string, string | number | null>[]
  alCambiar: (elegidas: string[]) => void
}) {
  const cols = columnas.filter((c) => elegidas.includes(c.clave))
  const primeraSuma = cols.findIndex((c) => c.suma)
  const MUESTRA = 3
  return (
    <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1, p: 1.25, display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <Box sx={{ flex: '1 1 180px', minWidth: 0 }}>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>Cuadro de los proyectos</Typography>
          <Typography variant="caption" color="text.secondary">{vista.length} filas. Lo arma el sistema con las fichas; la cabecera se repite en cada página.</Typography>
        </Box>
        <TextField select size="small" label="Columnas" value={elegidas} sx={{ flex: '1 1 220px' }}
          onChange={(e) => {
            const v = e.target.value as unknown
            const lista = typeof v === 'string' ? v.split(',') : (v as string[])
            if (lista.length) alCambiar(enOrden(columnas, lista))
          }}
          SelectProps={{ multiple: true, renderValue: (v) => `N° y ${(v as string[]).length} columnas` }}>
          {columnas.map((c) => (
            <MenuItem key={c.clave} value={c.clave} dense>
              <Checkbox size="small" checked={elegidas.includes(c.clave)} sx={{ p: 0.5, mr: 0.5 }} />
              <ListItemText primary={c.etiqueta} primaryTypographyProps={{ variant: 'body2' }} />
            </MenuItem>
          ))}
        </TextField>
      </Box>
      {/* El cuadro como saldrá: las primeras filas y el total. */}
      <TablaDesplazable soloHorizontal etiqueta="Vista del cuadro" sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1 }}>
        <Table size="small" sx={{ '& td, & th': { fontSize: 12, py: 0.5, px: 1, verticalAlign: 'middle' } }}>
          <TableHead>
            <TableRow>
              <TableCell align="center" sx={{ fontWeight: 600 }}>N°</TableCell>
              {cols.map((c) => <TableCell key={c.clave} align={c.alinear} sx={{ fontWeight: 600, minWidth: c.clave === 'proyecto' ? 220 : undefined }}>{c.etiqueta}</TableCell>)}
            </TableRow>
          </TableHead>
          <TableBody>
            {vista.slice(0, MUESTRA).map((f, i) => (
              <TableRow key={i}>
                <TableCell align="center">{i + 1}</TableCell>
                {cols.map((c) => (
                  <TableCell key={c.clave} align={c.alinear} sx={{ whiteSpace: c.suma ? 'nowrap' : 'normal' }}>
                    {c.clave === 'proyecto' ? <Box component="span" sx={{ display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: 2, overflow: 'hidden' }}>{String(f[c.clave] ?? '—')}</Box> : String(f[c.clave] ?? '—')}
                  </TableCell>
                ))}
              </TableRow>
            ))}
            {vista.length > MUESTRA && (
              <TableRow><TableCell colSpan={cols.length + 1} sx={{ color: 'text.secondary' }}>… y {vista.length - MUESTRA} más</TableCell></TableRow>
            )}
            {primeraSuma >= 0 && (
              <TableRow>
                <TableCell colSpan={primeraSuma + 1} sx={{ fontWeight: 600 }}>Total</TableCell>
                {cols.slice(primeraSuma).map((c) => (
                  <TableCell key={c.clave} align="right" sx={{ fontWeight: 600, whiteSpace: 'nowrap' }}>
                    {c.suma ? soles.format(vista.reduce((a, f) => a + cifra(String(f[c.clave] ?? '')), 0)) : ''}
                  </TableCell>
                ))}
              </TableRow>
            )}
          </TableBody>
        </Table>
      </TablaDesplazable>
    </Box>
  )
}
