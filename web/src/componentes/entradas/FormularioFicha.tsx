/**
 * La FICHA de un documento recibido (2026-10-06): la misma en la vista previa de la subida (antes de registrar) y en el
 * panel de detalle. Lo que la ficha automática no supo leer se completa aquí; el remitente se elige del directorio (o
 * queda como texto libre).
 *
 * 2026-12-07 (Edison: «está demasiado abrumado, lleno de formularios… no permite trabajar, revisar correctamente los
 * datos»): se lee, no se llena. Cada dato es una línea de texto que un toque vuelve su control (FichaRevisable); lo
 * que falta o nadie confirmó sale arriba, en «Por confirmar». El lugar, que eran tres cajas, es una sola línea. Los
 * datos van en el orden en que se cotejan con el papel: el documento, cómo llegó, qué es para el despacho, la atención.
 *
 * 2026-12-07 (Edison, con el aviso de un sindicato que salió «Organización: Ministerio de Trabajo… · Lima»: «para Telegram
 * sale la organización, pero arriba en las opciones no tengo para actualizar esa data, con el correcto; las opciones de
 * arriba deberían mostrarme las opciones completas que entrega el resultado del prompt»): «Quién envía» abre el grupo con
 * los tres datos que el aviso nombra y que solo el prompt escribía — la entidad del membrete, el tipo de remitente y su
 * sede. Las listas vienen de la tipología (`remitente.tipos`, `remitente.departamentos`): el catálogo es el del backend.
 */
import { useEffect, useState, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import TextField from '@mui/material/TextField'
import Autocomplete from '@mui/material/Autocomplete'
import Typography from '@mui/material/Typography'
import type { MiembroEquipo } from './apoyo'
import { AutocompletadoDirectorio } from './piezas'
import { api, PALETA } from '@qillqa/tiqsi'
import { Dato, FichaRevisable, Grupo, PorConfirmar } from './FichaRevisable'
import { ATENCIONES, CATEGORIAS, CLASES, DIRIGIDOS, PEDIDOS, VIAS, categoriaDe, fechaCorta, pedidoDe, tipologia, type DatosFicha, type Pedido, type Tipologia } from './modelo'

export default function FormularioFicha({
  valor,
  alCambiar,
  equipo,
  campanas,
  sinAsignacion = false,
  soloLectura = false,
  conIngreso = true,
  bajoRemitente,
  remitenteDicho,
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
  /** Lo que el prompt dijo del remitente y no se edita (2026-12-07): su confianza en el tipo y la cita que lo prueba. */
  remitenteDicho?: { confianza?: string; evidencia?: string }
}) {
  // La tipología abierta (2026-11-07, punku/tipologia.yml): el tipo documental se elige de lo que el archivo declara.
  const [tipos, setTipos] = useState<Tipologia | null>(null)
  useEffect(() => { tipologia().then(setTipos).catch(() => setTipos(null)) }, [])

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

  /** Un dato de texto de la ficha. */
  const d = (clave: keyof DatosFicha, etiqueta: string, extra: object = {}) => (
    <Dato clave={clave} etiqueta={etiqueta} valor={valor[clave] as string | number | null}
      alCambiar={(v) => alCambiar({ [clave]: v } as Partial<DatosFicha>)} {...extra} />
  )
  /** Una fecha: se lee en palabras («12 nov 2026») y se edita con el calendario del navegador. */
  const f = (clave: 'fecha_documento' | 'fecha_recepcion' | 'plazo', etiqueta: string, extra: object = {}) =>
    d(clave, etiqueta, { tipo: 'fecha', texto: fechaCorta(valor[clave] as string) || undefined, ...extra })

  const lugar = [valor.departamento, valor.provincia, valor.distrito].filter(Boolean).join(' · ')
  const responsable = equipo.find((m) => m.id === valor.responsable_id)

  /** Lo que reclama una decisión de la persona: nada más sale arriba. */
  const pendientes: { clave: string; que: string; porque?: string }[] = []
  if (!valor.asunto?.trim()) pendientes.push({ clave: 'asunto', que: 'Asunto', porque: 'el documento no lo rotula: derívelo de lo que pide' })
  if (!valor.remitente?.trim()) pendientes.push({ clave: 'remitente', que: 'Remitente', porque: 'no se leyó quién firma' })
  // El tipo de remitente decide a qué tema del chat va el aviso (2026-11-11): si la IA dudó, se decide aquí.
  if (remitenteDicho?.confianza === 'baja' && valor.remitente_tipo) {
    pendientes.push({ clave: 'remitente_tipo', que: 'Tipo de remitente', porque: 'la IA lo propuso con poca confianza' })
  }
  if (valor.requiere_revision) pendientes.push({ clave: 'categoria', que: 'Relación', porque: 'la propuso la IA con poca confianza' })
  else if (!valor.categoria) pendientes.push({ clave: 'categoria', que: 'Relación', porque: 'quedó sin clasificar' })
  if (valor.atencion === 'responder' && !valor.plazo) pendientes.push({ clave: 'plazo', que: 'Plazo', porque: 'hay que responder y no tiene fecha' })

  return (
    <FichaRevisable soloLectura={soloLectura}>
      {!soloLectura && <PorConfirmar puntos={pendientes} />}

      <Grupo titulo="Quién envía">
        <Dato clave="remitente" etiqueta="Remitente" valor={valor.remitente} fuerte porConfirmar={!valor.remitente?.trim()}
          alCambiar={(v) => alCambiar({ remitente: v, remitente_persona_id: null, remitente_institucion_id: null })}
          bajo={bajoRemitente}
          editor={soloLectura ? undefined : () => (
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
          )} />
        {d('remitente_cargo', 'Cargo', { vacio: 'Sin cargo' })}
        {/* La entidad del membrete, el tipo y la sede (2026-12-07): los tres los lee el prompt del papel, los tres salen
            en el aviso al chat y a Telegram, y hasta hoy no había dónde corregirlos. */}
        {d('remitente_institucion', 'Entidad', { vacio: 'Sin entidad: firma a nombre propio',
          nota: 'la del membrete; sale en el aviso al chat y a Telegram' })}
        <Dato clave="remitente_tipo" etiqueta="Tipo de remitente" valor={valor.remitente_tipo} tipo="select"
          vacio="Por deducir" porConfirmar={remitenteDicho?.confianza === 'baja' && Boolean(valor.remitente_tipo)}
          nota={remitenteDicho?.evidencia || undefined}
          opciones={[{ v: '', t: 'Por deducir' }, ...Object.entries(tipos?.remitente?.tipos ?? {}).map(([v, t]) => ({ v, t }))]}
          alCambiar={(v) => alCambiar({ remitente_tipo: v })} />
        <Dato clave="remitente_departamento" etiqueta="Sede" valor={valor.remitente_departamento} tipo="select"
          vacio="Por deducir" nota={valor.remitente_departamento ? 'de dónde envía, no de qué trata' : undefined}
          opciones={[{ v: '', t: 'Por deducir' }, ...(tipos?.remitente?.departamentos ?? []).map((t) => ({ v: t, t }))]}
          alCambiar={(v) => alCambiar({ remitente_departamento: v })} />
      </Grupo>

      <Grupo titulo="El documento">
        {d('documento', 'Documento', { fuerte: true, extraEditor: { placeholder: 'Oficio N° 0456-2026-…' } })}
        {d('std_numero', 'Registro STD', { extraEditor: { inputProps: { inputMode: 'numeric' } } })}
        {f('fecha_documento', 'Fecha del documento')}
        {d('asunto', 'Asunto', { tipo: 'parrafo', fuerte: true, porConfirmar: !valor.asunto?.trim(),
          vacio: 'Sin asunto: escríbalo antes de registrar' })}
        {d('referencia', 'Referencia', { vacio: 'No cita nada', nota: valor.referencia ? 'lo que el documento cita' : undefined })}
      </Grupo>

      {/* A quién va dirigido (2026-11-14): lo que se nos remite para conocimiento, revisión o consideración y la
          distribución masiva en que el despacho es uno más. En la subida esto va arriba, con su confirmación. */}
      {conIngreso && (
        <Grupo titulo="Cómo llegó">
          {d('via', 'Canal de ingreso', { tipo: 'select', opciones: VIAS })}
          {d('dirigido', 'Va dirigido a', { tipo: 'select', opciones: DIRIGIDOS, vacio: 'Sin dato' })}
          {valor.dirigido === 'masivo' && (
            <Dato clave="destinatarios_total" etiqueta="Destinatarios" valor={valor.destinatarios_total} tipo="numero"
              vacio="No se sabe cuántos" extraEditor={{ inputProps: { min: 0, max: 100000 } }}
              alCambiar={(v) => alCambiar({ destinatarios_total: v === '' ? null : Math.max(0, Number(v)) })} />
          )}
        </Grupo>
      )}

      <Grupo titulo="Qué es para el despacho">
        {/* La clase es el TIPO DOCUMENTAL (la forma: oficio, memorando…) y `tipo_documental`, la MATERIA (de qué trata);
            2026-11-08, Edison: «“respuesta a un pedido de información” no es un tipo documental como oficio o memorando». */}
        {d('clase', 'Tipo documental', { tipo: 'select', opciones: CLASES })}
        {/* Categoría (2026-10-18): qué es para el despacho; «Por revisar» si la IA dudó o nadie la confirmó. */}
        <Dato clave="categoria" etiqueta="Relación" valor={valor.categoria} tipo="select" vacio="Sin clasificar"
          porConfirmar={Boolean(valor.requiere_revision) || !valor.categoria}
          texto={valor.categoria ? categoriaDe(String(valor.categoria)) : undefined}
          opciones={[{ v: '', t: 'Sin clasificar' }, ...CATEGORIAS.filter((c) => !c.vieja || c.v === valor.categoria).map((c) => ({ v: c.v, t: c.t, ayuda: c.ayuda }))]}
          // Elegirla ES confirmarla (como el canal de ingreso, 2026-11-14): la duda de la IA se va con la decisión.
          alCambiar={(v) => alCambiar({ categoria: v as DatosFicha['categoria'], requiere_revision: false })}
          bajo={!soloLectura && (
            <Chip size="small" label="Por revisar" variant={valor.requiere_revision ? 'filled' : 'outlined'}
              onClick={() => alCambiar({ requiere_revision: !valor.requiere_revision })}
              sx={{ height: 22, fontSize: 12, mt: 0.25, ...(valor.requiere_revision ? { bgcolor: PALETA.avisoFondo, color: PALETA.avisoOscuro, fontWeight: 600 } : { color: 'text.secondary' }) }} />
          )} />
        {/* Respuesta a un pedido de información de la entidad (2026-10-27): lo automático dice en qué se basó. Solo cuando
            el documento responde a un oficio nuestro (2026-11-08: si no, no es una pregunta que proceda). */}
        {(valor.categoria === 'respuesta' || Boolean(valor.pedido)) && (
          <Dato clave="pedido" etiqueta="Pedido que responde" valor={valor.pedido} tipo="select"
            vacio="No es respuesta a un pedido" texto={valor.pedido ? pedidoDe(String(valor.pedido)) : undefined}
            nota={valor.pedido && valor.pedido_senal ? `Automático: ${valor.pedido_senal}` : undefined}
            opciones={[{ v: '', t: 'No es respuesta a un pedido' }, ...PEDIDOS.map((c) => ({ v: c.v, t: c.t, ayuda: c.ayuda }))]}
            alCambiar={(v) => alCambiar({ pedido: v as Pedido | '', pedido_senal: '' })} />
        )}
        {/* La materia (de qué trata; 2026-11-07, tipologia.yml): lo que ordena el documento en sus casos y en la
            analítica. Los tipos que solo dicen la forma (oficio, memorando…) no se ofrecen: eso es el tipo documental. */}
        <Dato clave="tipo_documental" etiqueta="Materia" valor={valor.tipo_documental} tipo="select" vacio="Sin materia"
          texto={valor.tipo_documental ? (tipos?.materias?.[valor.tipo_documental] ?? tipos?.tipos[valor.tipo_documental]?.etiqueta ?? valor.tipo_documental) : undefined}
          opciones={[{ v: '', t: 'Sin materia' }, ...Object.entries(tipos?.materias ?? {}).map(([k, t]) => ({ v: k, t })),
            ...(valor.tipo_documental && !(tipos?.materias ?? {})[valor.tipo_documental]
              ? [{ v: valor.tipo_documental, t: `${tipos?.tipos[valor.tipo_documental]?.etiqueta ?? valor.tipo_documental} (anterior)` }] : [])]}
          alCambiar={(v) => alCambiar({ tipo_documental: v })} />
        {/* El lugar, en una línea (2026-12-07): eran tres cajas abiertas para un dato que casi nunca cambia. */}
        <Dato clave="lugar" etiqueta="Lugar" valor={lugar} vacio="Sin lugar"
          editor={() => (
            <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: 'repeat(3, minmax(0, 1fr))' }}>
              {(['departamento', 'provincia', 'distrito'] as const).map((k, j) => (
                <TextField key={k} size="small" fullWidth autoFocus={j === 0} label={k[0].toUpperCase() + k.slice(1)}
                  value={valor[k] ?? ''} onChange={(e) => alCambiar({ [k]: e.target.value } as Partial<DatosFicha>)} />
              ))}
            </Box>
          )} />
        {d('resumen', 'Resumen', { tipo: 'parrafo', vacio: 'Sin resumen' })}
      </Grupo>

      <Grupo titulo="La atención">
        <Dato clave="atencion" etiqueta="Qué se hace" valor={valor.atencion} tipo="select"
          texto={ATENCIONES.find((a) => a.v === valor.atencion)?.t}
          opciones={ATENCIONES.map((a) => ({ v: a.v, t: a.t, ayuda: a.ayuda }))}
          // «Responder» sin plazo: se propone el de 15 días hábiles (se cambia con un toque).
          alCambiar={(v) => {
            const atencion = v as DatosFicha['atencion']
            if (atencion === 'responder' && !valor.plazo) void ponerPlazo(15, { atencion })
            else alCambiar({ atencion })
          }} />
        {f('plazo', 'Plazo', {
          vacio: 'Sin plazo',
          porConfirmar: valor.atencion === 'responder' && !valor.plazo,
          bajo: !soloLectura && (
            <Box sx={{ display: 'flex', gap: 0.5, alignItems: 'center', flexWrap: 'wrap', mt: 0.25 }}>
              <Typography variant="caption" color="text.secondary">Desde la recepción:</Typography>
              {[7, 15].map((dias) => (
                <Chip key={dias} size="small" variant="outlined" label={calculando === dias ? '…' : `${dias} hábiles`}
                  onClick={() => void ponerPlazo(dias)} disabled={Boolean(calculando)} sx={{ height: 22, fontSize: 12 }} />
              ))}
              {valor.plazo && (
                <Chip size="small" variant="outlined" label="Sin plazo" onClick={() => alCambiar({ plazo: '' })}
                  sx={{ height: 22, fontSize: 12, color: 'text.secondary' }} />
              )}
            </Box>
          ),
        })}
        {(!sinAsignacion || equipo.length > 0) && (
          <Dato clave="responsable_id" etiqueta="Responsable" valor={valor.responsable_id} tipo="select"
            vacio="Sin responsable" texto={responsable?.nombre_completo}
            nota={responsable?.cargo || undefined}
            opciones={[{ v: '', t: 'Sin responsable' }, ...equipo.map((m) => ({ v: String(m.id), t: m.nombre_completo, ayuda: m.cargo || undefined }))]}
            alCambiar={(v) => alCambiar({ responsable_id: v === '' ? null : Number(v) })} />
        )}
        {f('fecha_recepcion', 'Fecha de recepción')}
        <Dato clave="campana" etiqueta="Campaña" valor={valor.campana} vacio="Sin campaña"
          nota={valor.campana ? undefined : 'agrupa cartas iguales de varios remitentes'}
          editor={() => (
            <Autocomplete
              freeSolo
              openOnFocus
              options={campanas}
              value={valor.campana}
              inputValue={valor.campana}
              onInputChange={(_, v) => alCambiar({ campana: v })}
              readOnly={soloLectura}
              renderInput={(p) => <TextField {...p} size="small" autoFocus label="Campaña o grupo (opcional)" />}
            />
          )} />
        {!sinAsignacion && d('nota', 'Nota interna', { tipo: 'parrafo', vacio: 'Sin nota' })}
      </Grupo>
    </FichaRevisable>
  )
}
