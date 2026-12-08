"""La papelera de la Mesa de Partes (2026-10-31, Edison: «poder eliminar un registro para volver a subirlo, con
confirmación y una papelera recuperable»), como la de Gestión documental (`qillqasqa/servicios/papelera.py`).

Eliminar un recibido lo guarda entero en `papelera_entradas` (sus columnas, sus anexos y sus versiones) y aparta sus
archivos en `recibidos/.papelera/<fecha>_<id>/`, con las mismas rutas de antes; nada se borra. Durante `DIAS` días se
restaura con su id, su huella y su número (o el siguiente, si ese ya se dio). Pasados los días se descarta solo.

Descartar BORRA todo menos el nombre (2026-12-07): se va la carpeta, los anexos, las versiones y las columnas, y queda
una fila mínima con el número del documento y el asunto. No es para poder restaurarlo —no se puede, y la papelera deja
de listarlo— sino porque lo que CITA a un recibido le sobrevive: un evento de la Agenda ligado a uno descartado dibujaba
su identificador interno, «entrada:268», que no le dice nada a nadie. Mientras el nombre viva aquí, su dueño puede
seguir respondiendo quién era, y nadie tiene que copiarlo antes de tiempo ni mantener copias sincronizadas.

La numeración (2026-11-03, Edison: «debe haber una opción de eliminar el registro»): se elimina cualquier recibido, no
solo el último de su año. Si era el último, el siguiente que se suba vuelve a tomar su número (no queda hueco); si era
intermedio, su número queda reservado en la papelera, no se da a otro y vuelve con él al restaurarlo. Lo que llegó por la
mesa virtual no se elimina: su expediente es la constancia del remitente. Tampoco lo que ya tiene respuesta vinculada.
"""
from __future__ import annotations

import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import DateTime, Date, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from punku import archivo as arch
from punku.modelos import Entrada, EntradaArchivo, EntradaVersion, PapeleraEntrada

DIAS = 30


def por_que_no(e, ultimo_del_anio: int | None) -> str:
    """El motivo por el que un recibido NO se puede eliminar, o '' si se puede (pura)."""
    if e.via == "mesa_virtual":
        return "Llegó por la mesa virtual: su expediente es la constancia del remitente. Archívelo."
    if e.respuesta_documento_id:
        return "Ya tiene una respuesta vinculada: quite el vínculo antes de eliminarlo."
    return ""   # `ultimo_del_anio` ya no limita (2026-11-03): uno intermedio deja su número reservado en la papelera


def a_json(fila) -> dict:
    """Las columnas de una fila, con las fechas como texto (pura)."""
    salida = {}
    for c in fila.__table__.columns:
        v = getattr(fila, c.key)
        salida[c.key] = v.isoformat() if isinstance(v, (datetime, date)) else v
    return salida


def de_json(clase, datos: dict) -> dict:
    """Lo inverso de `a_json` para construir la fila otra vez (pura)."""
    salida = {}
    for c in clase.__table__.columns:
        if c.key not in datos:
            continue
        v = datos[c.key]
        if v is not None and isinstance(c.type, DateTime):
            v = datetime.fromisoformat(v)
        elif v is not None and isinstance(c.type, Date):
            v = date.fromisoformat(v)
        salida[c.key] = v
    return salida


def raiz_papelera() -> str:
    from punku.config import CARPETA_RECIBIDOS

    return f"{CARPETA_RECIBIDOS}/{arch.PAPELERA}"


async def ultimo_registro(sesion: AsyncSession, anio: int | None) -> int | None:
    if not anio:
        return None
    return (await sesion.execute(select(func.max(Entrada.registro_numero)).where(Entrada.registro_anio == anio))).scalar()


def _apartar(rutas: list[str], destino: str) -> dict[str, str]:
    """Mueve cada archivo a `destino/<su ruta de antes>` → {antes: en la papelera}."""
    base = arch.raiz()
    hecho = {}
    for rel in rutas:
        ruta = arch.absoluta(rel)
        if ruta is None:
            continue
        nueva = base / destino / rel
        nueva.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(ruta), str(nueva))
        hecho[rel] = str(nueva.relative_to(base))
    return hecho


async def eliminar(sesion: AsyncSession, e: Entrada, usuario_id: int | None) -> PapeleraEntrada:
    """Guarda el recibido en la papelera, aparta sus archivos y borra su fila (sin commit)."""
    import asyncio

    exp = await arch.expediente_de(sesion, e)
    anexos = (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id))).scalars().all()
    versiones = (await sesion.execute(select(EntradaVersion).where(EntradaVersion.entrada_id == e.id))).scalars().all()
    piezas = await arch.piezas_de(sesion, e)
    ahora = datetime.now(timezone.utc)
    destino = f"{raiz_papelera()}/{ahora:%Y%m%d-%H%M%S}_{e.id}"
    archivos = await asyncio.to_thread(_apartar, [p.archivo for p in piezas], destino)
    # Lo que quede en su carpeta (lo retirado, una copia suelta) también se aparta: la carpeta no queda huérfana.
    # La carpeta donde ESTÁ (la de su principal: un recibido aún sin mudar al mes sigue en la de antes) o la de la convención.
    actual = Path(e.archivo or "").parent
    carpeta = (arch.raiz() / actual if exp and actual.name == exp else arch.raiz() / arch.carpeta_de(exp, *arch.fechas_de(e))) if exp else None
    if carpeta is not None and carpeta.is_dir():
        if any(carpeta.rglob("*")):
            await asyncio.to_thread(shutil.move, str(carpeta), str(arch.raiz() / destino / "resto"))
        else:
            carpeta.rmdir()
    fila = PapeleraEntrada(
        entrada_id=e.id, etiqueta=exp or f"n.º {e.id}", asunto=e.asunto or e.documento or e.nombre_original or "",
        remitente=e.remitente or "", eliminado_por=usuario_id, carpeta=destino if archivos else "",
        datos={"entrada": a_json(e), "anexos": [a_json(a) for a in anexos], "versiones": [a_json(v) for v in versiones],
               "archivos": archivos},
    )
    sesion.add(fila)
    await sesion.delete(e)
    return fila


class NoSeRestaura(Exception):
    """Lo que impide restaurar (el motivo va tal cual a la persona)."""


async def restaurar(sesion: AsyncSession, f: PapeleraEntrada) -> Entrada:
    """Vuelve a crear el recibido con su id, sus anexos y sus versiones, y devuelve sus archivos a su sitio (sin commit).
    Si su número ya se dio a otro, toma el siguiente; si su archivo se volvió a subir, no se restaura."""
    import asyncio

    if solo_el_nombre(f):
        raise NoSeRestaura("Ese recibido ya se descartó: de él solo queda su nombre, para que lo que lo cita siga "
                           "diciendo qué era.")
    d = de_json(Entrada, f.datos["entrada"])
    if await sesion.get(Entrada, d["id"]) is not None:
        raise NoSeRestaura("Ese recibido ya está en la Mesa de Partes.")
    otro = (await sesion.execute(select(Entrada.id, Entrada.registro_anio, Entrada.registro_numero)
                                 .where(Entrada.sha256 == d["sha256"]))).first()
    if otro is not None:
        etiqueta = arch.texto_registro(otro[1], otro[2]) if otro[2] else f"n.º {otro[0]}"
        raise NoSeRestaura(f"Ese archivo ya se volvió a subir ({etiqueta}): descarte esta copia.")
    if d.get("registro_numero"):
        ocupado = (await sesion.execute(select(Entrada.id).where(Entrada.registro_anio == d["registro_anio"],
                                                                 Entrada.registro_numero == d["registro_numero"]))).first()
        if ocupado is not None:
            d["registro_numero"] = await arch.siguiente_registro(sesion, d["registro_anio"])
    archivos = dict((f.datos or {}).get("archivos") or {})
    base = arch.raiz()

    def devolver() -> None:
        for antes, aparte in archivos.items():
            ruta = arch.absoluta(aparte)
            if ruta is None:
                continue
            final = base / antes
            final.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(ruta), str(final.parent / arch.unico_en(final.parent, final.name)))

    # Primero las filas (si algo choca, los archivos siguen en la papelera), después los archivos.
    e = Entrada(**d)
    sesion.add(e)
    await sesion.flush()
    for a in f.datos.get("anexos") or []:
        sesion.add(EntradaArchivo(**de_json(EntradaArchivo, a)))
    for v in f.datos.get("versiones") or []:
        sesion.add(EntradaVersion(**de_json(EntradaVersion, v)))
    await sesion.flush()
    await asyncio.to_thread(devolver)
    # Con otro número, o si algo cambió de sitio, la convención lo pone en orden.
    await arch.ordenar(sesion, e)
    if f.carpeta:
        apartada = base / f.carpeta
        resto = apartada / "resto"
        exp = await arch.expediente_de(sesion, e)
        if resto.is_dir() and exp:
            # Lo que quedaba en su carpeta (lo retirado, una copia suelta) vuelve a ella; lo que choca, con «-2».
            carpeta = base / arch.carpeta_de(exp, *arch.fechas_de(e))
            carpeta.mkdir(parents=True, exist_ok=True)
            for x in resto.iterdir():
                shutil.move(str(x), str(carpeta / arch.unico_en(carpeta, x.name)))
        if not resto.exists() or not any(resto.iterdir()):
            shutil.rmtree(apartada, ignore_errors=True)
    await sesion.delete(f)
    return e


def solo_el_nombre(f: PapeleraEntrada) -> bool:
    """¿Ya se descartó y solo queda su nombre? Entonces no se lista, no se restaura y no se vuelve a descartar. Pura."""
    return bool((f.datos or {}).get("descartada"))


async def descartar(sesion: AsyncSession, f: PapeleraEntrada) -> None:
    """Lo descarta para siempre: su carpeta apartada y TODO lo suyo, menos su nombre (sin commit).

    Lo que queda es el número del documento y el asunto, nada más: lo justo para que quien lo cite siga pudiendo leer
    qué era. No se puede restaurar desde aquí —los archivos y las columnas ya no están— y la papelera deja de
    listarlo."""
    if f.carpeta and f.carpeta.startswith(raiz_papelera() + "/"):
        shutil.rmtree(arch.raiz() / f.carpeta, ignore_errors=True)
    if solo_el_nombre(f):
        return
    e = (f.datos or {}).get("entrada") or {}
    f.carpeta = ""
    f.remitente = ""
    f.datos = {"descartada": True, "entrada": {"documento": e.get("documento") or "",
                                               "nombre_original": e.get("nombre_original") or ""}}


async def vaciar_viejos(sesion: AsyncSession) -> int:
    """Descarta lo que lleva más de DIAS días (sin commit)."""
    corte = datetime.now(timezone.utc) - timedelta(days=DIAS)
    viejos = [f for f in (await sesion.execute(
        select(PapeleraEntrada).where(PapeleraEntrada.eliminado_en < corte))).scalars().all() if not solo_el_nombre(f)]
    for f in viejos:
        await descartar(sesion, f)
    return len(viejos)


def ficha(f: PapeleraEntrada, nombres: dict[int, str]) -> dict:
    vence = f.eliminado_en + timedelta(days=DIAS)
    e = (f.datos or {}).get("entrada") or {}
    return {"id": f.id, "entrada_id": f.entrada_id, "etiqueta": f.etiqueta, "asunto": f.asunto, "remitente": f.remitente,
            "documento": e.get("documento") or "", "fecha_recepcion": e.get("fecha_recepcion") or "",
            "archivos": len((f.datos or {}).get("archivos") or {}),
            "eliminado_en": f.eliminado_en.isoformat(), "eliminado_por": nombres.get(f.eliminado_por, "") if f.eliminado_por else "",
            "vence": vence.date().isoformat()}
