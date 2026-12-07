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
 *
 * 2026-12-07 (Edison: «una opción de pegar prompt, un solo botón que abra una ventana para pegar resultado de prompt,
 * pero para documentos específicos… así pueda actualizar datos faltantes uno por uno, cuando son demasiado extensos y no
 * fueron leídos por completo»): «Pegar para este anexo» corre el MISMO prompt de siempre sobre ESTE archivo solo. Una
 * corrida sobre un envío de cuatro documentos largos deja huecos; una sobre el anexo solo, no. Lo pegado solo llena
 * ESTA ficha (`POST /api/entradas/pegar/anexo`): ni toca el documento principal ni registra nada.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import ContentPasteIcon from '@mui/icons-material/ContentPaste'
import { PALETA } from '@qillqa/tiqsi'
import { Dato, FichaRevisable, Grupo } from './FichaRevisable'
import { CLASES, fechaCorta, tipologia, type FichaDeArchivo, type Tipologia } from './modelo'

export default function FichaAnexo({ valor, alCambiar, nombre, papel, vacia, alVerPrincipal, alPegar, alCopiarPrompt }: {
  valor: FichaDeArchivo
  alCambiar: (cambio: Partial<FichaDeArchivo>) => void
  /** El nombre del archivo que se ve. */
  nombre: string
  /** Su lugar en el envío: «Anexo 2 de 3». */
  papel: string
  /** El prompt no trajo ficha de este anexo: se dice, en vez de dejar once líneas vacías sin explicación. */
  vacia: boolean
  alVerPrincipal: () => void
  /** Lee el resultado del prompt corrido sobre ESTE archivo y devuelve sus avisos; lanza si no es el formato. */
  alPegar: (texto: string) => Promise<string[]>
  /** Copia al portapapeles el prompt de recepción (el mismo de siempre) y devuelve qué decirle a la persona. */
  alCopiarPrompt: () => Promise<string>
}) {
  const [tipos, setTipos] = useState<Tipologia | null>(null)
  useEffect(() => { tipologia().then(setTipos).catch(() => setTipos(null)) }, [])
  const [pegando, setPegando] = useState(false)
  const [texto, setTexto] = useState('')
  const [leyendo, setLeyendo] = useState(false)
  const [error, setError] = useState('')
  const [dicho, setDicho] = useState('')
  const [copiado, setCopiado] = useState('')

  const aplicar = async () => {
    setLeyendo(true)
    setError('')
    try {
      const avisos = await alPegar(texto)
      setPegando(false)
      setTexto('')
      setDicho(avisos.length ? avisos.join(' · ') : 'Aplicado a la ficha de este anexo.')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo leer el resultado.')
    } finally {
      setLeyendo(false)
    }
  }

  // Cuántos datos del NÚCLEO del anexo quedaron sin leer. Las de relleno (referencia, plazo, observaciones) no cuentan:
  // un anexo puede no citar nada ni pedir nada y estar completo. Con la mitad en blanco, el envío fue demasiado largo
  // para una sola corrida y lo que corresponde es correr el prompt sobre este archivo solo (2026-12-07).
  const NUCLEO: (keyof FichaDeArchivo)[] = ['documento', 'clase', 'fecha_documento', 'remitente', 'remitente_cargo',
    'remitente_institucion', 'dirigido_a', 'asunto', 'resumen']
  const faltan = NUCLEO.filter((c) => !String(valor[c] ?? '').trim()).length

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
        <Button size="small" startIcon={<ContentPasteIcon />} onClick={() => { setPegando(true); setDicho(''); setError('') }}
          sx={{ textTransform: 'none' }}>Pegar para este anexo</Button>
        <Button size="small" onClick={alVerPrincipal} sx={{ textTransform: 'none' }}>Ver el documento principal</Button>
      </Box>
      <Typography variant="caption" color="text.secondary">
        {vacia
          ? 'El resultado del prompt no trajo la ficha de este anexo. Córralo aparte con «Pegar para este anexo», o complete lo que haga falta; se registra con el documento principal.'
          : faltan >= 5
            ? `Quedaron ${faltan} datos sin leer en este anexo. Si el envío era largo, la corrida del conjunto no llegó hasta aquí: córralo aparte con «Pegar para este anexo».`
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

      {/* La mini ventana del pegado por anexo: el mismo prompt, corrido sobre este archivo solo. */}
      <Dialog open={pegando} onClose={() => !leyendo && setPegando(false)} fullWidth maxWidth="sm">
        <DialogTitle sx={{ pb: 0.5 }}>Pegar el resultado de este anexo</DialogTitle>
        {leyendo && <LinearProgress />}
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5, overflowWrap: 'anywhere' }}>
            Corra el prompt de recepción sobre <b>{nombre}</b> solo y pegue aquí su resultado. Es el mismo prompt de
            siempre: lo que cambia es que lo lee un documento a la vez, para que no queden huecos cuando el envío es
            largo. Solo llena esta ficha; el documento principal y los demás anexos no se tocan.
          </Typography>
          {error && <Alert severity="error" sx={{ mb: 1.5 }}>{error}</Alert>}
          {copiado && <Alert severity="success" sx={{ mb: 1.5 }} onClose={() => setCopiado('')}>{copiado}</Alert>}
          <TextField multiline minRows={6} fullWidth autoFocus value={texto} onChange={(e) => setTexto(e.target.value)}
            placeholder="Pegue aquí el bloque que devolvió la IA…" />
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => void alCopiarPrompt().then(setCopiado)} sx={{ mr: 'auto', textTransform: 'none' }}>
            Copiar el prompt
          </Button>
          <Button onClick={() => setPegando(false)} disabled={leyendo}>Cancelar</Button>
          <Button variant="contained" onClick={() => void aplicar()} disabled={leyendo || !texto.trim()}>Aplicar</Button>
        </DialogActions>
      </Dialog>
      {dicho && <Alert severity="info" onClose={() => setDicho('')} sx={{ mt: 0.5 }}>{dicho}</Alert>}
    </Box>
  )
}
