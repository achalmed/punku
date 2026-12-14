/**
 * DETALLE de un documento recibido (2026-10-06): la ficha editable, el PDF (el
 * mismo visor de siempre), los documentos propios que lo responden y las
 * acciones — Responder (crea el borrador del oficio, vinculado), Agendar,
 * Crear tarea, Archivar o Reabrir. En pantallas muy anchas el PDF va en su
 * propia columna (`pdfAparte`); si no, en una pestaña.
 *
 * 2026-10-31: lo que llega por la mesa virtual abre en «Mesa virtual»; lo demás, en «Recepción» (PanelRecepcion), con la
 * misma gramática. Sin pestaña «Texto»: el OCR va en el mismo PDF (punku/archivo.py), que se lee y se busca.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import Alert from '@mui/material/Alert'
import Tabs from '@mui/material/Tabs'
import Tab from '@mui/material/Tab'
import LinearProgress from '@mui/material/LinearProgress'
import Badge from '@mui/material/Badge'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import MoreHorizIcon from '@mui/icons-material/MoreHoriz'
import Autocomplete from '@mui/material/Autocomplete'
import TextField from '@mui/material/TextField'
import ReplyOutlinedIcon from '@mui/icons-material/ReplyOutlined'
import EventOutlinedIcon from '@mui/icons-material/EventOutlined'
import AddTaskOutlinedIcon from '@mui/icons-material/AddTaskOutlined'
import ArchiveOutlinedIcon from '@mui/icons-material/ArchiveOutlined'
import UnarchiveOutlinedIcon from '@mui/icons-material/UnarchiveOutlined'
import DownloadIcon from '@mui/icons-material/Download'
import LinkOffIcon from '@mui/icons-material/LinkOff'
import ExpandLessIcon from '@mui/icons-material/ExpandLess'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import CloseIcon from '@mui/icons-material/Close'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import MoreTimeOutlinedIcon from '@mui/icons-material/MoreTimeOutlined'
import IosShareOutlinedIcon from '@mui/icons-material/IosShareOutlined'
import EstadoTelegram from './EstadoTelegram'
import ReenviarAviso from './ReenviarAviso'
import CompartirRespuesta from './CompartirRespuesta'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import { Desplazable, ErrorApi, MapaLocal, PALETA, Pieza, api, descargarArchivo, descargarBlob, hay, subirArchivo } from '@qillqa/tiqsi'
import NotasAdhesivas from '@qillqa/tiqsi/adhesivas'
import { buscarDocumentos, hayAgenda, hayDocumentos, hayTareas, hoyIso, mostrarRelacionado, rutaDelRemitente, origenDePegado, proponerEvento, registrarPegado, rutaDe, type MiembroEquipo, type PegadoAplicado } from './apoyo'
import { hayActuaciones } from './piezas'
import SeguimientoRecibido from './SeguimientoRecibido'
import PegadoDirecto, { type EstadoPegado } from './PegadoDirecto'
import { formatoPegado } from './lectura'
import PropuestaEvento from './PropuestaEvento'
import ResponderConIA from './ResponderConIA'
import ProyectoLey from './ProyectoLey'
import FormularioFicha from './FormularioFicha'
import PanelMesaVirtual from './PanelMesaVirtual'
import PanelRecepcion from './PanelRecepcion'
import RespondeA, { ControlDeRespuestas, PropuestaRespondeA } from './RespondeA'
import FichaArchivo from './FichaArchivo'
import CasosRecibido from './CasosRecibido'
import CasoCompleto from './CasoCompleto'
import AnalisisRecibido from './AnalisisRecibido'
import { GestionArchivos, VisorArchivos } from './ArchivosRecibido'
import { BotonEtiquetas, MenuEtiquetasRecibido } from './EtiquetasRecibido'
import { ROLES_VINCULO, datosDe, estadoDe, fechaCorta, type RolVinculo, type DatosFicha, type EventoPropuesto, type FichaCompleta, type PropuestasEntrada } from './modelo'
import { lecturaPlazo } from './plazo'
import { BarraPlazo, colorTramo } from './Plazo'
import { deLaAgenda, deLasTareas, type Indicativo } from './marcas'
import { copiarTexto } from '../mesa/modelo'
import { Segmentado } from './estilo'

interface DocVinculo {
  id: number
  numero_completo: string
  asunto: string
  estado: string
}

/** Un icono de la cabecera que además DICE qué hay (2026-12-07): el distintivo se ve de lejos, el globo lo explica al
 *  pasar el puntero y tocarlo lleva a lo que ya existe en vez de crear otro. `calla` lo deja como cualquier otro icono. */
function IconoConEstado({ que, etiqueta, alTocar, children }: {
  que: Indicativo
  /** Lo que hace cuando no hay nada: «Agendar», «Crear tarea». También es su nombre para quien usa lector de pantalla. */
  etiqueta: string
  alTocar: () => void
  children: React.ReactNode
}) {
  // Pendiente en ámbar y hecho en verde, como en el resto de la Mesa de Partes; «tiene» usa el acento, que no es un aviso.
  // `exito` y no `ok`: ese nombre no existe en la paleta y el distintivo salía sin color (visto en pantalla, 2026-12-07).
  const color = que.senal === 'falta' ? PALETA.aviso : que.senal === 'hecho' ? PALETA.exito : PALETA.acento
  const icono = (
    // Quien no ve el icono oye SOLO lo que hace (2026-12-07, visto en el navegador): juntar la etiqueta base con el
    // estado daba «Crear tarea: Tarea hecha» y «Agendar: En la agenda el 11/12/2026», que se contradicen —la tecla
    // abre lo que ya existe, no crea nada—. El texto del globo ya dice qué hay Y a dónde lleva: basta con él.
    <IconButton size="small" onClick={alTocar} aria-label={que.senal === 'calla' ? etiqueta : que.texto}
      sx={{ border: '1px solid', borderColor: que.senal === 'calla' ? 'divider' : color,
            color: que.senal === 'calla' ? undefined : color }}>
      {children}
    </IconButton>
  )
  return (
    <Tooltip title={que.texto}>
      {que.senal === 'calla' ? icono : (
        <Badge color="default" overlap="circular" anchorOrigin={{ vertical: 'top', horizontal: 'right' }}
          badgeContent={que.cuantos > 1 ? que.cuantos : ''} variant={que.cuantos > 1 ? 'standard' : 'dot'}
          slotProps={{ badge: { style: { backgroundColor: color, color: '#fff', minWidth: que.cuantos > 1 ? 16 : 8, height: que.cuantos > 1 ? 16 : 8, fontSize: 10 } } }}>
          {icono}
        </Badge>
      )}
    </Tooltip>
  )
}

export default function DetalleEntrada({
  id,
  equipo,
  campanas,
  pdfAparte = false,
  soloLectura = false,
  alCambiar,
  alCerrar,
  alEliminar,
  alAvisar,
}: {
  id: number
  equipo: MiembroEquipo[]
  campanas: string[]
  /** El PDF lo muestra la página en otra columna: aquí no va. */
  pdfAparte?: boolean
  soloLectura?: boolean
  /** Algo cambió (la lista se refresca). */
  alCambiar: () => void
  alCerrar?: () => void
  /** Se fue a la papelera (2026-10-31): la página lo deja de mostrar y ofrece «Deshacer». */
  alEliminar?: (papeleraId: number, etiqueta: string) => void
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
}) {
  const navegar = useNavigate()
  // El archivo que se ve (2026-11-07): lo comparten el visor (también el de la tercera columna) y la ficha, por `?archivo=`.
  const [consulta, setConsulta] = useSearchParams()
  const archivoSel = Number(consulta.get('archivo') ?? '0') || 0
  const elegirArchivo = useCallback((aid: number) => {
    const c = new URLSearchParams(consulta)
    if (aid) c.set('archivo', String(aid))
    else c.delete('archivo')
    setConsulta(c, { replace: true })
  }, [consulta, setConsulta])
  const [ficha, setFicha] = useState<FichaCompleta | null>(null)
  // Las etiquetas del recibido (2026-11-10): las pone la secretaria desde aquí; cada cambio se guarda al instante.
  const [anclaEtiquetas, setAnclaEtiquetas] = useState<HTMLElement | null>(null)
  const [datos, setDatos] = useState<DatosFicha | null>(null)
  const [cargando, setCargando] = useState(true)
  const [ocupado, setOcupado] = useState(false)
  const [anclaMas, setAnclaMas] = useState<HTMLElement | null>(null)
  // «Compartir» de la cabecera (2026-11-15) y lo del aviso en Telegram, que vive en su línea (2026-12-07): la ventana de
  // «Enviar otro aviso» y el número que hace releer el estado cuando el aviso sale o queda programado.
  const [reenviar, setReenviar] = useState(false)
  const [versionTelegram, setVersionTelegram] = useState(0)
  const [compartir, setCompartir] = useState(false)
  // La cabecera recogida a una línea; se recuerda en el aparato (vale para todos los recibidos).
  const [recogida, setRecogida] = useState(() => { try { return localStorage.getItem('punku_ficha_cabecera') === 'recogida' } catch { return false } })
  const alternarRecogida = () => setRecogida((v) => {
    try { localStorage.setItem('punku_ficha_cabecera', v ? 'abierta' : 'recogida') } catch { /* sin almacenamiento */ }
    return !v
  })
  const [pestana, setPestana] = useState<'mesa' | 'recepcion' | 'ficha' | 'pdf' | 'vinculos' | 'seguimiento' | 'proyecto' | 'casos' | 'analisis' | 'caso'>('ficha')
  // Sube cuando cambian los archivos del recibido (2026-10-31): el visor los pide otra vez.
  const [versionArchivos, setVersionArchivos] = useState(0)
  const [opcionesDoc, setOpcionesDoc] = useState<DocVinculo[]>([])
  const abrioMesa = useRef<number | null>(null)

  const cargar = useCallback(async () => {
    setCargando(true)
    try {
      const f = await api<FichaCompleta>(`/api/entradas/${id}`)
      // Abre en la vista limpia de su origen (una vez por recibido): la mesa virtual o la recepción (2026-10-31).
      if (abrioMesa.current !== id) {
        abrioMesa.current = id
        // `?pestana=caso` o `?pestana=analisis` (2026-11-14): el caso completo y «Estudiarla» abren ahí directo.
        const pedida = consulta.get('pestana')
        setPestana(pedida === 'caso' || pedida === 'analisis' ? pedida : f.via === 'mesa_virtual' ? 'mesa' : 'recepcion')
      }
      setFicha(f)
      setDatos(datosDe(f))
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo abrir el documento recibido.')
    } finally {
      setCargando(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])
  useEffect(() => {
    setTextoPegado('')
    setEstadoPegado({ fase: 'vacio' })
    setPropuestasPegado(null)
    setProyectoPegado('')
    setPestana('ficha')
    void cargar()
  }, [cargar])

  const original = useMemo(() => (ficha ? datosDe(ficha) : null), [ficha])
  const cambios = useMemo(() => {
    if (!datos || !original) return {}
    return Object.fromEntries(Object.entries(datos).filter(([k, v]) => original[k as keyof DatosFicha] !== v))
  }, [datos, original])
  const sucio = Object.keys(cambios).length > 0
  // El pegado aplicado a la ficha (constancia al guardar) y el evento que propone.
  const [pegado, setPegado] = useState<PegadoAplicado | null>(null)
  // Lo que el documento cambia en la Agenda (2026-11-11) y, si hay que elegir, la actividad elegida (su `clave`).
  const [evento, setEvento] = useState<{ ev: EventoPropuesto; existente: PropuestasEntrada['evento_existente']; crear: boolean;
    cambio?: PropuestasEntrada['agenda_cambio']; eleccion?: string | null } | null>(null)

  const guardar = async () => {
    setOcupado(true)
    try {
      // Lo que cambió a mano queda como 'persona'; lo aceptado del pegado, como 'pegado'.
      const origen_campos = { ...Object.fromEntries(Object.keys(cambios).map((k) => [k, 'persona' as const])), ...(pegado ? origenDePegado(pegado.aceptadas) : {}) }
      await api(`/api/entradas/${id}`, { method: 'PUT', body: JSON.stringify({ ...cambios, origen_campos }) })
      if (pegado) {
        const { aceptadas, rechazadas, ...resto } = pegado
        void registrarPegado({ ...resto, rechazados: rechazadas, entidad: `entrada:${id}`, campos_aplicados: Object.fromEntries([...aceptadas].map((k) => [k, (datos as unknown as Record<string, unknown>)[k]])) })
        setPegado(null)
      }
      if (evento?.crear && hayAgenda()) {
        try {
          // La Agenda es de Tareas y Agenda: el anfitrión la propone o la vincula («agenda.proponer_evento»).
          await proponerEvento(evento.ev as unknown as Record<string, unknown>, evento.existente?.id ?? null, `entrada:${id}`, evento.cambio, evento.eleccion)
        } catch (e) {
          alAvisar('error', `La ficha se guardó, pero no se pudo llevar a la Agenda${e instanceof Error && evento.cambio?.accion === 'elegir' ? `: ${e.message}` : '.'}`)
        }
        setEvento(null)
      }
      alAvisar('success', 'Ficha guardada.')
      await cargar()
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo guardar la ficha.')
    } finally {
      setOcupado(false)
    }
  }

  // El resultado del prompt pegado en la ficha (2026-11-03): se lee, se aplica y se guarda de una vez.
  const [textoPegado, setTextoPegado] = useState('')
  const [estadoPegado, setEstadoPegado] = useState<EstadoPegado>({ fase: 'vacio' })
  const [propuestasPegado, setPropuestasPegado] = useState<PropuestasEntrada | null>(null)
  const aplicarYGuardar = async (texto: string) => {
    if (!datos || !original || !texto.trim() || soloLectura) return
    setTextoPegado(texto)
    setEstadoPegado({ fase: 'leyendo' })
    try {
      const r = await api<{ lectura: { tipo: string; version: number | null; fuente: string; avisos: string[] }; campos: Record<string, unknown>;
        propuestas?: PropuestasEntrada; documentos?: { campos: Record<string, unknown> }[] }>('/api/entradas/pegar', {
        method: 'POST', body: JSON.stringify({ texto, actual: datos, excluir_id: id, ...(anexosEditables.length ? { nombre: principalActual, anexos: anexosEditables.map((a) => a.nombre) } : {}) }),
      })
      const claves = Object.keys(r.campos).filter((k) => k in datos || ['responde_a_documento_id', 'responde_a_propuesto', 'responde_a_motivo', 'requiere_revision'].includes(k))
      const nuevos = { ...datos, ...Object.fromEntries(claves.map((k) => [k, r.campos[k]])) } as DatosFicha
      const del_pegado = Object.fromEntries(claves.filter((k) => (original as unknown as Record<string, unknown>)[k] !== (nuevos as unknown as Record<string, unknown>)[k])
        .map((k) => [k, (nuevos as unknown as Record<string, unknown>)[k]]))
      // Lo que alguien ya cambió a mano y no guardó también se guarda, como suyo.
      const origen_campos = { ...Object.fromEntries(Object.keys(cambios).map((k) => [k, 'persona' as const])), ...origenDePegado(new Set(Object.keys(del_pegado))) }
      // Lo que no es del formulario (2026-11-17, REC-2026-00224): personas, pedidos, observaciones, códigos y la ficha de cada
      // anexo. REEMPLAZA lo del pegado anterior; sin esto, la ficha guardaba lo nuevo encima de lo del resultado equivocado.
      const p = r.propuestas
      const pegado = { ficha_extra: p?.ficha_extra ?? {}, identificadores: p?.identificadores ?? [], fichas_anexos: p?.fichas_anexos_por_id ?? {} }
      await api(`/api/entradas/${id}`, { method: 'PUT', body: JSON.stringify({ ...cambios, ...del_pegado, origen_campos, pegado }) })
      void registrarPegado({ tipo: r.lectura.tipo, version: r.lectura.version, fuente: r.lectura.fuente, texto, campos_propuestos: r.campos,
        campos_aplicados: del_pegado, rechazados: [], entidad: `entrada:${id}` })
      setPropuestasPegado(r.propuestas ?? null)
      setEvento(r.propuestas?.evento ? { ev: r.propuestas.evento, existente: r.propuestas.evento_existente ?? null, crear: true,
        cambio: r.propuestas.agenda_cambio ?? null, eleccion: null } : null)
      const otros = r.documentos?.length ?? 0
      const avisos = [...r.lectura.avisos,
        ...(r.propuestas?.duplicado ? [`El n.º STD ${r.propuestas.duplicado.std_numero} ya es de otro recibido: «${r.propuestas.duplicado.asunto}».`] : []),
        ...(r.propuestas?.requiere_revision ? ['La categoría no está clara: elíjala en la ficha; queda «Por revisar».'] : []),
        ...(otros ? [`El resultado trae ${otros} documento(s) más: súbalos con «Registrar documentos» y pegue ahí el mismo resultado; cada uno queda con su ficha.`] : [])]
      setEstadoPegado({ fase: 'aplicado', mensaje: `Guardado en la ficha: ${Object.keys(del_pegado).length} dato(s) del resultado del prompt.`, avisos })
      await cargar()
      alCambiar()
    } catch (e) {
      const d = e instanceof ErrorApi ? (e.detalle as { codigo?: string; errores?: string[] } | null) : null
      // El resultado de otro documento (2026-11-17, `pegado_ajeno`) no se guarda: se dice por qué.
      const conMotivo = d?.codigo === 'pegado_invalido' || d?.codigo === 'pegado_ajeno'
      setEstadoPegado({ fase: 'error', ajeno: d?.codigo === 'pegado_ajeno',
        mensaje: conMotivo ? d?.errores?.[0] ?? 'No se reconoció el formato.' : e instanceof Error ? e.message : 'No se pudo leer lo pegado.' })
    }
  }
  const agendarEvento = async () => {
    if (!evento) return
    try {
      await proponerEvento(evento.ev as unknown as Record<string, unknown>, evento.existente?.id ?? null, `entrada:${id}`, evento.cambio, evento.eleccion)
      alAvisar('success', evento.cambio?.accion === 'actualizar' || evento.cambio?.accion === 'elegir' ? 'Actividad actualizada en la Agenda.' : 'Actividad enviada a la Agenda.')
      setEvento(null)
    } catch (e) {
      alAvisar('error', e instanceof Error && evento.cambio?.accion === 'elegir' ? e.message : 'No se pudo llevar a la Agenda.')
    }
  }
  // Un proyecto de ley pegado en la ficha va a su pestaña, que lo lee (2026-11-03).
  const [proyectoPegado, setProyectoPegado] = useState('')
  // Y el seguimiento pegado (prompt 29), a la suya (2026-11-13).
  const [seguimientoPegado, setSeguimientoPegado] = useState('')
  /** Pegar en cualquier parte del recibido (2026-11-03): el resultado del prompt 13 se aplica y se guarda; el del 25, en
   *  «Proyecto de ley»; lo demás se pega como siempre. */
  const alPegarEnFicha = (e: React.ClipboardEvent) => {
    if (soloLectura) return
    const texto = e.clipboardData.getData('text')
    const formato = formatoPegado(texto)
    if (!formato || (e.target as HTMLElement).closest?.('[data-pegado]')) return
    e.preventDefault()
    if (formato === 'proyecto-ley-recibido') {
      setProyectoPegado(texto)
      setPestana('proyecto')
      return
    }
    if (formato === 'seguimiento-recibido') {
      if (!hayActuaciones()) return
      setSeguimientoPegado(texto)
      setPestana('seguimiento')
      return
    }
    setPestana('ficha')
    void aplicarYGuardar(texto)
  }
  const [confirmarEliminar, setConfirmarEliminar] = useState(false)
  const eliminar = async () => {
    setOcupado(true)
    try {
      const r = await api<{ papelera_id: number; etiqueta: string; dias: number }>(`/api/entradas/${id}`, { method: 'DELETE' })
      setConfirmarEliminar(false)
      alCambiar()
      if (alEliminar) alEliminar(r.papelera_id, r.etiqueta)
      else { alAvisar('success', `${r.etiqueta} está en la papelera: se puede restaurar durante ${r.dias} días.`); alCerrar?.() }
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo eliminar.')
    } finally {
      setOcupado(false)
    }
  }

  const accion = async (ruta: string, mensaje: string, cuerpo?: object) => {
    setOcupado(true)
    try {
      const r = await api<{ id?: number; ya_existia?: boolean }>(ruta, { method: 'POST', body: JSON.stringify(cuerpo ?? {}) })
      alAvisar('success', mensaje)
      await cargar()
      alCambiar()
      return r
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo completar la acción.')
      return null
    } finally {
      setOcupado(false)
    }
  }

  // «Responder» abre la ventana de la respuesta con IA (2026-11-16, ResponderConIA): con `pegar`, el borrador llega con la
  // caja de «Pegar el documento redactado» abierta (`?pegar=skill`, la entrada doble de «Nuevo documento»).
  const [responderIA, setResponderIA] = useState(false)
  const conPegar = (ruta: string) => `${ruta}${ruta.includes('?') ? '&' : '?'}pegar=skill`
  const responder = async (modelo = '', pegar = false) => {
    if (sucio) await guardar()
    const r = await accion(`/api/entradas/${id}/responder${modelo ? `?modelo=${modelo}` : ''}`,
      modelo === 'inasistencia' ? 'Borrador del oficio de agradecimiento y excusa creado y vinculado.' : 'Borrador del oficio de respuesta creado y vinculado.')
    const ruta = r?.id ? rutaDe(`doc:${r.id}`) : null
    if (ruta) navegar(pegar ? conPegar(ruta) : ruta)
  }
  const abrirRespuesta = async (pegar: boolean) => {
    const ruta = ficha?.respuesta ? rutaDe(`doc:${ficha.respuesta.id}`) : null
    if (ruta) navegar(pegar ? conPegar(ruta) : ruta)
    else await responder('', pegar)
  }

  // «Pedir ampliación» (2026-10-22): el oficio al remitente que pide más días hábiles, como «Reiterar»; el plazo se corre.
  const [ampliar, setAmpliar] = useState<{ dias: number; hasta: string } | null>(null)
  const elegirDias = async (dias: number) => {
    setAmpliar({ dias, hasta: '' })
    try {
      const r = await api<{ plazo: string }>(`/api/entradas/plazo?dias=${dias}&desde=${encodeURIComponent(ficha?.plazo ?? '')}`)
      setAmpliar((a) => (a && a.dias === dias ? { dias, hasta: r.plazo } : a))
    } catch { /* la fecha se verá al crear el oficio */ }
  }
  const pedirAmpliacion = async () => {
    if (!ampliar) return
    if (sucio) await guardar()
    const r = await accion(`/api/entradas/${id}/ampliacion`, `Borrador del oficio de ampliación creado: el plazo pasa al ${fechaCorta(ampliar.hasta) || 'nuevo día'}.`, { dias: ampliar.dias })
    setAmpliar(null)
    const ruta = r?.id ? rutaDe(`doc:${r.id}`) : null
    if (ruta) navegar(ruta)
  }

  // ¿Llegó impreso? (2026-11-11, el contrato de los temas): lo confirma una persona; solo con «Sí» va a «En físico».
  const fijarImpreso = async (impreso: boolean) => {
    setOcupado(true)
    try {
      const r = await api<{ cambio: boolean; tema_chat: string }>(`/api/entradas/${id}/impreso`, { method: 'POST', body: JSON.stringify({ impreso }) })
      await cargar()
      alCambiar()
      if (r.cambio) alAvisar('success', 'El aviso del chat pasa a su tema nuevo.')
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo cambiar.')
    } finally {
      setOcupado(false)
    }
  }

  // El tema del chat a mano (2026-11-13, punku/temas.py::elegir): lo elegido manda sobre la regla; vacío vuelve a ella.
  const elegirTema = async (tema: string) => {
    setOcupado(true)
    try {
      const r = await api<{ cambio: boolean }>(`/api/entradas/${id}/tema`, { method: 'POST', body: JSON.stringify({ tema_chat: tema || null }) })
      await cargar()
      alCambiar()
      if (r.cambio) alAvisar('success', 'El aviso del chat pasa a su tema nuevo.')
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo cambiar el tema.')
    } finally {
      setOcupado(false)
    }
  }

  // «Requiere atención» a mano (2026-11-09, punku/atencion.py): sí o no manda sobre la regla; null la devuelve a la regla.
  const fijarAtencion = async (valor: boolean | null) => {
    setOcupado(true)
    try {
      await api(`/api/entradas/${id}/atencion`, { method: 'PUT', body: JSON.stringify({ valor }) })
      await cargar()
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo cambiar.')
    } finally {
      setOcupado(false)
    }
  }

  // El rol de un oficio nuestro frente al recibido (2026-11-08): respuesta, traslado o consulta.
  const [rolNuevo, setRolNuevo] = useState<RolVinculo>('respuesta')
  const cambiarRol = async (docId: number, rol: RolVinculo) => {
    setOcupado(true)
    try {
      await api(`/api/entradas/${id}/vincular/${docId}/rol`, { method: 'PUT', body: JSON.stringify({ rol }) })
      alAvisar('success', `Ahora: ${ROLES_VINCULO.find((r) => r.v === rol)?.t.toLowerCase()}.`)
      await cargar()
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo cambiar.')
    } finally {
      setOcupado(false)
    }
  }

  const desvincular = async (docId: number) => {
    setOcupado(true)
    try {
      await api(`/api/entradas/${id}/vincular/${docId}`, { method: 'DELETE' })
      await cargar()
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo quitar el vínculo.')
    } finally {
      setOcupado(false)
    }
  }

  const buscarDocs = async (q: string) => {
    if (q.trim().length < 2) return setOpcionesDoc([])
    try {
      setOpcionesDoc(await buscarDocumentos<DocVinculo>(q))
    } catch {
      setOpcionesDoc([])
    }
  }

  // Los anexos que el equipo puede reordenar o volver principal (lo de la mesa virtual, no) y el principal de ahora.
  const anexosEditables = (ficha?.archivos ?? []).filter((a) => !a.principal && a.editable)
  const principalActual = (ficha?.archivos ?? []).find((a) => a.principal)?.nombre ?? ficha?.nombre_original ?? ''
  const hacerPrincipal = async (aid: number) => {
    setOcupado(true)
    try {
      await api(`/api/entradas/${id}/archivos/${aid}/principal`, { method: 'PUT' })
      alAvisar('success', 'Listo: ese archivo es ahora el documento principal.')
      setVersionArchivos((v) => v + 1)
      await cargar()
      alCambiar()
    } catch (e) {
      alAvisar('error', e instanceof Error ? e.message : 'No se pudo cambiar el principal.')
    } finally {
      setOcupado(false)
    }
  }

  // Los números de la cabecera se copian con un toque en su pastilla (2026-11-08): antes había filas «Registro · copiar»
  // repetidas en «Recepción».
  const copiarNumero = (rotulo: string, valor: string) =>
    copiarTexto(valor).then((ok) => alAvisar(ok ? 'info' : 'error', ok ? `${rotulo} copiado.` : 'No se pudo copiar.'))

  // El remitente se ve en el Directorio (2026-12-13): al abrir un recibido, el panel de la vista dividida que esté en el
  // Directorio va a su ficha.
  // Y lo demás que ya tiene: el documento con que se responde (o el oficio de la casa que este recibido contesta), su actividad en la Agenda y su tarea, cada uno en el
  // panel de su módulo (si está en su lista: a nadie se le saca de un trabajo abierto).
  const relacionadas = ficha ? [
    rutaDelRemitente(ficha),
    ficha.respuesta ? `/documentos/${ficha.respuesta.id}` : ficha.responde_a ? `/documentos/${ficha.responde_a.id}` : null,
    ficha.vinculado?.agenda?.id ? `/agenda?abrir=${ficha.vinculado.agenda.id}` : null,
    ficha.vinculado?.tareas?.id ? `/tareas?abrir=${ficha.vinculado.tareas.id}` : null,
  ].filter(Boolean).join('\n') : ''
  useEffect(() => {
    if (!relacionadas) return
    const t = window.setTimeout(() => relacionadas.split('\n').forEach((r) => mostrarRelacionado(r)), 600)
    return () => window.clearTimeout(t)
  }, [relacionadas])

  if (cargando && !ficha) return <LinearProgress />
  if (!ficha || !datos) return null
  const est = estadoDe(ficha.estado)
  const hoy = hoyIso()
  const abierta = ficha.estado === 'nueva' || ficha.estado === 'en_atencion'
  const requiere = ficha.requiere_atencion !== false
  // El plazo de un vistazo, con la misma lectura de la lista y del tablero (`plazo.ts`).
  const plazo = abierta && requiere && !ficha.evento_pasado ? lecturaPlazo(ficha, hoy) : null
  // Lo que ya tiene en la Agenda y en Tareas, para pintarlo en sus dos iconos (`marcas.ts`, puro).
  const enAgenda = deLaAgenda(ficha)
  const enTareas = deLasTareas(ficha)

  // Los datos de identidad del recibido, UNA vez, al principio de «Recepción» o de «Mesa virtual» (2026-11-08): el
  // estado, el plazo, el registro o el expediente y el STD (se copian con un toque), la campaña; y el documento con sus
  // páginas, su remitente y sus fechas. La cabecera queda con el asunto y las acciones.
  const datosRecibido = (
    <Box sx={{ mb: 2 }}>
      <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap', alignItems: 'center', mb: 0.75 }}>
        <Chip size="small" label={ficha.evento_pasado ? 'Cerrado: el evento pasó' : est.t} sx={{ height: 22, bgcolor: `${est.color}1A`, color: est.color, fontWeight: 600 }} />
        {plazo && (
          <Chip size="small" variant="outlined" label={`${plazo.texto} (${fechaCorta(plazo.fecha)})`}
            sx={{ height: 22, ...(plazo.tramo === 'vencido' ? { color: PALETA.error, borderColor: PALETA.error } : plazo.tramo === 'pronto' ? { color: PALETA.avisoOscuro, borderColor: PALETA.avisoBorde } : {}) }} />
        )}
        {ficha.mesa && (
          <Tooltip title="Copiar el número de expediente de la mesa virtual">
            <Chip size="small" variant="outlined" label={`Expediente ${ficha.mesa.expediente}`} onClick={() => void copiarNumero('Expediente', ficha.mesa!.expediente)}
              sx={{ height: 24, borderColor: PALETA.guinda, color: PALETA.guinda }} />
          </Tooltip>
        )}
        {!ficha.mesa && ficha.registro && (
          <Tooltip title="Copiar el número de registro">
            <Chip size="small" variant="outlined" label={ficha.registro} onClick={() => void copiarNumero('Registro', ficha.registro!)} sx={{ height: 24 }} />
          </Tooltip>
        )}
        {ficha.std_numero && (
          <Tooltip title="Copiar el número del STD">
            <Chip size="small" variant="outlined" label={`STD ${ficha.std_numero}`} onClick={() => void copiarNumero('N.º STD', ficha.std_numero!)} sx={{ height: 24 }} />
          </Tooltip>
        )}
        {ficha.campana && <Chip size="small" variant="outlined" label={ficha.campana} sx={{ height: 22 }} />}
      </Box>
      {/* Cuánto del plazo se fue (2026-12-13): una barra fina de la recepción a la fecha que cuenta, con sus días. */}
      {plazo && plazo.consumido !== null && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1, maxWidth: 360 }}>
          <BarraPlazo lectura={plazo} sx={{ flex: 1, minWidth: 80 }} />
          <Typography sx={{ fontSize: 12, color: colorTramo(plazo.tramo), whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>
            {plazo.dias_total !== null ? `${plazo.dias_pasados} de ${plazo.dias_total} días` : 'plazo cumplido'}
          </Typography>
        </Box>
      )}
      {/* Las tres preguntas de la recepción en una rejilla (2026-11-13, Edison a 375 px: los Sí | No empezaban en distinta
          x): la etiqueta a la izquierda y el selector en su columna, alineados; en el celular, el selector a la derecha y el
          tema del chat con su etiqueta arriba y a todo el ancho, para leerlo completo. */}
      {(abierta || ficha.parece_escaneo || ficha.ficha_extra?.recibido_impreso !== undefined || (ficha.temas_chat?.length ?? 0) > 0) && (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0, 1fr) auto', sm: 'max-content minmax(0, 1fr)' },
          columnGap: 2, rowGap: 0.75, alignItems: 'center', mb: 0.75 }}>
          {/* ¿Requiere atención? Una respuesta que no pide nada al despacho no queda por atender; una persona lo corrige aquí y
              la razón va en una línea tenue. «Responder» sigue a la mano en la cabecera. */}
          {abierta && (
            <>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>Requiere atención</Typography>
              <Box sx={{ justifySelf: { xs: 'end', sm: 'start' } }}>
                <Segmentado valor={requiere ? 'si' : 'no'} etiqueta="Requiere atención"
                  opciones={[{ v: 'si', t: 'Sí' }, { v: 'no', t: 'No' }]}
                  alElegir={(v) => { if (soloLectura || ocupado || (v === 'si') === requiere) return; void fijarAtencion(v === 'si') }} />
              </Box>
              {/* Venció (2026-11-23): lo ya atendido o que no pide respuesta se marca «No» y deja de avisarse como vencido. */}
              {ficha.vencida && requiere && !soloLectura && (
                <Typography variant="caption" color="text.secondary" sx={{ gridColumn: '1 / -1', mt: -0.5 }}>
                  Venció el plazo. Si ya se atendió o no pide respuesta, marque «No»: deja de avisarse como vencido.
                </Typography>
              )}
              {/* Demorado (2026-11-25): el documento no fija plazo; el que pasó lo sugirió la regla al registrarlo. */}
              {ficha.demorada && requiere && !soloLectura && (
                <Typography variant="caption" color="text.secondary" sx={{ gridColumn: '1 / -1', mt: -0.5 }}>
                  El documento no fija un plazo: el que pasó es el sugerido. Si se fija uno, cuenta como vencido al pasar.
                </Typography>
              )}
              {(ficha.requiere_atencion_razon || (ficha.requiere_atencion_fijada != null && !soloLectura)) && (
                <Box sx={{ gridColumn: '1 / -1', display: 'flex', alignItems: 'baseline', columnGap: 1, flexWrap: 'wrap', mt: -0.5 }}>
                  {ficha.requiere_atencion_razon && (
                    <Typography variant="caption" color="text.secondary">{ficha.requiere_atencion_razon}</Typography>
                  )}
                  {ficha.requiere_atencion_fijada != null && !soloLectura && (
                    <Button size="small" onClick={() => void fijarAtencion(null)} disabled={ocupado} sx={{ minWidth: 0, py: 0, px: 0.5, textTransform: 'none' }}>
                      Que lo decida la regla
                    </Button>
                  )}
                </Box>
              )}
            </>
          )}
          {/* ¿Se recibió impreso? Se pregunta cuando parece un escaneo o ya se respondió; quién envía y por qué va a su tema, en
              una línea tenue (2026-11-11). */}
          {(ficha.parece_escaneo || ficha.ficha_extra?.recibido_impreso !== undefined) && (
            <>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>¿Se recibió impreso?</Typography>
              <Box sx={{ justifySelf: { xs: 'end', sm: 'start' } }}>
                <Segmentado valor={ficha.recibido_impreso ? 'si' : 'no'} etiqueta="¿Se recibió impreso?"
                  opciones={[{ v: 'si', t: 'Sí' }, { v: 'no', t: 'No' }]}
                  alElegir={(v) => { if (soloLectura || ocupado || (v === 'si') === Boolean(ficha.recibido_impreso)) return; void fijarImpreso(v === 'si') }} />
              </Box>
            </>
          )}
          {/* A qué tema del chat va (2026-11-13): según la regla o el que eligió una persona; la línea tenue dice por qué. El
              texto elegido se parte en dos líneas antes que cortarse. */}
          {ficha.temas_chat && ficha.temas_chat.length > 0 && (
            <>
              <Typography variant="body2" sx={{ fontWeight: 600, gridColumn: { xs: '1 / -1', sm: 'auto' }, mb: { xs: -0.25, sm: 0 } }}>Tema del chat</Typography>
              <TextField select size="small" fullWidth value={ficha.tema_elegido ? (ficha.tema_chat ?? '') : ''} disabled={soloLectura || ocupado}
                sx={{ gridColumn: { xs: '1 / -1', sm: 'auto' }, maxWidth: { sm: 420 }, '& .MuiSelect-select': { whiteSpace: 'normal', lineHeight: 1.35 } }}
                inputProps={{ 'aria-label': 'Tema del chat' }}
                SelectProps={{ displayEmpty: true, MenuProps: { slotProps: { paper: { sx: { maxWidth: 'calc(100vw - 32px)' } } } } }}
                onChange={(e) => { const v = e.target.value; if (v !== (ficha.tema_elegido ? (ficha.tema_chat ?? '') : '')) void elegirTema(v) }}>
                <MenuItem value="" sx={{ whiteSpace: 'normal' }}>Según la regla: {ficha.tema_regla_nombre}</MenuItem>
                {ficha.temas_chat.map((t) => <MenuItem key={t.clave} value={t.clave} sx={{ whiteSpace: 'normal' }}>{t.nombre}</MenuItem>)}
              </TextField>
            </>
          )}
        </Box>
      )}
      {(ficha.remitente_tipo_etiqueta || ficha.tema_motivo) && (
        <Typography variant="caption" color="text.secondary" component="div" sx={{ mb: 0.5, wordBreak: 'break-word' }}>
          {[ficha.remitente_tipo_etiqueta, ficha.remitente_departamento, ficha.tema_motivo].filter(Boolean).join(' · ')}
        </Typography>
      )}
      <Typography variant="body2" sx={{ wordBreak: 'break-word' }}>
        {[ficha.documento, ficha.paginas && `${ficha.paginas} pág.`, ficha.fecha_documento && `del ${fechaCorta(ficha.fecha_documento)}`,
          ficha.fecha_recepcion && `recibido el ${fechaCorta(ficha.fecha_recepcion)}`].filter(Boolean).join(' · ')}
      </Typography>
      {/* El remitente va en su sección de «Recepción» (nombre, cargo, institución y su ficha del Directorio), no aquí. */}
    </Box>
  )

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: 0, height: '100%' }}>
      {(cargando || ocupado) && <LinearProgress sx={{ mb: -0.5 }} />}
      {/* Cabecera: solo el asunto y las acciones (2026-11-08, Edison, con una captura: «hay mucha información en la
          cabecera; esos datos, mover donde correspondan»). El estado, los números, el documento, el remitente y las fechas
          van UNA vez al principio de «Recepción» / «Mesa virtual» (`datosRecibido`); el pedido y «responde a», en
          «Respuestas y relaciones». */}
      {/* `flexShrink: 0` (2026-11-15, Edison: «Más plazo» se montaba encima de «Versiones del PDF»): en la columna flex la cabecera
          no se encoge bajo su contenido. */}
      {/* La cabecera se RECOGE a una línea (2026-12-13, Edison, con la ficha en un panel de la vista dividida: «abajo no me
          queda mucho espacio para revisar»): queda el asunto en un renglón con la flecha y cerrar; las acciones, el aviso de
          Telegram y las versiones siguen montados (ocultos), y vuelven con la misma flecha. Se recuerda en el aparato. */}
      <Box sx={{ px: { xs: 2, sm: 2.5 }, pt: recogida ? 0.75 : { xs: 1.75, sm: 2.25 }, pb: recogida ? 0.75 : 1.5, borderBottom: '1px solid', borderColor: 'divider', flexShrink: 0 }}>
        {/* En el celular los iconos (etiquetas, cerrar) flotan arriba a la derecha y el asunto fluye debajo de ellos a todo
            el ancho (2026-11-13, Edison: el título quedaba en una columna angosta con un hueco vacío a la derecha); desde la
            tableta, título e iconos van lado a lado, como siempre. */}
        <Box sx={{ display: recogida ? 'flex' : { xs: 'flow-root', sm: 'flex' }, alignItems: recogida ? 'center' : 'flex-start', gap: 1 }}>
          <Box sx={{ float: 'right', flexShrink: 0, order: recogida ? 2 : { sm: 2 }, display: 'flex', alignItems: 'center', gap: { xs: 0.5, sm: 1 }, ml: { xs: 1, sm: 0 }, mb: { xs: 0.25, sm: 0 }, mt: { xs: -0.5, sm: 0 } }}>
            {!soloLectura && <BotonEtiquetas cuantas={(ficha.etiquetas ?? []).length} alPulsar={(ev) => setAnclaEtiquetas(ev.currentTarget)} />}
            <MenuEtiquetasRecibido ancla={anclaEtiquetas} documentoId={ficha.id} ids={ficha.etiquetas ?? []} autos={ficha.etiquetas_auto ?? []}
              alCerrar={() => setAnclaEtiquetas(null)}
              alCambiar={(ids, apagadas, autos) => {
                setFicha((f) => (f ? { ...f, etiquetas: ids, etiquetas_auto: autos ?? (f.etiquetas_auto ?? []).map((a) => ({ ...a, apagada: apagadas.includes(a.clave) })) } : f))
                alCambiar()
              }} />
            <Tooltip title={recogida ? 'Mostrar las acciones' : 'Recoger la cabecera: más espacio para la ficha'}>
              <IconButton onClick={alternarRecogida} aria-label={recogida ? 'Mostrar las acciones' : 'Recoger la cabecera'} aria-expanded={!recogida} size="small"
                sx={{ '@media (pointer: coarse)': { width: 40, height: 40 } }}>
                {recogida ? <ExpandMoreIcon /> : <ExpandLessIcon />}
              </IconButton>
            </Tooltip>
            {alCerrar && (
              <IconButton onClick={alCerrar} aria-label="Cerrar el detalle" size="small" sx={{ '@media (pointer: coarse)': { width: 40, height: 40 } }}>
                <CloseIcon />
              </IconButton>
            )}
          </Box>
          <Box sx={{ minWidth: 0, flex: 1, order: recogida ? 1 : { sm: 1 } }}>
            <Typography component="h2" title={recogida ? ficha.asunto || ficha.documento || undefined : undefined}
              sx={recogida
                ? { fontWeight: 700, fontSize: 14, lineHeight: 1.3, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }
                : { fontWeight: 700, fontSize: { xs: 16, sm: 20 }, lineHeight: 1.3, letterSpacing: '-0.01em', wordBreak: 'break-word' }}>
              {/* El nombre del archivo nunca hace de asunto (2026-11-10, REC-2026-00110 «Scan20261110123940»). */}
              {ficha.asunto || ficha.documento || <Box component="span" sx={{ color: 'text.secondary', fontWeight: 600 }}>Sin asunto, por completar</Box>}
            </Typography>
            {/* Las etiquetas ya no se repiten junto al título (2026-11-10, Edison marcó con una X la de la cabecera): se
                ven en la lista y se ponen con el botón «Etiquetas». */}
          </Box>
        </Box>
        <Box sx={{ display: recogida ? 'none' : 'block' }}>
        {/* 2026-10-06: quitado el aviso «Sin respuesta: el plazo venció…»: lo dice el chip rojo del plazo. */}
        {ficha.respuesta && (
          <Alert severity={ficha.estado === 'respondida' ? 'success' : 'info'} variant="outlined" sx={{ mt: 1, py: 0 }}
            action={rutaDe(`doc:${ficha.respuesta.id}`) && (
              <>
                {/* Redactarla con IA si aún está en curso (2026-11-16): la misma ventana de «Responder», sobre este oficio. */}
                {!soloLectura && ficha.estado !== 'respondida' && (
                  <Button size="small" color="inherit" onClick={() => setResponderIA(true)}>Con IA</Button>
                )}
                <Button size="small" color="inherit" onClick={() => navegar(rutaDe(`doc:${ficha.respuesta!.id}`)!)}>Abrir</Button>
              </>
            )}>
            {ficha.estado === 'respondida' ? 'Respondido con' : 'Respuesta en curso:'} {ficha.respuesta.numero} ({ficha.respuesta.estado.toLowerCase()})
          </Alert>
        )}
        {/* Atendido por TRASLADO a otras entidades o en CONSULTA antes de responder (2026-11-08): los oficios, en una línea;
            el detalle (quién respondió y quién falta), en «Relaciones». */}
        {!ficha.respuesta && (['traslado', 'consulta'] as const).map((rol) => {
          const docs = ficha.vinculos.filter((v) => v.rol === rol)
          if (!docs.length) return null
          const texto = rol === 'traslado'
            ? `${ficha.estado === 'respondida' ? 'Atendido por traslado' : 'Traslado en curso'}: ${docs.map((d) => `${d.numero} (${d.estado.toLowerCase()})`).join(' · ')}`
            : `En consulta: ${docs.map((d) => `${d.numero} (${d.estado.toLowerCase()})`).join(' · ')}; falta responder al remitente`
          return (
            <Alert key={rol} severity={rol === 'traslado' && ficha.estado === 'respondida' ? 'success' : 'info'} variant="outlined" sx={{ mt: 1, py: 0 }}
              action={<Button size="small" color="inherit" onClick={() => setPestana('vinculos')}>Ver</Button>}>
              {texto}
            </Alert>
          )
        })}
        {(ficha.ampliaciones ?? []).map((a) => (
          <Typography key={a.documento_id} variant="body2" color="text.secondary" sx={{ mt: 0.75, display: 'flex', gap: 0.75, alignItems: 'center', flexWrap: 'wrap' }}>
            Plazo ampliado {a.dias} días hábiles, del {fechaCorta(a.antes)} al {fechaCorta(a.plazo)}.
            {rutaDe(`doc:${a.documento_id}`) && (
              <Button size="small" sx={{ minWidth: 0, p: 0, minHeight: 24, textTransform: 'none' }} onClick={() => navegar(rutaDe(`doc:${a.documento_id}`)!)}>Abrir el oficio</Button>
            )}
          </Typography>
        ))}
        {/* Acciones (rediseño del 2026-11-08): «Responder» como principal; al lado, lo que corresponde a ESTE documento
            (excusar una invitación, pedir más plazo, agendar, crear tarea); lo demás (archivar, copiar la cita, eliminar), en
            «⋯». En el celular los secundarios quedan como iconos con su nombre al pasar o mantener pulsado. */}
        {!soloLectura && (
          <Box sx={{ display: 'flex', gap: 0.75, alignItems: 'center', flexWrap: 'wrap', mt: 1.5 }}>
            {abierta && !ficha.respuesta && hayDocumentos() && (
              <Button size="small" variant="contained" startIcon={<ReplyOutlinedIcon />} onClick={() => setResponderIA(true)} disabled={ocupado} sx={{ borderRadius: 999, px: 2 }}>
                Responder
              </Button>
            )}
            {/* Compartir el documento (2026-11-15, Edison: «un botón para volver a mandar a Telegram y otro para compartir
                por WhatsApp, correo u otro»): en el celular, iconos con su nombre al pulsar. Lo de Telegram se fue a su línea
                (`EstadoTelegram`, 2026-12-07), que dice además dónde está el aviso y permite quitarlo del grupo. */}
            {ficha.tiene_pdf && (
              <Tooltip title="Compartir el documento por WhatsApp, correo u otro medio">
                <Button size="small" variant="outlined" startIcon={<IosShareOutlinedIcon />} onClick={() => setCompartir(true)} disabled={ocupado}
                  sx={{ borderRadius: 999, minWidth: 0, '& .MuiButton-startIcon': { mr: { xs: 0, sm: 1 } } }} aria-label="Compartir">
                  <Box component="span" sx={{ display: { xs: 'none', sm: 'inline' } }}>Compartir</Box>
                </Button>
              </Tooltip>
            )}
            {abierta && !ficha.respuesta && hayDocumentos() && (ficha.categoria === 'invitacion' || ficha.clase === 'invitacion' || ficha.clase === 'citacion' || ficha.atencion === 'agendar') && (
              <Tooltip title="El oficio que agradece la invitación y excusa la inasistencia; se revisa antes de generarlo">
                <Button size="small" variant="outlined" onClick={() => void responder('inasistencia')} disabled={ocupado} sx={{ borderRadius: 999 }}>No podrá asistir</Button>
              </Tooltip>
            )}
            {abierta && ficha.plazo && hayDocumentos() && (
              <Tooltip title="El oficio al remitente que pide más días hábiles para atenderlo; el plazo se corre">
                <Button size="small" variant="outlined" startIcon={<MoreTimeOutlinedIcon />} onClick={() => void elegirDias(7)} disabled={ocupado} sx={{ borderRadius: 999 }}>
                  Más plazo
                </Button>
              </Tooltip>
            )}
            {/* Tareas y Agenda, si está (sola, no): sus pantallas, con el recibido. */}
            {hayTareas() && (
              <>
                <IconoConEstado que={enAgenda} etiqueta="Agendar"
                  alTocar={() => navegar(enAgenda.id ? `/agenda?abrir=${enAgenda.id}` : `/agenda?nuevo=1&entrada=${id}`)}>
                  <EventOutlinedIcon fontSize="small" />
                </IconoConEstado>
                <IconoConEstado que={enTareas} etiqueta="Crear tarea"
                  alTocar={() => navegar(enTareas.id ? `/tareas?abrir=${enTareas.id}` : `/tareas?nueva=1&entrada=${id}`)}>
                  <AddTaskOutlinedIcon fontSize="small" />
                </IconoConEstado>
              </>
            )}
            {/* Las notas adhesivas del recibido (2026-12-13): apuntes de cada quien o compartidos, sin tocar el registro. Las
                guarda el anfitrión; sin él (la Mesa sola), no aparece. */}
            <NotasAdhesivas entidad={`entrada:${id}`} variante="icono" rotulo={ficha.registro || ficha.mesa?.expediente || `recibido ${id}`} />
            {/* OCR, sello de recepción, comprimir o foliar lo recibido (Raphi R6): sin Raphi montada, no aparece. El
                resultado se guarda COMO VERSIÓN junto al original, que no se toca (decisión de Edison, 2026-10-27). */}
            {ficha.tiene_pdf && (
              <Pieza pieza="raphi.Acciones" variante="icono" nombre={`${(ficha.registro || ficha.mesa?.expediente || ficha.std_numero || `recibido-${id}`).replace(/[\\/:*?"<>|]+/g, '-')}.pdf`}
                archivo={() => descargarBlob(`/api/entradas/${id}/pdf`)} sugeridas={['sello', 'comprimir', 'foliar']}
                etiquetaGuardar="Guardar como versión"
                guardar={async (resultado: Blob, nombre: string) => {
                  const datos = new FormData()
                  datos.append('archivo', resultado, nombre)
                  await subirArchivo(`/api/entradas/${id}/versiones`, datos)
                  await cargar()
                  alAvisar('success', `«${nombre}» quedó como versión; el PDF recibido sigue igual.`)
                }} />
            )}
            <Tooltip title="Más acciones">
              <IconButton size="small" onClick={(e) => setAnclaMas(e.currentTarget)} aria-label="Más acciones"><MoreHorizIcon fontSize="small" /></IconButton>
            </Tooltip>
            <Menu anchorEl={anclaMas} open={Boolean(anclaMas)} onClose={() => setAnclaMas(null)} slotProps={{ paper: { sx: { borderRadius: 2.5, minWidth: 240 } } }}>
              <MenuItem onClick={() => { setAnclaMas(null); void copiarTexto(ficha.cita).then(() => alAvisar('info', 'Cita copiada: péguela en la Referencia del oficio.')) }}>
                <ListItemIcon><ContentCopyIcon fontSize="small" /></ListItemIcon><ListItemText primary="Copiar la cita" secondary="Para la Referencia de un oficio" />
              </MenuItem>
              {ficha.estado !== 'archivada' ? (
                <MenuItem disabled={ocupado} onClick={() => { setAnclaMas(null); void accion(`/api/entradas/${id}/archivar`, 'Archivado. Se puede reabrir cuando haga falta.') }}>
                  <ListItemIcon><ArchiveOutlinedIcon fontSize="small" /></ListItemIcon><ListItemText primary="Archivar" />
                </MenuItem>
              ) : (
                <MenuItem disabled={ocupado} onClick={() => { setAnclaMas(null); void accion(`/api/entradas/${id}/reabrir`, 'Reabierto.') }}>
                  <ListItemIcon><UnarchiveOutlinedIcon fontSize="small" /></ListItemIcon><ListItemText primary="Reabrir" />
                </MenuItem>
              )}
              {/* Eliminar a la papelera (2026-11-03, Edison: «que haya una opción de borrar un registro»). */}
              {ficha.via !== 'mesa_virtual' && (
                <MenuItem disabled={ocupado || Boolean(ficha.eliminar?.motivo)} onClick={() => { setAnclaMas(null); setConfirmarEliminar(true) }}>
                  <ListItemIcon><DeleteOutlineIcon fontSize="small" sx={{ color: PALETA.error }} /></ListItemIcon>
                  <ListItemText primary="Eliminar" secondary={ficha.eliminar?.motivo || 'Va a la papelera'} primaryTypographyProps={{ color: PALETA.error }} />
                </MenuItem>
              )}
            </Menu>
          </Box>
        )}
        {/* Lo que este recibido tiene en el grupo de Telegram, y sus dos acciones (2026-12-07): una línea tenue, para que
            nadie tenga que abrir el menú de moderación de Telegram. */}
        <EstadoTelegram entradaId={id} soloLectura={soloLectura} version={versionTelegram} alReenviar={() => setReenviar(true)} alAvisar={alAvisar} />
        {/* Las versiones del PDF (Raphi R6): tocar una la descarga; el original sigue siendo el de arriba. */}
        {ficha.versiones.length > 0 && (
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, flexWrap: 'wrap', mt: 1.25 }}>
            <Typography variant="caption" color="text.secondary">Versiones del PDF:</Typography>
            {ficha.versiones.map((v) => (
              <Chip key={v.id} size="small" variant="outlined" icon={<DownloadIcon />} label={v.nombre || v.archivo}
                title={`${v.archivo}${v.creado_en ? ` · ${new Date(v.creado_en).toLocaleString('es-PE')}` : ''}`}
                onClick={() => void descargarArchivo(`/api/entradas/${id}/versiones/${v.id}/pdf`, v.archivo)} />
            ))}
          </Box>
        )}
        </Box>
      </Box>

      <Tabs value={pestana} onChange={(_, v) => setPestana(v)} variant="scrollable" allowScrollButtonsMobile sx={{ px: 1, minHeight: 40, borderBottom: '1px solid', borderColor: 'divider', '& .MuiTab-root': { minHeight: 40, textTransform: 'none' } }}>
        {ficha.via === 'mesa_virtual' ? <Tab value="mesa" label="Mesa virtual" /> : <Tab value="recepcion" label="Recepción" />}
        <Tab value="ficha" label="Ficha" />
        {/* El caso completo (2026-11-14): el pedido, nuestros oficios, lo que respondieron y «Compartir». */}
        <Tab value="caso" label="Caso completo" />
        {!pdfAparte && <Tab value="pdf" label="PDF" />}
        {/* Sin documentos propios, mapa ni seguimiento (la Mesa de Partes sola), estas pestañas no tienen qué mostrar. */}
        {(ficha.vinculos.length > 0 || hayDocumentos() || hay('MapaLocal')) && (
          <Tab value="vinculos" label={`Relaciones${ficha.vinculos.length ? ` (${ficha.vinculos.length})` : ''}`} />
        )}
        {hayActuaciones() && <Tab value="seguimiento" label="Seguimiento" />}
        {/* El laboratorio documental (2026-11-07): sus códigos y sus fichas de caso; el análisis especializado (prompt 26). */}
        <Tab value="casos" label="Casos" />
        <Tab value="analisis" label="Análisis" />
        {/* La propuesta de ley que trae (prompt 25, 2026-11-03): su ficha y el mensaje del grupo. */}
        <Tab value="proyecto" label={ficha.proyecto_ley ? 'Proyecto de ley ✓' : 'Proyecto de ley'} />
      </Tabs>

      <Desplazable sx={{ flex: 1 }} sxContenido={{ p: { xs: 1.5, sm: 2 } }} onPasteCapture={alPegarEnFicha}>
        {(pestana === 'recepcion' || pestana === 'mesa') && datosRecibido}
        {pestana === 'mesa' && ficha.via === 'mesa_virtual' && (
          <PanelMesaVirtual
            entradaId={id}
            soloLectura={soloLectura}
            respuesta={ficha.respuesta}
            vinculos={ficha.vinculos}
            alCambiar={() => { void cargar(); alCambiar() }}
            alAvisar={alAvisar}
          />
        )}
        {pestana === 'recepcion' && ficha.via !== 'mesa_virtual' && (
          <PanelRecepcion ficha={ficha} equipo={equipo} soloLectura={soloLectura}
            alCambiar={() => { void cargar(); alCambiar() }} alAvisar={alAvisar} />
        )}
        {/* Los archivos del envío viven en la recepción (2026-11-07, Edison: «la lista general de archivos debe permanecer en
            la sección de recepción y no repetirse en la ficha»): verlos, descargarlos con su original, sumar, ordenar, unir. */}
        {(pestana === 'recepcion' || pestana === 'mesa') && (
          <GestionArchivos entradaId={id} soloLectura={soloLectura} alAvisar={alAvisar} version={versionArchivos} principalFijo={ficha.via === 'mesa_virtual'}
            elegido={archivoSel} alElegir={(aid) => { elegirArchivo(aid); if (!pdfAparte) setPestana('pdf') }}
            alCambiar={() => { setVersionArchivos((v) => v + 1); void cargar(); alCambiar() }} />
        )}
        {pestana === 'ficha' && !pdfAparte && (ficha.archivos?.length ?? 0) > 1 && (
          // Qué documento del envío muestra la ficha (2026-11-07): el que se ve en el visor. Con el visor en su columna, sus
          // pastillas son el único selector (2026-11-08: antes se repetían aquí); sin él, se elige aquí.
          <Box sx={{ display: 'flex', gap: 0.5, overflowX: 'auto', mb: 1.25, pb: 0.25 }}>
            {(ficha.archivos ?? []).filter((a) => a.principal || a.editable !== false).map((a) => (
              <Chip key={a.id} size="small" onClick={() => elegirArchivo(a.id)} color={a.id === archivoSel ? 'primary' : 'default'} variant={a.id === archivoSel ? 'filled' : 'outlined'}
                label={a.principal ? 'Documento principal' : a.ficha?.documento || a.descripcion || a.nombre} title={a.nombre} sx={{ flexShrink: 0, maxWidth: 260 }} />
            ))}
          </Box>
        )}
        {pestana === 'ficha' && archivoSel > 0 && (() => {
          const a = (ficha.archivos ?? []).find((x) => x.id === archivoSel)
          return a ? (
            <FichaArchivo entradaId={id} archivo={a} soloLectura={soloLectura} alAvisar={alAvisar} alVolver={() => elegirArchivo(0)}
              alGuardar={() => { setVersionArchivos((v) => v + 1); void cargar() }} />
          ) : null
        })()}
        {pestana === 'ficha' && !(archivoSel > 0 && (ficha.archivos ?? []).some((x) => x.id === archivoSel)) && (
          <>
            <PropuestaRespondeA ficha={ficha} soloLectura={soloLectura} alCambiar={() => { void cargar(); alCambiar() }} alAvisar={alAvisar} />
            {ficha.categoria === 'proyecto_ley' && !ficha.proyecto_ley && (
              <Alert severity="info" sx={{ mb: 1.5 }} action={<Button size="small" color="inherit" onClick={() => setPestana('proyecto')}>Abrir</Button>}>
                Trae un proyecto de ley: en «Proyecto de ley» se registran sus datos y se comparten con el equipo.
              </Alert>
            )}
            {!soloLectura && (
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, mb: 1.5 }}>
                {/* Pegar el resultado del prompt LO GUARDA (2026-11-03, Edison: «pego los resultados de la IA pero no se
                    reflejan en los formularios»): antes había que leer, aplicar y además «Guardar cambios». */}
                <PegadoDirecto texto={textoPegado} estado={estadoPegado} varios={1 + anexosEditables.length} enFicha
                  alCambiar={(t) => { setTextoPegado(t); setEstadoPegado({ fase: t.trim() ? 'pendiente' : 'vacio' }) }}
                  alAplicar={(t) => void aplicarYGuardar(t)} />
                {!!propuestasPegado?.principal_indice && anexosEditables[propuestasPegado.principal_indice - 1] && (
                  <Alert severity="info" sx={{ py: 0 }}
                    action={!soloLectura && <Button size="small" color="inherit" onClick={() => void hacerPrincipal(anexosEditables[propuestasPegado.principal_indice! - 1].id)}>Hacer principal</Button>}>
                    El documento principal es «{propuestasPegado.principal}».
                  </Alert>
                )}
                {propuestasPegado?.responde_a_propuesto && !propuestasPegado?.responde_a && (
                  <Alert severity="info" sx={{ py: 0 }}>Podría responder a nuestro {propuestasPegado.responde_a_propuesto.numero} ({propuestasPegado.responde_a_motivo}): confírmelo arriba.</Alert>
                )}
                {evento && (
                  <>
                    <PropuestaEvento evento={evento.ev} existente={evento.existente} marcado={evento.crear} alMarcar={(v) => setEvento({ ...evento, crear: v })}
                      cambio={evento.cambio} eleccion={evento.eleccion} alElegir={(c) => setEvento({ ...evento, eleccion: c })} />
                    {!sucio && evento.crear && evento.cambio?.accion !== 'sin_actividad' && (
                      <Box><Button size="small" variant="outlined" startIcon={<EventOutlinedIcon />} disabled={ocupado || (evento.cambio?.accion === 'elegir' && !evento.eleccion)}
                        onClick={() => void agendarEvento()}>
                        {evento.cambio?.accion === 'actualizar' || evento.cambio?.accion === 'elegir' ? 'Actualizar en la Agenda' : 'Agendar esta actividad'}
                      </Button></Box>
                    )}
                  </>
                )}
              </Box>
            )}
            <FormularioFicha valor={datos} alCambiar={(c) => setDatos({ ...datos, ...c })} equipo={equipo} campanas={campanas} soloLectura={soloLectura}
              // Elegir el tipo ES confirmarlo: la duda de la IA se va con la decisión, sin esperar a guardar.
              remitenteDicho={{ confianza: 'remitente_tipo' in cambios ? '' : (ficha.remitente_tipo_confianza ?? ''),
                evidencia: ficha.remitente_evidencia ?? '' }} />
            {/* 2026-11-08: quitadas las líneas «Archivo: … · pág. · registrado por» y «Los N archivos se gestionan en…»: el
                nombre del archivo está en «Recepción», las páginas en la cabecera y quién lo registró, en «Recepción». */}
          </>
        )}
        {pestana === 'pdf' && !pdfAparte && (
          // Con varios archivos, el visor los recorre (2026-10-31); el que se ve es el de la ficha (2026-11-07).
          <VisorArchivos entradaId={id} alto="70dvh" version={versionArchivos} respaldo={ficha.nombre_original} elegido={archivoSel} alElegir={elegirArchivo} />
        )}
        {pestana === 'caso' && <CasoCompleto entradaId={id} alAvisar={alAvisar} />}
        {pestana === 'casos' && <CasosRecibido entradaId={id} soloLectura={soloLectura} alAvisar={alAvisar} alCambiar={alCambiar} />}
        {pestana === 'analisis' && (
          <AnalisisRecibido entradaId={id} archivos={ficha.archivos ?? []} archivoId={archivoSel} soloLectura={soloLectura} alAvisar={alAvisar}
            alCambiar={() => { void cargar(); alCambiar() }} />
        )}
        {pestana === 'vinculos' && (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
            <RespondeA ficha={ficha} soloLectura={soloLectura} alCambiar={() => { void cargar(); alCambiar() }} alAvisar={alAvisar} />
            {/* CÓMO LO ATENDEMOS (2026-11-08, Edison: «no respondimos directamente: enviamos un documento a otra institución para que
                responda…; o esas instituciones nos responden y luego respondemos nosotros»): cada oficio nuestro con su rol, que se
                cambia; el de traslado o consulta muestra a quién fue y quién respondió. */}
            <Typography variant="overline" sx={{ color: 'text.secondary', lineHeight: 1.6, mt: 1 }}>Cómo lo atendemos</Typography>
            {ficha.vinculos.length === 0 && (
              <Typography variant="body2" color="text.secondary">
                Ningún oficio nuestro todavía. Use «Responder», cítelo en una Referencia o vincule uno abajo.
              </Typography>
            )}
            {ficha.vinculos.map((v) => (
              <Box key={v.relacion_id} sx={{ p: 1, border: '1px solid', borderColor: 'divider', borderRadius: 1.5, display: 'flex', flexDirection: 'column', gap: 0.75 }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                  <Box sx={{ minWidth: 0, flex: 1, cursor: 'pointer' }} onClick={() => { const r = rutaDe(`doc:${v.id}`); if (r) navegar(r) }}>
                    <Typography variant="body2" sx={{ fontWeight: 600 }}>{v.numero}</Typography>
                    <Typography variant="caption" color="text.secondary" component="div" noWrap title={v.asunto}>{v.asunto} · {v.estado.toLowerCase()}</Typography>
                  </Box>
                  <TextField select size="small" value={v.rol ?? 'respuesta'} disabled={soloLectura || ocupado} sx={{ minWidth: 220 }}
                    onChange={(e) => void cambiarRol(v.id, e.target.value as RolVinculo)}>
                    {ROLES_VINCULO.map((r) => <MenuItem key={r.v} value={r.v} title={r.ayuda}>{r.t}</MenuItem>)}
                  </TextField>
                  {!soloLectura && (
                    <Tooltip title="Quitar el vínculo">
                      <IconButton size="small" onClick={() => void desvincular(v.id)} aria-label="Quitar el vínculo"><LinkOffIcon fontSize="small" /></IconButton>
                    </Tooltip>
                  )}
                </Box>
                {(v.rol === 'traslado' || v.rol === 'consulta') && (
                  <Box sx={{ pl: 1, borderLeft: '2px solid', borderColor: 'divider' }}>
                    <ControlDeRespuestas docId={v.id} soloLectura={soloLectura} alAvisar={alAvisar} />
                  </Box>
                )}
              </Box>
            ))}
            {!soloLectura && hayDocumentos() && (
              <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
                <TextField select size="small" label="Como" value={rolNuevo} onChange={(e) => setRolNuevo(e.target.value as RolVinculo)} sx={{ minWidth: 220 }}>
                  {ROLES_VINCULO.map((r) => <MenuItem key={r.v} value={r.v}>{r.t}</MenuItem>)}
                </TextField>
                <Autocomplete sx={{ flex: '1 1 280px' }}
                  options={opcionesDoc}
                  getOptionLabel={(o) => `${o.numero_completo}: ${o.asunto}`}
                  filterOptions={(x) => x}
                  onInputChange={(_, v) => void buscarDocs(v)}
                  onChange={(_, o) => o && void accion(`/api/entradas/${id}/vincular`, `${o.numero_completo} quedó vinculado: ${ROLES_VINCULO.find((r) => r.v === rolNuevo)?.t.toLowerCase()}.`, { documento_id: o.id, rol: rolNuevo })}
                  renderInput={(p) => <TextField {...p} size="small" label="Vincular un oficio nuestro" placeholder="Número o asunto" />}
                  noOptionsText="Escriba el número o parte del asunto"
                />
              </Box>
            )}
            <MapaLocal foco={`entrada:${id}`} alto={220} titulo="Relaciones de este documento recibido" />
          </Box>
        )}
        {pestana === 'seguimiento' && (
          // Con su prompt y su caja de pegado en línea (2026-11-13, SeguimientoRecibido.tsx).
          <SeguimientoRecibido key={`${id}-${seguimientoPegado.length}`} ficha={ficha} soloLectura={soloLectura} alAvisar={alAvisar}
            pegadoInicial={seguimientoPegado} />
        )}
        {pestana === 'proyecto' && (
          <ProyectoLey key={`${id}-${proyectoPegado.length}`} ficha={ficha} soloLectura={soloLectura} alAvisar={alAvisar} pegadoInicial={proyectoPegado}
            alGuardar={() => { setProyectoPegado(''); void cargar(); alCambiar() }} />
        )}
      </Desplazable>

      {sucio && !soloLectura && (
        <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end', p: 1.25, borderTop: '1px solid', borderColor: 'divider', bgcolor: PALETA.superficieTenue }}>
          <Button color="inherit" onClick={() => { setDatos(original); setPegado(null); setEvento(null) }} disabled={ocupado}>Descartar</Button>
          <Button variant="contained" onClick={() => void guardar()} disabled={ocupado}>Guardar cambios</Button>
        </Box>
      )}
      {reenviar && <ReenviarAviso abierto ficha={ficha} alCerrar={() => setReenviar(false)}
        alHecho={(m) => { alAvisar('success', m); setVersionTelegram((v) => v + 1); void cargar() }} />}
      <ResponderConIA abierto={responderIA} entradaId={ficha.id} yaHay={Boolean(ficha.respuesta)} alCerrar={() => setResponderIA(false)}
        alAbrirBorrador={abrirRespuesta} alAvisar={alAvisar} />
      {compartir && (
        <CompartirRespuesta abierto entradaId={ficha.id} queEs="documento" titulo={ficha.documento || ficha.asunto || 'Documento recibido'} pedidoId={null}
          beneficiario={{ nombre: '', cargo: '', persona_id: null, institucion_id: null, institucion: '', contactos: [] }}
          alCerrar={() => setCompartir(false)} alCompartido={() => setCompartir(false)} alAvisar={alAvisar} />
      )}
      <Dialog open={confirmarEliminar} onClose={() => !ocupado && setConfirmarEliminar(false)} fullWidth maxWidth="xs">
        <DialogTitle sx={{ pb: 0.5 }}>¿Eliminar {ficha.registro || 'este recibido'}?</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary">
            Va a la papelera con sus archivos y se puede restaurar durante 30 días. Su número de registro queda reservado: no se da a otro.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmarEliminar(false)} disabled={ocupado}>Cancelar</Button>
          <Button color="error" variant="contained" disableElevation onClick={() => void eliminar()} disabled={ocupado}>Eliminar</Button>
        </DialogActions>
      </Dialog>
      <Dialog open={Boolean(ampliar)} onClose={() => setAmpliar(null)} fullWidth maxWidth="xs">
        <DialogTitle sx={{ pb: 0.5 }}>Pedir ampliación de plazo</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
            Se crea el borrador del oficio al remitente, con este recibido en la Referencia. El plazo vence el {fechaCorta(ficha.plazo)}.
          </Typography>
          <Box sx={{ display: 'flex', gap: 0.75, flexWrap: 'wrap' }}>
            {[5, 7, 10, 15].map((d) => (
              <Chip key={d} label={`${d} días hábiles`} onClick={() => void elegirDias(d)} color={ampliar?.dias === d ? 'primary' : 'default'}
                variant={ampliar?.dias === d ? 'filled' : 'outlined'} />
            ))}
          </Box>
          <Typography variant="body2" sx={{ mt: 1.5 }}>
            {ampliar?.hasta ? <>Nuevo plazo: <b>{fechaCorta(ampliar.hasta)}</b></> : ' '}
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setAmpliar(null)}>Cancelar</Button>
          <Button variant="contained" disableElevation onClick={() => void pedirAmpliacion()} disabled={ocupado || !ampliar}>Crear el oficio</Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
