"""Modelos de la MESA DE PARTES VIRTUAL (2026-10-12; servicios/mesa_virtual.py, api/mesa_publica.py).

Lo que una persona o una entidad presenta por la página pública `/mesa-de-partes`, sin cuenta.
Cada presentación es un TRÁMITE con su expediente correlativo (`MPV-2026-00001`, para el cargo) y
su CÓDIGO de seguimiento aleatorio (`K7QF-9M2X-HT4P`, que nunca es correlativo). El trámite crea
una `Entrada` de Recibidos con `via='mesa_virtual'`: el equipo la procesa con todo lo que ya
existe (responder, agendar, crear tarea, pegar el resultado del prompt, vincular). Aquí vive solo
lo que la mesa añade: el remitente identificado, los archivos con su huella, el estado PÚBLICO y
su historia (lo que ve el remitente) y el registro de auditoría de la página pública.

Desde Punku P1a (fase 10.2b, 2026-10-20) con su propia Base (`BasePunku`) y sin claves foráneas hacia Qillqa (la
cuenta, la persona, la institución y el documento se guardan como número): aquí vive también `Entrada`, el
documento recibido, que salió de `modelos.py`. Las crea servicios/punku_db.py. docs/arquitectura.md §28.
"""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, event, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from tiqsi.bandeja_sql import tabla_bandeja


class BasePunku(DeclarativeBase):
    """Las tablas de la Mesa de Partes (proyecto Punku; fase 10.2b, 2026-10-20): su `create_all` es el del módulo
    (servicios/punku_db.py), no el de la base documental."""


class Entrada(BasePunku):
    """Documento RECIBIDO en la bandeja de entrada (2026-10-06; servicios/entradas.py).

    Lo que llega al despacho sin que el despacho lo haya pedido o en respuesta a un
    oficio propio: cartas de gremios, pedidos de municipios, invitaciones, citaciones,
    respuestas de entidades. Es una entidad APARTE de `Documento` (docs/decisiones.md,
    2026-10-06): no se numera ni pasa por el flujo de redacción y firma; tiene su propio
    ciclo (nueva → en atención → respondida | archivada), un tipo de atención, un
    responsable y un plazo. Su PDF vive en el archivo documental
    (`<MDD_DOCUMENTOS>/recibidos/entradas/AAAA-MM/`), con la ruta RELATIVA a esa raíz.

    Los vínculos con los documentos propios son relaciones genéricas (`relaciones`,
    `doc:N` → `entrada:M`, tipo `responde`): las crea «Responder» y la conciliación
    automática cuando un oficio cita en su Referencia el número STD de la entrada."""

    __tablename__ = "entradas"

    id: Mapped[int] = mapped_column(primary_key=True)
    despacho_id: Mapped[int] = mapped_column(Integer, default=1)
    periodo: Mapped[str] = mapped_column(String(20), default="")
    # El PDF: ruta relativa a la raíz del archivo documental (config.raiz_documentos()).
    archivo: Mapped[str] = mapped_column(Text, default="")
    nombre_original: Mapped[str] = mapped_column(String(300), default="")
    # Huella del PDF: dos subidas del mismo archivo son la misma entrada.
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    bytes: Mapped[int] = mapped_column(Integer, default=0)
    paginas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Texto extraído del PDF (búsqueda); vacío si es un escaneo sin capa de texto.
    texto: Mapped[str] = mapped_column(Text, default="")
    # N.º de registro del STD del Congreso (7 dígitos, prefijo del nombre al descargarlo).
    std_numero: Mapped[str] = mapped_column(String(20), default="", index=True)
    # Tipo y número del documento de origen («Oficio N° 0456-2026-UGEL-H/D»).
    documento: Mapped[str] = mapped_column(String(300), default="")
    # oficio | carta | solicitud | invitacion | citacion | informe | otro
    clase: Mapped[str] = mapped_column(String(20), default="otro")
    # Qué es para el despacho (2026-10-18): comunicacion | respuesta | invitacion | seguimiento |
    # pronunciamiento | anexo; vacío = sin clasificar. `requiere_revision`: la categoría la propuso la IA con
    # poca confianza o nadie la confirmó. `responde_a_documento_id`: el oficio PROPIO al que este recibido
    # responde (lo contrario de `respuesta_documento_id`, que es el oficio propio que responde a este).
    categoria: Mapped[str] = mapped_column(String(30), default="")
    requiere_revision: Mapped[bool] = mapped_column(Boolean, default=False)
    responde_a_documento_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Respuesta a un pedido de información de la entidad (2026-10-27, entradas.PEDIDOS): el tipo, atiende | parcial |
    # deriva | prorroga; vacío = no lo es. Quién lo puso, en `origen_campos['pedido']` (documento, pegado o persona); `pedido_senal`, en
    # qué se basó la regla (se muestra junto a «automático»).
    # El documento propio al que PROBABLEMENTE responde (2026-10-28): una vinculación dudosa no se aplica sola, se
    # propone aquí con su motivo hasta que una persona la confirme o la descarte. `responde_a_destinatario`: a cuál de
    # los destinatarios del documento propio corresponde esta respuesta, si lo fijó una persona (si no, se calcula).
    responde_a_propuesto: Mapped[int | None] = mapped_column(Integer, nullable=True)
    responde_a_motivo: Mapped[str] = mapped_column(String(300), default="", server_default="")
    responde_a_destinatario: Mapped[str] = mapped_column(String(300), default="", server_default="")
    # El recibido al que este se unió como anexo (2026-10-31, «unir» lo que llegó por separado); queda archivado.
    unida_a: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Su número de registro, «REC-2026-00012» (2026-10-31, punku/archivo.py): correlativo por año para lo que no llega
    # por la mesa virtual (allí manda el expediente MPV). Nombra su carpeta y sus archivos.
    registro_anio: Mapped[int | None] = mapped_column(Integer, nullable=True)
    registro_numero: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pedido: Mapped[str] = mapped_column(String(30), default="", server_default="")
    pedido_senal: Mapped[str] = mapped_column(String(300), default="", server_default="")
    # El canal de ingreso (punku/entradas.py `VIAS`): std, correo, mesa_partes, mesa_virtual, whatsapp, telegram, mano u otro.
    via: Mapped[str] = mapped_column(String(20), default="std")
    # A quién va dirigido (2026-11-14, punku/entradas.py `DIRIGIDOS`): despacho, copia, traslado (va a otro y se nos remite
    # para conocimiento, revisión o consideración) o masivo (distribución masiva); '' sin dato. `destinatarios_total`: cuántos
    # destinatarios trae el correo o la lista, si consta.
    dirigido: Mapped[str] = mapped_column(String(20), default="", server_default="")
    destinatarios_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Remitente: del directorio si coincide; si no, solo el texto.
    remitente: Mapped[str] = mapped_column(String(300), default="")
    remitente_cargo: Mapped[str] = mapped_column(String(300), default="")
    remitente_persona_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    remitente_institucion_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Fechas como texto AAAA-MM-DD, como en el resto de la plataforma.
    fecha_documento: Mapped[str] = mapped_column(String(10), default="")
    fecha_recepcion: Mapped[str] = mapped_column(String(10), default="")
    asunto: Mapped[str] = mapped_column(Text, default="")
    referencia: Mapped[str] = mapped_column(Text, default="")
    resumen: Mapped[str] = mapped_column(Text, default="")
    # responder | agendar | emitir_opinion | interceder | conocimiento
    atencion: Mapped[str] = mapped_column(String(20), default="conocimiento")
    responsable_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    plazo: Mapped[str] = mapped_column(String(10), default="")
    # nueva | en_atencion | respondida | archivada
    estado: Mapped[str] = mapped_column(String(20), default="nueva", index=True)
    # Grupo de cartas iguales (p. ej. la campaña de los sindicatos sobre un PL).
    campana: Mapped[str] = mapped_column(String(160), default="", index=True)
    # El oficio propio que la responde (también está en `relaciones`; esto es el atajo).
    respuesta_documento_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    nota: Mapped[str] = mapped_column(Text, default="")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    respondida_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    archivada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Cuándo se avisó de que venció el plazo sin respuesta (un aviso por vencimiento).
    aviso_vencida_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # De dónde salió cada campo de la ficha (2026-10-11, «pegar resultado»): {campo: 'documento' (reglas
    # sobre el PDF) | 'pegado' (resultado de un prompt, aplicado por una persona) | 'persona'}.
    origen_campos: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    # Las ampliaciones de plazo pedidas (2026-10-22, «Pedir ampliación»): [{documento_id, dias, antes, plazo, en,
    # usuario_id}]; `antes` es el plazo que tenía, `plazo` el nuevo (el de la entrada mientras sea la última).
    ampliaciones: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    # El proyecto de ley que trae (2026-11-03, prompt 25): {ficha (el bloque `proyecto-ley-recibido` leído), mensaje (el
    # del grupo que escribió la IA), usuario_id, guardado_en, compartido (cuántas veces se contó en el chat)}; {} = ninguno.
    proyecto_ley: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    # Las ETIQUETAS (2026-11-10, Edison: «etiquetas en la Mesa de Partes como las del modo Word de Gestión documental, con
    # colorcito, breves y exactas»): los ids del catálogo (`EtiquetaRecibido`) que puso una persona y las claves de las
    # automáticas que se apagaron a mano (`auto:<grupo>:<valor>`; punku/etiquetas.py).
    etiquetas: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    etiquetas_apagadas: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    # El laboratorio documental (2026-11-07, docs/arquitectura.md §Laboratorio): la huella del CONTENIDO (duplicados.py),
    # el formato con que llegó y, si no era PDF, su original intacto (la ruta relativa; el PDF es la copia de lectura);
    # el tipo documental de la tipología abierta (tipologia.yml) y lo que la ficha sabe además de sus columnas
    # (ubicación, personas, compromisos, pedidos, relaciones propuestas, lo propio de su tipo: `ficha_extra`).
    texto_huella: Mapped[str] = mapped_column(String(64), default="", server_default="")
    formato: Mapped[str] = mapped_column(String(10), default="pdf", server_default="pdf")
    original: Mapped[str] = mapped_column(Text, default="", server_default="")
    tipo_documental: Mapped[str] = mapped_column(String(60), default="", server_default="")
    departamento: Mapped[str] = mapped_column(String(80), default="", server_default="")
    provincia: Mapped[str] = mapped_column(String(80), default="", server_default="")
    distrito: Mapped[str] = mapped_column(String(80), default="", server_default="")
    ficha_extra: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    # ¿Requiere atención? (2026-11-09, punku/atencion.py): «por atender» = abierto y esto. Una respuesta a un documento
    # propio que no pide nada al despacho no lo requiere. Lo recalcula cada guardado (eventos de abajo); `_razon`, la
    # línea tenue que lo explica; `_fijada`, lo que marcó una persona (None = automático), que manda.
    requiere_atencion: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    requiere_atencion_razon: Mapped[str] = mapped_column(String(300), default="", server_default="")
    requiere_atencion_fijada: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


@event.listens_for(Entrada, "before_insert")
@event.listens_for(Entrada, "before_update")
def _al_guardar_entrada(_mapper, _conexion, entrada: Entrada) -> None:
    """Cada guardado pone al día «requiere atención» (lo cambian la vinculación, el análisis, el texto o una persona)."""
    from punku import atencion

    atencion.recalcular(entrada)


class EntradaArchivo(BasePunku):
    """Otro archivo del MISMO envío (2026-10-31, Edison: «llegan 3, 4, 5 o más archivos y deben estar en un solo lugar»):
    el principal es `Entrada.archivo`; estos son sus anexos, en el orden en que llegaron (que se puede cambiar), en la
    carpeta del envío (`entradas.carpeta_de_envio`), con la descripción que da el resultado del prompt o una persona."""

    __tablename__ = "entrada_archivos"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("entradas.id", ondelete="CASCADE"), index=True)
    orden: Mapped[int] = mapped_column(Integer, default=1)
    # Ruta RELATIVA a la raíz documental, como la del principal.
    archivo: Mapped[str] = mapped_column(Text, default="")
    # El nombre con que llegó (para mostrar) y qué contiene.
    nombre: Mapped[str] = mapped_column(String(300), default="")
    descripcion: Mapped[str] = mapped_column(String(500), default="")
    bytes: Mapped[int] = mapped_column(Integer, default=0)
    paginas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    # Su propia ficha (2026-11-07, Edison: «si selecciono el informe técnico, la ficha debe mostrar SUS metadatos»):
    # documento, clase, tipo documental, fecha, remitente, asunto y resumen del anexo, con su texto, su huella, su formato
    # y su original (como en `Entrada`). Vacía = solo su descripción.
    ficha: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    origen_campos: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    texto: Mapped[str] = mapped_column(Text, default="", server_default="")
    texto_huella: Mapped[str] = mapped_column(String(64), default="", server_default="")
    formato: Mapped[str] = mapped_column(String(10), default="pdf", server_default="pdf")
    original: Mapped[str] = mapped_column(Text, default="", server_default="")
    # La norma publicada que ya estaba en la biblioteca Calibre (2026-11-18, punku/normas.py): el libro al que este archivo
    # es un ENLACE DURO (los mismos bytes, cero espacio). None = una copia propia, como cualquier anexo.
    calibre_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EntradaIdentificador(BasePunku):
    """Un código del recibido (identificadores.py): un CUI, un proyecto de ley, un expediente… `archivo_id` dice qué
    archivo del envío lo trae (None = el principal). `origen`: documento (las reglas), pegado (el prompt) o persona."""

    __tablename__ = "entrada_identificadores"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("entradas.id", ondelete="CASCADE"), index=True)
    archivo_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tipo: Mapped[str] = mapped_column(String(40))
    valor: Mapped[str] = mapped_column(String(120))
    texto: Mapped[str] = mapped_column(String(200), default="")
    origen: Mapped[str] = mapped_column(String(12), default="documento")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Caso(BasePunku):
    """Una FICHA de caso (2026-11-07): lo que reúne los documentos de un mismo asunto, con su clave cuando la tiene (el CUI
    de un proyecto de inversión, el número de un proyecto de ley, el oficio de un pedido de información, la actividad de
    una Semana de representación). Su tipo y sus campos propios vienen de la tipología (`tipologia.yml`, `casos:`), que se
    amplía sin tocar el código. `situacion` es la OFICIAL y solo la pone una persona, con su fuente: un documento que pide
    archivar o modificar no la cambia (se registra como acción). docs/arquitectura.md §Laboratorio."""

    __tablename__ = "casos"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(40), index=True)
    clave: Mapped[str] = mapped_column(String(120), default="", index=True)
    titulo: Mapped[str] = mapped_column(Text, default="")
    entidad: Mapped[str] = mapped_column(String(300), default="")
    institucion_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    departamento: Mapped[str] = mapped_column(String(80), default="")
    provincia: Mapped[str] = mapped_column(String(80), default="")
    distrito: Mapped[str] = mapped_column(String(80), default="")
    # abierto | en_seguimiento | cerrado (el estado de trabajo de la entidad, no el oficial).
    estado: Mapped[str] = mapped_column(String(20), default="abierto", index=True)
    # El semáforo que pone el equipo (2026-11-07, el «cuadro de los CUI»: «qué CUI están en verde»): verde | ambar | rojo.
    semaforo: Mapped[str] = mapped_column(String(10), default="")
    situacion: Mapped[str] = mapped_column(Text, default="")
    situacion_fuente: Mapped[str] = mapped_column(String(300), default="")
    # Los campos propios de su tipo (tipología) y lo que se sistematizó de sus documentos.
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)
    resumen: Mapped[str] = mapped_column(Text, default="")
    nota: Mapped[str] = mapped_column(Text, default="")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class CasoVinculo(BasePunku):
    """Un documento o registro del caso: `ref` es `entrada:N`, `archivo:N` (un anexo), `doc:N` (un documento propio),
    `sr:N` (una Semana de representación), `evento:N`… `rol` dice qué es para el caso (antecedente, respuesta, informe
    técnico…); `origen` quién lo vinculó (regla, pegado, persona) y `motivo` en qué se basó: una regla solo vincula por un
    identificador verificable (el mismo CUI, el mismo proyecto de ley), nunca por un texto parecido."""

    __tablename__ = "caso_vinculos"
    __table_args__ = (UniqueConstraint("caso_id", "ref", name="caso_vinculos_unico"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id", ondelete="CASCADE"), index=True)
    ref: Mapped[str] = mapped_column(String(40), index=True)
    rol: Mapped[str] = mapped_column(String(40), default="documento")
    origen: Mapped[str] = mapped_column(String(12), default="persona")
    motivo: Mapped[str] = mapped_column(String(300), default="")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CasoAccion(BasePunku):
    """Una acción pendiente, un compromiso o una solicitud del caso (2026-11-07): lo que el despacho debe hacer, lo que
    alguien se comprometió a hacer, lo que un documento PIDE (modificar, archivar, continuar). Se cierra (hecha o
    descartada), nunca se borra."""

    __tablename__ = "caso_acciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id", ondelete="CASCADE"), index=True)
    # accion | compromiso | pedido | verificacion | solicitud_modificacion | solicitud_archivo | solicitud_continuidad | observacion
    tipo: Mapped[str] = mapped_column(String(40), default="accion")
    descripcion: Mapped[str] = mapped_column(Text, default="")
    quien: Mapped[str] = mapped_column(String(300), default="")
    fuente_ref: Mapped[str] = mapped_column(String(40), default="")
    responsable_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    plazo: Mapped[str] = mapped_column(String(10), default="")
    # pendiente | hecha | descartada
    estado: Mapped[str] = mapped_column(String(12), default="pendiente", index=True)
    origen: Mapped[str] = mapped_column(String(12), default="persona")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cerrada_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cerrada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CasoHistorial(BasePunku):
    """Cada cambio de un caso: qué campo, de qué a qué, por qué (`fuente`: `persona`, `analisis:N`, `regla`) y quién."""

    __tablename__ = "caso_historial"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id", ondelete="CASCADE"), index=True)
    campo: Mapped[str] = mapped_column(String(80), default="")
    antes: Mapped[str] = mapped_column(Text, default="")
    despues: Mapped[str] = mapped_column(Text, default="")
    fuente: Mapped[str] = mapped_column(String(60), default="persona")
    usuario_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Analisis(BasePunku):
    """Un ANÁLISIS ESPECIALIZADO de un documento (2026-11-07; el segundo nivel de la IA, `analisis.py` y el prompt 26):
    el texto íntegro que se pegó, lo que se leyó de él (`resultado`, el bloque `analisis-documental`), con qué perfil y
    sobre qué documento y caso. `aplicado` guarda lo que una persona aceptó llevar a la ficha o al caso, y quién y cuándo:
    nada del análisis cambia una ficha sin esa revisión. Nunca se borra (se descarta)."""

    __tablename__ = "analisis"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrada_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    archivo_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    caso_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    perfil: Mapped[str] = mapped_column(String(40), default="general")
    version: Mapped[int] = mapped_column(Integer, default=1)
    texto: Mapped[str] = mapped_column(Text, default="")
    resultado: Mapped[dict] = mapped_column(JSONB, default=dict)
    # registrado | aplicado | descartado
    estado: Mapped[str] = mapped_column(String(12), default="registrado")
    aplicado: Mapped[dict] = mapped_column(JSONB, default=dict)
    usuario_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    aplicado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aplicado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EntradaVersion(BasePunku):
    """Otra versión del PDF de un recibido: con OCR, sellada, comprimida o foliada (la hace Raphi y vuelve por
    «Guardar como versión»; Raphi R6, 2026-10-27). Edison decidió que fuera «como versión»: vive junto al original, en
    su misma carpeta, y el original nunca se toca, porque lo recibido es la constancia de lo que llegó."""

    __tablename__ = "entrada_versiones"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("entradas.id", ondelete="CASCADE"), index=True)
    # Ruta RELATIVA a la raíz documental, como la del original.
    archivo: Mapped[str] = mapped_column(Text, default="")
    # El nombre con que llegó («ENT-2437652_foliado.pdf»): dice qué se le hizo.
    nombre: Mapped[str] = mapped_column(String(300), default="")
    bytes: Mapped[int] = mapped_column(Integer, default=0)
    paginas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PapeleraEntrada(BasePunku):
    """Un recibido eliminado (2026-10-31, Edison: «eliminar un registro para volver a subirlo», con una papelera como la
    de Gestión documental): su fila entera, la de sus anexos y versiones, y su carpeta apartada en
    `recibidos/.papelera/`. Se restaura durante `papelera.DIAS` días; después se descarta sola."""

    __tablename__ = "papelera_entradas"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrada_id: Mapped[int] = mapped_column(Integer, index=True)
    # «REC-2026-00012» (o lo que la identificaba) y lo que se ve en la lista.
    etiqueta: Mapped[str] = mapped_column(String(40), default="")
    asunto: Mapped[str] = mapped_column(Text, default="")
    remitente: Mapped[str] = mapped_column(String(300), default="")
    # Las columnas del recibido y las filas de sus anexos y versiones, tal cual.
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)
    # La carpeta apartada, relativa a la raíz documental ('' si no tenía archivos).
    carpeta: Mapped[str] = mapped_column(Text, default="")
    eliminado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    eliminado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class EscaneoPorRevisar(BasePunku):
    """Un documento en papel escaneado con el teléfono que aún no se registra (2026-12-21, punku/escaneos.py). Es de quien
    lo escaneó: nadie más lo ve ni lo abre. Sale de aquí al registrarse, al descartarlo o a los `escaneos.DIAS` días."""

    __tablename__ = "escaneos_por_revisar"
    __table_args__ = (UniqueConstraint("usuario_id", "sha256", name="escaneos_por_revisar_unico"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(Integer)
    # La huella del PDF: el envío que el teléfono repite porque no le llegó la respuesta es el mismo escaneo.
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    nombre: Mapped[str] = mapped_column(String(300), default="")
    # Relativa a la raíz documental: `recibidos/.escaneos/<cuenta>-<huella>.pdf`.
    archivo: Mapped[str] = mapped_column(Text, default="")
    bytes: Mapped[int] = mapped_column(Integer, default=0)
    paginas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MesaTramite(BasePunku):
    """Un documento presentado por la mesa de partes virtual."""

    __tablename__ = "mesa_tramites"
    __table_args__ = (UniqueConstraint("anio", "correlativo", name="mesa_tramites_expediente_unico"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    despacho_id: Mapped[int] = mapped_column(Integer, default=1)
    entrada_id: Mapped[int | None] = mapped_column(ForeignKey("entradas.id", ondelete="SET NULL"), nullable=True, index=True)
    # Expediente correlativo por año (para el cargo) y código de seguimiento aleatorio (para seguirlo).
    anio: Mapped[int] = mapped_column(Integer)
    correlativo: Mapped[int] = mapped_column(Integer)
    expediente: Mapped[str] = mapped_column(String(30), unique=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    # Remitente: 'natural' (DNI o carné de extranjería) o 'juridica' (RUC y representante).
    tipo_persona: Mapped[str] = mapped_column(String(10), default="natural")
    doc_tipo: Mapped[str] = mapped_column(String(10), default="DNI")
    doc_numero: Mapped[str] = mapped_column(String(20), default="", index=True)
    nombre: Mapped[str] = mapped_column(String(300), default="")           # nombres y apellidos, o razón social
    representante: Mapped[str] = mapped_column(String(200), default="")
    representante_doc_tipo: Mapped[str] = mapped_column(String(10), default="")
    representante_doc: Mapped[str] = mapped_column(String(20), default="")
    cargo: Mapped[str] = mapped_column(String(200), default="")
    correo: Mapped[str] = mapped_column(String(200), default="")
    telefono: Mapped[str] = mapped_column(String(30), default="")
    direccion: Mapped[str] = mapped_column(String(300), default="")
    # El documento.
    tipo_documento: Mapped[str] = mapped_column(String(60), default="")
    numero_documento: Mapped[str] = mapped_column(String(120), default="")
    folios: Mapped[int] = mapped_column(Integer, default=1)
    asunto: Mapped[str] = mapped_column(Text, default="")
    comentario: Mapped[str] = mapped_column(Text, default="")
    referencia: Mapped[str] = mapped_column(String(300), default="")
    # Cuándo llegó (instante real) y desde cuándo se tiene por presentado (horario y días hábiles).
    recibido_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    presentado_el: Mapped[date] = mapped_column(Date)
    fuera_de_horario: Mapped[bool] = mapped_column(Boolean, default=False)
    # Declaración jurada de veracidad y consentimiento de datos personales (Ley 29733): cuándo y qué texto.
    declaracion: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Estado PÚBLICO: recibido | en_revision | observado | derivado | atendido | archivado.
    estado: Mapped[str] = mapped_column(String(20), default="recibido", index=True)
    # Observación vigente: qué subsanar y hasta cuándo (día hábil).
    observacion: Mapped[str] = mapped_column(Text, default="")
    plazo_subsanacion: Mapped[date | None] = mapped_column(Date, nullable=True)
    ip: Mapped[str] = mapped_column(String(64), default="")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class MesaArchivo(BasePunku):
    """Un archivo de un trámite: el principal, un anexo, una subsanación o la respuesta de la entidad."""

    __tablename__ = "mesa_archivos"

    id: Mapped[int] = mapped_column(primary_key=True)
    tramite_id: Mapped[int] = mapped_column(ForeignKey("mesa_tramites.id", ondelete="CASCADE"), index=True)
    # principal | anexo | subsanacion | respuesta
    clase: Mapped[str] = mapped_column(String(20), default="anexo")
    # Ruta RELATIVA a la raíz documental (config.raiz_documentos()); nunca la ruta que mandó el usuario.
    archivo: Mapped[str] = mapped_column(Text, default="")
    nombre: Mapped[str] = mapped_column(String(200), default="")         # nombre original saneado (solo para mostrar)
    tipo: Mapped[str] = mapped_column(String(10), default="pdf")         # pdf | jpg | png (por su firma de bytes)
    bytes: Mapped[int] = mapped_column(Integer, default=0)
    paginas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    # Respuesta tomada de un documento propio de Qillqa (firmado o generado), si fue así.
    documento_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Subsanación presentada después del plazo: el equipo decide (TUO 27444, art. 125.4).
    fuera_de_plazo: Mapped[bool] = mapped_column(Boolean, default=False)
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MesaMovimiento(BasePunku):
    """Un paso de la historia del trámite. `publico` = lo ve el remitente en el seguimiento."""

    __tablename__ = "mesa_movimientos"

    id: Mapped[int] = mapped_column(primary_key=True)
    tramite_id: Mapped[int] = mapped_column(ForeignKey("mesa_tramites.id", ondelete="CASCADE"), index=True)
    estado: Mapped[str] = mapped_column(String(20), default="")
    # recibido | revision | observado | subsanado | derivado | atendido | archivado | reabierto
    accion: Mapped[str] = mapped_column(String(20), default="")
    nota: Mapped[str] = mapped_column(Text, default="")
    publico: Mapped[bool] = mapped_column(Boolean, default=True)
    usuario_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MesaAuditoria(BasePunku):
    """Registro de la página pública: cada envío, consulta, descarga y rechazo, con la IP y el
    navegador. Para auditar abusos; no se muestra al remitente y nunca se borra desde la web."""

    __tablename__ = "mesa_auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    ip: Mapped[str] = mapped_column(String(64), default="", index=True)
    # envio | envio_rechazado | seguimiento | seguimiento_fallido | descarga | subsanacion | limite | trampa
    accion: Mapped[str] = mapped_column(String(30), default="")
    tramite_id: Mapped[int | None] = mapped_column(ForeignKey("mesa_tramites.id", ondelete="SET NULL"), nullable=True)
    detalle: Mapped[str] = mapped_column(String(500), default="")
    navegador: Mapped[str] = mapped_column(String(300), default="")


class AjustePunku(BasePunku):
    """Los ajustes de la Mesa de Partes (P1a): hoy, la configuración de la mesa de partes virtual. Antes vivía en
    `ajustes` de la plataforma; se copia aquí una vez (servicios/punku_db.py)."""

    __tablename__ = "punku_ajustes"

    clave: Mapped[str] = mapped_column(String(60), primary_key=True)
    valor: Mapped[dict] = mapped_column(JSONB, default=dict)


# Su bandeja de salida durable (Punku P1b, 2026-10-20; tiqsi.bandeja): lo que la Mesa de Partes cuenta («entrada.*», para
# las reglas de Qillqa y Tareas y Agenda) y los avisos de su campana («aviso.nuevo») entran en la MISMA transacción que el
# cambio; el repartidor del anfitrión los entrega al bus a lo sumo 2 s después (servicios/punku_eventos.py).
BANDEJA = tabla_bandeja(BasePunku.metadata, "punku_bandeja")


class SalidaPunku(BasePunku):
    """Una fila de la bandeja (para anotarla con `sesion.add`)."""

    __table__ = BANDEJA


class EtiquetaRecibido(BasePunku):
    """Una ETIQUETA de lo recibido (2026-11-10; punku/etiquetas.py): grupo, nombre breve y color. El catálogo nace con las
    preparadas (prioridad, trámite, tema) y cualquiera del equipo agrega más; retirar una la deja de mostrar."""

    __tablename__ = "etiquetas_recibidos"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(60), unique=True)
    grupo: Mapped[str] = mapped_column(String(60), default="")
    color: Mapped[str] = mapped_column(String(9), default="#5F6368")
    orden: Mapped[int] = mapped_column(Integer, default=0)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InversionTerritorio(BasePunku):
    """Una inversión del DEPARTAMENTO de la entidad según los datos abiertos del MEF (2026-11-11; punku/mef_abiertos.py):
    todo el Banco de Inversiones de la región, no solo lo que sigue el despacho. Se reemplaza entera en cada descarga."""

    __tablename__ = "inversiones_territorio"

    cui: Mapped[str] = mapped_column(String(20), primary_key=True)
    departamento: Mapped[str] = mapped_column(String(80), default="", index=True)
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)
    # La fecha del archivo del MEF (Last-Modified) y la de la descarga.
    fecha_archivo: Mapped[str] = mapped_column(String(40), default="")
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EnvioRecibido(BasePunku):
    """Una RESPUESTA compartida con quien la pidió (2026-11-14, Edison: «al volver a la institución me costó encontrar la
    respuesta y compartirla»; punku/compartir.py, api_hilo.py). Abrir WhatsApp o el correo no prueba que se envió: esto
    registra QUE se compartió, por dónde, con quién y qué texto. `pedido_id` es el recibido que originó el caso (el
    beneficiario lo pidió ahí). Nada se borra."""

    __tablename__ = "envios_recibido"

    id: Mapped[int] = mapped_column(primary_key=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("entradas.id", ondelete="CASCADE"), index=True)
    # 0 = el documento principal; N = el anexo `entrada_archivos.id`.
    archivo_id: Mapped[int] = mapped_column(Integer, default=0)
    pedido_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    # whatsapp | pdf (el menú de compartir del celular) | correo | mesa_partes | enlace (copiado)
    via: Mapped[str] = mapped_column(String(20))
    persona_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    institucion_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    destinatario: Mapped[str] = mapped_column(String(300), default="")
    contacto: Mapped[str] = mapped_column(String(300), default="")  # el número, el correo o la mesa usada
    texto: Mapped[str] = mapped_column(Text, default="")
    enlace_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EnlaceCompartido(BasePunku):
    """Un ENLACE TEMPORAL a un archivo de lo recibido (2026-11-14): quien lo tiene ve ese PDF y nada más, hasta que vence
    o se retira (`GET /api/publico/compartido/{token}`). Solo se guarda la huella SHA-256 del token."""

    __tablename__ = "enlaces_compartidos"

    id: Mapped[int] = mapped_column(primary_key=True)
    huella: Mapped[str] = mapped_column(String(64), unique=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("entradas.id", ondelete="CASCADE"), index=True)
    archivo_id: Mapped[int] = mapped_column(Integer, default=0)
    vence_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    retirado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    vistas: Mapped[int] = mapped_column(Integer, default=0)
    ultima_vista_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Agenda(BasePunku):
    """Una AGENDA DE PEDIDOS (2026-11-18; punku/agendas.py): un asunto público con su tiempo (el Presupuesto 2027, un
    crédito suplementario, una reforma), con su etiqueta, sus palabras, sus tipos de pedido y su ventana. Se crea desde la
    pantalla; la del Presupuesto del año nace sola. Retirarla la deja de aplicar al registrar; sus pedidos se conservan."""

    __tablename__ = "agendas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(60), unique=True)
    descripcion: Mapped[str] = mapped_column(Text, default="")
    # La etiqueta de lo recibido que la representa (etiquetas_recibidos.id): la que pone la regla y la que basta para entrar.
    etiqueta_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    anio: Mapped[str] = mapped_column(String(4), default="")
    desde: Mapped[str] = mapped_column(String(10), default="")
    hasta: Mapped[str] = mapped_column(String(10), default="")
    palabras: Mapped[list] = mapped_column(JSONB, default=list)
    tipos: Mapped[list] = mapped_column(JSONB, default=list)
    tipos_documentales: Mapped[list] = mapped_column(JSONB, default=list)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class AgendaPedido(BasePunku):
    """Un RECIBIDO QUE LE PIDE ALGO A UNA AGENDA, con sus tipos de pedido. `estado`: incluido (entra al consolidado),
    posible (la regla lo vio solo en el documento: una persona decide) o excluido (una persona lo sacó, con su motivo).
    `origen`: regla o persona; lo que decidió una persona la regla no lo vuelve a tocar."""

    __tablename__ = "agenda_pedidos"
    __table_args__ = (UniqueConstraint("agenda_id", "entrada_id", name="agenda_pedidos_unico"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    agenda_id: Mapped[int] = mapped_column(ForeignKey("agendas.id", ondelete="CASCADE"), index=True)
    entrada_id: Mapped[int] = mapped_column(ForeignKey("entradas.id", ondelete="CASCADE"), index=True)
    estado: Mapped[str] = mapped_column(String(12), default="incluido")
    tipos: Mapped[list] = mapped_column(JSONB, default=list)
    confianza: Mapped[str] = mapped_column(String(8), default="media")
    motivo: Mapped[str] = mapped_column(String(400), default="")
    origen: Mapped[str] = mapped_column(String(10), default="regla")
    nota: Mapped[str] = mapped_column(String(400), default="")
    usuario_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class AgendaCarga(BasePunku):
    """Lo que se CARGÓ de una autoridad (2026-11-18): una transcripción de la sesión, un acta, el documento que compartió.
    Guarda el texto entero y la fuente (APA 7) para volver a partirlo; sus trozos son `AgendaPronunciamiento`."""

    __tablename__ = "agenda_cargas"

    id: Mapped[int] = mapped_column(primary_key=True)
    agenda_id: Mapped[int] = mapped_column(ForeignKey("agendas.id", ondelete="CASCADE"), index=True)
    titulo: Mapped[str] = mapped_column(String(300), default="")
    # transcripcion | acta | documento | nota
    clase: Mapped[str] = mapped_column(String(20), default="transcripcion")
    autoridad: Mapped[str] = mapped_column(String(200), default="")
    cargo: Mapped[str] = mapped_column(String(200), default="")
    entidad: Mapped[str] = mapped_column(String(200), default="")
    fecha: Mapped[str] = mapped_column(String(10), default="")
    evento: Mapped[str] = mapped_column(String(300), default="")
    # La referencia APA 7: autor, fecha, título, medio o sitio, url (2026-11-18; qillqa-fuentes-en-apa).
    fuente: Mapped[dict] = mapped_column(JSONB, default=dict)
    texto: Mapped[str] = mapped_column(Text, default="")
    archivo: Mapped[str] = mapped_column(String(300), default="")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AgendaPronunciamiento(BasePunku):
    """LO QUE DIJO UNA AUTORIDAD sobre la agenda: un trozo de una carga (o uno escrito a mano), con quién lo dijo, sus
    tipos de pedido (los mismos de la agenda), su postura y sus montos. Una persona corrige lo que la regla leyó."""

    __tablename__ = "agenda_pronunciamientos"

    id: Mapped[int] = mapped_column(primary_key=True)
    agenda_id: Mapped[int] = mapped_column(ForeignKey("agendas.id", ondelete="CASCADE"), index=True)
    carga_id: Mapped[int | None] = mapped_column(ForeignKey("agenda_cargas.id", ondelete="CASCADE"), nullable=True, index=True)
    orden: Mapped[int] = mapped_column(Integer, default=0)
    autoridad: Mapped[str] = mapped_column(String(200), default="")
    cargo: Mapped[str] = mapped_column(String(200), default="")
    entidad: Mapped[str] = mapped_column(String(200), default="")
    tipo_autoridad: Mapped[str] = mapped_column(String(20), default="otro")
    fecha: Mapped[str] = mapped_column(String(10), default="")
    minuto: Mapped[str] = mapped_column(String(12), default="")
    texto: Mapped[str] = mapped_column(Text, default="")
    tipos: Mapped[list] = mapped_column(JSONB, default=list)
    postura: Mapped[str] = mapped_column(String(12), default="menciona")
    evidencia: Mapped[str] = mapped_column(String(300), default="")
    montos: Mapped[list] = mapped_column(JSONB, default=list)
    origen: Mapped[str] = mapped_column(String(10), default="regla")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
