/**
 * LA FICHA PROPIA DE UN ANEXO, ANTES DE REGISTRAR (2026-12-07, Edison, con un envío de tres archivos: «cuando vaya
 * eligiendo el PDF en el cuadro 1, la información del cuadro 2 me debería mostrar la información respectiva; en este caso
 * solo me muestra info del documento principal, eso no está bien»).
 *
 * Es la misma decisión que ya rige el detalle desde el 2026-11-07 (`FichaArchivo`): si el visor muestra un anexo, al lado
 * van los datos DE ESE anexo, no los del principal. Aquí, en la subida, con la gramática de lectura de la ficha
 * (`FichaRevisable`): se lee, y un toque vuelve el dato su control. Lo que trae el prompt en `fichas_anexos` llega ya
 * escrito; lo que falta se completa. Lo de la recepción (canal, plazo, responsable, aviso) es del envío, no del anexo:
 * vive en el documento principal y aquí solo se dice.
 */
import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { PALETA } from '@qillqa/tiqsi'
import { Dato, FichaRevisable, Grupo } from './FichaRevisable'
import { CLASES, fechaCorta, tipologia, type FichaDeArchivo, type Tipologia } from './modelo'

export default function FichaAnexo({ valor, alCambiar, nombre, papel, vacia, alVerPrincipal }: {
  valor: FichaDeArchivo
  alCambiar: (cambio: Partial<FichaDeArchivo>) => void
  /** El nombre del archivo que se ve. */
  nombre: string
  /** Su lugar en el envío: «Anexo 2 de 3». */
  papel: string
  /** El prompt no trajo ficha de este anexo: se dice, en vez de dejar once líneas vacías sin explicación. */
  vacia: boolean
  alVerPrincipal: () => void
}) {
  const [tipos, setTipos] = useState<Tipologia | null>(null)
  useEffect(() => { tipologia().then(setTipos).catch(() => setTipos(null)) }, [])

  const d = (clave: keyof FichaDeArchivo, etiqueta: string, extra: object = {}) => (
    <Dato clave={clave} etiqueta={etiqueta} valor={valor[clave] ?? ''}
      alCambiar={(v) => alCambiar({ [clave]: v } as Partial<FichaDeArchivo>)} {...extra} />
  )

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, minWidth: 0 }}>
      <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1, flexWrap: 'wrap',
        borderLeft: '3px solid', borderColor: 'divider', pl: 1.25 }}>
        <Typography variant="body2" sx={{ fontWeight: 600, flex: '1 1 180px', minWidth: 0, wordBreak: 'break-word' }}>
          {papel}: {nombre}
        </Typography>
        <Button size="small" onClick={alVerPrincipal} sx={{ textTransform: 'none' }}>Ver el documento principal</Button>
      </Box>
      <Typography variant="caption" color="text.secondary">
        {vacia
          ? 'El resultado del prompt no trajo la ficha de este anexo. Complete lo que haga falta; se registra con el documento principal.'
          : 'Lo que el prompt leyó en este anexo. El canal, el plazo, el responsable y el aviso son del envío: están en el documento principal.'}
      </Typography>

      <FichaRevisable>
        <Grupo titulo="Qué es este anexo">
          {d('documento', 'Documento', { fuerte: true, vacio: 'Sin número', extraEditor: { placeholder: 'Informe N° 000106-2026-…' } })}
          {d('clase', 'Tipo documental', { tipo: 'select', vacio: 'Sin tipo',
            opciones: [{ v: '', t: 'Sin tipo' }, ...CLASES.map((c) => ({ v: c.v, t: c.t }))] })}
          {d('tipo_documental', 'Materia', { tipo: 'select', vacio: 'Sin materia',
            texto: valor.tipo_documental ? (tipos?.materias?.[valor.tipo_documental] ?? tipos?.tipos[valor.tipo_documental]?.etiqueta ?? valor.tipo_documental) : undefined,
            opciones: [{ v: '', t: 'Sin materia' }, ...Object.entries(tipos?.materias ?? {}).map(([v, t]) => ({ v, t }))] })}
          {d('fecha_documento', 'Fecha del documento', { tipo: 'fecha', vacio: 'Sin fecha',
            texto: fechaCorta(valor.fecha_documento ?? '') || undefined })}
        </Grupo>

        <Grupo titulo="Quién lo firma">
          {d('remitente', 'Quien firma', { fuerte: true, vacio: 'No se leyó quién firma' })}
          {d('remitente_cargo', 'Cargo', { vacio: 'Sin cargo' })}
          {d('remitente_institucion', 'Entidad', { vacio: 'Sin entidad' })}
          {d('dirigido_a', 'Dirigido a', { vacio: 'Sin destinatario' })}
        </Grupo>

        <Grupo titulo="De qué trata">
          {d('asunto', 'Asunto', { tipo: 'parrafo', fuerte: true, vacio: 'Sin asunto' })}
          {d('referencia', 'Referencia', { vacio: 'No cita nada' })}
          {d('resumen', 'Resumen', { tipo: 'parrafo', vacio: 'Sin resumen' })}
          {d('accion_requerida', 'Qué pide', { vacio: 'No pide nada' })}
          {d('plazo', 'Plazo que dice', { vacio: 'No dice plazo' })}
          {d('observaciones', 'Observaciones', { tipo: 'parrafo', vacio: 'Sin observaciones' })}
        </Grupo>
      </FichaRevisable>
      <Typography variant="caption" sx={{ color: PALETA.apagado }}>
        Esta ficha es del archivo; el recibido es uno solo.
      </Typography>
    </Box>
  )
}
