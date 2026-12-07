/**
 * La FICHA de un documento recibido, editable (2026-10-06): la misma en la vista
 * previa de la subida (antes de registrar) y en el panel de detalle. Lo que la
 * ficha automática no supo leer se completa aquí; el remitente se elige del
 * directorio (o queda como texto libre).
 */
import { useEffect, useState, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import TextField from '@mui/material/TextField'
import MenuItem from '@mui/material/MenuItem'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import Autocomplete from '@mui/material/Autocomplete'
import Typography from '@mui/material/Typography'
import type { MiembroEquipo } from './apoyo'
import { AutocompletadoDirectorio } from './piezas'
import { api } from '@qillqa/tiqsi'
import { ATENCIONES, CATEGORIAS, CLASES, DIRIGIDOS, PEDIDOS, VIAS, categoriaDe, pedidoDe, tipologia, type DatosFicha, type Pedido, type Tipologia } from './modelo'

export default function FormularioFicha({
  valor,
  alCambiar,
  equipo,
  campanas,
  sinAsignacion = false,
  soloLectura = false,
  conIngreso = true,
  bajoRemitente,
}: {
  valor: DatosFicha
  alCambiar: (cambio: Partial<DatosFicha>) => void
  equipo: MiembroEquipo[]
  campanas: string[]
  /** En la subida la asignación es opcional: se muestra igual, más abajo. */
  sinAsignacion?: boolean
  soloLectura?: boolean
  /** El canal y a quién va dirigido aquí (la ficha) o aparte, arriba, con su confirmación (la subida, 2026-11-14). */
  conIngreso?: boolean
  /** Lo que va junto al campo del remitente (2026-11-15: en la subida, si se lee en el documento y el Directorio). */
  bajoRemitente?: ReactNode
}) {
  const fila = { display: 'grid', gap: 1.25, gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, minmax(0, 1fr))' } }
  // La tipología abierta (2026-11-07, punku/tipologia.yml): el tipo documental se elige de lo que el archivo declara.
  const [tipos, setTipos] = useState<Tipologia | null>(null)
  useEffect(() => { tipologia().then(setTipos).catch(() => setTipos(null)) }, [])
  const campo = (clave: keyof DatosFicha, etiqueta: string, extra: object = {}) => (
    <TextField
      size="small"
      label={etiqueta}
      value={(valor[clave] as string | null) ?? ''}
      onChange={(e) => alCambiar({ [clave]: e.target.value } as Partial<DatosFicha>)}
      InputProps={{ readOnly: soloLectura }}
      fullWidth
      {...extra}
    />
  )
  const fecha = (clave: 'fecha_documento' | 'fecha_recepcion' | 'plazo', etiqueta: string) =>
    campo(clave, etiqueta, { type: 'date', InputLabelProps: { shrink: true } })

  // El plazo para responder en días hábiles desde la recepción (2026-10-22, Edison: «cuando recibimos un documento
  // tenemos de 7 a 15 días para responder, cuando corresponda»): un toque lo calcula; la fecha sigue editable.
  const [calculando, setCalculando] = useState(0)
  const ponerPlazo = async (dias: number, extra: Partial<DatosFicha> = {}) => {
    setCalculando(dias)
    try {
      const r = await api<{ plazo: string }>(`/api/entradas/plazo?dias=${dias}&desde=${encodeURIComponent(valor.fecha_recepcion || '')}`)
      alCambiar({ ...extra, plazo: r.plazo })
    } catch {
      alCambiar(extra)
    } finally {
      setCalculando(0)
    }
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25 }}>
      <Box sx={fila}>
        {campo('documento', 'Documento (tipo y número)', { placeholder: 'Oficio N° 0456-2026-…' })}
        {campo('std_numero', 'N.° de registro STD', { inputProps: { inputMode: 'numeric' } })}
      </Box>
      {soloLectura ? (
        campo('remitente', 'Remitente')
      ) : (
        <AutocompletadoDirectorio
          etiqueta="Remitente (persona o institución del directorio, o texto libre)"
          valor={valor.remitente}
          alEscribir={(v) => alCambiar({ remitente: v, remitente_persona_id: null, remitente_institucion_id: null })}
          alElegir={(e) =>
            e.ref.tipo === 'persona'
              ? alCambiar({
                  remitente: e.nombre,
                  remitente_cargo: e.cargo || valor.remitente_cargo,
                  remitente_persona_id: e.ref.datos.id,
                  remitente_institucion_id: e.ref.datos.institucion_id,
                })
              : alCambiar({ remitente: e.ref.datos.nombre, remitente_persona_id: null, remitente_institucion_id: e.ref.datos.id })
          }
        />
      )}
      {bajoRemitente}
      <Box sx={fila}>
        {campo('remitente_cargo', 'Cargo del remitente')}
        {conIngreso && campo('via', 'Canal de ingreso', {
          select: true,
          children: VIAS.map((v) => <MenuItem key={v.v} value={v.v}>{v.t}</MenuItem>),
        })}
      </Box>
      {/* A quién va dirigido (2026-11-14): lo que se nos remite para conocimiento, revisión o consideración y la distribución
          masiva en que el despacho es uno más. */}
      {conIngreso && (
        <Box sx={fila}>
          {campo('dirigido', 'A quién va dirigido', {
            select: true,
            SelectProps: { renderValue: (v: unknown) => DIRIGIDOS.find((d) => d.v === v)?.t ?? <em>Sin dato</em>, displayEmpty: true },
            InputLabelProps: { shrink: true },
            children: [<MenuItem key="" value=""><em>Sin dato</em></MenuItem>, ...DIRIGIDOS.map((d) => <MenuItem key={d.v} value={d.v}>{d.t}</MenuItem>)],
          })}
          {valor.dirigido === 'masivo' && (
            <TextField size="small" type="number" label="Destinatarios" value={valor.destinatarios_total ?? ''} fullWidth
              InputProps={{ readOnly: soloLectura }} inputProps={{ min: 0, max: 100000 }}
              onChange={(e) => alCambiar({ destinatarios_total: e.target.value === '' ? null : Math.max(0, Number(e.target.value)) })} />
          )}
        </Box>
      )}
      {campo('asunto', 'Asunto', { multiline: true, minRows: 2 })}
      {campo('referencia', 'Referencia (lo que cita el documento)')}
      {/* La clase es el TIPO DOCUMENTAL (la forma: oficio, memorando…) y `tipo_documental`, la MATERIA (de qué trata);
          2026-11-08, Edison: «“respuesta a un pedido de información” no es un tipo documental como oficio o memorando». */}
      <Box sx={fila}>
        {campo('clase', 'Tipo documental', {
          select: true,
          children: CLASES.map((c) => <MenuItem key={c.v} value={c.v}>{c.t}</MenuItem>),
        })}
        {fecha('fecha_documento', 'Fecha del documento')}
      </Box>
      {/* Categoría (2026-10-18): qué es para el despacho; «Por revisar» si la IA dudó o nadie la confirmó. La ayuda solo en
          la lista, no bajo lo elegido (2026-11-08). */}
      <Box sx={fila}>
        {campo('categoria', 'Relación con el despacho', {
          select: true,
          SelectProps: { renderValue: (v: unknown) => (v ? categoriaDe(String(v)) : <em>Sin clasificar</em>) },
          children: [<MenuItem key="" value=""><em>Sin clasificar</em></MenuItem>, ...CATEGORIAS.filter((c) => !c.vieja || c.v === valor.categoria).map((c) => (
            <MenuItem key={c.v} value={c.v}>
              <Box>
                <Typography variant="body2">{c.t}</Typography>
                <Typography variant="caption" color="text.secondary">{c.ayuda}</Typography>
              </Box>
            </MenuItem>
          ))],
        })}
        <FormControlLabel
          sx={{ ml: 0, mr: 0, alignSelf: 'center', flex: '1 1 160px', minWidth: 0 }}
          control={<Checkbox size="small" checked={Boolean(valor.requiere_revision)} disabled={soloLectura} onChange={(e) => alCambiar({ requiere_revision: e.target.checked })} />}
          label={<Typography variant="body2">Por revisar</Typography>}
        />
      </Box>
      {/* Respuesta a un pedido de información de la entidad (2026-10-27): lo automático dice en qué se basó. Solo cuando el
          documento responde a un oficio nuestro (2026-11-08: si no, no es una pregunta que proceda). */}
      {(valor.categoria === 'respuesta' || Boolean(valor.pedido)) && <TextField
        size="small" select fullWidth label="Respuesta a un pedido de información" value={valor.pedido ?? ''}
        InputProps={{ readOnly: soloLectura }}
        SelectProps={{ renderValue: (v: unknown) => (v ? pedidoDe(String(v)) : <em>No es respuesta a un pedido</em>) }}
        helperText={valor.pedido && valor.pedido_senal ? `Automático: ${valor.pedido_senal}` : undefined}
        onChange={(e) => alCambiar({ pedido: e.target.value as Pedido | '', pedido_senal: '' })}
      >
        <MenuItem value=""><em>No es respuesta a un pedido</em></MenuItem>
        {PEDIDOS.map((c) => (
          <MenuItem key={c.v} value={c.v}>
            <Box>
              <Typography variant="body2">{c.t}</Typography>
              <Typography variant="caption" color="text.secondary">{c.ayuda}</Typography>
            </Box>
          </MenuItem>
        ))}
      </TextField>}
      {/* La materia (de qué trata; 2026-11-07, tipologia.yml) y la ubicación: lo que ordena el documento en sus casos y en
          la analítica. Los tipos que solo dicen la forma (oficio, memorando…) no se ofrecen: eso es el tipo documental. */}
      <Box sx={fila}>
        <TextField size="small" select fullWidth label="Materia (de qué trata)" value={valor.tipo_documental ?? ''} InputProps={{ readOnly: soloLectura }}
          onChange={(e) => alCambiar({ tipo_documental: e.target.value })}>
          <MenuItem value=""><em>Sin materia</em></MenuItem>
          {Object.entries(tipos?.materias ?? {}).map(([k, t]) => <MenuItem key={k} value={k}>{t}</MenuItem>)}
          {valor.tipo_documental && !(tipos?.materias ?? {})[valor.tipo_documental] && (
            <MenuItem value={valor.tipo_documental}><em>{tipos?.tipos[valor.tipo_documental]?.etiqueta ?? valor.tipo_documental} (anterior)</em></MenuItem>
          )}
        </TextField>
        <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: 'repeat(3, minmax(0, 1fr))' }}>
          {campo('departamento', 'Departamento')}
          {campo('provincia', 'Provincia')}
          {campo('distrito', 'Distrito')}
        </Box>
      </Box>
      {campo('resumen', 'Resumen', { multiline: true, minRows: 2, maxRows: 8 })}

      <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6, mt: 0.5 }}>
        Atención
      </Typography>
      <Box sx={fila}>
        {campo('atencion', 'Tipo de atención', {
          select: true,
          children: ATENCIONES.map((a) => (
            <MenuItem key={a.v} value={a.v}>
              <Box>
                <Typography variant="body2">{a.t}</Typography>
                <Typography variant="caption" color="text.secondary">{a.ayuda}</Typography>
              </Box>
            </MenuItem>
          )),
          SelectProps: { renderValue: (v: unknown) => ATENCIONES.find((a) => a.v === v)?.t ?? String(v) },
          // «Responder» sin plazo: se propone el de 15 días hábiles (se cambia con un toque).
          onChange: (e: React.ChangeEvent<HTMLInputElement>) => {
            const atencion = e.target.value as DatosFicha['atencion']
            if (atencion === 'responder' && !valor.plazo) void ponerPlazo(15, { atencion })
            else alCambiar({ atencion })
          },
        })}
        <Box>
          {fecha('plazo', 'Plazo de atención')}
          {!soloLectura && (
            <Box sx={{ display: 'flex', gap: 0.5, alignItems: 'center', mt: 0.5, flexWrap: 'wrap' }}>
              <Typography variant="caption" color="text.secondary">Desde la recepción:</Typography>
              {[7, 15].map((d) => (
                <Chip key={d} size="small" variant="outlined" label={calculando === d ? '…' : `${d} hábiles`} onClick={() => void ponerPlazo(d)}
                  disabled={Boolean(calculando)} sx={{ height: 22, fontSize: 12 }} />
              ))}
              {valor.plazo && (
                <Chip size="small" variant="outlined" label="Sin plazo" onClick={() => alCambiar({ plazo: '' })} sx={{ height: 22, fontSize: 12, color: 'text.secondary' }} />
              )}
            </Box>
          )}
        </Box>
      </Box>
      <Box sx={fila}>
        {!sinAsignacion || equipo.length ? (
          <TextField
            size="small"
            select
            label="Responsable"
            value={valor.responsable_id ?? ''}
            onChange={(e) => alCambiar({ responsable_id: e.target.value === '' ? null : Number(e.target.value) })}
            InputProps={{ readOnly: soloLectura }}
            fullWidth
          >
            <MenuItem value="">
              <em>Sin responsable</em>
            </MenuItem>
            {equipo.map((m) => (
              <MenuItem key={m.id} value={m.id}>
                {m.nombre_completo}
                {m.cargo ? <Typography component="span" variant="caption" color="text.secondary">&nbsp;· {m.cargo}</Typography> : null}
              </MenuItem>
            ))}
          </TextField>
        ) : (
          <span />
        )}
        {fecha('fecha_recepcion', 'Fecha de recepción')}
      </Box>
      <Autocomplete
        freeSolo
        options={campanas}
        value={valor.campana}
        inputValue={valor.campana}
        onInputChange={(_, v) => alCambiar({ campana: v })}
        readOnly={soloLectura}
        renderInput={(p) => (
          <TextField {...p} size="small" label="Campaña o grupo (opcional)" helperText="Agrupa cartas iguales de varios remitentes" />
        )}
      />
      {!sinAsignacion && campo('nota', 'Nota interna', { multiline: true, minRows: 1, maxRows: 6 })}
    </Box>
  )
}
