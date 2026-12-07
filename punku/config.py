"""La configuración PROPIA de la Mesa de Partes (proyecto Punku P1a; fase 10.2b de docs/plataforma/propuesta-repositorios.md,
2026-10-20). Lee las mismas variables que Qillqa (DATABASE_URL, ZONA_HORARIA, MDD_DOCUMENTOS/MDD_RUTA, PERIODO, SIGLAS,
VITE_NOMBRE_DESPACHO, JWT_SECRET) más las suyas: PUNKU_DATABASE_URL (vacía: la base documental, como hasta hoy) y
PUNKU_DIR (sola: su carpeta). No depende de `app.config`: viaja con el módulo.
"""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings

# La carpeta de lo recibido dentro del archivo documental (la del tipo `recibido` del registro de tipos de Qillqa;
# tests/test_fronteras.py comprueba que siga siendo la misma).
CARPETA_RECIBIDOS = "recibidos"


class ConfigPunku(BaseSettings):
    database_url: str = "postgresql+asyncpg://qillqa:qillqa@db:5432/qillqa"
    punku_database_url: str = ""
    zona_horaria: str = "America/Lima"
    mdd_ruta: str = "/framework"
    mdd_documentos: str = ""
    periodo: str = "2026-2027"
    siglas: str = "DESPACHO-CD/CRP"
    vite_nombre_despacho: str = ""
    # La firma de los enlaces de la mesa virtual y, sola (punku/sola.py), de las sesiones.
    jwt_secret: str = "cambiar-en-produccion"
    punku_dir: str = ""
    # El departamento de la entidad (2026-11-09): lo que llega de entidades de ahí va al tema «Recibidos · Región …» del chat.
    departamento_despacho: str = ""
    # La región de la entidad para priorizar los CUI (2026-11-08; punku/priorizacion.py): vacía, la del departamento de la
    # mayoría de las fichas de CUI.
    region_despacho: str = ""
    # Los CUI de lo que llega pasan solos al consolidado (2026-11-10; punku/consolidados.py `cui_de_recibido`). Se apaga con
    # CUI_AL_CONSOLIDADO=false en el .env.
    cui_al_consolidado: bool = True
    # Las etiquetas preparadas que la regla sabe poner (Inversión pública, Para la Semana) se ponen solas al registrar
    # (2026-11-10; punku/etiquetas.py `poner_por_regla`). Se apaga con ETIQUETAS_AL_REGISTRAR=false en el .env.
    etiquetas_al_registrar: bool = True
    # Las inversiones del territorio se ponen al día solas cuando el MEF publica un archivo nuevo de datos abiertos
    # (2026-11-11; punku/mef_abiertos.py `bucle`). Se apaga con DATOS_ABIERTOS_DIARIO=false en el .env.
    datos_abiertos_diario: bool = True
    # Los pedidos de articulado para la Ley de Presupuesto (2026-11-12; punku/presupuesto.py): el año fiscal de la ley que se
    # pide (vacío: el siguiente al de hoy) y si los artículos de lo que llega pasan solos al consolidado (una ficha por
    # artículo). Se apaga con PRESUPUESTO_AL_CONSOLIDADO=false en el .env.
    presupuesto_anio: str = ""
    presupuesto_al_consolidado: bool = True
    # El archivo de Descargas, a la papelera tras registrar (2026-11-14; punku/descargas.py): la carpeta (DESCARGAS_DIR de
    # core/env.sh; vacía, apagado) y el interruptor de toda la instalación (DESCARGAS_A_PAPELERA=false en el .env).
    descargas_dir: str = ""
    descargas_a_papelera: bool = True
    # LA CADUCIDAD de lo recibido (2026-12-03; punku/caducidad.py): los días que se guarda cada cosa que deja de servir
    # —una invitación a un acto que ya pasó, la agenda de una sesión, una distribución masiva que nadie tomó— contados
    # desde el día del acto, de la sesión o de la recepción. Pasados, va a la PAPELERA (otros 30 días, recuperable).
    # La pasada diaria se apaga con CADUCIDAD_AUTOMATICA=false en el .env: entonces solo mira, avisa y espera el botón.
    # Los días que eligió Edison el 2026-12-03, viendo la simulación sobre los 332 recibidos de la Mesa de Partes.
    caducidad_evento_dias: int = 7
    caducidad_agenda_dias: int = 3
    caducidad_masivo_dias: int = 14
    caducidad_automatica: bool = True


config = ConfigPunku()


def url_base() -> str:
    """La URL de su base: PUNKU_DATABASE_URL o, mientras no se separe, la documental."""
    return config.punku_database_url or config.database_url


def raiz() -> Path:
    """La raíz de sus archivos: PUNKU_DIR (sola) o la raíz documental de Qillqa (la misma regla que app.config)."""
    if config.punku_dir:
        return Path(config.punku_dir)
    return Path(config.mdd_documentos) if config.mdd_documentos else Path(config.mdd_ruta) / "documentos"
