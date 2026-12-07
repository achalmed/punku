"""La TIPOLOGÍA documental (2026-11-07): lee `tipologia.yml` y propone el tipo de un documento por sus señales.

Lo extensible vive en el YAML; aquí solo se lee, se valida y se consulta. PURO salvo la lectura del archivo (una vez por
proceso). Lo prueba tests/test_tipologia.py.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ARCHIVO = Path(__file__).with_name("tipologia.yml")
# Los tipos que dicen solo la FORMA del documento (lo que ya es su clase, punku/entradas.py::CLASES): se proponen si ningún
# contenido tiene señal y NO se ofrecen como materia en la ficha (2026-11-08, Edison: «“respuesta a un pedido de
# información” no es un tipo documental como oficio o memorando; es otro dato del documento»).
FORMAS = frozenset({"oficio", "memorando", "carta", "anexo", "fotografia", "hoja_calculo", "presentacion", "otro"})


# La MATERIA es el TEMA del documento, y solo eso (2026-11-08, Edison: «definir bien qué es cada formulario para no duplicar:
# veo “informe técnico” en el tipo documental y también en la materia»). Tres campos, tres preguntas, sin cruces:
#   - tipo documental (`clase`): QUÉ DOCUMENTO es (oficio, memorando, informe técnico, expediente técnico, proyecto de ley…);
#   - relación con el despacho (`categoria`): si es nuevo, si RESPONDE a un oficio nuestro, si sigue un trámite o completa otro;
#     y, si responde a un pedido de información, cómo lo atiende (`pedido`);
#   - materia (`tipo_documental`): DE QUÉ TRATA (inversión pública, presupuesto, servicio público, legislativo, control…).
# Las claves de la tipología que dicen la forma o la relación no se ofrecen como materia; siguen valiendo para los datos
# viejos y para elegir el perfil del análisis y el tipo de caso (`perfil_de`, `caso_de` miran también la clase y el pedido).
MATERIAS = {
    "proyecto_inversion": "Inversión pública (proyecto con CUI)",
    "obra_publica": "Obra pública (ejecución, paralización, liquidación)",
    "ejecucion_presupuestal": "Ejecución presupuestal",
    "presupuestal": "Presupuesto (pedidos, créditos, transferencias)",
    "servicio_publico": "Servicios públicos y sectores (educación, salud, agua, vías)",
    "informe_actividades": "Gestión institucional",
    "opinion_legislativa": "Opinión sobre una ley o un proyecto",
    "solicitud_legislativa": "Pedido de modificar, archivar o continuar una ley",
    "fiscalizacion": "Fiscalización",
    "denuncia": "Denuncia de irregularidades",
    "informe_control": "Control, supervisión o auditoría",
    "documento_judicial": "Proceso judicial o procesal",
    "contrato": "Contratación pública",
    "emergencia": "Emergencia o riesgo de desastre",
    "intervencion": "Pedido de intervención de la entidad",
    "compromiso": "Compromisos y acuerdos",
    "representacion": "Semana de representación",
    # Los asuntos que el despacho sigue los próximos años (2026-11-14; cada uno alimenta su tipo de caso).
    "demanda_laboral": "Demanda laboral, gremial o previsional",
    "conflicto_social": "Conflicto social o socioambiental",
    "demarcacion_territorial": "Demarcación territorial",
    "derechos_humanos": "Derechos humanos, víctimas y reparaciones",
    "control_politico": "Control político",
    "pedido_iniciativa": "Pedido de presentar una ley o una moción",
    "implementacion_normativa": "Implementación o reglamentación de una ley",
    "financiamiento": "Financiamiento sin proyecto registrado",
    "otro": "Otra materia",
}


def materias() -> dict:
    """{clave: etiqueta} de las materias que se ofrecen en la ficha (las que existen en la tipología)."""
    return {k: v for k, v in MATERIAS.items() if k in tipos()}


def _plano(t: str) -> str:
    t = unicodedata.normalize("NFKD", (t or "").replace("º", "°").replace("°", " ")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


@lru_cache(maxsize=1)
def cargar() -> dict:
    import yaml

    datos = yaml.safe_load(ARCHIVO.read_text(encoding="utf-8")) or {}
    for clave in ("tipos", "perfiles", "casos"):
        datos.setdefault(clave, {})
    return datos


def tipos() -> dict:
    return cargar()["tipos"]


def perfiles() -> dict:
    return cargar()["perfiles"]


def casos() -> dict:
    return cargar()["casos"]


def etiqueta_tipo(tipo: str) -> str:
    return (tipos().get(tipo) or {}).get("etiqueta") or (tipo or "").replace("_", " ").capitalize()


def resolver_materia(texto: str) -> str:
    """La clave de la materia que una persona escribió (2026-11-10, el bot: «/materia 12 presupuesto»): su clave
    («presupuestal», también «proyecto inversion»), su etiqueta entera o un trozo que solo una materia tenga, sin
    distinguir mayúsculas ni tildes. Solo entre las que ofrece la ficha (`materias()`); si no hay ninguna o hay varias,
    un `ValueError` que dice cuáles (pura salvo la lectura de la tipología)."""
    ofrecidas = materias()
    opciones = "; ".join(f"{k} ({v})" for k, v in ofrecidas.items())
    buscado = _plano(texto)
    if not buscado:
        raise ValueError(f"Diga la materia. Opciones: {opciones}.")
    for clave, etiqueta in ofrecidas.items():
        if buscado in (_plano(clave), _plano(etiqueta)):
            return clave
    halladas = [k for k, v in ofrecidas.items() if buscado in f"{_plano(k)} {_plano(v)}"]
    if len(halladas) == 1:
        return halladas[0]
    if halladas:
        raise ValueError(f"«{texto}» puede ser más de una materia: {'; '.join(f'{k} ({ofrecidas[k]})' for k in halladas)}. "
                         "Dígala con su clave.")
    raise ValueError(f"La materia «{texto}» no existe. Opciones: {opciones}.")


def perfil_de(tipo_documental: str, categoria: str = "", pedido: str = "", clase: str = "") -> str:
    """El perfil de análisis de un recibido: una respuesta a un pedido de información se analiza como tal (2026-11-08: la
    materia ya no dice «respuesta a pedido»); si no, el de su materia, el de su clase (la forma) o el de su categoría."""
    if pedido:
        return "respuesta_pedido"
    t = tipos().get(tipo_documental or "")
    if t and t.get("perfil"):
        return t["perfil"]
    t = tipos().get(clase or "")
    if t and t.get("perfil") and t.get("perfil") != "general":
        return t["perfil"]
    por_categoria = {"proyecto_ley": "legislativo", "invitacion": "invitacion", "respuesta": "respuesta_pedido"}
    if categoria in por_categoria:
        return por_categoria[categoria]
    t = tipos().get(clase or "")
    return (t or {}).get("perfil") or "general"


def caso_de(tipo_documental: str, categoria: str = "", clase: str = "", pedido: str = "") -> str:
    """El tipo de caso que alimenta un recibido ('' si ninguno): el de su materia; si no, una respuesta a un pedido alimenta
    el pedido de información, y la clase (un proyecto de ley, un expediente técnico) el suyo."""
    t = tipos().get(tipo_documental or "") or {}
    if t.get("caso"):
        return t["caso"]
    if pedido:
        return "pedido_informacion"
    t = tipos().get(clase or "") or {}
    if t.get("caso"):
        return t["caso"]
    return "proyecto_ley" if categoria == "proyecto_ley" else ""


def proponer(texto: str, asunto: str = "", clase: str = "", documento: str = "") -> tuple[str, str]:
    """(tipo documental, señal) por las señales del documento (su tipo y número: «Informe Técnico N.° 12» pesa el triple),
    del asunto (el doble) y de las primeras líneas. ('', '') si nada casa: la persona o el prompt lo eligen."""
    cabeza = _plano(f"{asunto}\n{(texto or '')[:4000]}")
    asunto_p = _plano(asunto)
    documento_p = _plano(documento)
    # La FORMA (oficio, memorando, carta) ya es la clase del recibido; el tipo documental dice el CONTENIDO (2026-11-07):
    # un tipo de contenido con alguna señal gana a una forma con más.
    mejor, puntos_mejor, senal_mejor = "", (False, 0, 0), ""
    for clave, t in tipos().items():
        puntos, largo, senal = 0, 0, ""
        for s in t.get("senales") or []:
            s = _plano(s)
            if not s:
                continue
            patron = re.compile(rf"\b{re.escape(s)}\b")
            if documento_p and patron.match(documento_p):
                puntos, largo = puntos + 3, largo + len(s)
                senal = senal or s
            elif patron.search(asunto_p):
                puntos, largo = puntos + 2, largo + len(s)
                senal = senal or s
            elif patron.search(cabeza):
                puntos, largo = puntos + 1, largo + len(s)
                senal = senal or s
        # A igual puntaje gana la señal más específica (la más larga): «modificar el artículo» antes que «proyecto de ley».
        clave_orden = (clave not in FORMAS, puntos, largo)
        if puntos and clave_orden > puntos_mejor:
            mejor, puntos_mejor, senal_mejor = clave, clave_orden, senal
    if not mejor and clase in tipos():
        return clase, f"la clase «{clase}»"
    return mejor, (f"«{senal_mejor}»" if senal_mejor else "")


def lista_para_prompt() -> str:
    """La tipología, en texto, para el final del prompt de recepción: así un tipo nuevo llega al prompt sin editarlo."""
    filas = [f"- `{k}`: {v.get('etiqueta', k)}" + (f" (códigos: {', '.join(v['identificadores'])})" if v.get("identificadores") else "")
             for k, v in tipos().items()]
    # Los tipos de caso (2026-11-14, esquema 13): el registro propone uno en `tipo_caso` (la web arma lo mismo en
    # `tipologiaParaPrompt`).
    de_caso = [f"- `{k}`: {v.get('etiqueta', k)}" + (f" (su clave: {v['clave']})" if v.get("clave") else "")
               for k, v in casos().items() if k != "general"]
    return "\n".join(filas) + "\n\nTipos de caso (valores de `tipo_caso`):\n" + "\n".join(de_caso)


def validar() -> list[str]:
    """Los errores de la tipología (perfiles o casos que no existen, claves vacías)."""
    errores = []
    for k, t in tipos().items():
        if not isinstance(t, dict) or not t.get("etiqueta"):
            errores.append(f"El tipo «{k}» no tiene etiqueta.")
            continue
        if t.get("perfil") and t["perfil"] not in perfiles():
            errores.append(f"El tipo «{k}» usa el perfil «{t['perfil']}», que no existe.")
        if t.get("caso") and t["caso"] not in casos():
            errores.append(f"El tipo «{k}» alimenta el caso «{t['caso']}», que no existe.")
    for k, c in casos().items():
        if not isinstance(c, dict) or "campos" not in c:
            errores.append(f"El caso «{k}» no declara sus campos.")
            continue
        if c.get("perfil") and c["perfil"] not in perfiles():
            errores.append(f"El caso «{k}» se analiza con el perfil «{c['perfil']}», que no existe.")
        for otro in [*(c.get("cede_a") or []), *([c["sin_clave"]] if c.get("sin_clave") else [])]:
            if otro not in casos():
                errores.append(f"El caso «{k}» cede al caso «{otro}», que no existe.")
        for otro in c.get("cede_a") or []:
            if not (casos().get(otro) or {}).get("clave"):
                errores.append(f"El caso «{k}» cede a «{otro}», que no tiene clave.")
        for grupo in c.get("grupos") or []:
            for campo in grupo.get("campos") or []:
                if campo not in (c.get("campos") or {}):
                    errores.append(f"El grupo «{grupo.get('etiqueta')}» del caso «{k}» nombra el campo «{campo}», que no declara.")
    for k, p in perfiles().items():
        if p.get("ficha") and p["ficha"] not in casos():
            errores.append(f"El perfil «{k}» alimenta el caso «{p['ficha']}», que no existe.")
    return errores


def temas_de_casos(tipos_caso) -> list[str]:
    """Los temas del Observatorio que activan unos tipos de caso (`temas` de la tipología), sin repetir (puro)."""
    return list(dict.fromkeys(t for k in tipos_caso or () for t in (casos().get(k) or {}).get("temas") or ()))
