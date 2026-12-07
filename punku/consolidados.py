"""punku/consolidados.py — lo que la Mesa de Partes APORTA al motor de consolidados de Qillqa (2026-11-08; el contrato
vive en `tiqsi/consolidados.py`, el anfitrión las reúne como reúne el catálogo de prompts).

Edison: «un motor universal de consolidación: recuperar, filtrar, agrupar, cruzar y presentar la información ya
sistematizada (recibidos, fichas de caso, análisis…) como tablas, gráficos, indicadores e informes». Cinco fuentes, cada
una con sus campos declarados (tipo, etiqueta, procedencia) y sus filas con `_id`, `_procedencia` y `_enlace`:

- `recibidos`: lo que llegó, con sus códigos, su caso, su estado y sus días (las mismas filas de la analítica);
- `casos`: las fichas de caso con sus campos comunes y los propios de cada tipo (`datos_<campo>`), sus documentos y
  sus oficios enviados: el cuadro de los CUI, los pedidos de información, los proyectos de ley;
- `acciones_caso`: las acciones, compromisos, pedidos y solicitudes de cada caso, con su estado y su plazo;
- `analisis`: los análisis especializados aplicados, con su perfil, su recibido y su caso;
- `enviados_seguimiento`: los documentos ENVIADOS que esperan respuesta y las respuestas que llegaron (lo que la Mesa
  cruza con «documentos.v1»), con los casos y CUI a los que están vinculados.

Nada se inventa: un campo sin valor viaja como None y el motor lo cuenta como faltante. Las funciones puras (las
fuentes declaradas, la fila de un caso) las prueba tests/test_consolidados.py.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

from sqlalchemy import select
from tiqsi.consolidados import Campo, Fuente

from punku import casos as casos_svc
from punku import catalogo_mef
from punku import tipologia

MODULO = "recibidos"
RUTA_RECIBIDO = "/recibidos?ver={_id}"
RUTA_CASO = "/recibidos?vista=casos&caso={_id}"
# Los campos de la ficha que SON del MEF por definición (punku/mef.py): su procedencia es la consulta, no la persona.
from punku.mef import DEL_MEF as _DEL_MEF_SEPARADOS  # noqa: E402  (los campos que son del MEF, también los separados)

_DEL_MEF = (*_DEL_MEF_SEPARADOS, "consulta_mef")
_MONTOS = ("monto_inversion", "monto_despacho", "monto_solicitado", "pim", "pia", "devengado", "monto_viable", "pia_anio", "pim_anio",
           "devengado_anio", "devengado_acumulado", "costo_actualizado", "costo_total_actualizado", "costo_total_viable",
           "control_concurrente_viable", "control_concurrente", "costo_controversias", "carta_fianza", "saldo_acumulado", "certificado_anio", "comprometido_anio", "saldo_por_devengar",
           "monto_contratado", "monto_pedido")
# Los datos separados que son número o fecha (2026-11-10; los del catálogo, 2026-11-12): se filtran por rango y se ordenan como tales.
_NUMEROS = ("avance_financiero_pct", "avance_fisico_pct", "anio_fiscal", "beneficiarios_num", "variacion_costo_pct", "avance_acumulado_pct")
_FECHAS = ("fecha_aprobacion_et", "fecha_viabilidad", "fecha_inicio", "fecha_fin", "fecha_registro", "fecha_ultimo_12b", "fecha_pedido")
# Los que llevan varios valores separados por «; » (cada uno cuenta aparte al filtrar y agrupar).
_LISTAS = ("contratistas", "objeto_contratacion", "especificas_gasto", "unidad_ejecutora_presupuestal", "fuente_financiamiento",
           "brecha_indicador", "brecha_etapa")
# Los montos de UN año fiscal (2026-11-11): cada ficha trae los del último año con ejecución, así que el PIM de una puede
# ser de 2019 y el de otra de 2026. El motor solo suma los del año más reciente de lo filtrado (`Campo.periodo`).
_DEL_ANIO = ("pim", "pia", "devengado", "pim_anio", "pia_anio", "devengado_anio", "certificado_anio", "comprometido_anio", "saldo_por_devengar")


def _campos_de_casos() -> list[Campo]:
    """Los campos propios de TODOS los tipos de caso, una vez cada uno (`datos_<clave>`), con la etiqueta del primer tipo
    que lo declara y, si varios lo comparten, los tipos entre paréntesis."""
    vistos: dict[str, tuple[str, list[str]]] = {}
    for tipo, defin in tipologia.casos().items():
        for clave, etiqueta in (defin.get("campos") or {}).items():
            if clave in vistos:
                vistos[clave][1].append(defin.get("etiqueta", tipo))
            else:
                vistos[clave] = (etiqueta, [defin.get("etiqueta", tipo)])
    salida = []
    for clave, (etiqueta, tipos) in vistos.items():
        procedencia = "consulta del MEF" if clave in _DEL_MEF else ("la relación de la entidad" if clave == "monto_despacho" else "ficha del caso")
        salida.append(Campo(f"datos_{clave}", etiqueta if len(tipos) == 1 else f"{etiqueta} ({', '.join(tipos)})",
                            "monto" if clave in _MONTOS else "numero" if clave in _NUMEROS else "fecha" if clave in _FECHAS
                            else "lista" if clave in _LISTAS else "texto",
                            procedencia=procedencia, periodo="datos_anio_fiscal" if clave in _DEL_ANIO else ""))
    return salida


# El catálogo de filtros del CUI en la fuente «casos» (2026-11-12; punku/catalogo_mef.py): cada campo con su grupo, su
# sección, el orden de sus valores, su padre y su nombre oficial como filtro (la columna conserva su etiqueta).
_FACETAS_CASOS = tuple(catalogo_mef.clave_en_la_fuente(f) for f in catalogo_mef.CATALOGO)


def _con_catalogo(campos: tuple[Campo, ...]) -> tuple[Campo, ...]:
    por_clave = {catalogo_mef.clave_en_la_fuente(f): f for f in catalogo_mef.CATALOGO}

    def con(c: Campo) -> Campo:
        f = por_clave.get(c.clave)
        if f is None:
            return c
        return replace(c, grupo=f.grupo, seccion=f.seccion, orden=f.orden, padre=f.padre, etiqueta_filtro=f.etiqueta)
    return tuple(con(c) for c in campos)


# Las inversiones del territorio (2026-11-11; etapa 3 del laboratorio; punku/mef_abiertos.py): las claves son las de la
# ficha del CUI donde las hay, así una consulta guardada sobre las fichas se lee igual aquí.
_ABIERTOS = "datos abiertos del MEF (DETALLE_INVERSIONES.csv)"
_DEL_ANIO_ABIERTOS = ("pia_anio", "pim_anio", "certificado_anio", "comprometido_anio", "devengado_anio")


def _campos_territorio() -> tuple[Campo, ...]:
    def c(clave: str, etiqueta: str, tipo: str = "texto", **kw) -> Campo:
        return Campo(clave, etiqueta, tipo, procedencia=kw.pop("procedencia", _ABIERTOS),
                     periodo="anio_fiscal" if clave in _DEL_ANIO_ABIERTOS else "", **kw)
    calculo = "cálculo de Qillqa con los datos abiertos del MEF"
    return (
        c("cui", "CUI"), c("nombre", "Nombre de la inversión", agrupable=False),
        c("en_qillqa", "Con ficha en Qillqa", procedencia="las fichas de caso de la Mesa de Partes"),
        c("ficha", "N.º de ficha", "numero", agrupable=False, procedencia="las fichas de caso de la Mesa de Partes"),
        c("departamento", "Departamento"), c("provincia", "Provincia"), c("distrito", "Distrito"), c("ubigeo", "Ubigeo"),
        c("latitud", "Latitud", "numero", agrupable=False), c("longitud", "Longitud", "numero", agrupable=False),
        c("nivel_gobierno", "Nivel de gobierno"), c("sector", "Sector"), c("entidad", "Entidad"), c("unidad_ejecutora", "Unidad ejecutora presupuestal"),
        c("opmi", "OPMI"), c("uf", "Unidad formuladora (UF)"), c("uei", "Unidad ejecutora de inversiones (UEI)"),
        c("estado_inversion", "Estado de la inversión"), c("situacion_inversion", "Situación de la inversión"), c("marco", "Marco"),
        c("tipo_inversion", "Tipo de inversión"), c("modalidad_ejecucion", "Modalidad de ejecución", "lista"),
        c("funcion", "Función"), c("programa", "Programa"), c("subprograma", "Subprograma"), c("tipologia", "Tipología"),
        c("monto_viable", "Monto viable", "monto"), c("costo_actualizado", "Costo actualizado", "monto"),
        c("fecha_registro", "Fecha de registro", "fecha"), c("fecha_viabilidad", "Fecha de viabilidad", "fecha"),
        c("programacion_multianual", "En la programación multianual"), c("expediente_tecnico", "Expediente técnico"),
        c("formato_08", "Formato 8"), c("etapa_f8", "Etapa del formato 8"), c("formato_12b", "Formato 12-B"),
        c("formato_09", "Formato 9 (cierre)"), c("informe_cierre", "Informe de cierre"), c("emergencia", "IOARR de emergencia"),
        c("avance_fisico_pct", "Avance físico (%)", "numero"), c("avance_ejecucion_pct", "Avance de ejecución (%)", "numero"),
        c("anio_fiscal", "Año fiscal de los montos", "numero"),
        c("pia_anio", "PIA del año", "monto"), c("pim_anio", "PIM del año", "monto"), c("certificado_anio", "Certificado del año", "monto"),
        c("comprometido_anio", "Comprometido del año", "monto"), c("devengado_anio", "Devengado del año", "monto"),
        c("devengado_acumulado", "Devengado acumulado", "monto"), c("saldo_por_ejecutar", "Saldo por ejecutar", "monto"),
        c("avance_financiero_pct", "Avance financiero del año (%)", "numero", procedencia=calculo),
        c("pim_sin_devengado", "PIM sin devengado en el año", procedencia=calculo),
        c("primer_devengado", "Primer devengado (mes)"), c("ultimo_devengado", "Último devengado (mes)"),
        c("fecha_inicio", "Inicio de ejecución", "fecha"), c("fecha_fin", "Fin de ejecución", "fecha"),
        c("beneficiarios_num", "Beneficiarios", "numero"), c("control_concurrente", "Control concurrente", "monto"),
        c("monto_laudo", "Monto de laudos", "monto"), c("consulta_mef", "Consulta del MEF", agrupable=False),
    )


def fuentes_declaradas() -> list[Fuente]:
    comunes_caso = (
        Campo("id", "N.º de ficha", "numero", agrupable=False), Campo("tipo", "Tipo de caso (clave)"), Campo("tipo_etiqueta", "Tipo de caso"),
        Campo("clave", "Clave (CUI, proyecto de ley, oficio del pedido)"), Campo("titulo", "Título", agrupable=False),
        Campo("entidad", "Entidad"), Campo("departamento", "Departamento"), Campo("provincia", "Provincia"), Campo("distrito", "Distrito"),
        Campo("estado", "Estado del expediente (despacho)"), Campo("semaforo", "Semáforo"), Campo("situacion", "Situación oficial", agrupable=False, procedencia="una persona, con su fuente"),
        Campo("situacion_fuente", "Fuente de la situación", agrupable=False), Campo("resumen", "Resumen", agrupable=False),
        Campo("nota", "Nota", agrupable=False), Campo("n_documentos", "Documentos vinculados", "numero"),
        Campo("n_pendientes", "Acciones pendientes", "numero"), Campo("n_analisis", "Análisis aplicados", "numero"),
        Campo("documentos", "Documentos relacionados", "lista", agrupable=False), Campo("oficios", "Oficios de la entidad", "lista", agrupable=False),
        Campo("recibidos_cui", "Recibidos que traen la clave", "lista", agrupable=False),
        Campo("acciones_pendientes", "Acciones pendientes (detalle)", "lista", agrupable=False),
        Campo("creado_en", "Creado", "fecha"), Campo("actualizado_en", "Actualizado", "fecha"),
        # La priorización de los CUI (2026-11-08; punku/priorizacion.py): None en lo que no es un proyecto de inversión.
        Campo("prioridad", "Prioridad", "numero", agrupable=False, procedencia="cálculo de la Mesa de Partes (punku/priorizacion.py)",
              descripcion="1 = el más viable y urgente de la región; luego las otras regiones de interés. Sin prioridad: otra región sin marca de interés."),
        Campo("bloque", "Región o bloque", procedencia="la región de la entidad y la marca de interés de la ficha"),
        Campo("viabilidad", "Viabilidad (semáforo)", procedencia="el semáforo del equipo o, sin él, la consulta del MEF",
              descripcion="Verde: viable, con expediente técnico y sin paralización. Ámbar: sin expediente, en formulación o sin consulta. Rojo: desactivado, cerrado, no viable o paralizado."),
        Campo("viabilidad_motivo", "Por qué ese color", agrupable=False),
        Campo("urgencia", "Urgencia (puntos)", "numero", procedencia="cálculo de la Mesa de Partes (punku/priorizacion.py)"),
        Campo("urgencia_motivo", "Por qué es urgente", agrupable=False),
        Campo("interes", "De interés de la entidad", "booleano"),
        # Las columnas del CUADRO de un oficio con varios CUI (2026-11-12; punku/oficios_cui.py `_valor_columna`), con la misma regla:
        # el costo total actualizado (a+b+c+d) de la fase de ejecución (el que usan los oficios) o, si falta, el de la relación del
        # despacho o el costo según el MEF; la unidad ejecutora o, si falta, la entidad; el
        # nombre del proyecto del MEF o, si falta, el título. Así la tabla vinculada a un oficio sale igual que el cuadro.
        Campo("monto_oficio", "Monto (S/)", "monto", agrupable=False,
              procedencia="el costo total actualizado (a+b+c+d) de la fase de ejecución del MEF o, si falta, la relación de la entidad o el costo según el MEF"),
        Campo("entidad_oficio", "Entidad o unidad ejecutora", procedencia="la unidad ejecutora del MEF o, si falta, la entidad de la ficha"),
        Campo("proyecto_oficio", "Proyecto de inversión", agrupable=False, procedencia="el nombre del MEF o, si falta, el título de la ficha"),
    )
    return [
        Fuente(
            clave="recibidos", nombre="Documentos recibidos", modulo=MODULO, objeto="recibido", ruta=RUTA_RECIBIDO,
            descripcion="Lo que llegó al despacho por cualquier vía: ficha, códigos, caso, estado, plazo y días.",
            campos=(
                Campo("id", "N.º interno", "numero", agrupable=False), Campo("registro", "Registro"), Campo("fecha_recepcion", "Recibido", "fecha"),
                Campo("fecha_documento", "Fecha del documento", "fecha"), Campo("mes", "Mes de recepción"), Campo("documento", "Documento", agrupable=False),
                Campo("asunto", "Asunto", agrupable=False), Campo("resumen", "Resumen", agrupable=False), Campo("entidad", "Entidad remitente"),
                Campo("remitente_cargo", "Cargo del remitente"), Campo("tipo_documental_etiqueta", "Tipo documental"), Campo("tipo_documental", "Tipo documental (clave)"),
                Campo("categoria_etiqueta", "Categoría"), Campo("clase", "Clase"), Campo("via_etiqueta", "Vía de ingreso"), Campo("estado_etiqueta", "Estado"),
                Campo("estado", "Estado (clave)"), Campo("pedido_etiqueta", "Respuesta a pedido"), Campo("atencion_etiqueta", "Atención"),
                Campo("campana", "Campaña"), Campo("departamento", "Departamento"), Campo("provincia", "Provincia"), Campo("distrito", "Distrito"),
                Campo("responsable", "Responsable"), Campo("plazo", "Plazo", "fecha"), Campo("vencida", "Vencido", "booleano"), Campo("demorada", "Demorado", "booleano"),
                Campo("abierta", "Abierto", "booleano"), Campo("std_numero", "N.º STD", agrupable=False), Campo("cui", "CUI", "lista"),
                Campo("pl", "Proyecto de ley", "lista"), Campo("codigos", "Códigos", "lista", agrupable=False), Campo("casos", "Casos", "lista"),
                Campo("caso_tipo", "Tipo de caso", "lista"), Campo("con_cui", "Trae CUI"), Campo("acciones_pendientes", "Con acciones pendientes", "booleano"),
                Campo("dias_atencion", "Días hasta atender", "numero"), Campo("dias_abierta", "Días abierto", "numero"),
                Campo("responde_a", "Responde al oficio", agrupable=False),
                # Lo que dice la ficha de sus CUI (2026-11-14): el lugar, la entidad y el sector del proyecto.
                Campo("cui_ficha", "Ficha del CUI", "lista", procedencia="las fichas de caso de la Mesa de Partes"),
                Campo("cui_sin_ficha", "CUI sin ficha", "lista", agrupable=False, procedencia="las fichas de caso de la Mesa de Partes"),
                Campo("cui_departamento", "Departamento del proyecto (CUI)", "lista", procedencia="la ficha del CUI"),
                Campo("cui_provincia", "Provincia del proyecto (CUI)", "lista", procedencia="la ficha del CUI"),
                Campo("cui_distrito", "Distrito del proyecto (CUI)", "lista", procedencia="la ficha del CUI"),
                Campo("cui_entidad", "Entidad del proyecto (CUI)", "lista", procedencia="la ficha del CUI"),
                Campo("cui_sector", "Sector del proyecto (CUI)", "lista", procedencia="consulta del MEF"),
                Campo("cui_nivel_gobierno", "Nivel de gobierno (CUI)", "lista", procedencia="consulta del MEF"),
                Campo("cui_funcion", "Función (CUI)", "lista", procedencia="consulta del MEF"),
                Campo("cui_estado_mef", "Estado de la inversión (CUI)", "lista", procedencia="consulta del MEF"),
            ),
            enlaces={"cui": "cui", "pl": "pl", "entidad": "entidad", "distrito": "distrito", "provincia": "provincia", "responde_a": "oficio",
                     # El expediente por departamento (2026-11-12): cruza con el Observatorio, cuyas cifras son por departamento.
                     "departamento": "departamento"},
            predeterminadas=("registro", "fecha_recepcion", "entidad", "documento", "asunto", "tipo_documental_etiqueta", "estado_etiqueta", "cui", "casos"),
            orden="-fecha_recepcion",
        ),
        Fuente(
            clave="casos", nombre="Fichas de caso", modulo=MODULO, objeto="caso", ruta=RUTA_CASO, agregar="CUI",
            descripcion="Las fichas que reúnen los documentos de un asunto: proyectos de inversión (CUI), proyectos de ley, pedidos de información, actividades.",
            campos=_con_catalogo(comunes_caso + tuple(_campos_de_casos())),
            enlaces={"clave": "cui", "entidad": "entidad", "distrito": "distrito", "provincia": "provincia", "departamento": "departamento"},
            # El panel de filtros de la izquierda (2026-11-12): el catálogo del CUI, con la jerarquía y los nombres de la
            # ficha del SSI del MEF (punku/catalogo_mef.py); el mismo que antes tenía aparte el oficio con varios CUI.
            facetas=_FACETAS_CASOS,
            predeterminadas=("id", "tipo_etiqueta", "clave", "titulo", "distrito", "provincia", "estado", "situacion", "n_documentos"),
            orden="-actualizado_en",
        ),
        Fuente(
            clave="acciones_caso", nombre="Acciones y compromisos de los casos", modulo=MODULO, objeto="acción", ruta=RUTA_CASO.replace("{_id}", "{caso_id}"),
            descripcion="Acciones de la entidad, compromisos, pedidos, solicitudes de modificación o archivo, verificaciones y reiteraciones, con su estado y su plazo.",
            campos=(
                Campo("id", "N.º", "numero", agrupable=False), Campo("caso_id", "Ficha", "numero", agrupable=False), Campo("caso_tipo", "Tipo de caso"),
                Campo("caso_clave", "Clave del caso"), Campo("caso_titulo", "Caso", agrupable=False), Campo("tipo_etiqueta", "Tipo de acción"), Campo("tipo", "Tipo (clave)"),
                Campo("descripcion", "Descripción", agrupable=False), Campo("quien", "Quién"), Campo("estado", "Estado"), Campo("plazo", "Plazo", "fecha"),
                Campo("responsable_id", "Responsable", "usuario"), Campo("origen", "Origen"), Campo("fuente_ref", "Documento fuente", agrupable=False),
                Campo("creado_en", "Registrada", "fecha"), Campo("cerrada_en", "Cerrada", "fecha"), Campo("entidad", "Entidad del caso"),
                Campo("distrito", "Distrito del caso"), Campo("provincia", "Provincia del caso"),
            ),
            enlaces={"caso_clave": "cui", "entidad": "entidad", "distrito": "distrito", "provincia": "provincia"},
            predeterminadas=("caso_titulo", "tipo_etiqueta", "descripcion", "quien", "estado", "plazo", "responsable_id"),
            orden="plazo",
        ),
        Fuente(
            clave="analisis", nombre="Análisis especializados", modulo=MODULO, objeto="análisis", ruta=RUTA_RECIBIDO.replace("{_id}", "{entrada_id}"),
            descripcion="Cada análisis pegado desde la IA externa: su perfil, el recibido y el caso, su estado y lo que una persona llevó a la ficha.",
            campos=(
                Campo("id", "N.º", "numero", agrupable=False), Campo("creado_en", "Fecha", "fecha"), Campo("perfil_etiqueta", "Perfil"), Campo("perfil", "Perfil (clave)"),
                Campo("entrada_id", "Recibido", "numero", agrupable=False), Campo("registro", "Registro del recibido"), Campo("asunto", "Asunto del recibido", agrupable=False),
                Campo("entidad", "Entidad remitente"), Campo("caso_id", "Ficha", "numero", agrupable=False), Campo("caso_titulo", "Caso", agrupable=False),
                Campo("caso_clave", "Clave del caso"), Campo("estado", "Estado"), Campo("aplicado_en", "Aplicado", "fecha"),
                Campo("n_nuevo", "Datos nuevos propuestos", "numero"), Campo("n_acciones", "Acciones propuestas", "numero"),
                Campo("n_por_verificar", "Por verificar", "numero"), Campo("conclusiones", "Conclusiones", agrupable=False),
                Campo("usuario_id", "Quién lo pegó", "usuario"),
            ),
            enlaces={"caso_clave": "cui", "entidad": "entidad"},
            predeterminadas=("creado_en", "perfil_etiqueta", "registro", "entidad", "caso_titulo", "estado", "n_acciones", "n_por_verificar"),
            orden="-creado_en",
        ),
        Fuente(
            clave="enviados_seguimiento", nombre="Oficios enviados y sus respuestas", modulo=MODULO, objeto="oficio", ruta="/documentos/{_id}",
            descripcion="Los documentos enviados que esperan respuesta (Gestión documental), con las respuestas que llegaron a la Mesa de Partes y los casos a los que pertenecen.",
            campos=(
                Campo("id", "N.º interno", "numero", agrupable=False), Campo("numero", "Documento"), Campo("asunto", "Asunto", agrupable=False),
                Campo("entidad", "Entidad o destinatarios"), Campo("destinatarios", "Destinatarios", "lista", agrupable=False), Campo("multiple", "Oficio múltiple", "booleano"),
                Campo("estado", "Estado del documento"), Campo("situacion_etiqueta", "Situación"), Campo("situacion", "Situación (clave)"),
                Campo("vence", "Vence", "fecha"), Campo("dias_para_vencer", "Días para vencer", "numero"), Campo("n_respuestas", "Respuestas recibidas", "numero"),
                Campo("con_respuesta", "Con respuesta", "booleano"), Campo("primera_respuesta", "Primera respuesta", "fecha"),
                Campo("ultima_respuesta_tipo", "Tipo de la última respuesta"), Campo("respuestas", "Respuestas (registro y fecha)", "lista", agrupable=False),
                Campo("casos", "Casos", "lista"), Campo("cui", "CUI", "lista"), Campo("caso_tipo", "Tipo de caso", "lista"),
            ),
            enlaces={"cui": "cui", "entidad": "entidad", "numero": "oficio"},
            predeterminadas=("numero", "asunto", "entidad", "situacion_etiqueta", "vence", "n_respuestas", "primera_respuesta", "casos"),
            orden="vence",
        ),
        Fuente(
            clave="inversiones_territorio", nombre="Inversiones del territorio (datos abiertos del MEF)", modulo=MODULO, objeto="inversión",
            descripcion="Todas las inversiones activas del departamento de la entidad en el Banco de Inversiones, con las que ya tienen "
                        "ficha en Qillqa y las que no. Del archivo de datos abiertos del MEF, que se pone al día cada día.",
            campos=_campos_territorio(),
            enlaces={"cui": "cui", "entidad": "entidad", "distrito": "distrito", "provincia": "provincia", "departamento": "departamento"},
            predeterminadas=("cui", "nombre", "provincia", "distrito", "situacion_inversion", "costo_actualizado", "pim_anio", "devengado_anio",
                             "en_qillqa"),
            orden="-pim_anio",
        ),
        # Las agendas de pedidos (2026-11-18, punku/agendas.py): lo que piden los gremios, las organizaciones y las entidades
        # para un asunto público (el Presupuesto 2027) y lo que dicen de ello las autoridades, con el contraste ya hecho.
        Fuente(
            clave="agenda_pedidos", nombre="Pedidos de una agenda (Presupuesto 2027 y otras)", modulo=MODULO, objeto="pedido", ruta=RUTA_RECIBIDO,
            descripcion="Los recibidos que piden algo a una agenda (el Presupuesto del año, un crédito suplementario, una reforma), con su tipo "
                        "de pedido, quién lo pide y si alguna autoridad lo incluyó, lo condicionó, lo descartó o no habló de ello.",
            campos=(
                Campo("agenda", "Agenda"), Campo("registro", "Registro"), Campo("fecha", "Recibido", "fecha"), Campo("mes", "Mes de recepción"),
                Campo("remitente", "Remitente"), Campo("institucion", "Institución que pide"), Campo("clase_remitente", "Quién pide"),
                Campo("departamento", "Departamento"), Campo("asunto", "Asunto", agrupable=False), Campo("resumen", "Resumen", agrupable=False),
                Campo("tipos", "Tipos de pedido", "lista", procedencia="la regla de la agenda o una persona"),
                Campo("tipo_principal", "Tipo de pedido (principal)", procedencia="la regla de la agenda o una persona"),
                Campo("estado", "En la agenda"), Campo("confianza", "Confianza de la regla"), Campo("origen", "Lo decidió"),
                Campo("contraste", "Lo que dijeron las autoridades", procedencia="cálculo de la Mesa de Partes (punku/agendas.py)"),
                Campo("autoridad", "Autoridad que lo nombró", procedencia="los pronunciamientos cargados"),
                Campo("postura", "Su postura", procedencia="los pronunciamientos cargados"),
                Campo("cita", "Lo que dijo", agrupable=False, procedencia="los pronunciamientos cargados"),
                Campo("n_directos", "Pronunciamientos que lo nombran", "numero"), Campo("n_tema", "Pronunciamientos sobre su tema", "numero"),
                Campo("estado_recibido", "Estado del recibido"),
            ),
            enlaces={"institucion": "entidad"},
            predeterminadas=("agenda", "registro", "fecha", "institucion", "clase_remitente", "asunto", "tipos", "contraste", "autoridad", "postura"),
            orden="-fecha",
        ),
        Fuente(
            clave="agenda_pronunciamientos", nombre="Lo que dijeron las autoridades (agendas)", modulo=MODULO, objeto="pronunciamiento",
            ruta="/recibidos?vista=agendas&agenda={agenda_id}&pestana=autoridades",
            descripcion="Lo que dijeron ministros, viceministros y titulares de organismos autónomos sobre una agenda, de las transcripciones y "
                        "los documentos cargados, con sus tipos de pedido, su postura, sus montos y su fuente en APA 7.",
            campos=(
                Campo("agenda", "Agenda"), Campo("autoridad", "Autoridad"), Campo("cargo", "Cargo"), Campo("entidad", "Entidad"),
                Campo("tipo_autoridad", "Clase de autoridad"), Campo("fecha", "Fecha", "fecha"), Campo("evento", "Sesión o evento"),
                Campo("minuto", "Minuto", agrupable=False), Campo("tipos", "Tipos de pedido", "lista", procedencia="la regla de la agenda o una persona"),
                Campo("tipo_principal", "Tipo de pedido (principal)"), Campo("postura", "Postura", procedencia="la regla de la agenda o una persona"),
                Campo("monto", "Monto que menciona (S/)", "monto", agrupable=False), Campo("texto", "Lo que dijo", agrupable=False),
                Campo("referencia", "Fuente (APA 7)", agrupable=False), Campo("origen", "Lo revisó"),
            ),
            enlaces={"entidad": "entidad"},
            predeterminadas=("agenda", "fecha", "autoridad", "cargo", "tipos", "postura", "texto", "referencia"),
            orden="-fecha",
        ),
    ]


async def fuentes() -> list[dict]:
    return [f.como_dict() for f in fuentes_declaradas()]


# --- el panel de filtros de la Mesa de Partes ----------------------------------------------------------------------

# Las facetas de la lista de recibidos (2026-11-10; fase 4 del plan de los filtros que aprobó Edison), con las MISMAS claves
# que la fuente «recibidos»: lo elegido en la Mesa de Partes se abre tal cual en el Generador de consolidados (`facetas`).
PANEL_MESA: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Identificación", ("cui", "pl")),
    ("El documento", ("estado_etiqueta", "abierta", "vencida", "demorada", "atencion_etiqueta", "pedido_etiqueta", "tipo_documental_etiqueta",
                      "via_etiqueta", "con_cui", "acciones_pendientes", "campana")),
    ("Quién", ("entidad", "responsable")),
    ("Lugar", ("departamento", "provincia", "distrito")),
    # Los recibidos con CUI por lo que dice la ficha del proyecto (2026-11-14): lugar, entidad y sector, combinables.
    ("Inversión (CUI)", ("cui_ficha", "cui_departamento", "cui_provincia", "cui_distrito", "cui_entidad", "cui_sector",
                         "cui_nivel_gobierno", "cui_funcion", "cui_estado_mef")),
    ("Fechas", ("fecha_documento", "fecha_recepcion", "plazo")),
)
_PADRES = {"provincia": "departamento", "distrito": "provincia", "cui_provincia": "cui_departamento", "cui_distrito": "cui_provincia"}
_ORDEN = {"estado_etiqueta": ["Nueva", "En atención", "Respondida", "Archivada"], "abierta": ["Sí", "No"], "vencida": ["Sí", "No"], "demorada": ["Sí", "No"]}
_ETIQUETA = {"abierta": "Por atender", "vencida": "Plazo vencido", "demorada": "Demorado (plazo sugerido)", "entidad": "Entidad que envía", "cui_ficha": "Ficha del CUI",
            "cui_departamento": "Departamento", "cui_provincia": "Provincia", "cui_distrito": "Distrito", "cui_entidad": "Entidad del proyecto",
            "cui_sector": "Sector", "cui_nivel_gobierno": "Nivel de gobierno", "cui_funcion": "Función", "cui_estado_mef": "Estado en el MEF"}
# Al abrir la lista, todo menos lo archivado (como antes); se quita con su «x».
SELECCION_INICIAL_MESA = {"estado_etiqueta": {"valores": ["Nueva", "En atención", "Respondida"]}}


def facetas_de_la_mesa(filas: list[dict], seleccion: dict) -> list[dict]:
    """Las facetas del panel de la Mesa de Partes sobre las filas de la fuente «recibidos» (puro): las de `PANEL_MESA` que
    sirven para filtrar, en su grupo y su orden, con el lugar en cascada; una entidad puede tener muchas opciones (se
    buscan en el panel)."""
    from tiqsi import facetas as fc

    recibidos = next(f for f in fuentes_declaradas() if f.clave == "recibidos")
    claves = [k for _, ks in PANEL_MESA for k in ks]
    hay = {f["clave"]: f for f in fc.facetas_de(recibidos, filas, max_opciones=400, claves=claves, seleccion=seleccion)}
    salida = []
    for grupo, ks in PANEL_MESA:
        for k in ks:
            if k in hay:
                f = {**hay[k], "grupo": grupo, "etiqueta": _ETIQUETA.get(k, hay[k]["etiqueta"])}
                if k in _PADRES:
                    f["padre"] = _PADRES[k]
                if k in _ORDEN:
                    f["orden"] = _ORDEN[k]
                salida.append(f)
    return salida


async def panel_de_la_mesa(sesion, ids: set[int], seleccion: dict, universo: bool = False) -> dict:
    """El panel de la lista de recibidos: sobre los recibidos `ids` (los que dejan los demás filtros de la lista), las
    facetas, sus conteos (que no aplican la propia) y los ids que cumplen lo elegido. → {facetas, conteos, ids}."""
    from tiqsi import facetas as fc

    filas = [f for f in await _filas_recibidos(sesion) if f["_id"] in ids]
    facetas = facetas_de_la_mesa(filas, seleccion)
    return {"facetas": facetas, "conteos": fc.contar(filas, facetas, seleccion, universo),
            "ids": {int(f["_id"]) for f in fc.filtrar(filas, facetas, seleccion)}}


# --- las filas -----------------------------------------------------------------------------------------------------


def fila_de_caso(c, n_documentos: int, n_pendientes: int, n_analisis: int, documentos: list[str], oficios: list[str],
                 recibidos_cui: list[str], acciones_pendientes: list[str]) -> dict:
    """La fila de una ficha para el motor (puro sobre la fila): los campos comunes, `datos_<campo>` de TODOS los campos de
    la tipología (None los que la ficha no tiene) y sus documentos."""
    from punku.mef import separados_de_resumen

    d = casos_svc.como_dict(c, n_documentos, n_pendientes)
    # Los términos del MEF por separado; la ficha que aún no se actualizó, desde su resumen (2026-11-10).
    datos = {**separados_de_resumen(c.datos or {}), **(c.datos or {})} if c.tipo == "proyecto_inversion" else (c.datos or {})
    if c.tipo == "proyecto_inversion" and not datos.get("contratistas") and isinstance(datos.get("mef_detalle"), dict):
        # La ficha consultada antes de que se guardaran los contratistas: salen del detalle que ya tiene (etapa 3).
        from punku.mef_detalle import contratistas_de

        datos["contratistas"] = contratistas_de(datos["mef_detalle"])
    fila = {k: d.get(k) for k in ("id", "tipo", "tipo_etiqueta", "clave", "titulo", "entidad", "departamento", "provincia", "distrito", "estado",
                                  "semaforo", "situacion", "situacion_fuente", "resumen", "nota", "n_documentos", "n_pendientes", "creado_en", "actualizado_en")}
    fila.update({"n_analisis": n_analisis, "documentos": documentos, "oficios": oficios, "recibidos_cui": recibidos_cui,
                 "acciones_pendientes": acciones_pendientes})
    for campo in _campos_de_casos():
        clave = campo.clave[len("datos_"):]
        v = datos.get(clave)
        if clave in _LISTAS and isinstance(v, str):
            v = [x.strip() for x in v.split(";") if x.strip()]
        fila[campo.clave] = v if v not in (None, "", []) else None
    fila.update(columnas_oficio({**d, "datos": datos}) if c.tipo == "proyecto_inversion" else
                {"monto_oficio": None, "entidad_oficio": None, "proyecto_oficio": None})
    fila["_id"] = c.id
    fila["_procedencia"] = f"ficha de caso {c.id} (Mesa de Partes)" + (f"; MEF: {str(datos.get('consulta_mef'))[:10]}" if datos.get("consulta_mef") else "")
    fila["_enlace"] = RUTA_CASO.format(_id=c.id)
    return fila


def columnas_oficio(ficha: dict) -> dict:
    """El monto, la entidad y el proyecto de una ficha de CUI tal como los escribe el cuadro de un oficio con varios CUI
    (oficios_cui._valor_columna, puro): None lo que falta."""
    from punku.oficios_cui import _valor_columna

    monto = _valor_columna(ficha, "monto")[1]
    texto = {k: _valor_columna(ficha, c)[0] for k, c in (("entidad_oficio", "entidad"), ("proyecto_oficio", "proyecto"))}
    return {"monto_oficio": monto, **{k: (None if v == "—" else v) for k, v in texto.items()}}


async def _filas_casos(sesion) -> list[dict]:
    from punku import puertos
    from punku.modelos import Analisis, Caso, CasoAccion, CasoVinculo, Entrada, EntradaIdentificador

    casos = (await sesion.execute(select(Caso).order_by(Caso.id))).scalars().all()
    if not casos:
        return []
    ids = [c.id for c in casos]
    vinculos = (await sesion.execute(select(CasoVinculo.caso_id, CasoVinculo.ref, CasoVinculo.rol).where(CasoVinculo.caso_id.in_(ids)))).all()
    eids = sorted({int(r.split(":")[1]) for _, r, _ in vinculos if r.startswith("entrada:")})
    dids = sorted({int(r.split(":")[1]) for _, r, _ in vinculos if r.startswith("doc:")})
    ents = {e.id: e for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(eids)))).scalars()} if eids else {}
    breves = await puertos.breves(dids) if dids else {}
    pend = (await sesion.execute(select(CasoAccion.caso_id, CasoAccion.tipo, CasoAccion.descripcion).where(
        CasoAccion.caso_id.in_(ids), CasoAccion.estado == "pendiente"))).all()
    n_analisis: dict[int, int] = defaultdict(int)
    for (cid,) in (await sesion.execute(select(Analisis.caso_id).where(Analisis.caso_id.in_(ids), Analisis.estado == "aplicado"))).all():
        n_analisis[cid] += 1
    # Los recibidos que traen la clave del caso (aunque nadie los haya vinculado): por su identificador.
    claves = {(c.tipo, c.clave) for c in casos if c.clave}
    por_ident = casos_svc.tipos_por_identificador()
    idents_de: dict[str, set[int]] = defaultdict(set)
    if claves:
        tipos_ident = list(por_ident)
        for eid, tipo_i, valor in (await sesion.execute(select(EntradaIdentificador.entrada_id, EntradaIdentificador.tipo, EntradaIdentificador.valor)
                                                          .where(EntradaIdentificador.tipo.in_(tipos_ident)))).all():
            idents_de[f"{por_ident.get(tipo_i)}:{valor}"].add(eid)
    todos_eids = sorted({e for s in idents_de.values() for e in s} - set(ents))
    if todos_eids:
        ents.update({e.id: e for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(todos_eids)))).scalars()})
    docs_de: dict[int, list[str]] = defaultdict(list)
    oficios_de: dict[int, list[str]] = defaultdict(list)
    for cid, ref, rol in vinculos:
        tipo, _, num = ref.partition(":")
        if tipo == "entrada" and int(num) in ents:
            e = ents[int(num)]
            docs_de[cid].append(" · ".join(x for x in (f"REC-{e.registro_anio}-{e.registro_numero:05d}" if e.registro_numero else f"recibido {e.id}",
                                                       e.documento or "", (e.asunto or "")[:80]) if x))
        elif tipo == "doc":
            b = breves.get(int(num)) or {}
            oficios_de[cid].append(" · ".join(x for x in (str(b.get("numero") or f"documento {num}"), (b.get("asunto") or "")[:80]) if x))
        elif tipo == "sr":
            docs_de[cid].append(f"Semana de representación n.º {num}")
        elif tipo == "archivo":
            docs_de[cid].append(f"anexo {num}")
    pend_de: dict[int, list[str]] = defaultdict(list)
    for cid, tipo, descripcion in pend:
        pend_de[cid].append(f"{casos_svc.ETIQUETA_ACCION.get(tipo, tipo)}: {(descripcion or '')[:120]}")
    salida = []
    for c in casos:
        rec = []
        for eid in sorted(idents_de.get(f"{c.tipo}:{c.clave}", set())):
            e = ents.get(eid)
            if e is not None:
                rec.append(" · ".join(x for x in (f"REC-{e.registro_anio}-{e.registro_numero:05d}" if e.registro_numero else f"recibido {e.id}",
                                                  (e.remitente or "")[:60]) if x))
        salida.append(fila_de_caso(c, len(docs_de[c.id]) + len(oficios_de[c.id]), len(pend_de[c.id]), n_analisis.get(c.id, 0),
                                   docs_de[c.id], oficios_de[c.id], rec, pend_de[c.id]))
    return priorizar_filas(salida)


def priorizar_filas(filas: list[dict]) -> list[dict]:
    """La priorización de los CUI sobre las filas de casos (punku/priorizacion.py), con la región de la entidad y el año de Lima."""
    from punku import priorizacion
    from punku.config import config
    from punku.entradas import hoy_lima

    return priorizacion.priorizar(filas, priorizacion.region_del_despacho(filas, config.region_despacho), int(hoy_lima()[:4]))


async def agregar(clave: str, texto: str, confirmar: bool = False, extra: dict | None = None, usuario_id: int | None = None,
                  fuente: str = "persona") -> dict:
    """AGREGAR UN CUI A MANO a un consolidado de fichas de caso (2026-11-10; contrato en tiqsi/consolidados.py): busca su
    ficha y, si hace falta, la completa. Sin `confirmar` no escribe nada: dice qué hará («confirmar», con lo que hay que
    completar en `pedir`). Con `confirmar`: crea la ficha con los datos del MEF (y el departamento que dio la persona) o
    marca «de interés de la entidad» la de otra región; cada cambio, a su historial. → {estado, id, mensaje, pedir}."""
    import re

    from punku import api_casos, mef, priorizacion
    from punku import eventos as punku_eventos
    from punku import identificadores as idents
    from punku.config import config
    from punku.db import SesionPunku
    from punku.entradas import hoy_lima
    from punku.modelos import Caso, CasoHistorial
    from punku.texto import sin_gritos

    if clave != "casos":
        return {"estado": "error", "mensaje": "En esta fuente no se agrega a mano."}
    cui = idents.normalizar("cui", re.sub(r"\s", "", texto or ""))
    if not idents.valido("cui", cui):
        return {"estado": "error", "mensaje": priorizacion.mensaje_codigo_invalido(cui)}
    extra = extra or {}
    tipo = priorizacion.TIPO
    async with SesionPunku() as sesion:
        deps = [d for (d,) in (await sesion.execute(select(Caso.departamento).where(Caso.tipo == tipo))).all()]
        region = priorizacion.region_del_despacho([{"tipo": tipo, "departamento": d} for d in deps], config.region_despacho)
        c = (await sesion.execute(select(Caso).where(Caso.tipo == tipo, Caso.clave == cui))).scalar()
        interes = c is not None and priorizacion.es_de_interes((c.datos or {}).get("interes_despacho"))
        que = priorizacion.al_agregar(c is not None, c.departamento if c else "", interes, region)
        if c is not None and que == "listo":
            return {"estado": "listo", "id": str(c.id), "mensaje": f"CUI {cui} agregado: {c.titulo}."}
        if c is not None:      # de otra región, sin la marca
            lugar = c.departamento or "otra región"
            if not confirmar:
                return {"estado": "confirmar", "id": str(c.id),
                        "mensaje": f"El CUI {cui} ({c.titulo}) es de {lugar}. Al agregarlo se marca «de interés de la entidad» y va al bloque de otras regiones."}
            d = dict(c.datos or {})
            sesion.add(CasoHistorial(caso_id=c.id, campo="datos.interes_despacho", antes=str(d.get("interes_despacho") or ""), despues="Sí",
                                     fuente=fuente, usuario_id=usuario_id))
            d["interes_despacho"] = "Sí"
            c.datos = d
            punku_eventos.bitacora(sesion, usuario_id, "casos", f"Caso {c.id} (CUI {cui}) marcado de interés al agregarlo a un consolidado")
            await sesion.commit()
            return {"estado": "listo", "id": str(c.id), "mensaje": f"CUI {cui} agregado y marcado de interés de la entidad."}
        # Sin ficha: lo que dice el MEF (el nombre, la entidad); el lugar lo da la persona.
        try:
            r = await mef.consultar(cui, hoy_lima())
        except mef.ErrorMef as e:
            return {"estado": "error", "mensaje": str(e)}
        nombre = r.get("titulo") or f"Proyecto de inversión {cui}"
        # El lugar: lo que escribió la persona; si no, el que el MEF puso en el nombre; el departamento, al final, la región.
        leido = priorizacion.lugar_del_nombre(nombre)
        pedir = [{"clave": k, "etiqueta": e, "valor": str(extra.get(k) or leido[k] or (region if k == "departamento" else ""))}
                 for k, e in (("departamento", "Departamento"), ("provincia", "Provincia"), ("distrito", "Distrito"))]
        # Lo que trae la relación de la entidad (2026-11-10, la lista de un asesor): el monto y el Presupuesto para el que se
        # propone. Sin el año, la urgencia no suma «propuesto para el Presupuesto».
        pedir += [{"clave": "monto_despacho", "etiqueta": "Monto (relación de la entidad)", "valor": str(extra.get("monto_despacho") or "")},
                  {"clave": "presupuesto_propuesto", "etiqueta": "Propuesto para el Presupuesto (año)", "valor": str(extra.get("presupuesto_propuesto") or "")}]
        if not confirmar:
            return {"estado": "confirmar", "pedir": pedir,
                    "mensaje": f"El CUI {cui} aún no tiene ficha. Se crea con los datos del MEF: «{nombre}» ({r.get('entidad') or 'sin entidad'}). "
                               "Revise el lugar: lo que el MEF no dice se completa a mano."}
        lugar = {k: sin_gritos(str(extra.get(k) or "").strip(), "titulo")[:80] for k in ("departamento", "provincia", "distrito")}
        if not lugar["departamento"]:
            return {"estado": "confirmar", "pedir": pedir, "mensaje": "Falta el departamento del proyecto."}
        propios = priorizacion.datos_de_la_relacion(extra)
        c = Caso(tipo=tipo, clave=cui, titulo=nombre, entidad=r.get("entidad") or "", creado_por=usuario_id, datos={}, **lugar)
        sesion.add(c)
        await sesion.flush()
        sesion.add(CasoHistorial(caso_id=c.id, campo="creado", despues=c.titulo, fuente=fuente, usuario_id=usuario_id))
        await api_casos._aplicar_mef(sesion, c, r, usuario_id)
        for k, v in propios.items():
            sesion.add(CasoHistorial(caso_id=c.id, campo=f"datos.{k}", despues=v, fuente=fuente, usuario_id=usuario_id))
        c.datos = {**(c.datos or {}), **propios}
        de_fuera = priorizacion.al_agregar(True, lugar["departamento"], False, region) == "marcar_interes"
        if de_fuera:
            c.datos = {**(c.datos or {}), "interes_despacho": "Sí"}
            sesion.add(CasoHistorial(caso_id=c.id, campo="datos.interes_despacho", despues="Sí", fuente=fuente, usuario_id=usuario_id))
        punku_eventos.bitacora(sesion, usuario_id, "casos", f"Caso {c.id} (CUI {cui}) creado con los datos del MEF al agregarlo a un consolidado")
        await sesion.commit()
        return {"estado": "listo", "id": str(c.id), "creado": True,
                "mensaje": f"Ficha del CUI {cui} creada con los datos del MEF y agregada" + (", de interés de la entidad." if de_fuera else ".")}


async def _filas_recibidos(sesion) -> list[dict]:
    from punku import api_analitica as analitica
    from punku import puertos

    filas = analitica._legibles(await analitica._filas(sesion, analitica.Filtros.vacios()))
    responde = {f["id"]: None for f in filas}
    ids_doc = {}
    from punku.modelos import Entrada

    for eid, did in (await sesion.execute(select(Entrada.id, Entrada.responde_a_documento_id).where(Entrada.id.in_(list(responde)),
                                                                                                    Entrada.responde_a_documento_id.is_not(None)))).all():
        ids_doc[eid] = did
    breves = await puertos.breves(set(ids_doc.values())) if ids_doc else {}
    salida = []
    for f in filas:
        did = ids_doc.get(f["id"])
        fila = {**f, "responde_a": (breves.get(did) or {}).get("numero") if did else None,
                "_id": f["id"], "_procedencia": f"recibido {f['registro'] or f['id']} (Mesa de Partes)", "_enlace": RUTA_RECIBIDO.format(_id=f["id"])}
        for k in ("tipo_documental", "categoria", "via", "pedido", "campana", "provincia", "distrito", "departamento", "responsable", "std_numero",
                  "fecha_documento", "plazo", "remitente_cargo", "resumen"):
            if fila.get(k) in ("", None):
                fila[k] = None
        for k in ("tipo_documental_etiqueta", "categoria_etiqueta", "pedido_etiqueta"):
            if fila.get(k) == "":
                fila[k] = None
        salida.append(fila)
    return salida


async def _filas_acciones(sesion) -> list[dict]:
    from punku.modelos import Caso, CasoAccion

    filas = (await sesion.execute(select(CasoAccion, Caso).join(Caso, Caso.id == CasoAccion.caso_id).order_by(CasoAccion.id))).all()
    salida = []
    for a, c in filas:
        d = casos_svc.accion_dict(a)
        salida.append({**{k: (v if v not in ("", None) else None) for k, v in d.items()},
                       "caso_tipo": (tipologia.casos().get(c.tipo) or {}).get("etiqueta", c.tipo), "caso_clave": c.clave or None, "caso_titulo": c.titulo,
                       "entidad": c.entidad or None, "distrito": c.distrito or None, "provincia": c.provincia or None,
                       "_id": a.id, "_procedencia": f"acción {a.id} del caso {c.id} ({a.origen})", "_enlace": RUTA_CASO.format(_id=c.id)})
    return salida


async def _filas_analisis(sesion) -> list[dict]:
    from punku.modelos import Analisis, Caso, Entrada

    filas = (await sesion.execute(select(Analisis).where(Analisis.estado != "descartado").order_by(Analisis.id))).scalars().all()
    eids = {a.entrada_id for a in filas if a.entrada_id}
    cids = {a.caso_id for a in filas if a.caso_id}
    ents = {e.id: e for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(eids)))).scalars()} if eids else {}
    casos = {c.id: c for c in (await sesion.execute(select(Caso).where(Caso.id.in_(cids)))).scalars()} if cids else {}
    perfiles = tipologia.perfiles()
    salida = []
    for a in filas:
        e, c, r = ents.get(a.entrada_id), casos.get(a.caso_id), a.resultado or {}
        conclusiones = r.get("conclusiones")
        salida.append({
            "id": a.id, "creado_en": a.creado_en.isoformat() if a.creado_en else None, "perfil": a.perfil,
            "perfil_etiqueta": (perfiles.get(a.perfil) or {}).get("etiqueta", a.perfil), "entrada_id": a.entrada_id,
            "registro": (f"REC-{e.registro_anio}-{e.registro_numero:05d}" if e is not None and e.registro_numero else None),
            "asunto": (e.asunto or e.documento) if e is not None else None, "entidad": (e.remitente or None) if e is not None else None,
            "caso_id": a.caso_id, "caso_titulo": c.titulo if c is not None else None, "caso_clave": (c.clave or None) if c is not None else None,
            "estado": a.estado, "aplicado_en": a.aplicado_en.isoformat() if a.aplicado_en else None,
            "n_nuevo": len(r.get("nuevo") or []) if isinstance(r.get("nuevo"), (list, dict)) else None,
            "n_acciones": len(r.get("acciones") or []) if isinstance(r.get("acciones"), list) else None,
            "n_por_verificar": len(r.get("por_verificar") or []) if isinstance(r.get("por_verificar"), list) else None,
            "conclusiones": (conclusiones if isinstance(conclusiones, str) else "; ".join(str(x) for x in conclusiones)) if conclusiones else None,
            "usuario_id": a.usuario_id,
            "_id": a.id, "_procedencia": f"análisis {a.id} ({(perfiles.get(a.perfil) or {}).get('etiqueta', a.perfil)}), {a.estado}",
            "_enlace": RUTA_RECIBIDO.format(_id=a.entrada_id) if a.entrada_id else (RUTA_CASO.format(_id=a.caso_id) if a.caso_id else ""),
        })
    return salida


async def _filas_enviados(sesion) -> list[dict]:
    from punku import api_analitica as analitica
    from punku.modelos import Caso, CasoVinculo

    filas = await analitica.filas_seguimiento(sesion)
    ids = [f["id"] for f in filas]
    casos_de: dict[int, list] = defaultdict(list)
    if ids:
        refs = [f"doc:{i}" for i in ids]
        for ref, tipo, clave, titulo in (await sesion.execute(select(CasoVinculo.ref, Caso.tipo, Caso.clave, Caso.titulo)
                                                              .join(Caso, Caso.id == CasoVinculo.caso_id).where(CasoVinculo.ref.in_(refs)))).all():
            casos_de[int(ref[4:])].append((tipo, clave, titulo))
    salida = []
    for f in filas:
        vinc = casos_de.get(f["id"], [])
        salida.append({**f, "con_respuesta": f["n_respuestas"] > 0, "primera_respuesta": f["primera_respuesta"] or None,
                       "ultima_respuesta_tipo": f["ultima_respuesta_tipo"] or None, "vence": f["vence"] or None, "entidad": f["entidad"] or None,
                       "respuestas": [f"{r.get('documento') or ('recibido ' + str(r['entrada_id']))} ({r.get('fecha') or 'sin fecha'})" for r in f["respuestas"]],
                       "casos": [f"{(tipologia.casos().get(t) or {}).get('etiqueta', t)} {k}".strip() for t, k, _ in vinc],
                       "cui": sorted({k for t, k, _ in vinc if t == "proyecto_inversion" and k}), "caso_tipo": sorted({t for t, _, _ in vinc}),
                       "_id": f["id"], "_procedencia": f"documento propio {f['numero']} (Gestión documental) y sus respuestas (Mesa de Partes)",
                       "_enlace": f"/documentos/{f['id']}"})
    return salida


def filas_territorio(inversiones: list[dict], fichas: dict[str, int]) -> list[dict]:
    """Las filas de las inversiones del territorio (puro): sus datos, si tienen ficha en Qillqa (`fichas`: {CUI: id}) y su
    enlace, a la ficha si la tiene y, si no, a la consulta del MEF. La modalidad, una lista (cada una cuenta aparte)."""
    salida = []
    for d in inversiones:
        cui = str(d.get("cui") or "")
        ficha = fichas.get(cui)
        fila = {"_id": cui, "_procedencia": _ABIERTOS, **d, "en_qillqa": "Sí" if ficha else "No", "ficha": ficha,
                "_enlace": RUTA_CASO.format(_id=ficha) if ficha else d.get("consulta_mef", "")}
        if isinstance(fila.get("modalidad_ejecucion"), str):
            fila["modalidad_ejecucion"] = [m.strip() for m in fila["modalidad_ejecucion"].split(";") if m.strip()]
        salida.append(fila)
    return salida


async def _filas_territorio(sesion) -> list[dict]:
    from sqlalchemy import select

    from punku.mef_abiertos import departamento
    from punku.modelos import Caso, InversionTerritorio

    depto = await departamento(sesion)
    inversiones = [d for (d,) in (await sesion.execute(select(InversionTerritorio.datos).where(InversionTerritorio.departamento == depto))).all()]
    fichas = {str(k).strip(): i for i, k in (await sesion.execute(select(Caso.id, Caso.clave).where(Caso.tipo == "proyecto_inversion"))).all() if k}
    return filas_territorio(inversiones, fichas)


def fila_agenda_pedido(agenda: str, p: dict, nombres: dict[str, str]) -> dict:
    """La fila de un pedido de una agenda para el motor (puro sobre el pedido del contraste)."""
    cita = p.get("cita") or {}
    tipos = [nombres.get(t, t) for t in p.get("tipos") or []]
    vacio = lambda v: v if v not in ("", None, []) else None  # noqa: E731
    return {"agenda": agenda, "registro": p.get("registro"), "fecha": vacio(p.get("fecha")), "mes": vacio(str(p.get("fecha") or "")[:7]),
            "remitente": vacio(p.get("remitente")), "institucion": vacio(p.get("institucion")), "clase_remitente": p.get("clase_remitente"),
            "departamento": vacio(p.get("departamento")), "asunto": p.get("asunto"), "resumen": vacio(p.get("resumen")), "tipos": tipos or None,
            "tipo_principal": tipos[0] if tipos else None, "estado": {"incluido": "Incluido", "posible": "Posible", "excluido": "Excluido"}.get(p.get("estado"), p.get("estado")),
            "confianza": p.get("confianza"), "origen": "una persona" if p.get("origen") == "persona" else "la regla",
            "contraste": p.get("contraste_etiqueta"), "autoridad": vacio(cita.get("autoridad")),
            "postura": vacio({"compromete": "Se compromete o lo incluye", "condiciona": "Lo condiciona o lo evalúa", "descarta": "Lo descarta",
                              "menciona": "Solo lo menciona"}.get(cita.get("postura") or "", "")),
            "cita": vacio(cita.get("texto")), "n_directos": len(p.get("directos") or []), "n_tema": len(p.get("por_tema") or []),
            "estado_recibido": p.get("estado_recibido"),
            "_id": p.get("entrada_id"), "_procedencia": f"recibido {p.get('registro')} (Mesa de Partes), agenda {agenda}",
            "_enlace": RUTA_RECIBIDO.format(_id=p.get("entrada_id"))}


async def _filas_agenda_pedidos(sesion) -> list[dict]:
    """Los pedidos de TODAS las agendas: los incluidos con su contraste; los posibles y los excluidos, sin él."""
    from punku import agendas as ag
    from punku import api_agendas
    from punku.modelos import Agenda

    salida = []
    for a in (await sesion.execute(select(Agenda).order_by(Agenda.id))).scalars().all():
        nombres = ag.nombres_de_tipos(api_agendas._como_dict(a))
        c = await api_agendas.contraste_de(sesion, a)
        salida += [fila_agenda_pedido(a.nombre, p, nombres) for p in c["pedidos"]]
        salida += [fila_agenda_pedido(a.nombre, p, nombres) for p in await api_agendas._pedidos(sesion, a, ("posible", "excluido"))]
    return salida


async def _filas_agenda_pronunciamientos(sesion) -> list[dict]:
    from punku import agendas as ag
    from punku import api_agendas
    from punku.modelos import Agenda

    salida = []
    for a in (await sesion.execute(select(Agenda).order_by(Agenda.id))).scalars().all():
        for p in await api_agendas._pronunciamientos(sesion, a):
            salida.append({"agenda": a.nombre, "agenda_id": a.id, "autoridad": p["autoridad"] or None, "cargo": p["cargo"] or None,
                           "entidad": p["entidad"] or None, "tipo_autoridad": ag.TIPOS_AUTORIDAD.get(p["tipo_autoridad"]),
                           "fecha": p["fecha"] or None, "evento": p["evento"] or None, "minuto": p["minuto"] or None,
                           "tipos": p["tipos_nombres"] or None, "tipo_principal": (p["tipos_nombres"] or [None])[0],
                           "postura": p["postura_etiqueta"] or None, "monto": sum(p["montos"]) if p["montos"] else None, "texto": p["texto"],
                           "referencia": p["referencia"] or None, "origen": "una persona" if p["origen"] == "persona" else "la regla",
                           "_id": p["id"], "_procedencia": f"{p['referencia'] or p['carga'] or 'pronunciamiento ' + str(p['id'])}",
                           "_enlace": f"/recibidos?vista=agendas&agenda={a.id}&pestana=autoridades"})
    return salida


async def consolidado(clave: str, filtros: list[dict] | None = None) -> list[dict]:
    """Las filas de una fuente de la Mesa de Partes (todas: el motor filtra). Una clave desconocida devuelve vacío."""
    from punku.db import SesionPunku

    lectores = {"recibidos": _filas_recibidos, "casos": _filas_casos, "acciones_caso": _filas_acciones, "analisis": _filas_analisis,
                "enviados_seguimiento": _filas_enviados, "inversiones_territorio": _filas_territorio,
                "agenda_pedidos": _filas_agenda_pedidos, "agenda_pronunciamientos": _filas_agenda_pronunciamientos}
    lector = lectores.get(clave)
    if lector is None:
        return []
    async with SesionPunku() as sesion:
        return await lector(sesion)


async def cui_de_recibido(eid: int, usuario_id: int | None = None, automatico: bool = True) -> list[dict]:
    """LOS CUI QUE LLEGAN PASAN SOLOS AL CONSOLIDADO (2026-11-10, Edison: «de manera automática esos CUI de Mesa de Partes
    deben ir en los consolidados de los CUI»): por cada CUI que trae el recibido, lo mismo que «Agregar un CUI» confirmado
    (`agregar`): la ficha que falta se crea con los datos del MEF y el lugar que dice su nombre (o la región de la entidad);
    una de otra región se marca de interés, porque llegó al despacho. El historial lo dice: fuente «regla:<registro>».
    Después, el recibido queda vinculado a sus fichas. Nunca hace fallar nada. `automatico`: solo los CUI que la regla
    deja pasar (`priorizacion.cuis_para_consolidar`); False (lo eligió una persona): todos. → [{cui, estado, mensaje}]."""
    from sqlalchemy import select as _select

    from punku import api_casos, archivo, priorizacion
    from punku.db import SesionPunku
    from punku.modelos import Entrada, EntradaIdentificador

    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, eid)
        if e is None:
            return []
        todos = sorted({v for (v,) in (await sesion.execute(_select(EntradaIdentificador.valor).where(
            EntradaIdentificador.entrada_id == eid, EntradaIdentificador.tipo == "cui"))).all()})
        cuis = priorizacion.cuis_para_consolidar(todos, e.atencion or "", e.clase or "", e.pedido or "") if automatico else todos
        origen = archivo.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else f"recibido {eid}"
    salida = []
    for cui in cuis:
        try:
            r = await agregar("casos", cui, False, {}, usuario_id, fuente=f"regla:{origen}")
            if r.get("estado") == "confirmar":
                extra = {p["clave"]: p["valor"] for p in r.get("pedir") or []}
                r = await agregar("casos", cui, True, extra, usuario_id, fuente=f"regla:{origen}")
            salida.append({"cui": cui, "estado": r.get("estado"), "mensaje": r.get("mensaje", "")})
        except Exception as error:  # noqa: BLE001 — el MEF puede no responder: el recibido ya está registrado
            salida.append({"cui": cui, "estado": "error", "mensaje": str(error)[:200]})
    if any(x["estado"] == "listo" for x in salida):
        async with SesionPunku() as sesion:
            await api_casos.vincular_por_regla(sesion, eid)
            await sesion.commit()
    return salida
