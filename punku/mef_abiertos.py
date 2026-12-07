"""punku/mef_abiertos.py — LAS INVERSIONES DEL TERRITORIO en los datos abiertos del MEF (2026-11-11; etapa 3 del laboratorio de
inversiones que aprobó Edison: «los datos abiertos del MEF para tener los catálogos completos»).

El Portal de Datos Abiertos del MEF publica cada día `DETALLE_INVERSIONES.csv`: todas las inversiones activas del Banco de
Inversiones (unos 250 MB), con su ubicación (departamento, provincia, distrito, ubigeo y coordenadas), su estado y
situación, su clasificación funcional, sus unidades (OPMI, UF, UEI, ejecutora), sus montos (viable, actualizado, PIA, PIM,
certificado, comprometido y devengado del año, devengado acumulado, saldo) y sus formatos (8, 9, 12-B). Aquí se lee EN
FLUJO (nunca se guarda el archivo: el disco es poco) y se quedan solo las del departamento de la entidad, que van a la tabla
`inversiones_territorio`. Con ellas el Generador compara lo que sigue el despacho con TODO lo que hay en su región y
muestra las inversiones que aún no tienen ficha.

`lineas`, `filas_del_departamento` y `fila_de` son puras (tests/test_mef_abiertos.py); `descargar` es lo único que habla
con la red (síncrona: se llama en un hilo).
"""
from __future__ import annotations

import csv
import logging
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone

from punku.mef import FICHA, _NIVELES, con_tildes
from punku.priorizacion import plano
from punku.texto import sin_gritos

URL = "https://fs.datosabiertos.mef.gob.pe/datastorefiles/DETALLE_INVERSIONES.csv"
PORTAL = "https://datosabiertos.mef.gob.pe/dataset/detalle-de-inversiones"
ENCABEZADOS = {"User-Agent": "Qillqa (datos abiertos de inversiones)"}

log = logging.getLogger("qillqa.entradas")
# Cada cuánto se pregunta al MEF si hay un archivo nuevo (una consulta HEAD: no se descarga nada).
INTERVALO = 3600

# Lo que se está trayendo (una sola descarga a la vez): {en_curso, departamento, inicio, leidas, error}.
ESTADO: dict = {"en_curso": False, "departamento": "", "inicio": "", "leidas": 0, "error": ""}


# --- lo puro ------------------------------------------------------------------------------------------------------------


def lineas(trozos: Iterable[str]) -> Iterator[str]:
    """Las líneas de un texto que llega por trozos, CON su salto (puro): el lector de CSV las necesita así para unir un
    campo entre comillas que ocupa varias líneas (el nombre de algunas inversiones las tiene)."""
    resto = ""
    for trozo in trozos:
        resto += trozo
        partes = resto.splitlines(keepends=True)
        if partes and not partes[-1].endswith(("\n", "\r")):
            resto = partes.pop()
        else:
            resto = ""
        yield from partes
    if resto:
        yield resto


def filas_del_departamento(lineas_csv: Iterable[str], departamento: str, al_leer=None) -> Iterator[dict]:
    """Las filas crudas del CSV cuyo DEPARTAMENTO es el pedido (puro; sin tildes ni mayúsculas). `al_leer(n)` se llama
    cada 20 000 filas leídas (para mostrar el avance)."""
    objetivo = plano(departamento)
    lector = csv.DictReader(lineas_csv)
    for n, fila in enumerate(lector, start=1):
        if al_leer and n % 20000 == 0:
            al_leer(n)
        if plano(fila.get("DEPARTAMENTO")) == objetivo:
            yield fila
    if al_leer:
        al_leer(lector.line_num)


def _num(v) -> float | None:
    """El número de un campo del CSV; un 0 es un 0 (el PIM del año en cero es un dato), lo vacío es None."""
    t = "" if v is None else str(v).strip()
    try:
        return float(t) if t else None
    except ValueError:
        return None


def _soles(v) -> str:
    n = _num(v)
    return f"S/ {n:,.2f}" if n is not None else ""


def _fecha(v) -> str:
    """«2026-01-09 00:00:00» → «2026-01-09»."""
    t = str(v or "").strip()[:10]
    return t if len(t) == 10 and t[4] == "-" else ""


def _mes(v) -> str:
    """«202610» (el primer o el último devengado) → «2026-10»."""
    t = str(v or "").strip()
    return f"{t[:4]}-{t[4:6]}" if len(t) == 6 and t.isdigit() else ""


def _si_no(v) -> str:
    t = str(v or "").strip().upper()
    return "Sí" if t == "SI" else ("No" if t == "NO" else "")


def _texto(v, modo: str = "oracion") -> str:
    # El archivo trae «¿» donde el registro tenía un guion entre espacios («emp. PE ¿ 32A»): se repone el guion.
    return con_tildes(sin_gritos(str(v or "").strip().replace(" ¿ ", " - "), modo))


def fila_de(r: dict) -> dict:
    """Una fila del CSV en los campos de Qillqa (puro), con las MISMAS claves que la ficha del CUI donde las hay (el PIM del
    año es `pim_anio`, la UEI es `uei`…). Solo lo que viene lleno; un 0 que el MEF usa como «no hay» (las coordenadas, el
    PIA vacío) no se toma. El devengado acumulado es el de los años anteriores más el del año."""
    cui = str(r.get("CODIGO_UNICO") or "").strip()
    pim, dev = _num(r.get("PIM_ANIO_ACTUAL")), _num(r.get("DEV_ANIO_ACTUAL"))
    ant = _num(r.get("DEVEN_ACUMUL_ANIO_ANT"))
    lat, lon = _num(r.get("LATITUD")), _num(r.get("LONGITUD"))
    salida = {
        "cui": cui,
        "nombre": _texto(r.get("NOMBRE_INVERSION")),
        "nivel_gobierno": _NIVELES.get(str(r.get("NIVEL") or "").strip().upper(), ""),
        "sector": _texto(r.get("SECTOR"), "titulo"),
        "entidad": _texto(r.get("ENTIDAD"), "titulo"),
        "unidad_ejecutora": _texto(r.get("NOMBRE_UEP"), "titulo"),
        "opmi": _texto(r.get("NOMBRE_OPMI"), "titulo"),
        "uf": _texto(r.get("NOMBRE_UF"), "titulo"),
        "uei": _texto(r.get("NOMBRE_UEI"), "titulo"),
        "estado_inversion": _texto(r.get("ESTADO")),
        "situacion_inversion": _texto(r.get("SITUACION")),
        "marco": "Invierte.pe" if str(r.get("MARCO") or "").upper() == "INVIERTE" else ("SNIP" if str(r.get("MARCO") or "").upper() == "SNIP" else ""),
        "tipo_inversion": _texto(r.get("TIPO_INVERSION")),
        "modalidad_ejecucion": "; ".join(_texto(m) for m in str(r.get("DES_MODALIDAD") or "").split(",") if m.strip()),
        "funcion": _texto(r.get("FUNCION")),
        "programa": _texto(r.get("PROGRAMA")),
        "subprograma": _texto(r.get("SUBPROGRAMA")),
        "tipologia": _texto(r.get("DES_TIPOLOGIA")),
        "monto_viable": _soles(r.get("MONTO_VIABLE")),
        "costo_actualizado": _soles(r.get("COSTO_ACTUALIZADO")),
        "fecha_registro": _fecha(r.get("FECHA_REGISTRO")),
        "fecha_viabilidad": _fecha(r.get("FECHA_VIABILIDAD")),
        "programacion_multianual": _si_no(r.get("REGISTRADO_PMI")),
        "expediente_tecnico": _si_no(r.get("EXPEDIENTE_TECNICO")),
        "formato_08": _si_no(r.get("TIENE_F8")),
        "etapa_f8": _texto(r.get("ETAPA_F8")),
        "formato_12b": _si_no(r.get("TIENE_F12B")),
        "formato_09": _si_no(r.get("TIENE_F9")),
        "informe_cierre": _si_no(r.get("INFORME_CIERRE")),
        "emergencia": _si_no(r.get("IND_IOARR_EMERG")),
        "avance_fisico_pct": f"{_num(r.get('AVANCE_FISICO')):.2f}" if _num(r.get("AVANCE_FISICO")) is not None else "",
        "avance_ejecucion_pct": f"{_num(r.get('AVANCE_EJECUCION')):.2f}" if _num(r.get("AVANCE_EJECUCION")) is not None else "",
        "anio_fiscal": str(r.get("ANIO_PROCESO") or "").strip(),
        "pia_anio": _soles(r.get("PIA_ANIO_ACTUAL")),
        "pim_anio": _soles(pim),
        "certificado_anio": _soles(r.get("CERTIF_ANIO_ACTUAL")),
        "comprometido_anio": _soles(r.get("COMPROM_ANUAL_ANIO_ACTUAL")),
        "devengado_anio": _soles(dev),
        "devengado_acumulado": _soles((ant or 0) + (dev or 0)) if ant is not None or dev is not None else "",
        "saldo_por_ejecutar": _soles(r.get("SALDO_EJECUTAR")),
        # Calculados por Qillqa, del mismo año fiscal (su rótulo lo dice).
        "avance_financiero_pct": f"{(dev or 0) / pim * 100:.2f}" if pim else "",
        "pim_sin_devengado": ("Sí" if not dev else "No") if pim else "",
        "primer_devengado": _mes(r.get("PRIMER_DEVENGADO")),
        "ultimo_devengado": _mes(r.get("ULTIMO_DEVENGADO")),
        "fecha_inicio": _fecha(r.get("FEC_INI_EJECUCION")),
        "fecha_fin": _fecha(r.get("FEC_FIN_EJECUCION")),
        "departamento": _texto(r.get("DEPARTAMENTO"), "titulo"),
        "provincia": _texto(r.get("PROVINCIA"), "titulo"),
        "distrito": _texto(r.get("DISTRITO"), "titulo"),
        "ubigeo": str(r.get("UBIGEO") or "").strip(),
        "latitud": f"{lat}" if lat else "",
        "longitud": f"{lon}" if lon else "",
        "beneficiarios_num": str(int(_num(r.get("NUM_HABITANTES_BENEF")))) if (_num(r.get("NUM_HABITANTES_BENEF")) or 0) > 0 else "",
        "control_concurrente": _soles(r.get("CTRL_CONCURR")) if (_num(r.get("CTRL_CONCURR")) or 0) > 0 else "",
        "monto_laudo": _soles(r.get("MONTO_LAUDO")) if (_num(r.get("MONTO_LAUDO")) or 0) > 0 else "",
        "consulta_mef": FICHA.format(cui=cui) if cui.isdigit() else "",
    }
    return {k: v for k, v in salida.items() if v}


# --- la red -------------------------------------------------------------------------------------------------------------


def descargar(departamento: str, cliente=None) -> tuple[list[dict], str]:
    """Las inversiones del departamento (en los campos de `fila_de`) y la fecha del archivo (`Last-Modified`). Lee el CSV
    en flujo; nunca lo guarda. Lanza si la red falla o el archivo no trae ninguna del departamento (no se borra lo que
    había por un archivo vacío)."""
    import httpx

    from punku.mef import _contexto_tls

    def avance(n: int) -> None:
        ESTADO["leidas"] = n

    propio = cliente is None
    cliente = cliente or httpx.Client(timeout=httpx.Timeout(60.0, read=120.0), verify=_contexto_tls(), headers=ENCABEZADOS,
                                      follow_redirects=False)
    try:
        with cliente.stream("GET", URL) as r:
            r.raise_for_status()
            r.encoding = "utf-8"
            fecha = r.headers.get("last-modified", "")
            texto = r.iter_text()
            # El archivo empieza con la marca de orden de bytes (BOM): fuera, o la primera columna no se llamaría NIVEL.
            primero = next(texto, "").lstrip("﻿")
            filas = [fila_de(x) for x in filas_del_departamento(lineas(_unir([primero], texto)), departamento, avance)]
    finally:
        if propio:
            cliente.close()
    filas = [f for f in filas if f.get("cui")]
    if not filas:
        raise ValueError(f"El archivo de datos abiertos no trajo inversiones de {departamento}.")
    return filas, fecha_iso(fecha)


def _unir(primeros: list[str], resto: Iterator[str]) -> Iterator[str]:
    yield from primeros
    yield from resto


def hay_archivo_nuevo(remota: str, guardada: str) -> bool:
    """¿El MEF publicó un archivo distinto del que se trajo? (puro). Sin fecha remota (no respondió), no."""
    return bool(remota) and remota != (guardada or "")


def fecha_remota(cliente=None) -> str:
    """La fecha del archivo publicado (`Last-Modified` de una consulta HEAD), sin descargarlo. '' si no responde."""
    import httpx

    from punku.mef import _contexto_tls

    propio = cliente is None
    cliente = cliente or httpx.Client(timeout=30.0, verify=_contexto_tls(), headers=ENCABEZADOS, follow_redirects=False)
    try:
        r = cliente.head(URL)
        return fecha_iso(r.headers.get("last-modified", "")) if r.status_code == 200 else ""
    except Exception:  # noqa: BLE001 (sin red, lo sabrá la vuelta siguiente)
        return ""
    finally:
        if propio:
            cliente.close()


def fecha_iso(http: str) -> str:
    """«Tue, 10 Nov 2026 19:03:05 GMT» → «2026-11-10T19:03:05+00:00» (o '' si no se entiende)."""
    try:
        return datetime.strptime(http.strip(), "%a, %d %b %Y %H:%M:%S GMT").replace(tzinfo=timezone.utc).isoformat()
    except (ValueError, AttributeError):
        return ""


# --- la base ------------------------------------------------------------------------------------------------------------


async def departamento(sesion) -> str:
    """El departamento de la entidad: REGION_DESPACHO o DEPARTAMENTO_DESPACHO del .env; si no, el de la mayoría de las fichas
    de CUI (punku/priorizacion.py). Nada de la entidad se escribe aquí."""
    from sqlalchemy import select

    from punku.config import config
    from punku.modelos import Caso
    from punku.priorizacion import TIPO, region_del_despacho

    configurado = config.region_despacho or config.departamento_despacho
    if configurado.strip():
        return configurado.strip()
    filas = [{"tipo": t, "departamento": d} for t, d in (await sesion.execute(select(Caso.tipo, Caso.departamento).where(Caso.tipo == TIPO))).all()]
    return region_del_despacho(filas)


async def guardar(sesion, depto: str, filas: list[dict], fecha_archivo: str) -> int:
    """Reemplaza las inversiones del departamento por las de la descarga (en una transacción). Un CUI repetido en el archivo
    queda una vez (la última)."""
    from sqlalchemy import delete

    from punku.modelos import InversionTerritorio

    unicas = {f["cui"]: f for f in filas}
    await sesion.execute(delete(InversionTerritorio).where(InversionTerritorio.departamento == depto))
    ahora = datetime.now(timezone.utc)
    sesion.add_all(InversionTerritorio(cui=cui, departamento=depto, datos=f, fecha_archivo=fecha_archivo, actualizado_en=ahora)
                   for cui, f in unicas.items())
    await sesion.commit()
    return len(unicas)


async def resumen(sesion) -> dict:
    """Lo que hay y lo que se está haciendo: {departamento, total, fecha_archivo, actualizado_en, portal, en_curso, leidas,
    error}."""
    from sqlalchemy import func, select

    from punku.modelos import InversionTerritorio

    depto = await departamento(sesion)
    total, fecha, cuando = (await sesion.execute(select(func.count(), func.max(InversionTerritorio.fecha_archivo), func.max(InversionTerritorio.actualizado_en))
                                                 .where(InversionTerritorio.departamento == depto))).one()
    from punku.config import config

    return {"departamento": depto, "total": total or 0, "fecha_archivo": fecha or "", "actualizado_en": cuando.isoformat() if cuando else "",
            "portal": PORTAL, "automatico": config.datos_abiertos_diario, **{k: ESTADO[k] for k in ("en_curso", "leidas", "error")}}


async def actualizar() -> None:
    """Descarga y guarda (en segundo plano; una a la vez). El resultado queda en ESTADO: el error, si lo hubo, para la
    persona; lo que había no se toca si la descarga falla."""
    import asyncio

    from punku.db import SesionPunku

    if ESTADO["en_curso"]:
        return
    ESTADO.update(en_curso=True, leidas=0, error="", inicio=datetime.now(timezone.utc).isoformat())
    try:
        async with SesionPunku() as sesion:
            depto = await departamento(sesion)
        if not depto:
            raise ValueError("No se sabe el departamento de la entidad: póngalo en REGION_DESPACHO o registre fichas de CUI.")
        ESTADO["departamento"] = depto
        filas, fecha = await asyncio.to_thread(descargar, depto)
        async with SesionPunku() as sesion:
            await guardar(sesion, depto, filas, fecha)
    except Exception as e:  # noqa: BLE001 (red, archivo, base: se dice y se conserva lo que había)
        ESTADO["error"] = f"No se pudo traer los datos abiertos del MEF: {e}"
    finally:
        ESTADO["en_curso"] = False


async def bucle() -> None:
    """LA PUESTA AL DÍA SOLA (2026-11-11; la lanza el manifiesto): cada hora pregunta al MEF la fecha de su archivo y lo
    trae solo si es nuevo. Se apaga con DATOS_ABIERTOS_DIARIO=false; un fallo se anota y se reintenta en la vuelta
    siguiente (la API no se detiene)."""
    import asyncio

    from punku.config import config
    from punku.db import SesionPunku

    await asyncio.sleep(300)
    while True:
        try:
            if config.datos_abiertos_diario and not ESTADO["en_curso"]:
                async with SesionPunku() as sesion:
                    guardada = (await resumen(sesion))["fecha_archivo"]
                if hay_archivo_nuevo(await asyncio.to_thread(fecha_remota), guardada):
                    await actualizar()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("Inversiones del territorio (datos abiertos del MEF)")
        await asyncio.sleep(INTERVALO)
