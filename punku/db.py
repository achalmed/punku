"""La base de la Mesa de Partes: su motor, su sesión y la preparación de sus tablas (proyecto Punku P1a y P3; fase 10.2b,
2026-10-20). Con PUNKU_DATABASE_URL, su base propia (nace al arrancar si falta); sin ella, la documental.

Separar sus datos de la base documental es una orden del módulo (simula por omisión; tiqsi.sql.separar copia y verifica
cada tabla). Lee el origen de DATABASE_URL y el destino de PUNKU_DATABASE_URL:

    python -m punku.db separar             # qué copiaría (filas y huella por tabla)
    python -m punku.db separar --aplicar   # copia, verifica y trae su ajuste de `ajustes`

Su ajuste (la configuración de la mesa de partes virtual, «mesa_virtual») vivía en `ajustes` de la plataforma: en la
misma base se copia una vez a `punku_ajustes` al arrancar; a su base propia, al separar (allá se deja: nadie más lo lee).
Un seguro le impide arrancar sobre su base propia VACÍA si la documental aún tiene lo recibido: sembraría una Mesa de
Partes nueva y lo de antes quedaría a la vista de nadie (lo aprendido con el chat, Rimay R3).
"""
from __future__ import annotations

import logging
from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from punku.config import url_base

log = logging.getLogger("qillqa.punku.db")
motor = create_async_engine(url_base(), pool_pre_ping=True)
SesionPunku = async_sessionmaker(motor, expire_on_commit=False)

AJUSTES = ("mesa_virtual",)

# Migraciones ligeras e idempotentes (antes en main.py): lo que `create_all` no altera en tablas ya existentes y los
# índices de la lista. Sin claves foráneas hacia Qillqa (el documento al que responde, como número).
MIGRACIONES = (
    "CREATE INDEX IF NOT EXISTS entradas_plazo ON entradas (estado, plazo)",
    "CREATE INDEX IF NOT EXISTS entradas_responsable ON entradas (responsable_id)",
    "CREATE INDEX IF NOT EXISTS entradas_respuesta ON entradas (respuesta_documento_id)",
    # Pegar resultado (2026-10-11): de dónde salió cada campo de la ficha.
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS origen_campos jsonb NOT NULL DEFAULT '{}'::jsonb",
    # Clasificación (2026-10-18): categoría, «por revisar» y el oficio propio al que responde.
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS categoria varchar(30) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS requiere_revision boolean NOT NULL DEFAULT false",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS responde_a_documento_id integer",
    "CREATE INDEX IF NOT EXISTS entradas_responde_a ON entradas (responde_a_documento_id)",
    # Ampliaciones de plazo pedidas (2026-10-22).
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS ampliaciones jsonb NOT NULL DEFAULT '[]'::jsonb",
    # Pedidos de información (2026-10-27): el subtipo (vacío = no es pedido) y en qué se basó lo automático.
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS pedido varchar(30) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS pedido_senal varchar(300) NOT NULL DEFAULT ''",
    "CREATE INDEX IF NOT EXISTS entradas_pedido ON entradas (pedido) WHERE pedido <> ''",
    # La misma noche, corregido (Edison: «eran las respuestas a los pedidos de información que nosotros hacíamos»):
    # `pedido` pasa a ser el TIPO de respuesta; la «respuesta de entidad» de antes atiende y los pedidos que le hacían al
    # despacho dejan de serlo (idempotentes: tras la primera vez no encuentran nada).
    "UPDATE entradas SET pedido = 'atiende' WHERE pedido = 'respuesta_entidad'",
    "UPDATE entradas SET pedido = '', pedido_senal = '' WHERE pedido IN ('acceso_informacion', 'pedido_ciudadano')",
    # La respuesta a un documento propio, propuesta y por destinatario (2026-10-28).
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS responde_a_propuesto integer",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS responde_a_motivo varchar(300) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS responde_a_destinatario varchar(300) NOT NULL DEFAULT ''",
    "CREATE INDEX IF NOT EXISTS entradas_responde_a_propuesto ON entradas (responde_a_propuesto) WHERE responde_a_propuesto IS NOT NULL",
    # Un recibido con varios archivos (2026-10-31): la tabla nace con create_all; el recibido unido a otro, aquí.
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS unida_a integer",
    # El número de registro (2026-10-31, punku/archivo.py): uno por año, nunca repetido. La papelera nace con create_all.
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS registro_anio integer",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS registro_numero integer",
    "CREATE UNIQUE INDEX IF NOT EXISTS entradas_registro ON entradas (registro_anio, registro_numero) WHERE registro_numero IS NOT NULL",
    "DELETE FROM punku_ajustes WHERE clave = 'pedidos_ultima_pasada' AND valor::text ~ '(acceso_informacion|pedido_ciudadano|respuesta_entidad)'",
    # El proyecto de ley que trae un recibido (2026-11-03, prompt 25).
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS proyecto_ley jsonb NOT NULL DEFAULT '{}'::jsonb",
    # El laboratorio documental (2026-11-07): huella del contenido, formato y original, tipo documental, ubicación y lo
    # demás de la ficha; la ficha propia de cada anexo; los identificadores, los casos y los análisis nacen con create_all.
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS texto_huella varchar(64) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS formato varchar(10) NOT NULL DEFAULT 'pdf'",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS original text NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS tipo_documental varchar(60) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS departamento varchar(80) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS provincia varchar(80) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS distrito varchar(80) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS ficha_extra jsonb NOT NULL DEFAULT '{}'::jsonb",
    "CREATE INDEX IF NOT EXISTS entradas_texto_huella ON entradas (texto_huella) WHERE texto_huella <> ''",
    "ALTER TABLE entrada_archivos ADD COLUMN IF NOT EXISTS ficha jsonb NOT NULL DEFAULT '{}'::jsonb",
    "ALTER TABLE entrada_archivos ADD COLUMN IF NOT EXISTS origen_campos jsonb NOT NULL DEFAULT '{}'::jsonb",
    "ALTER TABLE entrada_archivos ADD COLUMN IF NOT EXISTS texto text NOT NULL DEFAULT ''",
    "ALTER TABLE entrada_archivos ADD COLUMN IF NOT EXISTS texto_huella varchar(64) NOT NULL DEFAULT ''",
    "ALTER TABLE entrada_archivos ADD COLUMN IF NOT EXISTS formato varchar(10) NOT NULL DEFAULT 'pdf'",
    "ALTER TABLE entrada_archivos ADD COLUMN IF NOT EXISTS original text NOT NULL DEFAULT ''",
    "CREATE INDEX IF NOT EXISTS entrada_identificadores_valor ON entrada_identificadores (tipo, valor)",
    "CREATE UNIQUE INDEX IF NOT EXISTS entrada_identificadores_unico ON entrada_identificadores (entrada_id, COALESCE(archivo_id, 0), tipo, valor)",
    "CREATE UNIQUE INDEX IF NOT EXISTS casos_clave_unica ON casos (tipo, clave) WHERE clave <> ''",
    # ¿Requiere atención? (2026-11-09, punku/atencion.py): nace en verdadero (lo de antes); `python -m punku.atencion`
    # recalcula lo ya registrado (simula por omisión).
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS requiere_atencion boolean NOT NULL DEFAULT true",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS requiere_atencion_razon varchar(300) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS requiere_atencion_fijada boolean",
    # A quién va dirigido y cuántos destinatarios (2026-11-14, docs/plataforma/propuesta-registro-recibidos.md de Qillqa).
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS dirigido varchar(20) NOT NULL DEFAULT ''",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS destinatarios_total integer",
    # Las etiquetas de lo recibido (2026-11-10, punku/etiquetas.py); el catálogo nace con `create_all` y se siembra una vez.
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS etiquetas jsonb NOT NULL DEFAULT '[]'::jsonb",
    "ALTER TABLE entradas ADD COLUMN IF NOT EXISTS etiquetas_apagadas jsonb NOT NULL DEFAULT '[]'::jsonb",
    # La norma que llegó como anexo y está en la biblioteca Calibre (2026-11-18, punku/normas.py): el libro al que se enlaza.
    "ALTER TABLE entrada_archivos ADD COLUMN IF NOT EXISTS calibre_id integer",
)


async def obtener_sesion_punku() -> AsyncGenerator[AsyncSession, None]:
    """Dependencia de FastAPI: una sesión de la base de la Mesa de Partes, siempre cerrada."""
    async with SesionPunku() as sesion:
        yield sesion


class SinSeparar(SystemExit):
    """Su base propia está vacía y la documental aún tiene lo recibido: arrancar así sembraría una Mesa de Partes nueva."""


async def _cuenta(conexion, tabla: str) -> int:
    if not (await conexion.execute(text(f"SELECT to_regclass('{tabla}')"))).scalar():
        return 0
    return (await conexion.execute(text(f"SELECT count(*) FROM {tabla}"))).scalar() or 0


async def _sin_separar() -> bool:
    """¿Su base es otra, está vacía y la documental aún tiene recibidos o trámites? Solo si DATABASE_URL está definida
    (sola, no)."""
    import os

    from punku.config import config

    if not config.punku_database_url or "DATABASE_URL" not in os.environ or config.punku_database_url == config.database_url:
        return False
    try:
        async with motor.connect() as c:
            if await _cuenta(c, "entradas") or await _cuenta(c, "mesa_tramites"):
                return False
        documental = create_async_engine(config.database_url)
        try:
            async with documental.connect() as c:
                return bool(await _cuenta(c, "entradas") or await _cuenta(c, "mesa_tramites"))
        finally:
            await documental.dispose()
    except Exception:  # noqa: BLE001 — sin la documental a la vista no hay nada que proteger
        return False


# Lo que la base da SI PUEDE: nada de esto es necesario para arrancar y cada una va en su propia transacción, porque
# fallar aquí (sin permiso para crear extensiones, por ejemplo) no puede tumbar el arranque.
#   - pg_trgm: comparar por parecido, el tercer intento de la búsqueda de recibidos cuando no halla nada
#     (2026-12-09, `punku/api_entradas.py::hay_parecido`: «Manrrique» halla a «Manrique»). Sin ella la búsqueda hace lo
#     de siempre y nadie se entera.
MIGRACIONES_OPCIONALES = (
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
)


async def preparar() -> None:
    """Su base (si falta), sus tablas, sus migraciones y, en la misma base que la plataforma, su ajuste (idempotente).
    Se NIEGA a arrancar sobre su base propia vacía si la documental aún tiene sus datos (separe primero)."""
    from tiqsi.sql import crear_base_si_falta

    from punku.modelos import BasePunku

    await crear_base_si_falta(motor.url)
    if await _sin_separar():
        raise SinSeparar("La base de la Mesa de Partes está vacía y la documental aún tiene lo recibido: sepárela "
                         "primero (python -m punku.db separar --aplicar).")
    async with motor.begin() as conexion:
        await conexion.run_sync(BasePunku.metadata.create_all)
        for sql in MIGRACIONES:
            await conexion.execute(text(sql))
        # El catálogo de etiquetas, con las preparadas, solo si está vacío (nunca pisa lo que el equipo cambió).
        from punku.etiquetas import POR_OMISION, TARDIAS

        if not (await conexion.execute(text("SELECT count(*) FROM etiquetas_recibidos"))).scalar():
            for i, (grupo, nombre, color) in enumerate(POR_OMISION):
                await conexion.execute(text("INSERT INTO etiquetas_recibidos (nombre, grupo, color, orden, activa) VALUES (:n, :g, :c, :o, true)"),
                                       {"n": nombre, "g": grupo, "c": color, "o": i})
        else:
            # Las que nacieron después del catálogo (el tipo de remitente, «Conservar»): solo las que falten, por su nombre.
            for grupo, nombre, color in [x for x in POR_OMISION if x[1] in TARDIAS]:
                await conexion.execute(text(
                    "INSERT INTO etiquetas_recibidos (nombre, grupo, color, orden, activa) SELECT :n, :g, :c, "
                    "COALESCE(MAX(orden), 0) + 1, true FROM etiquetas_recibidos ON CONFLICT (nombre) DO NOTHING"),
                    {"n": nombre, "g": grupo, "c": color})
        if (await conexion.execute(text("SELECT to_regclass('ajustes')"))).scalar():
            await conexion.execute(text(
                "INSERT INTO punku_ajustes (clave, valor) SELECT clave, valor FROM ajustes "
                "WHERE despacho_id = 1 AND clave = ANY(:claves) ON CONFLICT (clave) DO NOTHING"), {"claves": list(AJUSTES)})
    for sql in MIGRACIONES_OPCIONALES:
        try:
            async with motor.begin() as conexion:
                await conexion.execute(text(sql))
        except Exception:
            log.warning("La base no admitió «%s»; se sigue sin eso.", sql, exc_info=True)


async def separar(aplicar: bool = False) -> dict:
    """Sus tablas, de la base documental (DATABASE_URL) a la suya (PUNKU_DATABASE_URL), y su ajuste."""
    import json

    from tiqsi.sql import crear_base_si_falta, separar as separar_tablas

    from punku.modelos import BasePunku
    from punku.config import config

    if not config.punku_database_url:
        raise SystemExit("Falta PUNKU_DATABASE_URL (la base propia de la Mesa de Partes).")
    if aplicar:
        await crear_base_si_falta(motor.url)
    plan = await separar_tablas(config.database_url, config.punku_database_url, BasePunku.metadata, aplicar=aplicar)
    origen = create_async_engine(config.database_url)
    try:
        async with origen.connect() as o:
            ajustes = ((await o.execute(text("SELECT clave, valor FROM ajustes WHERE despacho_id = 1 AND clave = ANY(:c) ORDER BY clave"),
                                        {"c": list(AJUSTES)})).all()
                       if (await o.execute(text("SELECT to_regclass('ajustes')"))).scalar() else [])
        plan["(ajustes → punku_ajustes)"] = {"filas": len(ajustes), "huella": "-"}
        if not aplicar:
            return plan
        async with motor.begin() as d:
            for sql in MIGRACIONES:   # los índices que el modelo no declara
                await d.execute(text(sql))
            for clave, valor in ajustes:
                await d.execute(text("INSERT INTO punku_ajustes (clave, valor) VALUES (:c, CAST(:v AS jsonb)) ON CONFLICT (clave) DO NOTHING"),
                                {"c": clave, "v": json.dumps(valor)})
            copiados = (await d.execute(text("SELECT count(*) FROM punku_ajustes WHERE clave = ANY(:c)"), {"c": [a[0] for a in ajustes]})).scalar()
        if copiados != len(ajustes):
            raise SystemExit(f"Solo {copiados} de {len(ajustes)} ajustes llegaron.")
    finally:
        await origen.dispose()
    return plan


def _principal(argv: list[str]) -> int:
    import argparse
    import asyncio

    from tiqsi.sql import ErrorDeSeparacion

    p = argparse.ArgumentParser(prog="python -m punku.db", description="La base propia de la Mesa de Partes.")
    sub = p.add_subparsers(dest="orden", required=True)
    s = sub.add_parser("separar", help="sus tablas a su base (simula sin --aplicar)")
    s.add_argument("--aplicar", action="store_true")
    a = p.parse_args(argv)
    try:
        plan = asyncio.run(separar(a.aplicar))
    except ErrorDeSeparacion as e:
        print(f"[error] {e}")
        return 1
    for tabla, d in plan.items():
        print(f"  {tabla:<30} {d['filas']:>6} filas  {d['huella'][:12]}")
    print("Copiado y verificado." if a.aplicar else "Simulación: nada se copió (--aplicar para hacerlo).")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(_principal(sys.argv[1:]))
