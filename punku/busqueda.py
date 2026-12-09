"""Lo que se busca, en todas las formas en que la base puede tenerlo escrito (2026-12-09).

`punku/entradas.py` parte lo que se escribe en el buscador en TÉRMINOS (minúsculas, sin tildes, sin las palabras que no
deciden nada). Aquí cada término se abre en sus VARIANTES —su sigla o su nombre completo, sus equivalentes y su raíz—,
porque quien busca no recuerda cómo está escrito el documento:

    «MINEDU»                → minedu, ministerio de educacion
    «ministerio de educacion» → ministerio de educacion, minedu   (un solo grupo: las dos palabras juntas)
    «invitaciones»          → invitaciones, invitacion, invita, invitan, invit   (la raíz halla «invitamos», «invitado»)

Un GRUPO es lo que un término exige: basta UNA de sus variantes (o). Entre grupos se exigen todos (y), como siempre.
Edison, 2026-12-09: «el usuario busca solo con palabras clave, porque no se acuerda de muchos datos; solo busca con
siglas, asunto, número o nombre incompletos y no logra ubicar el documento».

Todo aquí es PURO salvo la lectura de `siglas.yml` (una vez por proceso). Lo prueba tests/test_busqueda.py.
"""
from __future__ import annotations

import re

from functools import lru_cache
from pathlib import Path

from punku.entradas import palabras_de_busqueda, termino_de_busqueda

ARCHIVO = Path(__file__).with_name("siglas.yml")

# Cuántas variantes lleva un grupo y cuán larga ha de quedar una raíz para valer. Cinco letras: «dialogos» → «dialogo»
# sirve; «andes» → «and» no, que aparecería dentro de media lista.
MAXIMO_VARIANTES = 5
MINIMO_RAIZ = 5

# Los finales que se le quitan a una palabra para hallarla escrita de otro modo, del más largo al más corto. La raíz no
# pretende ser lingüística: solo que «invitacion», «invitamos» e «invitado» se encuentren por «invit».
SUFIJOS = (
    "amientos", "amiento", "imientos", "imiento", "aciones", "acion", "atorias", "atoria", "adores", "ador",
    "ciones", "cion", "siones", "sion", "antes", "ante", "encias", "encia", "ancias", "ancia", "mente",
    "ando", "endo", "aron", "amos", "emos", "imos", "ados", "adas", "idos", "idas", "ado", "ada", "ido", "ida",
    "es", "s",
)


@lru_cache(maxsize=1)
def _crudo() -> dict:
    import yaml

    return yaml.safe_load(ARCHIVO.read_text(encoding="utf-8")) or {}


@lru_cache(maxsize=1)
def tabla() -> tuple[dict[str, str], tuple[tuple[str, ...], ...]]:
    """(siglas, equivalencias) de `siglas.yml`, ya normalizadas como las compara la base."""
    datos = _crudo()
    siglas = {termino_de_busqueda(s): termino_de_busqueda(n) for s, n in (datos.get("siglas") or {}).items()}
    siglas = {s: n for s, n in siglas.items() if s and n}
    grupos = tuple(tuple(dict.fromkeys(x for x in map(termino_de_busqueda, g or ()) if x))
                   for g in (datos.get("equivalencias") or ()))
    return siglas, tuple(g for g in grupos if len(g) > 1)


@lru_cache(maxsize=1)
def _etiquetas() -> dict[str, str]:
    """Cada forma normalizada → como se escribe en `siglas.yml`, con sus tildes y mayúsculas: para DECIRLE a quien
    busca con qué más se buscó («ministerio de educacion» se le muestra «Ministerio de Educación»)."""
    datos = _crudo()
    salida = {}
    for sigla, nombre in (datos.get("siglas") or {}).items():
        salida.setdefault(termino_de_busqueda(sigla), str(sigla))
        salida.setdefault(termino_de_busqueda(nombre), str(nombre))
    for grupo in datos.get("equivalencias") or ():
        for x in grupo or ():
            salida.setdefault(termino_de_busqueda(x), str(x))
    return {k: v for k, v in salida.items() if k}


def etiqueta(forma: str) -> str:
    """La forma como se le muestra a quien busca: con sus tildes si está en `siglas.yml`; tal cual si no."""
    return _etiquetas().get(forma, forma)


def es_raiz(forma: str, termino: str) -> bool:
    """Si `forma` es la RAÍZ de `termino` y no otra cosa (pura): un detalle del motor que no se le enseña a nadie
    («puell» por «puelles»), a diferencia de una sigla o un sinónimo, que sí vale la pena decir."""
    return bool(forma) and forma != termino and termino.startswith(forma)


@lru_cache(maxsize=1)
def _nombres() -> dict[tuple[str, ...], tuple[str, str]]:
    """Los términos del nombre de cada sigla → (el nombre entero, la sigla): ('ministerio', 'educacion') →
    ('ministerio de educacion', 'minedu'). La clave son los términos que deja `palabras_de_busqueda`, para reconocer lo
    que escribió la persona; el valor lleva el nombre ENTERO, con sus preposiciones, que es como lo dice el membrete."""
    salida: dict[tuple[str, ...], tuple[str, str]] = {}
    for sigla, nombre in tabla()[0].items():
        clave = tuple(palabras_de_busqueda(nombre, maximo=12))
        if len(clave) > 1:
            salida.setdefault(clave, (nombre, sigla))
    return salida


@lru_cache(maxsize=4096)
def raiz(palabra: str) -> str:
    """La palabra sin su final variable, si queda algo con que buscar (pura): «invitaciones» → «invit», «dialogos» →
    «dialogo», «andes» → «andes» (quitarle el plural dejaría «and», que está dentro de media lista)."""
    if " " in palabra or len(palabra) <= MINIMO_RAIZ or not palabra.isalpha():
        return palabra
    for sufijo in SUFIJOS:
        if palabra.endswith(sufijo) and len(palabra) - len(sufijo) >= MINIMO_RAIZ:
            return palabra[:-len(sufijo)]
    return palabra


def variantes(palabra: str) -> list[str]:
    """Las formas con que la base puede tener escrito un término, la suya primero (pura): su nombre completo si es una
    sigla, sus equivalentes de `siglas.yml` y su raíz. Hasta `MAXIMO_VARIANTES`."""
    siglas, equivalencias = tabla()
    salida = [palabra]
    if palabra in siglas:
        salida.append(siglas[palabra])
    for grupo in equivalencias:
        if palabra in grupo:
            salida.extend(x for x in grupo if x != palabra)
    r = raiz(palabra)
    if r != palabra and not any(v.startswith(r) and v != palabra for v in salida[1:]):
        salida.append(r)
    return list(dict.fromkeys(salida))[:MAXIMO_VARIANTES]


def grupos_de_busqueda(q: str, maximo: int = 10) -> list[list[str]]:
    """Lo que exige cada término de lo buscado, en orden y sin repetir (pura): una lista de formas equivalentes de las
    que basta UNA. Las palabras que son el nombre de una sigla se funden en un solo grupo con ella: «ministerio de
    educacion» → [['ministerio de educacion', 'minedu']], no dos exigencias sueltas."""
    terminos = palabras_de_busqueda(q, maximo)
    nombres = _nombres()
    largo = max((len(k) for k in nombres), default=0)
    grupos: list[list[str]] = []
    i = 0
    while i < len(terminos):
        fundido = None
        for n in range(min(largo, len(terminos) - i), 1, -1):
            hallado = nombres.get(tuple(terminos[i:i + n]))
            if hallado:
                fundido = (n, [hallado[0], hallado[1]])
                break
        if fundido:
            grupos.append(fundido[1])
            i += fundido[0]
        else:
            grupos.append(variantes(terminos[i]))
            i += 1
    return grupos[:maximo]


def patron(forma: str, entera: bool = False) -> str:
    r"""La forma como expresión regular de PostgreSQL que casa con el PRINCIPIO DE UNA PALABRA (pura; 2026-12-09).

    Antes se comparaba con LIKE «%mina%» y «mina» salía en «denominación», «lámina» y «terminal», y «agua» en
    «paraguas»: el ruido del que se quejó Edison. Con `\m` (principio de palabra) «mina» halla «minas» y «minería»
    pero no «denominación». Sigue siendo PREFIJO, para que un nombre a medias —«manri», «ayacu»— encuentre a Manrique
    y a Ayacucho; con `entera`, `\M` cierra también el final y la palabra ha de ser exactamente esa.

    Lo usan la bandeja de recibidos (`api_entradas`) y las fichas de caso (`api_casos`).
    """
    return "\\m" + re.sub(r"([^a-z0-9])", r"\\\1", forma) + ("\\M" if entera else "")
