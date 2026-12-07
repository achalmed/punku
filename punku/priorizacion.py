"""punku/priorizacion.py — qué CUI son más VIABLES y más URGENTES (2026-11-08; puro, sin base).

Edison, transmitiendo el pedido del asesor: «clasificar u ordenar los CUI más urgentes y viables de nuestra región», con
colores de semáforo (verde = viable) y, al final de las tablas, los CUI de otras regiones que son de nuestro interés.
Criterio aprobado por Edison el 2026-11-08 (`docs/decisiones.md` de Qillqa, «Priorización de los CUI»):

- **Viabilidad (el semáforo)**, de lo que la consulta del MEF dejó en la ficha:
  verde = activo y viable o aprobado en Invierte.pe, con expediente técnico (o su equivalente) y sin paralización;
  ámbar = viable pero sin expediente técnico, en formulación y evaluación, o sin consulta al MEF;
  rojo = desactivado, cerrado, no viable o paralizado.
  El semáforo que el equipo puso a mano en la ficha MANDA: el cálculo solo se anota al lado si difiere.
- **Urgencia** (puntos que ordenan dentro de cada color): propuesto para un Presupuesto vigente o el siguiente (+40); PIM
  del año en curso con menos de la mitad devengada, que puede revertir (+30); obra paralizada (+30); acciones pendientes
  de la entidad (+10 cada una, hasta +20). A igualdad, el de mayor monto primero.
- **El orden**: primero los CUI de nuestra región (verde, ámbar, rojo; cada color de más a menos urgente) y, en un bloque
  aparte, los de otras regiones marcados «de interés de la entidad» (campo `interes_despacho` de la ficha). Los de otras
  regiones sin esa marca no tienen prioridad (`prioridad` None) y el predefinido no los muestra.
- **La región** es la que da REGION_DESPACHO (el .env); si falta, la del departamento de la mayoría de las fichas de CUI
  (el despacho registra sobre todo los de su región). Nada de la entidad en el código.

Nada se inventa: sin el dato, la regla no suma ni resta, y el motivo lo dice («sin consulta al MEF»).
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

TIPO = "proyecto_inversion"
VERDE, AMBAR, ROJO = "Verde", "Ámbar", "Rojo"
_ORDEN_COLOR = {VERDE: 0, AMBAR: 1, ROJO: 2}
# El semáforo de la ficha (punku/casos.py SEMAFOROS) en la etiqueta de la tabla.
_DE_FICHA = {"verde": VERDE, "ambar": AMBAR, "rojo": ROJO}
BLOQUE_INTERES = "Otras regiones de interés"
BLOQUE_FUERA = "Otras regiones"
_SI = {"si", "sí", "s", "x", "true", "1", "de interes", "de interés"}


def plano(texto) -> str:
    """Minúsculas sin tildes, para comparar textos del MEF y de la ficha."""
    t = unicodedata.normalize("NFD", str(texto or "").strip().lower())
    return "".join(ch for ch in t if unicodedata.category(ch) != "Mn")


def monto(texto) -> float | None:
    """«S/ 31,335,705.20» o «S/ 88,624.00 (2025)» → 31335705.2; sin número, None (el formato del MEF: coma de miles)."""
    if isinstance(texto, (int, float)):
        return float(texto)
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(texto or "").replace(" ", ""))
    if not m:
        return None
    try:
        return float(m.group().replace(",", ""))
    except ValueError:
        return None


def anio_entre_parentesis(texto) -> int | None:
    """«S/ 88,624.00 (2025)» → 2025 (el año del PIM que trajo el MEF)."""
    m = re.search(r"\((\d{4})\)", str(texto or ""))
    return int(m.group(1)) if m else None


def porcentaje(texto) -> float | None:
    """«83.5 % del PIM 2026» → 83.5."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", str(texto or ""))
    return float(m.group(1).replace(",", ".")) if m else None


def es_de_interes(valor) -> bool:
    if isinstance(valor, bool):
        return valor
    return plano(valor) in _SI


def _paralizada(d: dict) -> bool:
    return "paraliz" in plano(d.get("situacion_invierte")) or "paraliz" in plano(d.get("problemas"))


def viabilidad_calculada(d: dict) -> tuple[str, str]:
    """(color, motivo) de los campos de la ficha de un CUI (`datos`), sin el semáforo que puso el equipo."""
    situacion = plano(d.get("situacion_invierte"))
    if not situacion:
        return AMBAR, "sin consulta al MEF"
    if _paralizada(d):
        return ROJO, "obra paralizada"
    if "desactivad" in situacion:
        return ROJO, "desactivado en Invierte.pe"
    if "cerrad" in situacion or "cierre" in plano(d.get("fase")):
        return ROJO, "cerrado en Invierte.pe"
    if "no viable" in situacion:
        return ROJO, "no viable en Invierte.pe"
    if "viable" not in situacion and "aprobad" not in situacion:
        return AMBAR, f"situación en Invierte.pe: {str(d.get('situacion_invierte')).strip()}"
    fase = plano(d.get("fase"))
    if fase.startswith("formulacion"):
        return AMBAR, "en formulación y evaluación"
    expediente = plano(d.get("estado_expediente"))
    if not expediente:
        return AMBAR, "sin dato del expediente técnico"
    if expediente.startswith("sin "):
        return AMBAR, "sin expediente técnico registrado"
    return VERDE, "viable, con expediente técnico" + (" y en ejecución" if fase.startswith("ejecucion") else "")


def viabilidad(semaforo_ficha: str, d: dict) -> tuple[str, str]:
    """El color que se muestra: el del equipo si lo puso (y el cálculo al lado si difiere); si no, el calculado."""
    color, motivo = viabilidad_calculada(d)
    puesto = _DE_FICHA.get(plano(semaforo_ficha))
    if puesto:
        return puesto, "puesto por el equipo" + ("" if puesto == color else f"; el cálculo da {color.lower()} ({motivo})")
    return color, motivo


def urgencia(d: dict, n_pendientes: int, anio: int) -> tuple[int, list[str]]:
    """(puntos, motivos) de urgencia de un CUI en el año `anio` (puro)."""
    puntos, motivos = 0, []
    propuesto = str(d.get("presupuesto_propuesto") or "")
    # El año propuesto es el primero del texto («2027 (desactivado temporal · viable según el MEF, 2026-11-07)»): lo que
    # sigue es la condición, con sus fechas.
    primero = re.search(r"\b(20\d\d)\b", propuesto)
    if primero and int(primero.group(1)) >= anio:
        puntos += 40
        motivos.append(f"propuesto para el Presupuesto {primero.group(1)}")
    pim, anio_pim = monto(d.get("pim")), anio_entre_parentesis(d.get("pim"))
    avance = porcentaje(d.get("avance_financiero"))
    if pim and anio_pim == anio:
        hecho = avance if avance is not None else 0.0
        if hecho < 50:
            puntos += 30
            motivos.append(f"PIM {anio} con {f'{hecho:.1f}'.replace('.', ',')} % devengado (puede revertir)")
    if _paralizada(d):
        puntos += 30
        motivos.append("obra paralizada")
    if n_pendientes:
        puntos += min(20, 10 * n_pendientes)
        motivos.append(f"{n_pendientes} {'acción pendiente' if n_pendientes == 1 else 'acciones pendientes'} de la entidad")
    return puntos, motivos


def region_del_despacho(filas: list[dict], configurada: str = "") -> str:
    """REGION_DESPACHO si está; si no, el departamento de la mayoría de las fichas de CUI ('' si no hay ninguna)."""
    if configurada.strip():
        return configurada.strip()
    cuenta = Counter(str(f.get("departamento") or "").strip() for f in filas if f.get("tipo") == TIPO and str(f.get("departamento") or "").strip())
    return cuenta.most_common(1)[0][0] if cuenta else ""


def priorizar(filas: list[dict], region: str, anio: int) -> list[dict]:
    """Añade a cada fila de caso (las del motor de consolidados: `datos_<campo>`, `semaforo`, `n_pendientes`,
    `departamento`) sus campos de priorización: `bloque`, `viabilidad`, `viabilidad_motivo`, `urgencia`,
    `urgencia_motivo`, `interes` y `prioridad` (1 = la primera de la tabla). Los que no son CUI quedan en None. Devuelve
    las mismas filas (las modifica)."""
    vacio = {"bloque": None, "viabilidad": None, "viabilidad_motivo": None, "urgencia": None, "urgencia_motivo": None,
             "interes": None, "prioridad": None}
    candidatos = []
    for f in filas:
        if f.get("tipo") != TIPO:
            f.update(vacio)
            continue
        d = {k[len("datos_"):]: v for k, v in f.items() if k.startswith("datos_")}
        color, motivo = viabilidad(f.get("semaforo") or "", d)
        puntos, motivos = urgencia(d, int(f.get("n_pendientes") or 0), anio)
        interes = es_de_interes(d.get("interes_despacho"))
        propia = bool(region) and plano(f.get("departamento")) == plano(region)
        bloque = region if propia else (BLOQUE_INTERES if interes else BLOQUE_FUERA)
        f.update({"bloque": bloque, "viabilidad": color, "viabilidad_motivo": motivo, "urgencia": puntos,
                  "urgencia_motivo": "; ".join(motivos) or None, "interes": interes, "prioridad": None})
        if bloque != BLOQUE_FUERA:
            monto_ref = monto(d.get("monto_despacho")) or monto(d.get("monto_inversion")) or 0.0
            candidatos.append((((0 if propia else 1), _ORDEN_COLOR[color], -puntos, -monto_ref, str(f.get("clave") or "")), f))
    for i, (_, f) in enumerate(sorted(candidatos, key=lambda x: x[0]), start=1):
        f["prioridad"] = i
    return filas


def al_agregar(existe: bool, departamento: str, interes: bool, region: str) -> str:
    """Qué pasa cuando una persona AGREGA un CUI a un consolidado escribiendo su código (2026-11-10; un asesor: «con solo
    poner el código del CUI se agrega a la tabla con todos sus datos»), puro:

    - «crear»: no hay ficha; se crea con los datos del MEF (y se pregunta de qué departamento es: el MEF no lo dice);
    - «listo»: la ficha es de la región de la entidad o ya está marcada de interés: entra con su prioridad, sin tocar nada;
    - «marcar_interes»: es de otra región sin la marca; al confirmarlo se marca «de interés de la entidad» y entra al
      bloque de otras regiones (la regla de siempre: lo de fuera se ve solo con esa marca).
    """
    if not existe:
        return "crear"
    if interes or (bool(region) and plano(departamento) == plano(region)):
        return "listo"
    return "marcar_interes"


DEPARTAMENTOS = ("Amazonas", "Áncash", "Apurímac", "Arequipa", "Ayacucho", "Cajamarca", "Callao", "Cusco", "Huancavelica", "Huánuco",
                 "Ica", "Junín", "La Libertad", "Lambayeque", "Lima", "Loreto", "Madre de Dios", "Moquegua", "Pasco", "Piura", "Puno",
                 "San Martín", "Tacna", "Tumbes", "Ucayali")
_CLAVE_LUGAR = r"(distrito|provincia|departamento|regi[oó]n)"


def lugar_del_nombre(nombre: str) -> dict:
    """El lugar que el MEF (o la relación de la entidad) suele escribir en el NOMBRE del proyecto (puro): «…del distrito de
    José Leonardo Ortiz, provincia Chiclayo, departamento Lambayeque», «…distrito de Malvas, provincia de Huarmey - Áncash»,
    «distrito de puquio de la provincia de Lucanas del departamento de Ayacucho», «distrito de San Juan
    Bautista-Huamanga-Ayacucho», «distrito de Alcamenca - Victor Fajardo - Ayacucho», «región Ayacucho». El departamento, solo
    si es uno de los del Perú (con su tilde). → {departamento, provincia, distrito}; lo que no esté, vacío. El MEF no da el
    lugar en otro campo (2026-11-10: COD_DPTO viene en 0)."""
    import re

    texto = " ".join(str(nombre or "").replace("“", " ").replace("”", " ").replace('"', " ").split())
    por_plano = {plano(d): d for d in DEPARTAMENTOS}
    salida = {"departamento": "", "provincia": "", "distrito": ""}
    hasta = re.compile(rf"\s*(?:[,.;:()]|\s[-–]\s|\s+(?:de\s+la\s+|del\s+|de\s+|en\s+(?:la|el)\s+)?{_CLAVE_LUGAR}\b|$)", re.I)
    fin_distrito = 0
    for m in re.finditer(rf"\b{_CLAVE_LUGAR}\b\s+(?:de\s+(?:la\s+|los\s+|las\s+)?|del\s+)?", texto, re.I):
        clave = "departamento" if m.group(1).lower().startswith("regi") else m.group(1).lower()
        resto = texto[m.end():]
        valor = resto[: hasta.search(resto).start()].strip(" -–")
        if not valor or salida[clave]:
            continue
        if clave == "distrito":
            fin_distrito = m.end() + len(valor)
            partes = [x.strip() for x in re.split(r"\s*[-–]\s*", valor) if x.strip()]
            if len(partes) == 3 and plano(partes[2]) in por_plano:      # «San Juan Bautista-Huamanga-Ayacucho»
                valor, salida["provincia"], salida["departamento"] = partes[0], sin_gritos_lugar(partes[1]), por_plano[plano(partes[2])]
            elif len(partes) == 2 and plano(partes[1]) in por_plano:
                valor, salida["departamento"] = partes[0], por_plano[plano(partes[1])]
        salida[clave] = sin_gritos_lugar(valor) if clave != "departamento" else por_plano.get(plano(valor), "")
    # Lo que va al final tras guiones: «… distrito de Alcamenca - Victor Fajardo - Ayacucho», «… provincia de Huarmey - ancash».
    cola = texto[fin_distrito:] if fin_distrito else texto
    m = re.search(r"[-–]\s*([^-–,.;]+?)\s*[-–]\s*([^-–,.;]+?)\s*\.?$", cola)
    if m and plano(m.group(2)) in por_plano and not salida["departamento"]:
        salida["departamento"] = por_plano[plano(m.group(2))]
        if not salida["provincia"] and not re.search(_CLAVE_LUGAR, m.group(1), re.I):
            salida["provincia"] = sin_gritos_lugar(m.group(1))
    if not salida["departamento"]:
        m = re.search(r"[-–]\s*([A-Za-zÁÉÍÓÚÜÑáéíóúüñ ]{3,20})\s*\.?$", texto)
        if m and plano(m.group(1)) in por_plano:
            salida["departamento"] = por_plano[plano(m.group(1))]
    return salida


def sin_gritos_lugar(t: str) -> str:
    """«SAN JUAN BAUTISTA», «san juan bautista» → «San Juan Bautista» (las partículas, en minúscula)."""
    menores = {"de", "del", "la", "las", "los", "y"}
    palabras = t.strip().lower().split()
    return " ".join(w if (i and w in menores) else w[:1].upper() + w[1:] for i, w in enumerate(palabras))


def mensaje_codigo_invalido(cifras: str) -> str:
    """Por qué un código no es un CUI, dicho para la persona (puro). Uno de cinco o seis cifras suele ser un código SNIP
    antiguo o un CUI al que le falta una cifra (2026-11-10: «326077» en la lista de un asesor)."""
    if not cifras:
        return "Escriba el CUI: siete cifras."
    if len(cifras) in (5, 6):
        return (f"«{cifras}» tiene {len(cifras)} cifras y un CUI tiene siete: puede ser un código SNIP antiguo o faltarle una cifra. "
                "Búsquelo en la consulta de inversiones del MEF y escriba su CUI.")
    return f"«{cifras}» tiene {len(cifras)} cifras; un CUI tiene siete."


def datos_de_la_relacion(extra: dict) -> dict:
    """Los datos de la ficha que vienen de la relación de la entidad al agregar un CUI (puro): el monto, escrito como en las
    demás fichas («S/ 11,326,318.46»), y el año del Presupuesto para el que se propone (las cuatro cifras). Lo que no se
    entiende no se guarda."""
    import re

    salida = {}
    n = monto(extra.get("monto_despacho"))
    if n:
        salida["monto_despacho"] = f"S/ {n:,.2f}"
    m = re.search(r"\b(20\d{2})\b", str(extra.get("presupuesto_propuesto") or ""))
    if m:
        salida["presupuesto_propuesto"] = m.group(1)
    return salida


def idents_valido_cui(valor: str) -> bool:
    """¿Tiene la forma de un CUI? (siete cifras)."""
    return len(str(valor or "")) == 7 and str(valor).isdigit()


MAX_CUI_AUTOMATICOS = 8


def cuis_para_consolidar(cuis, atencion: str = "", clase: str = "", pedido: str = "") -> list[str]:
    """Qué CUI de un recibido pasan SOLOS al consolidado (2026-11-10, puro). Al revisar lo ya recibido salió que no todo
    documento con un CUI lo pide: una citación al Pleno, un informe de liquidación que nombra de paso dieciséis proyectos.
    Pasan los de un pedido (interceder, responder, emitir opinión, agendar) o de una respuesta a un pedido de la entidad,
    hasta `MAX_CUI_AUTOMATICOS`; lo «para conocimiento», una citación o un documento con muchos CUI (un informe, una
    lista) no. Si es un pedido con muchos CUI, su etiqueta «N CUI por consolidar» avisa y la persona los agrega a mano en
    Consolidados; si no pide nada sobre sus CUI, no lleva etiqueta de CUI (`pide_sus_cui`)."""
    unicos = list(dict.fromkeys(str(c) for c in cuis or [] if idents_valido_cui(c)))
    if not unicos or len(unicos) > MAX_CUI_AUTOMATICOS:
        return []
    if not pide_sus_cui(atencion, clase, pedido):
        return []
    return unicos


def pide_sus_cui(atencion: str = "", clase: str = "", pedido: str = "") -> bool:
    """¿El recibido pide algo al despacho sobre los CUI que nombra? (2026-11-10, puro). Sí un pedido (interceder, responder,
    emitir opinión, agendar) o la respuesta a un pedido de la entidad; no lo «para conocimiento» ni una citación, que
    nombran proyectos de paso: REC-2026-00078, la citación al Pleno, llevaba «CUI por consolidar» por el CUI 2192844 de
    una moción de su agenda adjunta. Lo usan el paso solo al consolidado y las etiquetas automáticas (punku/etiquetas.py)."""
    return bool(pedido) or not (atencion == "conocimiento" or clase == "citacion")
