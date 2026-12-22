"""El manifiesto de la Mesa de Partes (proyecto Punku; fase 10.2b de docs/plataforma/propuesta-repositorios.md, 2026-10-20).

Aislándose por rebanadas, como Minka y Rimay. P1a (hecha): su configuración (servicios/punku_config.py), su sesión y
su Base sin claves foráneas hacia Qillqa (servicios/punku_db.py, punku/modelos.py) y su ajuste (`punku_ajustes`);
las cuentas, por «identidad.v1»; el directorio (las fichas del remitente, el cruce del membrete, «Llevar al
directorio»), por «directorio.v1»; los feriados, el registro de módulos, el pegado y las etiquetas, por sus
capacidades (servicios/punku_puertos.py). Aún toma de Qillqa el documento propio (responder, vincular), las
relaciones, el nombre y el número de los archivos, la campana y los eventos del sistema (P1b, P1c), y aún ofrece
«recibidos.v1» desde la plataforma (P2).

P1b (hecha): el documento propio por «documentos.v1» (su número y asunto, el que cita una referencia, el que se entrega
al remitente, el borrador de respuesta), el grafo de relaciones por «relaciones.v1» (después de su commit) y la campana
y los eventos de las reglas por su bandeja (`punku_bandeja`, servicios/punku_eventos.py). Cuando Qillqa concilia un
documento propio con los recibidos, la relación la registra ella en su transacción (servicios/conciliacion_recibidos.py).

P1c (hecha): la bitácora por su bandeja; sus nombres de archivo y el conteo de páginas, de Tiqsi.

P2 (hecha): Qillqa la usa solo por «recibidos.v1» (servicios/punku_contrato.py, que ahora vive aquí) y por el bus: al
guardar o firmar un oficio, Qillqa anota «recibidos.conciliar» en su bandeja de salida y Punku concilia después de su
commit, en su transacción, y pone al día el grafo por «relaciones.v1». Lo que lee un documento (normalizar, la fecha,
el remitente…) Qillqa lo tiene en su copia (servicios/lectura.py; la prueba de fronteras comprueba que lean igual).
"""
from __future__ import annotations

from tiqsi import Manifiesto
from tiqsi.bandeja_sql import BandejaSQL

from punku import api_analisis as analisis
from punku import api_analitica as analitica
from punku import api_agendas as agendas
from punku import api_casos as casos
from punku import api_entradas as entradas
from punku import api_escaneos as escaneos
from punku import api_etiquetas as etiquetas
from punku import api_hilo as hilo
from punku import api_mesa_publica as mesa_publica
from punku import api_mesa_virtual as mesa_virtual
from punku import api_presupuesto as presupuesto
from punku import unidas as punku_unidas
from punku.modelos import BANDEJA
from punku import contrato as punku_contrato
from punku import db as punku_db
from punku.db import SesionPunku

VERSION = "0.1.0"


async def _preparar_base(_anfitrion) -> None:
    """Su base (si falta), sus tablas, sus migraciones y su ajuste (P1a)."""
    await punku_db.preparar()


async def _datos_abiertos(_anfitrion) -> None:
    """Las inversiones del territorio al día con el archivo de datos abiertos del MEF (2026-11-11; punku/mef_abiertos.py)."""
    from punku import mef_abiertos

    await mef_abiertos.bucle()


async def _caducidad(_anfitrion) -> None:
    """Lo que dejó de servir, a la papelera, una vez al día (2026-12-03; punku/caducidad.py). Se apaga con
    CADUCIDAD_AUTOMATICA=false; de paso descarta lo viejo de la papelera, que antes solo se descartaba al abrirla."""
    from punku import caducidad

    await caducidad.bucle()


async def _avisos_programados(_anfitrion) -> None:
    """Los avisos que se programaron al volver a enviarlos (2026-11-15; punku/aviso.py)."""
    from punku import aviso

    await aviso.bucle_programados()


MANIFIESTO = Manifiesto(
    id="recibidos", nombre="Mesa de Partes", version=VERSION, contrato="^0.1",
    # Casos, análisis y analítica (2026-11-07) ANTES que los recibidos: sus rutas fijas no deben caer en `/{eid}`.
    # El presupuesto (2026-11-12), con sus rutas fijas `/presupuesto/…`, también antes.
    # El caso completo y compartir (2026-11-14), antes que los recibidos por `/hilo/documento/…`; su enlace público, aparte.
    # Las agendas de pedidos (2026-11-18, `/agendas/…`), también antes.
    routers=[presupuesto.router, agendas.router, casos.router, analisis.router, analitica.router, etiquetas.router, hilo.router,
             # Los escaneos del teléfono (2026-12-21, `/escaneos/…`), también antes.
             escaneos.router, entradas.router,
             mesa_publica.router, mesa_virtual.router, hilo.router_publico],
    # Los prefijos con que se apaga (los del registro de módulos encendibles, servicios/modulos.py).
    prefijos=("/api/entradas", "/api/mesa-virtual"), publico=True,
    necesita=("identidad.v1",),
    aprovecha=("directorio.v1", "pegado.v1", "redaccion.v1", "calendario.v1", "etiquetas.v1", "modulos.v1", "agenda.v1",
               "documentos.v1", "relaciones.v1",
               # Las normas que cita un recibido (el análisis y los casos; auditoría de integraciones, 2026-11-12).
               "normas.v1",
               # Si un recibido por agendar ya tiene su actividad: entonces no vence (2026-11-23, `entradas.avisar_vencidas`).
               "vinculos.v1",
               # Cuántas tareas suyas siguen abiertas, para el indicativo de la ficha (2026-12-07, `plazos.lo_vinculado`).
               "tareas.v1",
               # La norma que llega como anexo, enlazada a la de la biblioteca Calibre si ya está (2026-11-18).
               "biblioteca.v1",
               # Si el aviso de un recibido sigue en el grupo de Telegram, lo tuvo y se quitó, o nunca salió: la marca
               # de la bandeja (2026-12-07, `puertos.copias_telegram`); sin el chat, no se pinta.
               "conversaciones.v1"),
    al_arrancar=[_preparar_base],
    # Lo que corre solo: la puesta al día de las inversiones del territorio (se apaga con DATOS_ABIERTOS_DIARIO=false),
    # los avisos programados y la caducidad de lo recibido (se apaga con CADUCIDAD_AUTOMATICA=false).
    tareas=[_datos_abiertos, _avisos_programados, _caducidad],
    # Lo que cuenta a las reglas («entrada.*») y avisa a la campana («aviso.nuevo»), tras su commit (P1b).
    bandeja=BandejaSQL(SesionPunku, BANDEJA),
    # Lo que los demás leen y piden de lo recibido (servicios/punku_contrato.py; P2).
    ofrece={"recibidos.v1": punku_contrato.RECIBIDOS_V1},
    # La referencia «recibidos:entrada:<id>» (2026-11-12): quien resuelva un recibido por Tiqsi lo nombra.
    resolutores={"entrada": punku_contrato.resolver_entrada},
    # Qillqa guardó o cambió de estado un documento propio: sus recibidos al día (P2).
    eventos={"recibidos.conciliar": [punku_contrato.al_conciliar],
             # El Directorio unió fichas repetidas (2026-11-12): el remitente, los recibidos y los casos pasan a la que quedó.
             "directorio.unidas": [punku_unidas.al_unidas]},
)
