/**
 * SUBIR DOCUMENTOS RECIBIDOS (2026-10-06): arrastrar o elegir uno o varios PDF (Word e
 * imágenes se pasan a PDF) → el servidor lee cada uno y propone su FICHA (n.º STD,
 * remitente, fecha, asunto, atención, plazo) → se revisa y corrige aquí, con el PDF a la
 * vista → «Registrar». Solo el MISMO archivo (también dentro del lote) es un duplicado y no se registra; el mismo n.º STD es el
 * mismo envío, y lo de mismo contenido u otra versión se avisa para que la persona decida (2026-11-07, punku/duplicados.py).
 *
 * Varios archivos (2026-10-31, Edison: «llegan 3, 4, 5 o más, y deben estar en un solo lugar»): los que llegan juntos son,
 * de entrada, UN documento: el primero es el principal y los demás sus anexos (se reordenan y se describen); un toque los
 * separa en documentos distintos. Los archivos del MISMO trámite del STD nunca se parten en varios recibidos, aunque el
 * resultado del prompt los liste como documentos aparte (2026-12-03, svc.documentos_a_anexos): el servidor los devuelve
 * como anexos con su ficha, y si una persona los separa a mano, se avisa y se ofrece juntarlos.
 *
 * El resultado del prompt se pega y se aplica solo (PegadoDirecto); si quedó sin aplicar, se aplica al registrar, y si no
 * se reconoce, se dice por qué y no se registra nada.
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import Button from '@mui/material/Button'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import Alert from '@mui/material/Alert'
import Checkbox from '@mui/material/Checkbox'
import Chip from '@mui/material/Chip'
import Collapse from '@mui/material/Collapse'
import Tabs from '@mui/material/Tabs'
import Tab from '@mui/material/Tab'
import LinearProgress from '@mui/material/LinearProgress'
import TextField from '@mui/material/TextField'
import MenuItem from '@mui/material/MenuItem'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import FormControlLabel from '@mui/material/FormControlLabel'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward'
import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward'
import PictureAsPdfOutlinedIcon from '@mui/icons-material/PictureAsPdfOutlined'
import { ErrorApi, PALETA, VisorPdf, api, subirArchivo } from '@qillqa/tiqsi'
import { origenDePegado, proponerEvento, registrarPegado, type MiembroEquipo, type PegadoAplicado } from './apoyo'
import PegadoDirecto, { copiarPromptRecibido, type EstadoPegado } from './PegadoDirecto'
import { formatoPegado } from './lectura'
import { campoImpreso, porQuePreguntarImpreso } from './impreso'
import { Segmentado } from './estilo'
import FormularioFicha from './FormularioFicha'
import PropuestaEvento, { cuandoDe } from './PropuestaEvento'
import { fichaDeLoLeido, ordenDeLlegada, principalDelEnvio } from './envio'
import { DIRIGIDOS, VIAS, atencionDe, datosDe, fechaCorta, type Perteneciente, type Analizado, type DatosFicha, type EventoPropuesto, type FichaDeArchivo, type Parentesco, type PropuestasEntrada } from './modelo'
import { ACEPTA, formatoLegible } from './ArchivosRecibido'
import IngresoRegistro from './IngresoRegistro'
import { BotonFotografiar } from './FotografiarPaginas'
import { BotonEscanear } from './EscaneosPorRevisar'
import RemitenteRegistro from './RemitenteRegistro'
import FichaAnexo from './FichaAnexo'
import AvisoPrevio from './AvisoPrevio'
import { calibrePorOmision, libroOfrecido, lineaBiblioteca } from './biblioteca'
import { extraConAviso, ingresoPorConfirmar, lineaDescargas, type AjusteAviso, type ResultadoDescarga } from './registro'

/** Cómo llega el pegado a la subida (entrada doble, fase 9.5): la caja abierta en la primera
 *  ficha y, si viene del chat (`?pegar=<id>`), el texto ya puesto y leído. */
export interface PegadoEnSubida {
  abrir: boolean
  texto?: string
}

/** ¿Es un escaneo sin texto al que no se le pegó el resultado del prompt ni se le escribió el remitente? */
const sinResultado = (f: Fila): boolean => Boolean(f.a.ficha?.sin_texto && !f.anexoDe && !f.pegado && !f.textoPegado.trim() && !f.datos?.remitente?.trim() && !f.a.error && !f.a.duplicado)

const GRADOS: Parentesco['grado'][] = ['identico', 'mismo_contenido', 'version', 'mismo_envio', 'relacionado']

/** Suma a lo analizado los parentescos que llegan después (del prompt o de «Buscar parecidos por texto», 2026-11-09): uno
 *  por recibido, el más grave, sin repetir. → el analizado y si apareció uno nuevo que pide confirmar. */
const conParentescos = (a: Analizado, nuevos?: Parentesco[]): [Analizado, boolean] => {
  if (!nuevos?.length) return [a, false]
  const antes = a.parentescos ?? []
  const clave = (p: Parentesco) => `${p.id ?? p.nombre}`
  const todos = [...antes, ...nuevos].sort((x, y) => GRADOS.indexOf(x.grado) - GRADOS.indexOf(y.grado) || y.semejanza - x.semejanza)
  const unicos = todos.filter((p, k) => todos.findIndex((q) => clave(q) === clave(p)) === k).slice(0, 5)
  const pide = unicos.some((p) => p.confirmar && p.id !== null && !antes.some((q) => clave(q) === clave(p) && q.confirmar))
  return [{ ...a, parentescos: unicos }, pide]
}

/** ¿Se puede registrar (leída, sin error ni duplicado)? */
const valida = (f: Fila): boolean => Boolean(f.datos && f.a.token && !f.a.error && !f.a.duplicado)

/** La respuesta de `POST /api/entradas/pegar` que usa la subida. */
interface RespuestaPegar {
  lectura: { tipo: string; version: number | null; fuente: string; avisos: string[] }
  campos: Record<string, unknown>
  propuestas?: PropuestasEntrada & { reparto?: number[][] }
  /** Los OTROS documentos del envío (esquema v8, 2026-11-03), cada uno leído con sus cruces. */
  documentos?: (Omit<RespuestaPegar, 'documentos'> & { archivos: string[]; error?: string })[]
}

/** Las claves de la respuesta que van a la ficha (las del formulario y el vínculo con nuestro documento). */
const clavesFicha = (campos: Record<string, unknown>, datos: DatosFicha): string[] =>
  Object.keys(campos).filter((k) => k in datos || k === 'responde_a_documento_id' || k === 'responde_a_propuesto' || k === 'responde_a_motivo' || k === 'requiere_revision')

/** ¿El resultado pegado es de otro documento? (2026-11-17, REC-2026-00224) */
const esAjeno = (e: unknown): boolean =>
  e instanceof ErrorApi && (e.detalle as { codigo?: string } | null)?.codigo === 'pegado_ajeno'

/** El motivo de un pegado que no se reconoce, en una frase (el primero de los errores del lector). */
const motivoPegado = (e: unknown): string => {
  const d = e instanceof ErrorApi ? (e.detalle as { codigo?: string; errores?: string[] } | null) : null
  if (d?.codigo === 'pegado_invalido' || d?.codigo === 'pegado_ajeno') return d.errores?.[0] ?? 'No se reconoció el formato.'
  return e instanceof Error ? e.message : 'No se pudo leer lo pegado.'
}

interface Fila {
  a: Analizado
  datos: DatosFicha | null
  registrar: boolean
  abierta: boolean
  /** La caja de pegado abierta de entrada (primera fila de una subida «desde el prompt»). */
  pegarAbierto?: boolean
  /** Texto del chat que se lee solo en esa caja. */
  textoInicial?: string
  /** El resultado del prompt pegado y aplicado a la ficha (constancia tras registrar). */
  pegado: PegadoAplicado | null
  /** Lo pegado en la caja (aplicado o no) y cómo va (2026-10-31: pegar es aplicar). */
  textoPegado: string
  estadoPegado: EstadoPegado
  /** Qué contiene, cuando es un anexo de un envío con varios archivos. */
  descripcion: string
  /** Evento que propone el pegado; se crea al registrar si `crearEvento`. */
  evento: EventoPropuesto | null
  /** Si el evento ya está en la Agenda, se vincula a ese en vez de crearlo. */
  existente: PropuestasEntrada['evento_existente']
  crearEvento: boolean
  /** Lo que el documento cambia en la Agenda (2026-11-11) y, si hay que elegir, la actividad elegida (su `clave`). */
  cambio?: PropuestasEntrada['agenda_cambio']
  eleccion?: string | null
  /** Es un anexo del documento de otra fila (su token): se registra con ella (varios documentos, 2026-11-03). */
  anexoDe?: string | null
  /** Lo que el pegado trajo además de los campos (2026-11-07): códigos, lo demás de la ficha y la ficha de cada anexo. */
  propuestas?: PropuestasEntrada | null
  /** La ficha propia de este archivo cuando es un anexo (de `fichas_anexos`). */
  fichaPropia?: FichaDeArchivo | null
  /** «Buscar parecidos por texto» (opcional, 2026-11-09): cómo va. */
  porTexto?: 'buscando' | 'hecho' | 'nada' | 'error'
  /** ¿Se recibió impreso? (2026-11-11): lo que respondió la persona; sin elegir, «No». */
  impreso?: boolean
  /** En el celular, qué se ve: la ficha o el documento (2026-11-14). */
  vista?: 'datos' | 'documento'
  /** El canal y el destino que propuso el prompt, ya confirmados por la persona, y la finalidad de lo que se nos remite. */
  ingresoConfirmado?: boolean
  finalidad?: string
  /** Lo que la persona ajustó del aviso al chat y a Telegram (2026-11-14). */
  aviso?: AjusteAviso
  /** La norma que ya está en la biblioteca (2026-11-18): el libro de Calibre al que se enlaza; null, guardar la copia. */
  calibre?: number | null
}

/**
 * QUIÉN ENVÍA, de `propuestas.ficha_extra` a los campos de la ficha (2026-12-07, Edison: «las opciones de arriba deberían
 * mostrarme las opciones completas que entrega el resultado del prompt»). La entidad del membrete, el tipo de remitente y
 * su sede viven en `ficha_extra`, pero la ficha los edita como campos suyos: la API los recibe así (`_campos_remitente`) y
 * los vuelve a guardar donde van. Siempre las tres claves, aunque estén vacías: vaciar una la borra.
 */
const quienEnvia = (extra: Record<string, unknown> | null | undefined): Partial<DatosFicha> => ({
  remitente_institucion: String((extra ?? {}).remitente_institucion ?? ''),
  remitente_tipo: String((extra ?? {}).remitente_tipo ?? ''),
  remitente_departamento: String((extra ?? {}).remitente_departamento ?? ''),
})

/** ¿La persona corrigió lo que el prompt dijo de quién envía? Entonces es suyo: el tipo pasa a confianza alta. */
const quienEnviaDicho = (f: Fila): Record<string, 'persona'> => {
  const propuesto = quienEnvia(f.propuestas?.ficha_extra)
  return Object.fromEntries((Object.keys(propuesto) as (keyof DatosFicha)[])
    .filter((k) => String(f.datos?.[k] ?? '') !== String(propuesto[k] ?? ''))
    .map((k) => [k, 'persona' as const]))
}

/** Por qué se pregunta si llegó impreso ('' si no se pregunta). */
const motivoImpreso = (f: Fila): string =>
  porQuePreguntarImpreso({ parece_escaneo: f.a.ficha?.parece_escaneo, via: f.datos?.via, preguntar_impreso: f.propuestas?.preguntar_impreso })

const filaDe = (a: Analizado, abierta: boolean): Fila => ({
  a,
  datos: a.ficha ? datosDe(a.ficha) : null,
  // Lo que se parece a algo ya registrado (mismo contenido, otra versión) espera a que la persona decida (2026-11-07).
  registrar: !a.error && !a.duplicado && !(a.parentescos ?? []).some((p) => p.confirmar && p.id !== null),
  abierta,
  // El documento a la vista junto a la ficha (2026-11-14, Edison: «para comparar los datos que leyó el prompt con el
  // documento»); en el celular, con el interruptor «Datos · Documento».
  pegado: null,
  textoPegado: '',
  estadoPegado: { fase: 'vacio' },
  descripcion: '',
  evento: null,
  existente: null,
  crearEvento: false,
  // El mismo archivo que ya está en la biblioteca se enlaza solo (2026-11-18); la misma norma con otro archivo, lo elige la persona.
  calibre: calibrePorOmision(a),
})

/** Lo que se acepta al soltar: PDF, Word e imágenes (el servidor pasa a PDF lo que no lo es). */
// Todo lo que recibe la Mesa de Partes (2026-11-07, punku/formatos.py; la secretaria: «los Excel no los está reconociendo»).
export const ADMITIDOS = /\.(pdf|docx?|odt|rtf|xlsx|xlsm|xls|ods|csv|pptx?|odp|txt|md|jpe?g|png|webp|tiff?|bmp|gif)$/i

/** Zona para soltar PDF (o tocar y elegirlos: en el celular no hay arrastre). */
export function ZonaSoltar({ alElegir, compacta = false }: { alElegir: (f: File[]) => void; compacta?: boolean }) {
  const [encima, setEncima] = useState(false)
  const entrada = (
    <input
      type="file"
      hidden
      multiple
      accept={ACEPTA}
      onChange={(e) => {
        alElegir(Array.from(e.target.files ?? []))
        e.target.value = ''
      }}
    />
  )
  const soltar = {
    onDragOver: (e: React.DragEvent) => {
      e.preventDefault()
      setEncima(true)
    },
    onDragLeave: () => setEncima(false),
    onDrop: (e: React.DragEvent) => {
      e.preventDefault()
      setEncima(false)
      alElegir(Array.from(e.dataTransfer.files).filter((f) => ADMITIDOS.test(f.name)))
    },
  }
  // Con los archivos ya subidos (2026-11-15, Edison: «ya subí los archivos; ya solo debe ser sutil para no ocupar mucho
  // espacio»): una línea fina para sumar otro, que también recibe lo que se suelta.
  if (compacta) {
    return (
      <Box component="label" {...soltar}
        sx={{ display: 'flex', alignItems: 'center', gap: 0.75, px: 1.25, py: 0.5, minHeight: 36, borderRadius: 1.5, cursor: 'pointer',
          border: '1px dashed', borderColor: encima ? 'primary.main' : 'divider', bgcolor: encima ? PALETA.guindaSuave : 'transparent',
          color: 'text.secondary', transition: 'all .15s', '&:hover': { borderColor: PALETA.bordeFuerte } }}>
        <UploadFileOutlinedIcon sx={{ fontSize: 18 }} />
        <Typography variant="caption" sx={{ fontWeight: 600 }}>Sumar archivos</Typography>
        <Typography variant="caption" sx={{ display: { xs: 'none', sm: 'inline' } }}>· arrastre aquí o toque para elegir</Typography>
        {entrada}
      </Box>
    )
  }
  return (
    <Box
      component="label"
      {...soltar}
      sx={{
        display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
        gap: 1, p: 4, borderRadius: 2, cursor: 'pointer', textAlign: 'center',
        border: '2px dashed', borderColor: encima ? 'primary.main' : PALETA.bordeFuerte,
        bgcolor: encima ? PALETA.guindaSuave : PALETA.superficieTenue, transition: 'all .15s',
      }}
    >
      <UploadFileOutlinedIcon sx={{ fontSize: 40, color: 'primary.main' }} />
      <Box>
        <Typography sx={{ fontWeight: 600, fontSize: 16 }}>Arrastre aquí los documentos recibidos</Typography>
        <Typography variant="caption" color="text.secondary">
          o toque para elegirlos · PDF, Word, Excel, CSV, PowerPoint, fotos y escaneos · se conserva el original · el n.º STD se lee del nombre
        </Typography>
      </Box>
      {entrada}
    </Box>
  )
}

export default function SubirEntradas({
  abierto,
  archivos,
  equipo,
  campanas,
  alCerrar,
  alTerminar,
  pegado = null,
  escaneo = null,
}: {
  abierto: boolean
  /** PDF ya elegidos (soltados sobre la página). */
  archivos: File[]
  /** Pegado que acompaña a esta subida: va a la primera ficha que se lea. */
  pegado?: PegadoEnSubida | null
  /** El escaneo del teléfono por revisar con que se abre (2026-12-21): el servidor ya lo tiene, no se vuelve a subir. */
  escaneo?: number | null
  equipo: MiembroEquipo[]
  campanas: string[]
  alCerrar: () => void
  /** `nota`: lo que pasó con el archivo de Descargas (2026-11-14), para decirlo junto al «registrado». */
  alTerminar: (creadas: number[], nota?: string) => void
}) {
  const tema = useTheme()
  const celular = useMediaQuery(tema.breakpoints.down('sm'))
  const navegar = useNavigate()
  const [filas, setFilas] = useState<Fila[]>([])
  // Lo último de `filas`, para leerlo después de un `await` (aplicar el pegado y registrar).
  const filasRef = useRef<Fila[]>([])
  filasRef.current = filas
  // Varios archivos que llegan juntos: un documento con sus anexos (por omisión) o documentos distintos.
  const [unEnvio, setUnEnvio] = useState(true)
  const [analizando, setAnalizando] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  // Escaneos sin el resultado del prompt (2026-10-28, Edison: dos oficios escaneados quedaron «Remitente sin
  // identificar» porque se registraron sin pegar el resultado): antes de registrar, se pregunta.
  const [confirmarEscaneos, setConfirmarEscaneos] = useState(false)
  const [resultado, setResultado] = useState<{ creadas: number[]; duplicadas: { nombre: string; motivo: string }[] } | null>(null)
  const [campanaLote, setCampanaLote] = useState('')
  const [responsableLote, setResponsableLote] = useState<number | ''>('')
  // Lo que dijo el último reparto de varios documentos (2026-11-03).
  const [avisoReparto, setAvisoReparto] = useState('')
  // La respuesta de la IA pegada ANTES de subir los PDF (2026-11-03: «Pegar la respuesta» abría la subida sin caja y lo
  // pegado se perdía): se guarda aquí, se ve, y se aplica sola en cuanto se leen los PDF.
  const [respuestaAntes, setRespuestaAntes] = useState('')
  // El pegado que espera a que su fila exista para aplicarse (en vez de un `setTimeout` que a veces llegaba antes).
  const [porAplicar, setPorAplicar] = useState<{ i: number; texto: string } | null>(null)
  // El pegado pendiente se gasta en la primera fila que aparezca.
  const pegadoPendiente = useRef<PegadoEnSubida | null>(null)
  // En un envío, el archivo que se ve junto a la ficha (2026-11-14): el principal, o el que se toque en la lista.
  const [visorToken, setVisorToken] = useState<string | null>(null)
  // Registrar sin confirmar el canal y el destino que propuso el prompt: se pregunta una vez (2026-11-14).
  const [confirmarIngreso, setConfirmarIngreso] = useState(false)
  // Lo sumado a un recibido ya registrado («Agregar a REC-…», 2026-11-14).
  const [sumado, setSumado] = useState('')
  // El archivo de Descargas a la papelera tras registrar (2026-11-14, punku/descargas.py): solo si el servidor puede (la
  // computadora donde corre Qillqa); el interruptor se recuerda en este navegador.
  const [descargasDisponible, setDescargasDisponible] = useState(false)
  const [papelera, setPapeleraEstado] = useState<boolean>(() => {
    try { return localStorage.getItem('punku_papelera_descargas') !== '0' } catch { return true }
  })
  const setPapelera = (v: boolean) => { setPapeleraEstado(v); try { localStorage.setItem('punku_papelera_descargas', v ? '1' : '0') } catch { /* sin almacenamiento */ } }

  const validas = filas.filter(valida)
  const agrupar = unEnvio && validas.length > 1
  // En un envío, la ficha y el pegado son los del principal (el primero de los válidos).
  const principal = agrupar ? filas.indexOf(validas[0]) : -1

  const cambiar = (i: number, cambio: Partial<Fila>) => setFilas((fs) => fs.map((f, j) => (j === i ? { ...f, ...cambio } : f)))

  /**
   * LA FICHA PROPIA DE UN ARCHIVO DEL ENVÍO (2026-12-08, Edison: «los anexos no tienen datos, o sea no lee el resultado
   * del prompt adecuadamente»): la suya (`fichas_anexos`, o lo pegado para ese anexo), y si no la tiene, lo que el
   * RESULTADO DEL PROMPT dejó en su fila cuando se leyó como documento aparte (`repartir`). Así, juntar en un solo
   * recibido lo que el prompt listó como documentos distintos no borra lo leído de cada uno.
   *
   * La ficha automática del PDF no cuenta: no es lo que el prompt leyó, y el aviso «el resultado no trajo la ficha de
   * este anexo» tiene que seguir saliendo cuando de verdad no la trajo.
   */
  const fichaDeArchivo = (f: Fila): FichaDeArchivo =>
    (f.pegado ? fichaDeLoLeido(f.fichaPropia, f.datos, f.propuestas?.ficha_extra) : (f.fichaPropia ?? {})) as FichaDeArchivo

  /** Juntar los archivos en UN recibido: el que remite a los demás encabeza, por la clase que el prompt leyó de cada
   *  uno (2026-12-08); si no se leyó ninguna, se quedan como están. Solo al JUNTARLOS: tocar el chip ya elegido no
   *  deshace el orden que alguien puso con las flechas. */
  const juntarEnUnEnvio = () => {
    if (unEnvio) return
    setUnEnvio(true)
    setFilas((fs) => {
      const pos = fs.filter(valida).map((f) => fs.indexOf(f))
      const k = pos.length > 1 ? principalDelEnvio(pos.map((i) => fichaDeArchivo(fs[i]))) : 0
      if (k <= 0) return fs
      const n = [...fs]
      ;[n[pos[0]], n[pos[k]]] = [n[pos[k]], n[pos[0]]]
      return n
    })
  }

  /** Lee el resultado del prompt y lo aplica a la ficha de la fila `i`; → si se aplicó. Nunca falla en silencio. */
  /** El resultado del prompt corrido sobre UN anexo (2026-12-07): llena SOLO su ficha, sin tocar el envío. Devuelve los
   *  avisos del servidor; lanza si el texto no es el formato, y la ventana lo dice. */
  const pegarEnAnexo = async (i: number, fila: Fila, texto: string): Promise<string[]> => {
    const r = await api<{ ficha: FichaDeArchivo; avisos: string[] }>('/api/entradas/pegar/anexo', {
      method: 'POST', body: JSON.stringify({ texto, nombre: fila.a.nombre }),
    }).catch((e) => { throw new Error(motivoPegado(e)) })
    // Lo pegado MANDA sobre lo que trajo la corrida del envío, que es justo lo que se viene a corregir; lo que el
    // resultado no trae se queda como estaba, para no borrar lo que una persona ya escribió a mano (ni lo que se leyó
    // de este archivo como documento aparte, 2026-12-08).
    cambiar(i, { fichaPropia: { ...fichaDeArchivo(fila), ...r.ficha } })
    return r.avisos ?? []
  }

  const aplicarPegado = async (i: number, texto: string): Promise<boolean> => {
    const f = filasRef.current[i]
    if (!f?.datos || !texto.trim()) return false
    cambiar(i, { textoPegado: texto, estadoPegado: { fase: 'leyendo' } })
    const grupo = unEnvio ? filasRef.current.filter(valida) : []
    const anexos = grupo.length > 1 && grupo[0] === f ? grupo.slice(1) : []
    try {
      const r = await api<RespuestaPegar>('/api/entradas/pegar', {
        method: 'POST', body: JSON.stringify({ texto, actual: f.datos, anexos: anexos.map((x) => x.a.nombre), nombre: f.a.nombre, token: f.a.token ?? '',
          // Los archivos de los anexos (2026-11-18): si el resultado se lee en uno de ellos, ese pasa a ser el principal.
          tokens_anexos: anexos.map((x) => x.a.token ?? ''),
          envio: filasRef.current.filter(valida).map((x) => x.a.nombre) }),
      })
      // Varios documentos distintos en el envío (esquema v8): cada uno a su fila, con sus anexos.
      if (r.documentos?.length) {
        repartir(r, texto, f)
        return true
      }
      const p = r.propuestas
      // El prompt dice cuál es el principal (esquema v7, 2026-10-31): si es otro, ese pasa adelante con la ficha del pegado
      // y el de ahora queda como anexo, con su descripción.
      const nuevo = p?.principal_indice ? anexos[p.principal_indice - 1] ?? null : null
      const destino = nuevo ?? f
      const quedan = nuevo ? [f, ...anexos.filter((x) => x !== nuevo)] : anexos
      const claves = clavesFicha(r.campos, f.datos)
      const datos = { ...(destino.datos ?? f.datos), ...quienEnvia(p?.ficha_extra),
        ...Object.fromEntries(claves.map((k) => [k, r.campos[k]])) } as DatosFicha
      const resumen = [datos.remitente, datos.documento, p?.responde_a ? `responde a ${p.responde_a.numero}` : '',
        p?.responde_a_propuesto && !p.responde_a ? `¿responde a ${p.responde_a_propuesto.numero}?` : '',
        nuevo ? `principal: ${nuevo.a.nombre}` : '',
        anexos.length && p?.anexos_descripciones ? `${quedan.length} anexo(s) descrito(s)` : ''].filter(Boolean).join(' · ')
      const avisos = [...r.lectura.avisos,
        ...(p?.duplicado ? [`Mismo trámite STD ${p.duplicado.std_numero} que «${p.duplicado.asunto}» (no es un duplicado).`] : []),
        ...(p?.sin_asunto ? ['Sin asunto: complételo; la ficha queda «Por revisar».'] : p?.requiere_revision ? ['La categoría no está clara: la ficha queda «Por revisar».'] : [])]
      // Por su token (las filas se reemplazan mientras se lee): quién recibe la ficha, quién era el principal, los anexos.
      const tok = (x: Fila) => x.a.token ?? x.a.nombre
      const tokDestino = tok(destino)
      const tokAntes = tok(f)
      const tokQuedan = quedan.map(tok)
      setFilas((fs) => {
        const hechas = fs.map((x): Fila => {
        if (tok(x) === tokDestino) {
          // Lo registrado que se le parece por los metadatos del prompt (2026-11-09): si pide confirmar, se desmarca.
          const [a, pide] = conParentescos(x.a.ficha ? { ...x.a, ficha: { ...x.a.ficha, avisos: [] } } : x.a, p?.parentescos)
          return {
            ...x, datos, registrar: x.registrar && !pide,
            // Aplicado el pegado, los avisos de la ficha automática («el asunto sale del nombre…») ya no valen.
            a,
            pegado: { tipo: r.lectura.tipo, version: r.lectura.version, fuente: r.lectura.fuente, texto, campos_propuestos: r.campos, aceptadas: new Set(claves), rechazadas: [] },
            textoPegado: texto,
            estadoPegado: { fase: 'aplicado', mensaje: `Aplicado a la ficha${resumen ? `: ${resumen}` : ''}.`, avisos },
            evento: p?.evento ?? null, existente: p?.evento_existente ?? null, crearEvento: Boolean(p?.evento),
            cambio: p?.agenda_cambio ?? null, eleccion: null,
            descripcion: '', propuestas: p ?? null, fichaPropia: null,
            // El canal y el destino del prompt se confirman de nuevo con cada pegado (2026-11-14); el aviso vuelve a la regla.
            ingresoConfirmado: false, finalidad: p?.ingreso?.finalidad ?? '', aviso: {},
          }
        }
        // El principal de antes deja la ficha del pegado: ahora es un anexo más.
        const base = nuevo && tok(x) === tokAntes ? { ...x, pegado: null, textoPegado: '', estadoPegado: { fase: 'vacio' } as EstadoPegado, evento: null, existente: null, crearEvento: false, cambio: null, eleccion: null, propuestas: null } : x
        const k = tokQuedan.indexOf(tok(x))
        const desc = k >= 0 ? p?.anexos_descripciones?.[k] : ''
        // La ficha propia del anexo, si el prompt la trajo (esquema v9, `fichas_anexos`).
        const propia = k >= 0 ? p?.fichas_anexos?.[k] : undefined
        const conFicha = propia && Object.keys(propia).length ? { ...base, fichaPropia: propia } : base
        return desc && !conFicha.descripcion ? { ...conFicha, descripcion: desc } : conFicha
        })
        if (!nuevo) return hechas
        // El nuevo principal ocupa el lugar del de antes (y al revés).
        const a = fs.findIndex((x) => tok(x) === tokAntes)
        const b = fs.findIndex((x) => tok(x) === tokDestino)
        if (a < 0 || b < 0) return hechas
        const n = [...hechas]
        ;[n[a], n[b]] = [n[b], n[a]]
        return n
      })
      return true
    } catch (e) {
      cambiar(i, { textoPegado: texto, estadoPegado: { fase: 'error', mensaje: motivoPegado(e), ajeno: esAjeno(e) } })
      return false
    }
  }

  /** Varios documentos en un envío (esquema v8, 2026-11-03; Edison: «ese señor ha enviado oficios, memorandos, informes: el
   *  prompt debe reconocer cada documento y registrarlo con sus datos»): cada documento va a la fila de su primer archivo,
   *  con su ficha; sus demás archivos quedan como sus anexos. Pasa a «Documentos distintos». */
  const repartir = (r: RespuestaPegar, texto: string, origen: Fila) => {
    const vs = filasRef.current.filter(valida)
    const tok = (x: Fila) => x.a.token ?? x.a.nombre
    const docs = [{ campos: r.campos, propuestas: r.propuestas, lectura: r.lectura, archivos: [] as string[], error: '' }, ...(r.documentos ?? []).map((d) => ({ ...d, error: d.error ?? '' }))]
    const reparto = r.propuestas?.reparto ?? []
    const asignados: { tok: string; k: number; anexos: string[] }[] = []
    const sueltos: string[] = []
    docs.forEach((d, k) => {
      const idx = (reparto[k] ?? []).filter((j) => vs[j] && !asignados.some((s) => s.tok === tok(vs[j]) || s.anexos.includes(tok(vs[j]))))
      if (!idx.length && k === 0 && !asignados.some((s) => s.tok === tok(origen))) idx.push(vs.indexOf(origen))
      const nombre = String(d.campos?.documento ?? d.campos?.asunto ?? `el documento ${k + 1}`)
      if (d.error) { sueltos.push(`${nombre}: ${d.error}`); return }
      if (!idx.length || idx[0] < 0) { sueltos.push(`${nombre}: no casó con ningún archivo; súbalo o regístrelo aparte`); return }
      asignados.push({ tok: tok(vs[idx[0]]), k, anexos: idx.slice(1).map((j) => tok(vs[j])) })
    })
    setUnEnvio(false)
    const libres = vs.map(tok).filter((t) => !asignados.some((s) => s.tok === t || s.anexos.includes(t)))
    setFilas((fs) => fs.map((x): Fila => {
      const a = asignados.find((s) => s.tok === tok(x))
      if (a && x.datos) {
        const d = docs[a.k]
        const claves = clavesFicha(d.campos, x.datos)
        const datos = { ...x.datos, ...quienEnvia(d.propuestas?.ficha_extra),
          ...Object.fromEntries(claves.map((c) => [c, d.campos[c]])) } as DatosFicha
        const avisos = [...(d.lectura?.avisos ?? []), ...(d.propuestas?.duplicado ? [`Mismo trámite STD ${d.propuestas.duplicado.std_numero} que «${d.propuestas.duplicado.asunto}» (no es un duplicado).`] : []),
          ...(d.propuestas?.sin_asunto ? ['Sin asunto: complételo; la ficha queda «Por revisar».'] : d.propuestas?.requiere_revision ? ['La categoría no está clara: la ficha queda «Por revisar».'] : [])]
        const [conP, pide] = conParentescos(x.a.ficha ? { ...x.a, ficha: { ...x.a.ficha, avisos: [] } } : x.a, d.propuestas?.parentescos)
        return {
          ...x, datos, registrar: !pide && !(conP.parentescos ?? []).some((q) => q.confirmar && q.id !== null), anexoDe: null,
          a: conP,
          pegado: { tipo: d.lectura?.tipo ?? 'documento-recibido', version: d.lectura?.version ?? null, fuente: d.lectura?.fuente ?? 'yaml', texto, campos_propuestos: d.campos, aceptadas: new Set(claves), rechazadas: [] },
          textoPegado: a.k === 0 ? texto : '',
          estadoPegado: { fase: 'aplicado', mensaje: `Documento ${a.k + 1} de ${docs.length} del resultado del prompt${a.anexos.length ? `, con ${a.anexos.length} anexo(s)` : ''}.`, avisos },
          evento: d.propuestas?.evento ?? null, existente: d.propuestas?.evento_existente ?? null, crearEvento: Boolean(d.propuestas?.evento),
          cambio: d.propuestas?.agenda_cambio ?? null, eleccion: null,
          propuestas: d.propuestas ?? null,
        }
      }
      const padre = asignados.find((s) => s.anexos.includes(tok(x)))
      if (padre) return { ...x, anexoDe: padre.tok, registrar: false, abierta: false }
      // Un archivo que el resultado no describe (2026-11-10, REC-2026-00110: la proposición legislativa escaneada de un
      // envío de tres quedó con la ficha automática y el nombre del archivo de asunto) queda «por revisar».
      return libres.includes(tok(x)) && x.datos ? { ...x, datos: { ...x.datos, requiere_revision: true } } : x
    }))
    const nombresLibres = vs.filter((x) => libres.includes(tok(x))).map((x) => x.a.nombre)
    setAvisoReparto(`El resultado trae ${docs.length} documentos: cada uno quedó con su ficha${sueltos.length ? `. Sin registrar: ${sueltos.join(' · ')}` : ''}`
      + `${nombresLibres.length ? `. El resultado no describe ${nombresLibres.join(', ')}: queda con la ficha automática y «por revisar»; complétela, o no lo registre si es parte de otro documento` : ''}.`)
  }

  /** Pegar en cualquier parte de la ventana (2026-11-03): si es un resultado del prompt, se lee y se aplica a la ficha de
   *  esa fila (o a la del documento, en un envío); si no, se pega como siempre. La caja del resultado lo hace sola. */
  const alPegarEnVentana = (e: React.ClipboardEvent) => {
    const texto = e.clipboardData.getData('text')
    if (formatoPegado(texto) !== 'documento-recibido' || (e.target as HTMLElement).closest?.('[data-pegado]')) return
    const fs = filasRef.current
    if (!fs.some((f) => f.datos)) {
      // Aún no hay PDF leídos: la respuesta queda guardada y se aplica al subirlos.
      e.preventDefault()
      pegadoPendiente.current = { abrir: true, texto }
      setRespuestaAntes(texto)
      return
    }
    const enFila = Number((e.target as HTMLElement).closest?.('[data-fila]')?.getAttribute('data-fila') ?? -1)
    const i = agrupar ? principal : enFila >= 0 && fs[enFila]?.datos ? enFila : fs.findIndex((f) => f.datos && !f.pegado && !f.anexoDe)
    if (i < 0) return
    e.preventDefault()
    cambiar(i, { abierta: true })
    void aplicarPegado(i, texto)
  }

  const analizar = async (lista: File[]) => {
    if (!lista.length) return
    const fd = new FormData()
    lista.forEach((f) => fd.append('archivos', f))
    await leer(() => subirArchivo<Analizado[]>('/api/entradas/analizar', fd))
  }

  /** Lo que el servidor lee de lo subido (o de un escaneo que ya tenía), a las filas de la ventana. */
  const leer = async (pedir: () => Promise<Analizado[]>) => {
    setAnalizando(true)
    setError('')
    setResultado(null)
    try {
      const r = await pedir()
      const p = pegadoPendiente.current
      let aLeer: { i: number; texto: string } | null = null
      // Fuera del actualizador (2026-11-03): React lo corre después, y `aLeer` quedaba vacío al mirarlo.
      const antes = filasRef.current
      // Los que llegan juntos, con el que remite a los demás primero (2026-11-18, Edison: la matriz de aportes quedó de
      // principal por llegar primero y el oficio que la remite, de anexo): el orden de partida; el prompt y las flechas lo corrigen.
      const llegados = antes.length ? r : ordenDeLlegada(r)
      const nuevas = llegados.map((a) => filaDe(a, r.length === 1))
      const primera = nuevas.findIndex((f) => f.datos)
      if (p && primera >= 0) {
        nuevas[primera] = { ...nuevas[primera], abierta: true, textoPegado: p.texto ?? '', estadoPegado: { fase: p.texto ? 'pendiente' : 'vacio' } }
        if (p.texto) aLeer = { i: antes.length + primera, texto: p.texto }
        pegadoPendiente.current = null
      }
      setFilas((fs) => [...fs, ...nuevas])
      // Lo que llegó del chat (o se pegó antes de subir) se lee y se aplica solo, cuando su fila ya está.
      if (aLeer) {
        setPorAplicar(aLeer)
        setRespuestaAntes('')
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudieron leer los PDF.')
    } finally {
      setAnalizando(false)
    }
  }

  // Lo soltado sobre la página entra al abrir el diálogo.
  useEffect(() => {
    if (abierto) {
      setFilas([])
      setResultado(null)
      setCampanaLote('')
      setResponsableLote('')
      setUnEnvio(true)
      setAvisoReparto('')
      setRespuestaAntes(pegado?.texto ?? '')
      setVisorToken(null)
      setSumado('')
      pegadoPendiente.current = pegado
      api<{ disponible: boolean }>('/api/entradas/descargas').then((r) => setDescargasDisponible(r.disponible)).catch(() => setDescargasDisponible(false))
      void analizar(archivos)
      if (escaneo) void leer(() => api<Analizado[]>(`/api/entradas/escaneos/${escaneo}/analizar`, { method: 'POST' }))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto])

  useEffect(() => {
    if (porAplicar && filas[porAplicar.i]?.datos) {
      const { i, texto } = porAplicar
      setPorAplicar(null)
      void aplicarPegado(i, texto)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filas, porAplicar])

  const elegidas = useMemo(() => filas.filter((f) => f.registrar && f.datos && f.a.token), [filas])

  const aplicarLote = () =>
    setFilas((fs) =>
      fs.map((f) =>
        f.datos && f.registrar
          ? {
              ...f,
              datos: {
                ...f.datos,
                ...(campanaLote.trim() ? { campana: campanaLote.trim() } : {}),
                ...(responsableLote !== '' ? { responsable_id: Number(responsableLote) } : {}),
              },
            }
          : f,
      ),
    )

  /** Sube o baja un archivo del envío entre los válidos (el primero es el principal). */
  const mover = (i: number, paso: -1 | 1) =>
    setFilas((fs) => {
      const pos = fs.filter(valida).map((f) => fs.indexOf(f))
      const k = pos.indexOf(i)
      const j = pos[k + paso]
      if (k < 0 || j === undefined) return fs
      const n = [...fs]
      ;[n[i], n[j]] = [n[j], n[i]]
      return n
    })

  /** De dónde salió cada campo: lo que la ficha automática leyó del PDF y lo aceptado del pegado. */
  const origenDe = (f: Fila): Record<string, 'documento' | 'pegado' | 'persona'> => ({
    ...Object.fromEntries(Object.entries(f.a.ficha ?? {}).filter(([k, v]) => k in (f.datos ?? {}) && v !== '' && v != null).map(([k]) => [k, 'documento' as const])),
    // El tipo de respuesta que alguien cambió antes de registrar es suyo: la pasada no lo vuelve a tocar (2026-10-27).
    ...((f.datos?.pedido ?? '') !== (f.a.ficha?.pedido ?? '') ? { pedido: 'persona' as const } : {}),
    ...(f.pegado ? origenDePegado(f.pegado.aceptadas) : {}),
    // Quién envía, corregido a mano (2026-12-07): el tipo pasa a confianza alta y no se vuelve a deducir.
    ...quienEnviaDicho(f),
  })

  /** Lo que se registra: un envío (el principal con sus anexos) o cada fila marcada. */
  const aRegistrar = (fs: Fila[]): Fila[] => (unEnvio && fs.filter(valida).length > 1 ? fs.filter(valida).slice(0, 1) : fs.filter((f) => f.registrar && f.datos && f.a.token && !f.anexoDe))

  const registrar = async () => {
    setGuardando(true)
    setError('')
    try {
      // Lo pegado y no aplicado se aplica antes de guardar; si no se reconoce, no se registra nada.
      for (const f of aRegistrar(filasRef.current)) {
        if (f.textoPegado.trim() && f.estadoPegado.fase !== 'aplicado') {
          const i = filasRef.current.indexOf(f)
          if (!(await aplicarPegado(i, f.textoPegado))) {
            setError('El resultado del prompt no se pudo leer (el motivo, en la ficha). No se registró nada: corríjalo o bórrelo.')
            return
          }
        }
      }
      const fs = filasRef.current
      const lista = aRegistrar(fs)
      const grupo = unEnvio ? fs.filter(valida) : []
      // Un anexo viaja con su descripción y su ficha propia (2026-11-07).
      const anexo = (x: Fila) => ({ token: x.a.token, nombre: x.a.nombre, descripcion: x.descripcion, ficha: fichaDeArchivo(x), calibre_id: x.calibre ?? null })
      const items = lista.map((f) => ({
        token: f.a.token, nombre: f.a.nombre, ...f.datos, origen_campos: origenDe(f),
        // Los códigos que leyó la regla y los que trajo el prompt; lo demás de la ficha (2026-11-07).
        identificadores: [...(f.a.identificadores ?? []), ...(f.propuestas?.identificadores ?? [])].map((i) => ({ tipo: i.tipo, valor: i.valor, texto: i.texto ?? '', origen: i.origen ?? 'documento' })),
        // Lo demás de la ficha, con la finalidad confirmada y lo que se ajustó del aviso (2026-11-14): el aviso sale así.
        ficha_extra: extraConAviso({ ...(f.propuestas?.ficha_extra ?? {}), ...(f.finalidad ? { dirigido_finalidad: f.finalidad } : {}) }, f.aviso),
        // Lo que confirmó la persona (2026-11-11): solo con «Sí» va a «En físico».
        ...campoImpreso(Boolean(motivoImpreso(f)), f.impreso),
        ...(grupo.length > 1 && grupo[0] === f ? { anexos: grupo.slice(1).map(anexo) } : {}),
        // Varios documentos (2026-11-03): los anexos de cada uno van con él.
        ...(grupo.length <= 1 && fs.some((x) => x.anexoDe && x.anexoDe === (f.a.token ?? f.a.nombre))
          ? { anexos: fs.filter((x) => x.anexoDe === (f.a.token ?? f.a.nombre)).map(anexo) } : {}),
      }))
      const r = await api<{ creadas: number[]; duplicadas: { nombre: string; motivo: string }[]; por_token: Record<string, number>; descargas?: ResultadoDescarga[] }>('/api/entradas', {
        method: 'POST',
        body: JSON.stringify({ items, papelera_descargas: descargasDisponible && papelera }),
      })
      // Constancia de cada pegado aplicado, sobre la entrada que salió de ese PDF.
      for (const f of lista) {
        const eid = f.a.token ? r.por_token?.[f.a.token] : undefined
        if (f.pegado && eid) {
          const { aceptadas, rechazadas, ...resto } = f.pegado
          void registrarPegado({
            ...resto, rechazados: rechazadas, entidad: `entrada:${eid}`,
            campos_aplicados: Object.fromEntries([...aceptadas].map((k) => [k, (f.datos as unknown as Record<string, unknown>)[k]])),
          })
        }
      }
      // El evento de cada agenda, vinculado a su entrada (el mismo alta de la Agenda).
      const sinEvento: string[] = []
      for (const f of lista) {
        const eid = f.a.token ? r.por_token?.[f.a.token] : undefined
        if (!f.evento || !f.crearEvento || !eid) continue
        try {
          // La Agenda es de Tareas y Agenda: el anfitrión la propone o la vincula («agenda.proponer_evento»).
          await proponerEvento(f.evento as unknown as Record<string, unknown>, f.existente?.id ?? null, `entrada:${eid}`, f.cambio, f.eleccion)
        } catch (e) {
          sinEvento.push(e instanceof Error && f.cambio?.accion === 'elegir' ? `${f.evento.titulo} (${e.message})` : f.evento.titulo)
        }
      }
      setResultado(r)
      if (r.creadas.length) alTerminar(r.creadas, lineaDescargas(r.descargas))
      if (sinEvento.length) setError(`Se registraron, pero no se creó en la Agenda: ${sinEvento.join('; ')}.`)
      else if (!r.duplicadas.length) alCerrar()
    } catch (e) {
      setError(e instanceof ErrorApi || e instanceof Error ? e.message : 'No se pudieron registrar.')
    } finally {
      setGuardando(false)
    }
  }

  /**
   * EL DOCUMENTO Y SU FICHA, LADO A LADO (2026-12-07, Edison: «que permita revisar los datos correctos de cada PDF»):
   * dos paneles fijos — a la izquierda el PDF, grande y quieto mientras se baja por la ficha; a la derecha la ficha,
   * que se lee. En un envío hay una pestaña por archivo, y bajo el visor solo lo que es de ESE archivo (qué contiene,
   * su orden, su norma en la biblioteca): antes todos los archivos pedían atención a la vez, arriba de la ficha. En el
   * celular no caben los dos: el interruptor «Datos · Documento».
   *
   * Y el panel de la derecha sigue a la pestaña (2026-12-07, Edison: «cuando vaya eligiendo el PDF en el cuadro 1, la
   * información del cuadro 2 me debería mostrar la información respectiva»): con un anexo a la vista, al lado va la ficha
   * DE ESE anexo (`FichaAnexo`, como en el detalle desde el 2026-11-07), no la del envío.
   */
  const fichaDe = (f: Fila, i: number, n: number) => {
    const vista = f.vista ?? 'datos'
    const token = agrupar ? (visorToken && filas.some((x) => x.a.token === visorToken) ? visorToken : f.a.token) : f.a.token
    const conVisor = Boolean(token) && (celular ? vista === 'documento' : true)
    const conDatos = !celular || vista === 'datos' || !token
    const dos = conVisor && conDatos
    const extra: Record<string, unknown> = { ...(f.propuestas?.ficha_extra ?? {}), ...(f.finalidad ? { dirigido_finalidad: f.finalidad } : {}) }
    // El anexo que se ve, si lo que se ve no es el principal: entonces la derecha es suya.
    const archivos = agrupar ? validas : [f]
    const enVista = archivos.find((x) => x.a.token === token)
    const k = enVista ? archivos.indexOf(enVista) : 0
    const anexo = k > 0 && enVista ? enVista : null
    const iAnexo = anexo ? filas.indexOf(anexo) : -1
    return (
      <Box sx={{ display: 'grid', alignItems: 'start', gap: { xs: 1.5, md: 2.5 }, pb: 2,
        gridTemplateColumns: { xs: '1fr', md: dos ? 'minmax(0, 1.1fr) minmax(0, 1fr)' : '1fr' } }}>
        {celular && token && f.datos && (
          <Box sx={{ gridColumn: '1 / -1' }}>
            <Segmentado valor={vista} etiqueta="Qué ver" opciones={[{ v: 'datos', t: 'Datos' }, { v: 'documento', t: 'Documento' }]}
              alElegir={(v) => cambiar(i, { vista: v as 'datos' | 'documento' })} />
          </Box>
        )}
        {conVisor && token && panelDocumento(f, token)}
        {/* Un anexo a la vista: su propia ficha. Lo del envío (pegado, ingreso, aviso) sigue en el principal. */}
        {conDatos && anexo && (
          <FichaAnexo valor={fichaDeArchivo(anexo)} nombre={anexo.a.nombre}
            papel={`Anexo ${k} de ${archivos.length - 1}`} vacia={!Object.keys(fichaDeArchivo(anexo)).length}
            alCambiar={(c) => cambiar(iAnexo, { fichaPropia: { ...fichaDeArchivo(anexo), ...c } })}
            alVerPrincipal={() => setVisorToken(f.a.token ?? null)}
            alPegar={(t) => pegarEnAnexo(iAnexo, anexo, t)} alCopiarPrompt={copiarPromptRecibido} />
        )}
        {conDatos && !anexo && f.datos && (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.25, minWidth: 0 }}>
            {/* En un envío la cabecera no está arriba de la lista: los avisos del documento van con su ficha. */}
            {agrupar && avisosDe(f)}
            <PegadoDirecto texto={f.textoPegado} estado={f.estadoPegado} varios={n}
              alCambiar={(t) => cambiar(i, { textoPegado: t, estadoPegado: { fase: t.trim() ? 'pendiente' : 'vacio' } })}
              alAplicar={(t) => void aplicarPegado(i, t)} />
            {f.evento && <PropuestaEvento evento={f.evento} existente={f.existente} marcado={f.crearEvento} alMarcar={(v) => cambiar(i, { crearEvento: v })}
              cambio={f.cambio} eleccion={f.eleccion} alElegir={(c) => cambiar(i, { eleccion: c })} />}
            {motivoImpreso(f) && (
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>¿Se recibió impreso?</Typography>
                <Segmentado valor={f.impreso ? 'si' : 'no'} etiqueta="¿Este documento se recibió impreso?"
                  opciones={[{ v: 'si', t: 'Sí' }, { v: 'no', t: 'No' }]} alElegir={(v) => cambiar(i, { impreso: v === 'si' })} />
                <Typography variant="caption" color="text.secondary">{motivoImpreso(f)}</Typography>
              </Box>
            )}
            <IngresoRegistro datos={f.datos} finalidad={f.finalidad ?? ''} propuesto={f.propuestas?.ingreso} confirmado={Boolean(f.ingresoConfirmado)}
              alCambiar={(c) => cambiar(i, { datos: { ...f.datos!, ...c } })} alCambiarFinalidad={(v) => cambiar(i, { finalidad: v })}
              alConfirmar={() => cambiar(i, { ingresoConfirmado: true })} />
            <FormularioFicha valor={f.datos} alCambiar={(c) => cambiar(i, { datos: { ...f.datos!, ...c } })} equipo={equipo} campanas={campanas} sinAsignacion conIngreso={false}
              // Elegir el tipo ES confirmarlo (como la categoría): la duda de la IA se va con la decisión de la persona.
              remitenteDicho={{ confianza: quienEnviaDicho(f).remitente_tipo ? '' : String(extra.remitente_tipo_confianza ?? ''),
                evidencia: String(extra.remitente_evidencia ?? '') }}
              bajoRemitente={<RemitenteRegistro datos={f.datos} comprobado={f.propuestas?.remitente_en_documento}
                enviadoPor={f.propuestas?.ingreso?.enviado_por} alCambiar={(c) => cambiar(i, { datos: { ...f.datos!, ...c } })} />} />
            <AvisoPrevio datos={f.datos} extra={extra} ajuste={f.aviso ?? {}} alCambiar={(a) => cambiar(i, { aviso: a })}
              alCambiarDatos={(c) => cambiar(i, { datos: { ...f.datos!, ...c } })} />
          </Box>
        )}
      </Box>
    )
  }

  /** El panel del documento: la pestaña de cada archivo del envío, el visor y lo que es del archivo que se ve. */
  const panelDocumento = (f: Fila, token: string) => {
    // El visor llena la ventana y se queda a la vista mientras se baja por la ficha (2026-11-14).
    const altoVisor = Math.max(460, Math.min(1000, (typeof window !== 'undefined' ? window.innerHeight : 900) - (celular ? 320 : 196)))
    const archivos = agrupar ? validas : [f]
    const enVista = archivos.find((x) => x.a.token === token) ?? f
    const k = archivos.indexOf(enVista)
    const iEnVista = filas.indexOf(enVista)
    // Lo que dice la ficha del anexo manda sobre el nombre del archivo (el prompt ya lo nombró).
    const comoSeLlama = (k > 0 && (fichaDeArchivo(enVista).documento || '').trim()) || enVista.a.nombre
    const pertenece = k > 0 ? perteneceDe(enVista) : null
    return (
      <Box sx={{ position: { md: 'sticky' }, top: { md: 8 }, alignSelf: 'start', minWidth: 0 }}>
        {archivos.length > 1 && (
          <Tabs value={Math.max(0, k)} onChange={(_, v) => setVisorToken(archivos[v]?.a.token ?? null)}
            variant="scrollable" allowScrollButtonsMobile
            sx={{ minHeight: 38, mb: 0.75, '& .MuiTab-root': { minHeight: 38, textTransform: 'none', fontSize: 13, px: 1.5, maxWidth: 220 } }}>
            {archivos.map((x, j) => (
              <Tab key={x.a.token ?? x.a.nombre} label={`${j + 1}. ${x.a.nombre}`}
                sx={{ fontWeight: j === 0 ? 600 : 400, '& .MuiTab-wrapper': { display: 'block' } }} />
            ))}
          </Tabs>
        )}
        <VisorPdf ruta={`/api/entradas/por-confirmar/${token}/pdf`} alto={celular ? 520 : altoVisor} nombre={enVista.a.nombre} />
        {/* Lo que es de ESTE archivo: su papel en el envío, qué contiene, su orden y su norma en la biblioteca. */}
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, pt: 0.75 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, flexWrap: 'wrap' }}>
            <Typography variant="caption" color="text.secondary" sx={{ flex: '1 1 160px', minWidth: 0 }}>
              {[archivos.length > 1 ? (k === 0 ? 'Documento principal' : `Anexo ${k}: ${comoSeLlama}`) : enVista.a.nombre,
                enVista.a.paginas ? `${enVista.a.paginas} pág.` : ''].filter(Boolean).join(' · ')}
            </Typography>
            {archivos.length > 1 && (
              <>
                <IconButton size="small" disabled={k <= 0} onClick={() => mover(iEnVista, -1)} aria-label="Ponerlo antes"><ArrowUpwardIcon fontSize="small" /></IconButton>
                <IconButton size="small" disabled={k < 0 || k === archivos.length - 1} onClick={() => mover(iEnVista, 1)} aria-label="Ponerlo después"><ArrowDownwardIcon fontSize="small" /></IconButton>
              </>
            )}
          </Box>
          {k > 0 && (
            <TextField size="small" fullWidth label="Qué contiene este anexo" value={enVista.descripcion}
              placeholder="Lo llena el resultado del prompt" InputLabelProps={{ shrink: true }}
              onChange={(e) => cambiar(iEnVista, { descripcion: e.target.value })} />
          )}
          {pertenece && (
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
              <Typography variant="caption" color="text.secondary" sx={{ flex: '1 1 200px' }}>
                {pertenece.seguro ? 'Pertenece a' : 'Parece de'} {pertenece.codigo}: {pertenece.motivo}.
              </Typography>
              <Button size="small" disabled={guardando} onClick={() => void sumarA(pertenece, [enVista])}>Agregar a {pertenece.codigo}</Button>
            </Box>
          )}
          {k > 0 && filaBiblioteca(enVista, iEnVista)}
        </Box>
      </Box>
    )
  }

  /** El recibido ya registrado al que pertenece el archivo (2026-11-14): lo que vio la regla al leerlo o lo que dijo el prompt. */
  const perteneceDe = (f: Fila): Perteneciente | null => (f.a.duplicado ? null : f.propuestas?.pertenece_a ?? f.a.pertenece_a ?? null)

  /** La norma del anexo que ya está en la biblioteca Calibre (2026-11-18): qué hay, qué pasa con el archivo y una sola
   * acción para cambiarlo (enlazar o guardar la copia). Nada si no es una norma o la biblioteca no la tiene. */
  const filaBiblioteca = (f: Fila, i: number) => {
    const l = libroOfrecido(f.a)
    if (!l) return null
    const enlazada = f.calibre === l.calibre_id
    return (
      <Box sx={{ px: 1.5, pb: 1, pl: { xs: 1.5, sm: 5 }, display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <Typography variant="caption" color="text.secondary" sx={{ flex: '1 1 240px' }}>{lineaBiblioteca(l, f.calibre)}</Typography>
        {l.enlazable && (
          <Button size="small" disabled={guardando} onClick={() => cambiar(i, { calibre: enlazada ? null : l.calibre_id })}>
            {enlazada ? 'Guardar una copia' : l.identico ? 'Enlazar' : 'Usar la de la biblioteca'}
          </Button>
        )}
      </Box>
    )
  }

  /** «Agregar a REC-…» (2026-11-14): los archivos se suman como anexos del recibido ya registrado y salen de la lista. */
  const sumarA = async (p: Perteneciente, fs: Fila[]) => {
    setGuardando(true)
    setError('')
    try {
      const r = await api<{ registro: string; sumados: number; descargas?: ResultadoDescarga[] }>(`/api/entradas/${p.id}/anexos-en-espera`, {
        method: 'POST',
        body: JSON.stringify({ archivos: fs.map((x) => ({ token: x.a.token, nombre: x.a.nombre, descripcion: x.descripcion, calibre_id: x.calibre ?? null })),
          papelera_descargas: descargasDisponible && papelera }),
      })
      const tokens = new Set(fs.map((x) => x.a.token))
      setFilas((xs) => xs.filter((x) => !tokens.has(x.a.token)))
      setSumado([`Se agregó ${r.sumados === 1 ? `«${fs[0].a.nombre}»` : `${r.sumados} archivos`} a ${r.registro || p.codigo}.`, lineaDescargas(r.descargas)].filter(Boolean).join(' '))
      alTerminar([], '')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo agregar al recibido.')
    } finally {
      setGuardando(false)
    }
  }

  /** La cabecera de una fila: asunto, datos, avisos, duplicado y error. */
  /** «Buscar parecidos por texto» (2026-11-09): lo opcional; por defecto se compara por metadatos. */
  const buscarPorTexto = async (f: Fila) => {
    const token = f.a.token
    if (!token) return
    const poner = (cambio: (x: Fila) => Partial<Fila>) => setFilas((fs) => fs.map((x) => (x.a.token === token ? { ...x, ...cambio(x) } : x)))
    poner(() => ({ porTexto: 'buscando' }))
    try {
      const r = await api<{ parentescos: Parentesco[] }>('/api/entradas/parecidos', { method: 'POST', body: JSON.stringify({ token }) })
      poner((x) => {
        const [a, pide] = conParentescos(x.a, r.parentescos)
        return { a, registrar: x.registrar && !pide, porTexto: r.parentescos.length ? 'hecho' : 'nada' }
      })
    } catch {
      poner(() => ({ porTexto: 'error' }))
    }
  }

  /** El TÍTULO de una fila: el asunto y, bajo él, los datos con que se reconoce el documento. */
  const tituloDe = (f: Fila) => (
    <>
        <Typography sx={{ fontWeight: 600, fontSize: 14, wordBreak: 'break-word' }}>
          {f.datos?.asunto || f.a.nombre}
        </Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', wordBreak: 'break-word' }}>
          {[f.datos?.documento, f.datos?.std_numero && `STD ${f.datos.std_numero}`, f.datos?.remitente, fechaCorta(f.datos?.fecha_documento)]
            .filter(Boolean).join(' · ') || f.a.nombre}
        </Typography>
        {/* Una línea de texto, no una fila de pastillas (2026-11-08); los avisos, uno por línea en el color de aviso. */}
        <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5 }}>
          {[f.datos ? atencionDe(f.datos.atencion) : '', f.datos?.plazo ? `plazo ${fechaCorta(f.datos.plazo)}` : '', f.datos?.campana ?? '',
            f.evento && f.crearEvento && f.cambio?.accion !== 'sin_actividad'
              ? `${f.cambio?.accion === 'actualizar' ? `Agenda, ${f.cambio.cambio_nombre.toLowerCase()}` : f.existente ? 'en la Agenda' : 'Agenda'}: ${cuandoDe(f.evento)}` : '',
            formatoLegible(f.a.formato) ? `${formatoLegible(f.a.formato)}: se guarda el original` : ''].filter(Boolean).join(' · ')}
          {f.a.copia_de_descarga && <Box component="span" sx={{ color: PALETA.avisoOscuro, fontWeight: 600 }}> · descarga repetida «(1)»</Box>}
        </Typography>
    </>
  )

  /** Los AVISOS de una fila: lo que el lector no pudo leer, los parecidos, el duplicado y el error. */
  const avisosDe = (f: Fila) => {
    const fi = f.a.ficha
    return (
      <>
        {fi?.avisos.filter((a) => !(sinResultado(f) && a.startsWith('El PDF no tiene texto'))).map((a) => (
          <Typography key={a} variant="caption" component="div" sx={{ color: PALETA.avisoOscuro }}>{a}</Typography>
        ))}
        {sinResultado(f) && (
          <Alert severity="warning" sx={{ mt: 0.75, py: 0, bgcolor: PALETA.avisoFondo }}>
            Es un escaneo sin texto: dele el PDF a la IA con el prompt y pegue su resultado en «Resultado del prompt» (o en cualquier parte de esta ventana). Si no, queda sin remitente.
          </Alert>
        )}
        {f.a.error && <Alert severity="error" sx={{ mt: 0.75, py: 0 }}>{f.a.error}</Alert>}
        {/* El parentesco con lo ya registrado o con otro del lote (2026-11-07, punku/duplicados.py): solo el archivo
            idéntico impide registrar; lo demás se dice en una línea y la persona decide. */}
        {!f.a.duplicado && (f.a.parentescos ?? []).slice(0, 3).map((p, k) => {
          // Del mismo envío Y de este mismo lote (sin id): los dos archivos son del mismo trámite, así que van en UN
          // recibido (2026-12-03, REC-2026-00330/00331: se registraron por separado). Se avisa y se ofrece juntarlos.
          const delLote = p.grado === 'mismo_envio' && !p.id && validas.length > 1
          return (
          <Alert key={k} severity={p.confirmar || (delLote && !unEnvio) ? 'warning' : 'info'} sx={{ mt: 0.75, py: 0, bgcolor: p.confirmar || (delLote && !unEnvio) ? PALETA.avisoFondo : undefined }}
            action={p.id ? (
              <Button size="small" color="inherit" onClick={(e) => { e.stopPropagation(); alCerrar(); navegar(`/recibidos?ver=${p.id}`) }}>Ver</Button>
            ) : delLote && !unEnvio ? (
              <Button size="small" color="inherit" onClick={(e) => { e.stopPropagation(); setUnEnvio(true) }}>Juntar en uno</Button>
            ) : undefined}>
            <b>{p.etiqueta}</b>{p.nombre ? ` que «${p.nombre}»` : ''}: {p.motivo}.
            {p.confirmar && p.id ? ' Si es otro documento, márquelo para registrarlo.'
              : delLote ? (unEnvio ? ' No es un duplicado: es otro archivo de este mismo recibido.'
                : ' No es un duplicado, pero es del MISMO trámite: los archivos de un trámite van en un solo recibido, no en varios.')
              : p.grado === 'mismo_envio' ? ' No es un duplicado.' : ''}
          </Alert>
        )})}
        {/* El anexo olvidado de un recibido ya registrado (2026-11-14): se suma a él en vez de crear otro registro. */}
        {(() => {
          const p = perteneceDe(f)
          if (!p) return null
          const grupo = agrupar && f === filas[principal] ? validas : [f]
          return (
            <Alert severity="info" sx={{ mt: 0.75, py: 0.25, '& .MuiAlert-message': { width: '100%' } }}>
              {p.seguro ? 'Pertenece a' : 'Parece de'} <b>{p.codigo}</b>: {p.motivo}. Puede sumarlo como anexo en vez de registrarlo aparte.
              <Box sx={{ mt: 0.5 }}>
                <Button size="small" variant="outlined" disabled={guardando} sx={{ minHeight: 36 }}
                  onClick={(e) => { e.stopPropagation(); void sumarA(p, grupo) }}>
                  {grupo.length > 1 ? `Agregar los ${grupo.length} archivos a ${p.codigo}` : `Agregar a ${p.codigo}`}
                </Button>
              </Box>
            </Alert>
          )
        })()}
        {/* Lo opcional (2026-11-09): por defecto, solo metadatos; el texto con todo lo reciente, si la persona lo pide. */}
        {f.a.token && !f.a.duplicado && !f.a.error && (
          <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5 }}>
            {f.porTexto === 'buscando' ? 'Comparando el texto con lo registrado…'
              : f.porTexto === 'nada' ? 'Ningún recibido reciente tiene un texto parecido.'
              : f.porTexto === 'hecho' ? 'Comparado también por texto.'
              : (
                <Box component="button" type="button" onClick={(e: React.MouseEvent) => { e.stopPropagation(); void buscarPorTexto(f) }}
                  sx={{ all: 'unset', cursor: 'pointer', color: 'primary.main', fontWeight: 600, '&:hover': { textDecoration: 'underline' } }}>
                  {f.porTexto === 'error' ? 'No se pudo comparar; reintentar' : 'Buscar parecidos por texto'}
                </Box>
              )}
          </Typography>
        )}
        {(f.a.identificadores ?? []).filter((x) => x.tipo === 'cui' || x.tipo === 'pl').length > 0 && (
          <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5 }}>
            Códigos: {(f.a.identificadores ?? []).filter((x) => x.tipo !== 'norma').map((x) => `${x.tipo === 'cui' ? 'CUI' : x.tipo === 'pl' ? 'PL' : x.tipo} ${x.valor}`).join(' · ')}
          </Typography>
        )}
        {f.a.duplicado && (
          <Alert
            severity="warning"
            sx={{ mt: 0.75, py: 0, bgcolor: PALETA.avisoFondo }}
            action={f.a.duplicado.id ? (
              <Button size="small" color="inherit" onClick={(e) => { e.stopPropagation(); alCerrar(); navegar(`/recibidos?ver=${f.a.duplicado!.id}`) }}>
                Ver la registrada
              </Button>
            ) : undefined}
          >
            Ya está registrado: {f.a.duplicado.motivo}. No se vuelve a registrar.
          </Alert>
        )}
      </>
    )
  }

  /** La cabecera de una fila (la lista de documentos distintos): su título y sus avisos. */
  const cabeceraDe = (f: Fila) => <>{tituloDe(f)}{avisosDe(f)}</>

  /** En el escritorio el documento se ve siempre, junto a su ficha (2026-12-07): el botón es del celular, donde no
   *  caben los dos, y abre la ficha mostrando el PDF. */
  const botonPdf = (f: Fila, i: number) => celular && f.a.token && (
    <Tooltip title={f.vista === 'documento' ? 'Ver los datos' : 'Ver el documento'}>
      <IconButton size="small" aria-label={f.vista === 'documento' ? 'Ver los datos' : 'Ver el documento'}
        onClick={() => cambiar(i, { vista: f.vista === 'documento' ? 'datos' : 'documento', abierta: true })}>
        <PictureAsPdfOutlinedIcon fontSize="small" color={f.vista === 'documento' ? 'primary' : undefined} />
      </IconButton>
    </Tooltip>
  )

  /** Registrar, después de preguntar lo que falta: los escaneos sin el resultado del prompt y el canal y el destino sin
   *  confirmar (2026-11-14). `desde` salta las preguntas ya respondidas. */
  const intentarRegistrar = (desde: 0 | 1 | 2 = 0) => {
    const lista = aRegistrar(filasRef.current)
    if (desde < 1 && lista.some(sinResultado)) return setConfirmarEscaneos(true)
    if (desde < 2 && lista.some((f) => ingresoPorConfirmar(f.propuestas?.ingreso, f.ingresoConfirmado))) return setConfirmarIngreso(true)
    void registrar()
  }

  const n = elegidas.length
  const etiquetaRegistrar = agrupar ? 'Registrar' : `Registrar ${n || ''}`.trim()

  return (
    <Dialog open={abierto} onClose={guardando ? undefined : alCerrar} fullScreen={celular} maxWidth="xl" fullWidth>
      <DialogTitle sx={{ pb: 1 }}>
        Registrar documentos recibidos
        <Typography variant="body2" color="text.secondary">
          {agrupar ? 'Un documento con sus anexos: pegue el resultado del prompt y revise la ficha.' : 'Revise la ficha que se leyó de cada PDF; corrija lo que haga falta antes de registrar.'}
        </Typography>
      </DialogTitle>
      <DialogContent dividers sx={{ px: { xs: 1.5, sm: 3 } }} onPasteCapture={alPegarEnVentana}>
        {analizando && <LinearProgress sx={{ mb: 1.5 }} />}
        {avisoReparto && <Alert severity="info" sx={{ mb: 1.5 }} onClose={() => setAvisoReparto('')}>{avisoReparto}</Alert>}
        {sumado && <Alert severity="success" sx={{ mb: 1.5 }} onClose={() => setSumado('')}>{sumado}</Alert>}
        {error && <Alert severity="error" sx={{ mb: 1.5 }}>{error}</Alert>}
        {resultado?.duplicadas.length ? (
          <Alert severity="warning" sx={{ mb: 1.5 }}>
            Se registraron {resultado.creadas.length}. No se registraron:{' '}
            {resultado.duplicadas.map((d) => `${d.nombre} (${d.motivo})`).join('; ')}.
          </Alert>
        ) : null}

        {(pegado || respuestaAntes) && filas.length === 0 && !analizando && (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, mb: 1.5 }}>
            <Typography variant="subtitle2">1. Pegue aquí la respuesta de la IA</Typography>
            <TextField size="small" multiline minRows={4} maxRows={10} value={respuestaAntes} inputProps={{ 'data-pegado': '1' }}
              placeholder="El bloque que empieza por «tipo: documento-recibido» y el mensaje que sigue"
              onChange={(e) => { setRespuestaAntes(e.target.value); pegadoPendiente.current = { abrir: true, texto: e.target.value } }} />
            {respuestaAntes.trim() && (formatoPegado(respuestaAntes) === 'documento-recibido'
              ? <Alert severity="success" sx={{ py: 0 }}>Respuesta lista{/^\s*documentos\s*:\s*\n\s*-/m.test(respuestaAntes) || (respuestaAntes.match(/^tipo\s*:\s*["']?documento-recibido/gm) ?? []).length > 1 ? ': trae varios documentos; los que sean de trámites distintos quedarán cada uno con su ficha' : ''}. Ahora suba los PDF: se aplica sola.</Alert>
              : <Alert severity="warning" sx={{ py: 0 }}>No parece la respuesta del prompt: debe traer «tipo: documento-recibido».</Alert>)}
            <Typography variant="subtitle2" sx={{ mt: 0.5 }}>2. Suba los PDF del recibido</Typography>
          </Box>
        )}
        <ZonaSoltar compacta={filas.length > 0} alElegir={(f) => void analizar(f)} />
        {/* Un documento en papel, con la cámara (2026-12-19): sus fotos llegan ya como un solo PDF. */}
        <Box sx={{ display: 'flex', flexWrap: 'wrap', columnGap: 1, justifyContent: filas.length ? 'flex-start' : 'center' }}>
          {/* El escáner de la app vuelve abriendo esta página de nuevo: solo se ofrece cuando no hay nada que perder. */}
          {!filas.length && !analizando && !pegado && !respuestaAntes && <BotonEscanear />}
          <BotonFotografiar compacto={filas.length > 0} alListo={(pdf) => void analizar([pdf])} />
        </Box>

        {/* Varios archivos: un documento con sus anexos (por omisión) o documentos distintos. */}
        {validas.length > 1 && (
          <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', alignItems: 'center', mt: 1.5 }}>
            <Chip label={`Un documento con ${validas.length} archivos`} onClick={juntarEnUnEnvio}
              color={unEnvio ? 'primary' : 'default'} variant={unEnvio ? 'filled' : 'outlined'} sx={{ fontWeight: unEnvio ? 600 : 400 }} />
            <Chip label="Documentos distintos" onClick={() => setUnEnvio(false)}
              color={!unEnvio ? 'primary' : 'default'} variant={!unEnvio ? 'filled' : 'outlined'} sx={{ fontWeight: !unEnvio ? 600 : 400 }} />
          </Box>
        )}

        {!agrupar && filas.length > 1 && (
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center', mt: 1.5, p: 1.25, borderRadius: 2, bgcolor: PALETA.superficieTenue, border: '1px solid', borderColor: 'divider' }}>
            <Typography variant="body2" sx={{ fontWeight: 600, mr: 0.5 }}>A todos los marcados:</Typography>
            <TextField size="small" label="Campaña" value={campanaLote} onChange={(e) => setCampanaLote(e.target.value)}
              inputProps={{ list: 'campanas-entradas' }} sx={{ minWidth: 200, flex: '1 1 200px' }} />
            <datalist id="campanas-entradas">{campanas.map((c) => <option key={c} value={c} />)}</datalist>
            <TextField size="small" select label="Responsable" value={responsableLote}
              onChange={(e) => setResponsableLote(e.target.value === '' ? '' : Number(e.target.value))} sx={{ minWidth: 200, flex: '1 1 200px' }}>
              <MenuItem value=""><em>Sin cambiar</em></MenuItem>
              {equipo.map((m) => <MenuItem key={m.id} value={m.id}>{m.nombre_completo}</MenuItem>)}
            </TextField>
            <Button size="small" variant="outlined" onClick={aplicarLote} disabled={!campanaLote.trim() && responsableLote === ''}>
              Aplicar
            </Button>
          </Box>
        )}

        {agrupar ? (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, mt: 1.5 }}>
            {/* Los archivos que no se registran (repetidos, ilegibles) no tienen pestaña en el visor: se dicen aquí. */}
            {filas.filter((x) => !validas.includes(x)).map((x, j) => (
              <Box key={`${x.a.token ?? x.a.nombre}-${j}`} sx={{ border: '1px solid', borderColor: PALETA.avisoBorde, borderRadius: 2, px: 1.5, py: 1 }}>
                {cabeceraDe(x)}
              </Box>
            ))}
            {/* UN documento: el PDF y su ficha, sin una caja que repita arriba lo que la ficha ya dice. */}
            {fichaDe(filas[principal], principal, validas.length)}
          </Box>
        ) : (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, mt: 1.5 }}>
            {filas.map((f, i) => (
              <Box key={`${f.a.token ?? f.a.nombre}-${i}`} data-fila={i} sx={{ border: '1px solid', borderColor: f.a.duplicado || f.a.error ? PALETA.avisoBorde : 'divider', borderRadius: 2, bgcolor: 'background.paper', overflow: 'hidden', ml: f.anexoDe ? { xs: 2, sm: 4 } : 0 }}>
                <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 0.5, p: 1 }}>
                  <Checkbox
                    checked={f.registrar && !f.anexoDe}
                    disabled={!f.datos || Boolean(f.a.error) || Boolean(f.a.duplicado) || Boolean(f.anexoDe)}
                    onChange={(e) => cambiar(i, { registrar: e.target.checked })}
                    inputProps={{ 'aria-label': `Registrar ${f.a.nombre}` }}
                    sx={{ mt: -0.5 }}
                  />
                  <Box sx={{ minWidth: 0, flex: 1, cursor: f.datos ? 'pointer' : 'default' }} onClick={() => f.datos && !f.anexoDe && cambiar(i, { abierta: !f.abierta })}>
                    {f.anexoDe ? (
                      <>
                        <Typography sx={{ fontWeight: 600, fontSize: 14, wordBreak: 'break-word' }}>{f.a.nombre}</Typography>
                        <Typography variant="caption" color="text.secondary">
                          Anexo de «{filas.find((x) => (x.a.token ?? x.a.nombre) === f.anexoDe)?.datos?.asunto || 'otro documento'}»: se registra con él.{' '}
                          <Box component="span" role="button" tabIndex={0} sx={{ color: 'primary.main', cursor: 'pointer', fontWeight: 600 }}
                            onClick={(e) => { e.stopPropagation(); cambiar(i, { anexoDe: null, registrar: Boolean(f.datos) }) }}>Registrarlo aparte</Box>
                        </Typography>
                      </>
                    ) : cabeceraDe(f)}
                  </Box>
                  {botonPdf(f, i)}
                  {f.datos && (
                    <IconButton size="small" onClick={() => cambiar(i, { abierta: !f.abierta })} aria-label={f.abierta ? 'Cerrar la ficha' : 'Abrir la ficha'}>
                      <ExpandMoreIcon fontSize="small" sx={{ transform: f.abierta ? 'rotate(180deg)' : 'none', transition: 'transform .15s' }} />
                    </IconButton>
                  )}
                </Box>
                {f.anexoDe && filaBiblioteca(f, i)}
                <Collapse in={f.abierta && Boolean(f.datos)} unmountOnExit>
                  <Box sx={{ px: { xs: 1.25, sm: 2 } }}>{fichaDe(f, i, 1)}</Box>
                </Collapse>
              </Box>
            ))}
          </Box>
        )}
      </DialogContent>
      <DialogActions sx={{ px: { xs: 1.5, sm: 3 }, py: 1.25, gap: 1, flexWrap: 'wrap' }}>
        <Box sx={{ mr: 'auto', minWidth: 0, display: 'flex', flexDirection: 'column' }}>
          <Typography variant="body2" color="text.secondary">
            {agrupar ? `1 documento con ${validas.length} archivos` : filas.length ? `${n} de ${filas.length} por registrar` : ''}
          </Typography>
          {/* El archivo de Descargas (2026-11-14): el navegador no puede tocarlo; el servidor, solo en su computadora. */}
          {descargasDisponible ? (
            <FormControlLabel sx={{ ml: -0.75, mr: 0 }} control={<Checkbox size="small" checked={papelera} onChange={(e) => setPapelera(e.target.checked)} />}
              label={<Typography variant="caption" color="text.secondary">Mandar a la papelera el archivo de Descargas (en la computadora de Qillqa)</Typography>} />
          ) : (
            <Typography variant="caption" color="text.secondary">Bórrelo usted de Descargas: el navegador no puede mandarlo a la papelera.</Typography>
          )}
        </Box>
        <Button variant="contained" onClick={() => intentarRegistrar()} disabled={guardando || analizando || !n}>
          {guardando ? 'Registrando…' : etiquetaRegistrar}
        </Button>
      </DialogActions>
      <Dialog open={confirmarEscaneos} onClose={() => setConfirmarEscaneos(false)} maxWidth="xs" fullWidth>
        <DialogTitle>¿Registrar sin el resultado del prompt?</DialogTitle>
        <DialogContent>
          <Typography variant="body2">
            {(() => { const k = aRegistrar(filas).filter(sinResultado).length; return k === 1 ? 'Un documento es un escaneo sin texto y' : `${k} documentos son escaneos sin texto y` })()} no
            tiene el resultado del prompt: quedará sin remitente y sin vínculo a nuestro oficio. Se puede pegar después en su ficha.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button color="inherit" onClick={() => { setConfirmarEscaneos(false); intentarRegistrar(1) }}>Registrar igual</Button>
          <Button variant="contained" onClick={() => setConfirmarEscaneos(false)}>Volver y pegarlo</Button>
        </DialogActions>
      </Dialog>
      <Dialog open={confirmarIngreso} onClose={() => setConfirmarIngreso(false)} maxWidth="xs" fullWidth>
        <DialogTitle>¿El canal y el destino son correctos?</DialogTitle>
        <DialogContent>
          {aRegistrar(filas).filter((f) => ingresoPorConfirmar(f.propuestas?.ingreso, f.ingresoConfirmado)).map((f) => (
            <Typography key={f.a.token ?? f.a.nombre} variant="body2" sx={{ mb: 0.5 }}>
              {[f.datos?.asunto || f.a.nombre, VIAS.find((v) => v.v === f.datos?.via)?.t, DIRIGIDOS.find((d) => d.v === f.datos?.dirigido)?.t].filter(Boolean).join(' · ')}
            </Typography>
          ))}
          <Typography variant="caption" color="text.secondary">Los propuso el prompt; con «Sí» quedan confirmados.</Typography>
        </DialogContent>
        <DialogActions>
          <Button color="inherit" onClick={() => setConfirmarIngreso(false)}>Revisarlos</Button>
          <Button variant="contained" onClick={() => {
            setConfirmarIngreso(false)
            const fs = aRegistrar(filasRef.current)
            setFilas((xs) => xs.map((x) => (fs.includes(x) ? { ...x, ingresoConfirmado: true } : x)))
            void registrar()
          }}>Sí, registrar</Button>
        </DialogActions>
      </Dialog>
    </Dialog>
  )
}
