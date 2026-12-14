/**
 * BANDEJA DE ENTRADA (2026-10-06) — tipos, rótulos y colores de los documentos
 * RECIBIDOS (backend/app/api/entradas.py, servicios/entradas.py). Una sola fuente
 * para la página /recibidos, su panel de detalle, la subida y la tarjeta del Inicio.
 */
import { PALETA } from '@qillqa/tiqsi'
import type { CopiaTelegram } from '@qillqa/tiqsi/copias-telegram'

export type EstadoEntrada = 'nueva' | 'en_atencion' | 'respondida' | 'archivada'
export type Atencion = 'responder' | 'agendar' | 'emitir_opinion' | 'interceder' | 'conocimiento'
export type Clase = 'oficio' | 'memorando' | 'carta' | 'solicitud' | 'invitacion' | 'citacion' | 'comunicado' | 'informe' | 'informe_tecnico' | 'acta' | 'resolucion'
  | 'expediente_tecnico' | 'contrato' | 'proyecto_ley' | 'hoja_calculo' | 'presentacion' | 'fotografia' | 'otro'
/** Qué es para el despacho (2026-10-18; `servicios/entradas.py::CATEGORIAS`). */
export type Categoria = 'comunicacion' | 'respuesta' | 'invitacion' | 'seguimiento' | 'pronunciamiento' | 'anexo' | 'proyecto_ley'
/** Tipo de respuesta a un pedido de información de la entidad (2026-10-27; `punku/entradas.py::PEDIDOS`); vacío = no lo es. */
export type Pedido = 'atiende' | 'parcial' | 'deriva' | 'prorroga'
export type Via = 'std' | 'correo' | 'mesa_partes' | 'mano' | 'otro' | 'mesa_virtual' | 'telegram' | 'whatsapp'
/** A quién va dirigido (2026-11-14; `punku/entradas.py::DIRIGIDOS`); '' sin dato. */
export type Dirigido = '' | 'despacho' | 'copia' | 'traslado' | 'masivo'

/** Lo que se edita de una ficha (igual al cuerpo de `PUT /api/entradas/{id}`). */
export interface DatosFicha {
  std_numero: string
  documento: string
  clase: Clase
  via: Via
  /** A quién va dirigido y cuántos destinatarios (2026-11-14): lo que se nos remite y la distribución masiva. */
  dirigido?: Dirigido
  destinatarios_total?: number | null
  remitente: string
  remitente_cargo: string
  /** El cargo que hoy dice el Directorio de la persona vinculada (2026-11-08), para cotejarlo con el del documento. */
  remitente_cargo_directorio?: string
  /** El cargo de la persona en su ORGANIZACIÓN (junta, sindicato, frente) y su sigla; el cargo ya dado por bueno (2026-11-08). */
  remitente_cargo_organizacion?: string
  /** El contacto enlazado que NO es quien firma el documento (2026-11-08): se avisa y se muestra el nombre del documento. */
  remitente_contacto_distinto?: string
  remitente_organizacion?: string
  cargo_conciliado?: string
  /** Cómo se atiende: «respuesta», «traslado» (a otra entidad) o «consulta» (antes de responder); '' si nada aún. */
  forma_atencion?: string
  remitente_persona_id: number | null
  remitente_institucion_id: number | null
  /**
   * QUIÉN ENVÍA, lo que el prompt lee del membrete (2026-12-07, Edison: «para Telegram sale la organización, pero arriba
   * en las opciones no tengo para actualizar esa data, con el correcto»). El aviso al chat y a Telegram nombra estos
   * tres, y hasta hoy solo el prompt los escribía: viven en `ficha_extra`, y la API los recibe como campos de la ficha
   * (`_campos_remitente`) tanto al registrar como al corregir.
   */
  remitente_institucion?: string
  remitente_tipo?: string
  remitente_departamento?: string
  fecha_documento: string
  fecha_recepcion: string
  asunto: string
  referencia: string
  resumen: string
  atencion: Atencion
  /** Categoría (2026-10-18); vacía = sin clasificar. `requiere_revision`: la propuso la IA con poca confianza o nadie la confirmó. */
  categoria?: Categoria | ''
  requiere_revision?: boolean
  /** Respuesta a un pedido de información de la entidad: su tipo (2026-10-27) y en qué se basó la regla (vacía si lo puso una persona). */
  pedido?: Pedido | ''
  pedido_senal?: string
  /** El oficio PROPIO al que este recibido responde. */
  responde_a_documento_id?: number | null
  /** El que probablemente responde, por confirmar, y por qué (2026-10-28). */
  responde_a_propuesto?: number | null
  responde_a_motivo?: string
  responsable_id: number | null
  plazo: string
  campana: string
  nota: string
  /** El laboratorio documental (2026-11-07): el tipo de la tipología abierta y la ubicación. */
  tipo_documental?: string
  departamento?: string
  provincia?: string
  distrito?: string
}

/** Un código del documento (2026-11-07; punku/identificadores.py): un CUI, un proyecto de ley, un expediente… */
export interface Identificador {
  id?: number
  tipo: string
  etiqueta?: string
  valor: string
  texto?: string
  origen?: 'documento' | 'pegado' | 'persona'
  archivo_id?: number | null
}

/** El parentesco de un archivo con lo ya registrado o con otro del lote (2026-11-07; punku/duplicados.py). */
export interface Parentesco {
  grado: 'identico' | 'mismo_contenido' | 'version' | 'mismo_envio' | 'relacionado'
  etiqueta: string
  id: number | null
  nombre: string
  motivo: string
  semejanza: number
  bloquea: boolean
  confirmar: boolean
}

/** La ficha propia de un archivo del envío (2026-11-07): lo que se sabe de él como documento. */
export interface FichaDeArchivo {
  documento?: string
  clase?: string
  tipo_documental?: string
  categoria?: string
  fecha_documento?: string
  remitente?: string
  remitente_cargo?: string
  remitente_institucion?: string
  dirigido_a?: string
  asunto?: string
  referencia?: string
  resumen?: string
  accion_requerida?: string
  plazo?: string
  observaciones?: string
}

export interface DocBreve {
  id: number
  numero: string
  estado: string
  asunto: string
}

/** Un archivo de un recibido (2026-10-31): el principal (id 0) o un anexo, en orden. */
export interface ArchivoRecibido {
  id: number
  orden: number
  nombre: string
  descripcion: string
  /** Lo que ocupa AHORA en disco (2026-11-30): el OCR hace crecer el PDF, así que no es el tamaño con que llegó. */
  bytes: number
  /** El tamaño que guardó la base, si difiere del de disco (informativo). */
  bytes_base?: number
  /** La ficha lo nombra y no está en disco: su tamaño es 0 porque no se inventa. */
  falta?: boolean
  /** Son los mismos bytes de un libro de la biblioteca (un enlace duro, 2026-11-18): no ocupa espacio propio. */
  enlazado?: boolean
  paginas: number | null
  ruta: string
  principal: boolean
  /** pdf | jpg | png: la mesa virtual también recibe imágenes (2026-10-31). */
  tipo?: string
  /** Se ordena, se describe o se quita; lo que presentó el remitente en la mesa virtual, no. */
  editable?: boolean
  /** Su nombre en el disco, según la convención («ADJ-REC-2026-00012_01-Planos.pdf»). */
  en_disco?: string
  /** Su ficha propia, su formato y la ruta de su original si no llegó en PDF (2026-11-07). */
  ficha?: FichaDeArchivo
  origen_campos?: Record<string, string>
  formato?: string
  original?: string
  tipo_documental_etiqueta?: string
  /** Cómo se llama (2026-11-08): el documento que es («Informe N° 000106-2026-…»), su descripción o el nombre con que llegó. */
  titulo?: string
  /** Un oficio nuestro que el remitente devolvió adjunto y que ya está vinculado: sobra como anexo. */
  propio?: { id: number; numero: string } | null
  /** El principal es solo una hoja con un enlace (a una carpeta en la nube). */
  solo_enlace?: boolean
}

/** Un paso de lo que pasó con el recibido (sección «Recepción»). */
export interface PasoHistoria {
  fecha: string
  texto: string
  usuario: string
  nota: string
}

export interface Entrada extends DatosFicha {
  id: number
  /** Las etiquetas (2026-11-10): ids del catálogo puestos a mano y las automáticas (CUI en el consolidado…). */
  etiquetas?: number[]
  etiquetas_auto?: import('./etiquetas').EtiquetaAuto[]
  /** Cuándo se subió al sistema (ISO): la fecha que se ve al ordenar por «subido». */
  subido_en?: string
  /** Su número de registro, «REC-2026-00012»; lo de la mesa virtual lleva su expediente en `mesa` (2026-10-31). */
  registro?: string
  /** Cuántos archivos tiene (el principal y sus anexos), en la lista. */
  n_archivos?: number
  estado: EstadoEntrada
  responde_a?: DocBreve | null
  /** La vinculación dudosa, por confirmar (2026-10-28). */
  responde_a_propuesto_doc?: DocBreve | null
  /** A cuál destinatario del documento propio corresponde, si lo fijó una persona. */
  responde_a_destinatario?: string
  /** «Respondió la decana… a lo que dirigimos a: Rector…» (2026-11-14): la respuesta por delegación, en una línea. */
  delegacion?: string
  responsable: string
  remitente_persona: string
  remitente_institucion: string
  remitente_institucion_nombre: string
  nombre_original: string
  paginas: number | null
  bytes: number
  respuesta: DocBreve | null
  vencida: boolean
  por_vencer: boolean
  /** Venció de verdad o solo se demoró (2026-11-25, punku/plazos.py): `demorada`, pasó un plazo que puso la regla y nadie fijó.
   *  `plazo_limite`, la fecha que cuenta, y de dónde sale: «fijado» (el documento o una persona), «evento» (su día) o «sugerido».
   *  `evento_pasado`: una invitación cuyo evento ya fue; la regla la dio por cerrada. */
  demorada?: boolean
  plazo_limite?: string
  plazo_origen?: '' | 'fijado' | 'evento' | 'sugerido'
  evento_pasado?: boolean
  /** ¿Requiere atención? (2026-11-09, punku/atencion.py): una respuesta que no pide nada al despacho no queda por atender.
   *  La razón va en una línea tenue; `fijada`, lo que marcó una persona (null = la regla). */
  requiere_atencion?: boolean
  requiere_atencion_razon?: string
  requiere_atencion_fijada?: boolean | null
  /** Quién envía, su sede, si llegó impreso y por qué va a su tema del chat (2026-11-11, el contrato de los temas). */
  remitente_tipo?: string
  remitente_tipo_etiqueta?: string
  remitente_departamento?: string
  /** La entidad que el prompt leyó en el membrete (`ficha_extra.remitente_institucion`): la que nombra el aviso. */
  remitente_membrete?: string
  /** Cuánta confianza tuvo quien propuso el tipo y la cita que lo prueba (2026-12-07): para «Por confirmar» en la ficha. */
  remitente_tipo_confianza?: string
  remitente_evidencia?: string
  recibido_impreso?: boolean
  /** Pide fecha en la Agenda y todavía no la tiene (2026-12-07, punku/plazos.py `falta_agendar`). */
  falta_agendar?: boolean
  parece_escaneo?: boolean
  tema_chat?: string
  tema_motivo?: string
  /** Elegir el tema del chat a mano (2026-11-13, `punku/temas.py::del_selector`; solo en la ficha): si lo eligió una
   *  persona, su nombre, el que daría la regla y los temas de lo recibido. */
  tema_elegido?: boolean
  tema_nombre?: string
  tema_regla?: string
  tema_regla_nombre?: string
  temas_chat?: { clave: string; nombre: string }[]
  creado_por: string
  creado_en: string | null
  respondida_en: string | null
  archivada_en: string | null
  cita: string
  /** De dónde salió cada campo: 'documento' (reglas sobre el PDF), 'pegado' (prompt) o 'persona'. */
  origen_campos: Record<string, 'documento' | 'pegado' | 'persona'>
  /** Las ampliaciones de plazo pedidas (2026-10-22): el oficio, cuántos días hábiles, el plazo de antes y el nuevo. */
  ampliaciones?: { documento_id: number; dias: number; antes: string; plazo: string; en: string }[]
  /** Trae la ficha de un proyecto de ley (prompt 25, 2026-11-03); la ficha viaja en el detalle. */
  proyecto_ley?: boolean
  /** Llegó por la mesa de partes virtual (2026-10-12): expediente y estado que ve el remitente. */
  mesa?: { expediente: string; estado: string; estado_texto: string; plazo_subsanacion: string; vencido: boolean } | null
  /** Sus copias en el grupo de Telegram (2026-12-07, «conversaciones.v1»): una por tema donde salió, con `quitado_en`
   *  si ya no está. AUSENTE (no `[]`) cuando el chat no pudo contestar: entonces la fila no pinta la marca. */
  copias_telegram?: CopiaTelegram[]
}

export interface FichaCompleta extends Entrada {
  /** El principal y sus anexos, en orden (2026-10-31). */
  archivos?: ArchivoRecibido[]
  vinculos: (DocBreve & { tipo: string; fuente: string; contexto: string; relacion_id: number; rol?: RolVinculo })[]
  tiene_pdf: boolean
  /** Otras versiones del PDF (con OCR, sellada, foliada…), junto al original, que no se toca (Raphi R6). */
  versiones: VersionPdf[]
  /** Lo que pasó con él, de lo más antiguo a lo más reciente (2026-10-31). */
  historia?: PasoHistoria[]
  /** Por qué no se puede eliminar ('' si se puede). */
  eliminar?: { motivo: string }
  /** La ficha del proyecto de ley que trae ({} si ninguno). */
  proyecto_ley_ficha?: ProyectoLeyGuardado | Record<string, never>
  tipo_documental_etiqueta?: string
  formato?: string
  tiene_original?: boolean
  ficha_extra?: Record<string, unknown>
  /** Qué tiene ya en Tareas y Agenda, preguntado en vivo (2026-12-07, punku/plazos.py `lo_vinculado`). `null` es «no se
   * pudo saber» —la pantalla calla—; `{}` en `agenda` es «no tiene ninguna actividad». */
  vinculado?: {
    /** `id`: a qué evento o tarea lleva su icono en la cabecera; 0 si no hay ninguno y lo que toca es crearlo. */
    agenda: { fecha?: string; confirmado?: boolean; id?: number } | null
    tareas: { abiertas: number; hechas: number; id?: number } | null
  }
}

/** Un recibido en la papelera (2026-10-31). */
export interface EnPapelera {
  id: number
  entrada_id: number
  etiqueta: string
  asunto: string
  remitente: string
  documento: string
  fecha_recepcion: string
  archivos: number
  eliminado_en: string
  eliminado_por: string
  vence: string
}

export interface VersionPdf {
  id: number
  nombre: string
  archivo: string
  bytes: number
  paginas: number | null
  creado_en: string | null
}

/** La ficha automática que devuelve `POST /api/entradas/analizar`. */
export interface FichaAuto extends Omit<DatosFicha, 'via' | 'responsable_id' | 'nota'> {
  sin_texto: boolean
  /** ¿Preguntar si llegó impreso? (2026-11-11): sin texto propio, nombre de escáner o foto; y por qué. */
  parece_escaneo?: boolean
  escaneo_motivo?: string
  avisos: string[]
}

export interface Analizado {
  nombre: string
  error?: string
  token?: string
  bytes?: number
  paginas?: number | null
  ficha?: FichaAuto
  duplicado?: { id: number | null; motivo: string } | null
  /** Con qué se emparienta (2026-11-07): solo `identico` bloquea; lo demás se avisa. */
  parentescos?: Parentesco[]
  /** El formato con que llegó y su familia (pdf, texto, hoja, presentacion, plano, imagen). */
  formato?: string
  familia?: string
  identificadores?: Identificador[]
  copia_de_descarga?: boolean
  /** Cuántos archivos se unieron en este PDF (`POST /api/entradas/unir`). */
  partes?: number
  /** El recibido YA REGISTRADO al que este archivo parece pertenecer como anexo (2026-11-14): se ofrece «Agregar a REC-…». */
  pertenece_a?: Perteneciente | null
  /** ¿Cuánto parece el documento que remite a los demás? (2026-11-18, `registro.puntaje_principal`): el de más puntos va primero. */
  principal_puntaje?: number
  /** La norma publicada que ES el archivo (2026-11-18, punku/normas.py) y los libros de la biblioteca Calibre que son ella. */
  norma?: NormaDetectada | null
  biblioteca?: LibroDeBiblioteca[]
}

/** `normas.detectar`: la clave de la ingesta («ley_32568»), cómo se escribe y por qué se reconoció. */
export interface NormaDetectada {
  clave: string
  titulo: string
  senal: string
}

/** Un libro de la biblioteca que es esa norma (`api_entradas.norma_y_biblioteca`): idéntico = el mismo archivo; `por`:
 * huella, identificador o título; si no se puede enlazar, el motivo. */
export interface LibroDeBiblioteca {
  calibre_id: number
  titulo: string
  identico: boolean
  por: string
  enlazable: boolean
  motivo: string
}

/** `duplicados.pertenece_a`: el registrado, su número, por qué y si es seguro. */
export interface Perteneciente {
  id: number
  codigo: string
  nombre: string
  motivo: string
  seguro: boolean
}

/** Cómo llegó y para quién, como lo propone el prompt (2026-11-14; `punku/registro.py::ingreso`). */
export interface IngresoPropuesto {
  /** Quien envió el correo o el mensaje (esquema 15): no es el remitente. */
  enviado_por?: string
  via: string
  via_etiqueta: string
  via_evidencia: string
  via_confianza: '' | 'alta' | 'media' | 'baja'
  dirigido: string
  dirigido_etiqueta: string
  finalidad: string
  destinatarios_total: number | null
  confirmar: boolean
}

/** El evento que propone un pegado con agenda (cuerpo de `POST /api/agenda/eventos`). */
export interface EventoPropuesto {
  /** «confirmado» si la entidad concedió lo pedido (2026-12-11); sin él, entra por confirmar. */
  estado?: string
  titulo: string
  tipo: string
  inicio: string
  fin?: string | null
  todo_el_dia: boolean
  lugar: string
  modalidad: string
  enlace?: string
  descripcion: string
  participa?: string[]
  recordatorio_minutos?: number | null
}

/** `propuestas` de `POST /api/entradas/pegar` (2026-10-11): lo que el servidor cruzó con la base. */
export interface PropuestasEntrada {
  /** Lo registrado que se le parece por los metadatos que leyó el prompt (número, remitente, fecha, códigos; 2026-11-09). */
  parentescos?: Parentesco[]
  remitente_persona_id?: number | null
  remitente_institucion_id?: number | null
  instituciones_candidatas?: { id: number; nombre: string }[]
  /** Otra entrada tiene ese n.º STD: es del MISMO TRÁMITE (2026-11-07), no un duplicado. */
  duplicado?: { id: number; asunto: string; estado: string; std_numero: string; mismo_envio?: boolean }
  /** El laboratorio documental (esquema v9, 2026-11-07). */
  identificadores?: Identificador[]
  ficha_extra?: Record<string, unknown>
  fichas_anexos?: FichaDeArchivo[]
  /** Al volver a pegar sobre una ficha registrada (2026-11-17): la ficha de cada anexo por su id, para reemplazar la anterior. */
  fichas_anexos_por_id?: Record<string, FichaDeArchivo>
  casos?: { por_vincular: { caso_id: number; motivo: string }[]; por_crear: { tipo: string; clave: string; etiqueta: string; motivo: string }[] }
  /** El documento propio que la referencia cita: queda como «responde a» al registrar (2026-10-18). */
  responde_a?: DocBreve | null
  /** El que probablemente responde, por confirmar en la ficha, y por qué (2026-10-28). */
  responde_a_propuesto?: DocBreve | null
  responde_a_motivo?: string
  /** El oficio propio que lleva el expediente que el documento nombra. */
  expediente_doc?: DocBreve | null
  /** La reunión o actividad de la Agenda a la que da seguimiento. */
  reunion_existente?: { id: number; titulo: string; inicio: string } | null
  /** Con varios archivos (esquema v6, 2026-10-31): la lista «nombre: qué contiene» y, alineada con los anexos que se
   *  mandaron, la descripción de cada uno. */
  anexos?: string[]
  anexos_descripciones?: string[]
  /** El principal que dice el prompt (esquema v7): su posición entre [principal de ahora, ...anexos] y su nombre. */
  principal_indice?: number
  principal?: string
  /** La categoría propuesta y sus alternativas (la persona confirma); `requiere_revision` si la confianza fue baja. */
  categoria_opciones?: string[]
  requiere_revision?: boolean
  /** El resultado no trae asunto (o traía el nombre del archivo, 2026-11-10): la ficha queda «por revisar». */
  sin_asunto?: boolean
  evento?: EventoPropuesto | null
  /** El mismo evento ya está en la Agenda: se vincula en vez de crearlo otra vez. */
  evento_existente?: { id: number; titulo: string; inicio: string } | null
  /** Lo que el documento cambia en la Agenda (2026-11-11): la actividad que ya está y qué le cambia, o entre cuáles elegir. */
  agenda_cambio?: CambioAgenda | null
  /** El prompt dice que parece entregado en papel (2026-11-11): se pregunta «¿se recibió impreso?»; nunca decide el tema. */
  preguntar_impreso?: string
  /** Canal y destino que propone el prompt, por confirmar (2026-11-14). */
  ingreso?: IngresoPropuesto
  /** ¿El remitente se lee en el documento? (2026-11-15); sin texto que comprobar, no viene. */
  remitente_en_documento?: RemitenteEnDocumento
  /** El recibido ya registrado al que pertenece, según el prompt (`anexo_de`, el STD, remitente y asunto). */
  pertenece_a?: Perteneciente | null
  /** Códigos que se repiten entre los documentos del envío (REC-2026-00203). */
  codigos_repetidos?: string[]
}

/** Una actividad de la Agenda como se ve ese día: un evento único o la ocurrencia de una serie (`clave` «id:fecha»). */
export interface ActividadAgenda {
  clave: string
  evento_id: number
  ocurrencia: string | null
  titulo: string
  tipo: string
  estado: string
  inicio: string
  todo_el_dia: boolean
  lugar: string
  serie: boolean
}

/** «agenda.v1».cambio_propuesto: qué haría en la Agenda el documento que reprograma, suspende, cancela o actualiza. */
export interface CambioAgenda {
  accion: 'actualizar' | 'nada' | 'elegir' | 'crear' | 'sin_actividad'
  cambio: string
  cambio_nombre: string
  objetivo: ActividadAgenda | null
  candidatos: ActividadAgenda[]
  /** Lo que cambia, en líneas cortas («Fecha: mié 11/11 15:00 → jue 12/11 10:00»). */
  cambios: string[]
  /** La actividad leída del documento, tal cual: se manda de vuelta al aplicar. */
  actividad: Record<string, unknown>
  /** La entidad concede lo que el despacho pidió en el oficio que contesta (2026-12-11): queda confirmada, no por confirmar. */
  confirma?: boolean
}

export interface ResumenEntradas {
  nuevas: number
  en_atencion: number
  por_vencer: number
  vencidas: number
  demoradas?: number
  mias: number
  sin_responsable: number
  urgentes: Entrada[]
}

// El color se lee al usarlo (getter): este módulo se evalúa al importarse, antes de que el anfitrión esté activo, y
// una constante con `PALETA.x` dejaba Qillqa en blanco (2026-10-27).
export const ESTADOS: { v: EstadoEntrada; t: string; readonly color: string }[] = [
  { v: 'nueva', t: 'Nueva', get color() { return PALETA.guinda } },
  { v: 'en_atencion', t: 'En atención', get color() { return PALETA.info } },
  { v: 'respondida', t: 'Respondida', get color() { return PALETA.exito } },
  { v: 'archivada', t: 'Archivada', get color() { return PALETA.archivado } },
]
export const ATENCIONES: { v: Atencion; t: string; ayuda: string }[] = [
  { v: 'responder', t: 'Responder', ayuda: 'Pide algo: va un oficio de respuesta' },
  { v: 'agendar', t: 'Agendar', ayuda: 'Invitación, citación o pedido de reunión' },
  { v: 'emitir_opinion', t: 'Emitir opinión', ayuda: 'Piden la opinión de la entidad' },
  { v: 'interceder', t: 'Interceder', ayuda: 'Piden gestionar ante otra entidad' },
  { v: 'conocimiento', t: 'Para conocimiento', ayuda: 'Informa o responde a un oficio propio' },
]
/** La RELACIÓN CON EL DESPACHO (2026-11-08): las cuatro primeras se ofrecen; las demás quedan por los datos viejos (la
 *  invitación y el proyecto de ley ya los dice el tipo documental). */
export const CATEGORIAS: { v: Categoria; t: string; ayuda: string; vieja?: boolean }[] = [
  { v: 'comunicacion', t: 'Comunicación nueva', ayuda: 'Nada previo en el despacho' },
  { v: 'respuesta', t: 'Respuesta a un oficio', ayuda: 'Contesta algo que el despacho envió' },
  { v: 'seguimiento', t: 'Seguimiento de un trámite', ayuda: 'Continúa un expediente o trámite en curso' },
  { v: 'anexo', t: 'Complementa otro documento', ayuda: 'Anexo o informe que acompaña a otro' },
  { v: 'invitacion', t: 'Invitación o citación', ayuda: 'Invita, cita o agenda una actividad', vieja: true },
  { v: 'pronunciamiento', t: 'Pronunciamiento', ayuda: 'Posición de una institución o gremio', vieja: true },
  // 2026-11-03: una propuesta o un proyecto de ley que llega; su ficha, en «Proyecto de ley» (prompt 25).
  { v: 'proyecto_ley', t: 'Proyecto de ley', ayuda: 'Trae una propuesta o un proyecto de ley', vieja: true },
]
export const categoriaDe = (v: string | undefined | null) => CATEGORIAS.find((c) => c.v === v)?.t ?? ''
export const PEDIDOS: { v: Pedido; t: string; ayuda: string }[] = [
  { v: 'atiende', t: 'Atiende el pedido', ayuda: 'Remite la información pedida' },
  { v: 'parcial', t: 'Atiende en parte', ayuda: 'Falta información: conviene reiterar' },
  { v: 'deriva', t: 'Deriva o no la tiene', ayuda: 'La traslada a otra entidad o dice no tenerla' },
  { v: 'prorroga', t: 'Pide más plazo', ayuda: 'Solicita ampliar el plazo para responder' },
]
export const pedidoDe = (v: string | undefined | null) => PEDIDOS.find((c) => c.v === v)?.t ?? ''

/** Una respuesta, en breve (`_breve_entrada`). */
export interface RespuestaBreve { id: number; asunto: string; remitente: string; fecha_recepcion: string; pedido: string; estado: string }

/** `GET /api/entradas/control/{doc}` (2026-10-28): quién respondió y quién falta de un documento propio. */
export interface ControlRespuestas {
  documento: { id: number; numero: string; estado: string; asunto: string; multiple: boolean }
  destinatarios: { linea: string; nombre: string; respuestas: RespuestaBreve[] }[]
  /** Las personas con copia (2026-11-08): pueden responder, pero no se espera su respuesta (no cuentan en «faltan»). */
  copias?: { linea: string; nombre: string; respuestas: RespuestaBreve[] }[]
  sin_asignar: RespuestaBreve[]
  respondieron: number
  faltan: number
}

/** `GET /api/entradas/estadisticas` (2026-10-28): las cifras de la franja de la Mesa de Partes. */
export interface EstadisticasRecibidos {
  periodo: 'dia' | 'semana' | 'mes' | 'todo'
  desde: string
  /** «mes» con «Todo» (por_dia trae entonces «AAAA-MM»). */
  unidad?: 'dia' | 'mes'
  recibidos: number
  por_dia: { fecha: string; total: number }[]
  por_clase: { clase: string; total: number }[]
  por_entidad: { nombre: string; institucion_id: number | null; total: number }[]
  por_atender: number
  atendidos: number
  /** Lo que falta hacer con cada uno (2026-12-07): pide fecha en la Agenda y no la tiene; llegó solo para conocimiento. */
  por_agendar?: number
  para_conocimiento?: number
  vencidos: number
  demorados?: number
  respuestas: number
  faltan: number
  documentos_con_faltas: { id: number; numero: string; asunto: string; vence: string | null; situacion: string; faltan: string[]; n: number }[]
  por_confirmar: number
}

/** `GET /api/entradas/pedidos/resumen`: los conteos de la vista «Respuestas a pedidos» y sus entidades. */
export interface ResumenPedidos {
  total: number
  por_subtipo: Record<Pedido, number>
  sin_revisar: number
  entidades: { id: number; nombre: string; siglas: string; total: number }[]
}
/** La clase es el TIPO DOCUMENTAL en sentido estricto, la forma del documento (2026-11-08, Edison: «“respuesta a un pedido de
 *  información” no es un tipo documental como oficio o memorando»); de qué trata lo dice `tipo_documental` (la materia). */
export const CLASES: { v: Clase; t: string }[] = [
  { v: 'oficio', t: 'Oficio' },
  { v: 'memorando', t: 'Memorando' },
  { v: 'carta', t: 'Carta' },
  { v: 'solicitud', t: 'Solicitud' },
  { v: 'invitacion', t: 'Invitación' },
  { v: 'citacion', t: 'Citación' },
  { v: 'comunicado', t: 'Comunicado o pronunciamiento' },
  { v: 'informe', t: 'Informe' },
  { v: 'informe_tecnico', t: 'Informe técnico' },
  { v: 'acta', t: 'Acta' },
  { v: 'resolucion', t: 'Resolución' },
  { v: 'expediente_tecnico', t: 'Expediente técnico' },
  { v: 'proyecto_ley', t: 'Proyecto de ley' },
  { v: 'hoja_calculo', t: 'Hoja de cálculo' },
  { v: 'presentacion', t: 'Presentación' },
  { v: 'fotografia', t: 'Fotografía' },
  { v: 'otro', t: 'Otro' },
]
// El canal de ingreso (2026-11-14: correo, mesa de partes física o virtual, WhatsApp, Telegram, entregado en mano, otro); lo que
// llega por el grupo de Telegram entra solo con su vía (2026-11-07).
export const VIAS: { v: Via; t: string }[] = [
  { v: 'correo', t: 'Correo' },
  { v: 'mesa_partes', t: 'Mesa de partes física' },
  { v: 'mesa_virtual', t: 'Mesa de partes virtual' },
  { v: 'std', t: 'STD del Congreso' },
  { v: 'whatsapp', t: 'WhatsApp' },
  { v: 'telegram', t: 'Telegram' },
  { v: 'mano', t: 'Entregado en mano' },
  { v: 'otro', t: 'Otro' },
]
export const DIRIGIDOS: { v: Exclude<Dirigido, ''>; t: string }[] = [
  { v: 'despacho', t: 'Al despacho' },
  { v: 'copia', t: 'Con copia' },
  { v: 'traslado', t: 'Se nos remite' },
  { v: 'masivo', t: 'Distribución masiva' },
]
export const FINALIDADES: { v: string; t: string }[] = [
  { v: 'conocimiento', t: 'Para conocimiento' },
  { v: 'revision', t: 'Para revisión' },
  { v: 'consideracion', t: 'Para consideración' },
  { v: 'opinion', t: 'Para opinión' },
]
/** Qué es en realidad, para el aviso (2026-11-14; `punku/entradas.py::NATURALEZAS`). */
export const NATURALEZAS: { v: string; t: string }[] = [
  { v: 'invitacion_evento', t: 'Invitación a un evento' },
  { v: 'invitacion_actividad', t: 'Invitación a una actividad' },
  { v: 'invitacion_ceremonia', t: 'Invitación a una ceremonia' },
  { v: 'solicitud_reunion', t: 'Solicitud de reunión' },
  { v: 'citacion', t: 'Citación' },
  { v: 'pedido', t: 'Pedido al despacho' },
  { v: 'informacion', t: 'Información' },
  { v: 'denuncia', t: 'Denuncia o queja' },
  { v: 'respuesta', t: 'Respuesta' },
  { v: 'proyecto_ley', t: 'Proyecto de ley' },
  { v: 'otro', t: 'Otro' },
]
export const RESPUESTA_TIPOS: { v: string; t: string }[] = [
  { v: 'autoriza', t: 'Autoriza' }, { v: 'confirma', t: 'Confirma' }, { v: 'informa', t: 'Informa' },
  { v: 'atiende', t: 'Atiende lo pedido' }, { v: 'parcial', t: 'Atiende en parte' }, { v: 'niega', t: 'Lo niega' },
  { v: 'deriva', t: 'Lo deriva' }, { v: 'prorroga', t: 'Pide más plazo' }, { v: 'acusa_recibo', t: 'Acusa recibo' },
  { v: 'pide_datos', t: 'Pide más datos' }, { v: 'otro', t: 'Otra respuesta' },
]

export const estadoDe = (v: string) => ESTADOS.find((e) => e.v === v) ?? ESTADOS[0]
export const atencionDe = (v: string) => ATENCIONES.find((a) => a.v === v)?.t ?? v
export const claseDe = (v: string) => CLASES.find((c) => c.v === v)?.t ?? v

/** Texto sin gritar para la pantalla (2026-11-08, Edison: «nada de pura mayúscula en ninguna parte de la Mesa de Partes»): lo
 *  escrito todo en mayúsculas baja a mayúscula inicial conservando siglas cortas y códigos; lo normal vuelve igual. La
 *  misma regla que `punku/texto.py::sin_gritos` (modo oración). */
const SIGLAS = new Set(`CTS UE UEI UF UGEL GRA PCM MEF CUI PIM PIA PIP IOARR DREA DRE IE EESPP ISTP ISPP IESTP IESP IST PNP SIS ONP RUC DNI MTC GORE OCI CGR JNE
ONPE RENIEC MIDIS MINEDU MINSA MININTER MINJUSDH MINJUS MINAM MIMP MIDAGRI MTPE MVCS MRE PGE PPES SC DM VMGI VMGP DRELM AGI AGAIE AGP SEO DEO
ANIN JEF SG CD CRP ABC USD PEN EPS IPRESS DIRESA DIRIS UGELH UGELHTA UGELSUC OEFA SUNAT SUNEDU SERVIR INEI INDECI COER PRONIED PEIP PRONIS FONCODES
MEF-SSI SSI SIAF SEACE OSCE PERU PNUD ONU OIT OEA CIDH TC JNJ RD RM DS DL DU OM OL AI`.split(/\s+/))
export function sinGritos(texto: string | null | undefined, modo: 'oracion' | 'titulo' = 'oracion'): string {
  const t = (texto ?? '').replace(/\s+/g, ' ').trim()
  // Sin contar los códigos y números (una referencia en minúsculas con «ABC-CD/CRP» no grita).
  const letras = t.split(' ').filter((p) => !(/\d|°|º/.test(p) || (p.includes('/') && p.replace(/[^\p{L}\p{N}]/gu, '').length <= 12) || /\./.test(p.replace(/^[.,;:()]+|[.,;:()]+$/g, '')))).join('').replace(/[^\p{L}]/gu, '')
  if (letras.length < 5 || (letras.replace(/[^\p{Lu}]/gu, '').length <= letras.length * 0.55)) return t
  const conectores = new Set('de del la las los el y e o u a en con por para sobre al ante entre sin so tras hacia desde que su sus se un una unos unas lo como'.split(' '))
  const r = t.split(' ').map((p) => {
    const nucleo = p.replace(/[^\p{L}\p{N}]/gu, '')
    if (/\d|°|º/.test(p) || (p.includes('/') && nucleo.length <= 12) || /\./.test(p.replace(/^[.,;:()]+|[.,;:()]+$/g, ''))) return p
    if (conectores.has(nucleo.toLowerCase())) return p.toLowerCase()
    if (SIGLAS.has(nucleo.toUpperCase()) || (nucleo === nucleo.toUpperCase() && nucleo.length <= 5 && !/[AEIOUÁÉÍÓÚ]/.test(nucleo))) return p
    if (modo === 'titulo') return p.toLowerCase().replace(/(^|[-/(])(\p{L})/gu, (_, a: string, b: string) => a + b.toUpperCase())
    return p.toLowerCase()
  })
  if (modo === 'titulo') { const t2 = r.join(' '); return t2.charAt(0).toUpperCase() + t2.slice(1) }
  // Nombres propios detrás de lo que los anuncia (distrito, provincia, centro poblado, I.E., UGEL…): mayúscula inicial
  // hasta un conector o un signo; la misma regla que `punku/texto.py::_nombres_propios`.
  const anuncian = new Set('distrito provincia departamento region región localidad comunidad caserio caserío ciudad sector barrio anexo cp'.split(' '))
  const anuncianSigla = new Set('UGEL DRE DREA IE EESPP ISTP ISPP IESTP IESP IST GORE PNP DIRESA IPRESS'.split(' '))
  const esCodigo = (p: string) => /\d|°|º/.test(p) || (p.includes('/') && p.replace(/[^\p{L}\p{N}]/gu, '').length <= 12) || /\./.test(p.replace(/^[.,;:()]+|[.,;:()]+$/g, ''))
  const nuc = (p: string) => p.replace(/[^\p{L}\p{N}]/gu, '')
  for (let i = 0; i < r.length; i++) {
    let anuncia = anuncian.has(nuc(r[i]).toLowerCase()) || anuncianSigla.has(nuc(r[i]).toUpperCase()) || ['I.E', 'I.E.P', 'C.P'].includes(r[i].toUpperCase().replace(/[.,;:]+$/, ''))
    if (nuc(r[i]).toLowerCase() === 'centro' && nuc(r[i + 1] ?? '').toLowerCase() === 'poblado') { anuncia = true; i++ }
    if (!anuncia) continue
    let j = i + 1
    while (j < r.length && (['de', 'del', 'la', 'las', 'los', 'el'].includes(nuc(r[j]).toLowerCase()) || esCodigo(r[j]))) j++
    while (j < r.length) {
      const q = r[j]; const n2 = nuc(q)
      if (!n2 || conectores.has(n2.toLowerCase()) || esCodigo(q)) break
      r[j] = q.charAt(0).toUpperCase() + q.slice(1)
      j++
      if (/[,;:.)]$/.test(q)) break
    }
    i = Math.max(j - 1, i)
  }
  const texto2 = r.join(' ').replace(/(^|[.!?]\s+)(\p{Ll})/gu, (_, a: string, b: string) => a + b.toUpperCase())
  return texto2.charAt(0).toUpperCase() + texto2.slice(1)
}

/** «03/10/2026» de «2026-10-03» (vacío si no hay fecha). */
export const fechaCorta = (iso?: string | null) =>
  /^\d{4}-\d{2}-\d{2}/.test(iso ?? '') ? `${iso!.slice(8, 10)}/${iso!.slice(5, 7)}/${iso!.slice(0, 4)}` : ''

/** La ficha de la API como datos editables (lo que viaja al confirmar o guardar). */
export const datosDe = (e: Entrada | (FichaAuto & { via?: Via; responsable_id?: number | null; nota?: string })): DatosFicha => ({
  std_numero: e.std_numero ?? '',
  documento: e.documento ?? '',
  clase: (e.clase ?? 'otro') as Clase,
  via: (e.via ?? 'std') as Via,
  dirigido: ((e as { dirigido?: string }).dirigido ?? '') as Dirigido,
  destinatarios_total: (e as { destinatarios_total?: number | null }).destinatarios_total ?? null,
  remitente: e.remitente ?? '',
  remitente_cargo: e.remitente_cargo ?? '',
  remitente_persona_id: e.remitente_persona_id ?? null,
  remitente_institucion_id: e.remitente_institucion_id ?? null,
  remitente_institucion: (e as { remitente_membrete?: string }).remitente_membrete ?? '',
  remitente_tipo: (e as { remitente_tipo?: string }).remitente_tipo ?? '',
  remitente_departamento: (e as { remitente_departamento?: string }).remitente_departamento ?? '',
  fecha_documento: e.fecha_documento ?? '',
  fecha_recepcion: e.fecha_recepcion ?? '',
  asunto: e.asunto ?? '',
  referencia: e.referencia ?? '',
  categoria: ((e as { categoria?: string }).categoria ?? '') as Categoria | '',
  requiere_revision: Boolean((e as { requiere_revision?: boolean }).requiere_revision),
  responde_a_documento_id: (e as { responde_a_documento_id?: number | null }).responde_a_documento_id ?? null,
  responde_a_propuesto: (e as { responde_a_propuesto?: number | null }).responde_a_propuesto ?? null,
  responde_a_motivo: (e as { responde_a_motivo?: string }).responde_a_motivo ?? '',
  pedido: ((e as { pedido?: string }).pedido ?? '') as Pedido | '',
  pedido_senal: (e as { pedido_senal?: string }).pedido_senal ?? '',
  resumen: e.resumen ?? '',
  atencion: (e.atencion ?? 'conocimiento') as Atencion,
  responsable_id: e.responsable_id ?? null,
  plazo: e.plazo ?? '',
  campana: e.campana ?? '',
  nota: e.nota ?? '',
  tipo_documental: (e as { tipo_documental?: string }).tipo_documental ?? '',
  departamento: (e as { departamento?: string }).departamento ?? '',
  provincia: (e as { provincia?: string }).provincia ?? '',
  distrito: (e as { distrito?: string }).distrito ?? '',
})

/** La tipología de la Mesa de Partes (`GET /api/entradas/tipologia`, 2026-11-07): se pide una vez por sesión. */
export interface Tipologia {
  tipos: Record<string, { etiqueta: string; familia?: string; perfil?: string; caso?: string; identificadores?: string[]; /** Solo forma (oficio, memorando…): no es una materia. */ forma?: boolean }>
  /** Lo que se ofrece como «Materia» (el tema; 2026-11-08): {clave: etiqueta}. */
  materias?: Record<string, string>
  perfiles: Record<string, { etiqueta: string; establece?: string[] }>
  casos: Record<string, { etiqueta: string; clave?: string; campos: Record<string, string>; grupos?: { etiqueta: string; campos: string[] }[]
    /** El análisis que lo estudia y los temas del Observatorio que activa (2026-11-14). */
    perfil?: string; temas?: string[] }>
  identificadores: Record<string, string>
  acciones: Record<string, string>
  roles: string[]
  /** Quién envía (2026-12-07): el tipo de remitente ({clave: etiqueta}) y los departamentos, para corregir lo del prompt. */
  remitente?: { tipos: Record<string, string>; departamentos: string[] }
}

let _tipologia: Promise<Tipologia> | null = null
export function tipologia(): Promise<Tipologia> {
  if (!_tipologia) {
    _tipologia = import('@qillqa/tiqsi').then(({ api }) => api<Tipologia>('/api/entradas/tipologia')).catch((e) => { _tipologia = null; throw e })
  }
  return _tipologia
}

/** La tipología, en texto, para el final del prompt de recepción (así un tipo nuevo llega al prompt sin editarlo). */
export const tipologiaParaPrompt = (t: Tipologia): string =>
  '\n\n---\n\n## Tipología documental de Qillqa (valores de `tipo_documental`)\n\n' +
  Object.entries(t.tipos).map(([k, v]) => `- \`${k}\`: ${v.etiqueta}${v.identificadores?.length ? ` (códigos: ${v.identificadores.join(', ')})` : ''}`).join('\n') + '\n' +
  // Los tipos de caso (2026-11-14, esquema 13): el registro propone uno en `tipo_caso`.
  '\n## Tipos de caso de Qillqa (valores de `tipo_caso`)\n\n' +
  Object.entries(t.casos).filter(([k]) => k !== 'general').map(([k, v]) => `- \`${k}\`: ${v.etiqueta}${v.clave ? ` (su clave: ${t.identificadores[v.clave] ?? v.clave})` : ''}`).join('\n') + '\n'

/** El proyecto de ley que trae un recibido (prompt 25, esquema `proyecto-ley-recibido`, 2026-11-03). */
export interface FichaProyectoLey {
  titulo: string
  numero?: string
  situacion?: 'propuesta' | 'presentado' | 'desconocido'
  origen?: string
  proponente?: string
  proponente_cargo?: string
  grupo_parlamentario?: string
  pedido?: 'firmar' | 'adherirse' | 'patrocinar' | 'opinar' | 'apoyar' | 'conocimiento'
  plazo?: string
  contacto?: string
  via?: string
  fecha_recepcion?: string
  documento?: string
  materia?: string
  sectores?: string[]
  problema?: string
  propuesta?: string[]
  normas?: { norma: string; articulos?: string; efecto?: string }[]
  partes?: Partial<Record<'exposicion_motivos' | 'antecedentes' | 'costo_beneficio' | 'formula_legal' | 'beneficiarios', boolean>> & { firmas?: number }
  alertas?: string[]
  prioridad?: 'alta' | 'media' | 'baja'
  resumen?: string
  observaciones?: string[]
}

export interface ProyectoLeyGuardado {
  ficha: FichaProyectoLey
  /** El mensaje del grupo que escribió la IA, fuera del bloque. */
  mensaje: string
  guardado_en: string
  /** Cuántas veces se contó en el chat y en Telegram. */
  compartido: number
}

/** Cómo atiende un documento propio al recibido (2026-11-08, punku/entradas.py::ROLES_VINCULO). */
export type RolVinculo = 'respuesta' | 'traslado' | 'consulta'
export const ROLES_VINCULO: { v: RolVinculo; t: string; ayuda: string }[] = [
  { v: 'respuesta', t: 'Responde al remitente', ayuda: 'Nuestro oficio contesta a quien lo envió' },
  { v: 'traslado', t: 'Traslado a otra entidad', ayuda: 'Otra entidad atiende o responde al remitente' },
  { v: 'consulta', t: 'Consulta antes de responder', ayuda: 'Pedimos información; después respondemos' },
]
/** El estado que se lee en la bandeja: un recibido atendido por traslado no está «respondido» por nosotros. */
export const estadoVisible = (estado: string, forma?: string): string =>
  estado === 'respondida' && forma === 'traslado' ? 'Trasladado' : estado === 'en_atencion' && forma === 'consulta' ? 'En consulta' : estadoDe(estado).t



export { ORDENES, fechaSegunOrden, type OrdenRecibidos } from './orden'

/** ¿El remitente que trajo el prompt es quien firma? (2026-11-15; 2026-11-17 con la firma digital, REC-2026-00224).
 *  `motivo`: «no_aparece» (no se lee en el documento) o «no_firma» (la firma digital o su pie dicen otro nombre). */
export interface RemitenteEnDocumento {
  nombre: string
  esta: boolean
  motivo?: '' | 'no_aparece' | 'no_firma'
  /** Quien firma según el documento, para ofrecerlo, con su cargo y de dónde se leyó. */
  firma?: string
  firma_cargo?: string
  firma_fuente?: '' | 'firma_digital' | 'pie_de_firma' | 'regla'
}

/** La ficha guardada contra su PDF, tras el OCR (2026-11-17, `ficha_extra.revision_ficha`, punku/archivo.py `revisar_ficha`):
 *  «ajeno», el resultado pegado era de otro documento; «no_firma», el remitente no es quien firma. Vale mientras el
 *  remitente (y, si es «ajeno», el asunto) sigan como cuando se revisó. */
export interface RevisionFicha {
  motivo: 'ajeno' | 'no_firma'
  mensaje: string
  remitente: string
  asunto: string
  firma?: string
  firma_cargo?: string
  firma_fuente?: string
}

/** ¿La revisión sigue diciendo algo de la ficha como está? (puro) */
export const revisionVigente = (r: RevisionFicha | undefined, remitente?: string | null, asunto?: string | null): boolean => {
  const plano = (t?: string | null) => (t ?? '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/\s+/g, ' ').trim()
  return Boolean(r && plano(r.remitente) === plano(remitente) && (r.motivo !== 'ajeno' || plano(r.asunto) === plano(asunto)))
}
