/**
 * El módulo web de la Mesa de Partes (proyecto Punku; fase 10.2b P4 del contrato de Tiqsi, 2026-10-20): su pantalla, su
 * ruta, su página pública y cómo entra al menú del anfitrión. Qillqa arma con esto su entrada en el menú (navegacion.ts)
 * y sus rutas (App.tsx); la página de la Mesa de Partes SOLA (src/punku_sola.tsx), su cáscara mínima.
 *
 * Lo que llega al despacho —cartas, oficios, invitaciones, citaciones, y lo que entra por la mesa de partes virtual—
 * con su ficha, responsable, plazo y respuesta (antes «Recibidos»; módulo propio desde el 2026-10-12). El id, la ruta
 * (`/recibidos`) y la API (`entradas`) no cambian: solo lo visible. La mesa de partes virtual es PÚBLICA, sin sesión:
 * quien envía documentos al despacho no tiene cuenta (backend/app/api/mesa_publica.py).
 */
import MoveToInboxOutlinedIcon from '@mui/icons-material/MoveToInboxOutlined'
import PendingActionsOutlinedIcon from '@mui/icons-material/PendingActionsOutlined'
import EventBusyOutlinedIcon from '@mui/icons-material/EventBusyOutlined'
import HourglassBottomOutlinedIcon from '@mui/icons-material/HourglassBottomOutlined'
import FormatListBulletedIcon from '@mui/icons-material/FormatListBulleted'
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined'
import ManageSearchOutlinedIcon from '@mui/icons-material/ManageSearchOutlined'
import FolderSpecialOutlinedIcon from '@mui/icons-material/FolderSpecialOutlined'
import InsightsOutlinedIcon from '@mui/icons-material/InsightsOutlined'
import TrackChangesOutlinedIcon from '@mui/icons-material/TrackChangesOutlined'
import { definirModuloWeb } from '@qillqa/tiqsi'

export const PUNKU = definirModuloWeb({
  id: 'recibidos',
  nombre: 'Mesa de Partes',
  corto: 'Mesa de Partes',
  ruta: '/recibidos',
  icono: MoveToInboxOutlinedIcon,
  descripcion: 'Lo que llega al despacho, también por la mesa de partes virtual: ficha, responsable, plazo y respuesta.',
  opciones: [
    { etiqueta: 'Pendientes', ruta: '/recibidos?estado=nueva', icono: MoveToInboxOutlinedIcon, ayuda: 'Documentos sin atender todavía' },
    { etiqueta: 'En atención', ruta: '/recibidos?estado=en_atencion', icono: PendingActionsOutlinedIcon, ayuda: 'Con responsable y en trámite' },
    // Las respuestas a los pedidos de información de la entidad (2026-10-27, Edison: «que el diputado fácilmente pueda
    // acceder»).
    { etiqueta: 'Respuestas a pedidos', ruta: '/recibidos?pedido=todos', icono: ManageSearchOutlinedIcon, ayuda: 'Lo que respondieron las entidades a los pedidos de información de la entidad' },
    { etiqueta: 'Vencidos', ruta: '/recibidos?vencidas=1', icono: EventBusyOutlinedIcon, ayuda: 'Pasó un plazo que fija el documento o una persona, o piden una reunión que espera decisión' },
    { etiqueta: 'Demorados', ruta: '/recibidos?demoradas=1', icono: HourglassBottomOutlinedIcon, ayuda: 'Pasó el plazo sugerido al registrarlos; el documento no fija uno' },
    { etiqueta: 'Todos', ruta: '/recibidos?estado=todas', icono: FormatListBulletedIcon, ayuda: 'También los atendidos y archivados' },
    // El laboratorio documental (2026-11-07): las fichas de caso (el cuadro de los CUI), los cuadros y el seguimiento.
    { etiqueta: 'Casos y CUI', ruta: '/recibidos?vista=casos', icono: FolderSpecialOutlinedIcon, ayuda: 'Fichas de proyectos de inversión (CUI), proyectos de ley, pedidos y actividades, con sus documentos y acciones' },
    { etiqueta: 'Análisis y cuadros', ruta: '/recibidos?vista=analitica', icono: InsightsOutlinedIcon, ayuda: 'Indicadores, gráficos y tablas de lo recibido, con filtros y descarga en Excel' },
    { etiqueta: 'Seguimiento de enviados', ruta: '/recibidos?vista=seguimiento', icono: TrackChangesOutlinedIcon, ayuda: 'Los oficios enviados que esperan respuesta y las respuestas que llegaron' },
    { etiqueta: 'Registrar documentos', ruta: '/recibidos?subir=1', icono: UploadFileOutlinedIcon, accion: true, ayuda: 'Subir los PDF que llegaron; el sistema lee su ficha' },
  ],
  cargar: () => import('../../paginas/Entradas'),
  publicas: [{ ruta: '/mesa-de-partes/*', cargar: () => import('../../paginas/MesaVirtual') }],
})
