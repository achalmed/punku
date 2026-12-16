"""punku/contrato.py — «recibidos.v1»: lo que la Mesa de Partes (proyecto Punku) ofrece a los demás (fase 10.2b, P2, 2026-10-20).

Qillqa y Tareas y Agenda leen y piden lo recibido solo por aquí, cada función con su propia sesión de la base de Punku:

- `por_atender()`, `existen(ids)`, `ficha(id)`: lo que leen la agenda detectada y las tareas automáticas (con el texto);
- `fichas(ids)` y `todas(archivadas)`: las fichas sin el texto (las etiquetas, el chat, el Mapa);
- `citables(limite, con_texto=False)`: lo que se ofrece al citar un recibido (el buscador de referencias), con cómo se cita; con
  `con_texto`, el texto extraído, sus páginas y su archivo (Inteligencia Legislativa lo indexa);
- `buscar(std, documento)`: el recibido por su n.º STD o por el número de su documento (el pegado de seguimiento);
- `archivos()`: los PDF de lo recibido que están en disco (la copia sin conexión);
- `vincular(entrada_id, doc, usuario_id, contexto)`: un documento propio ({id, estado}) responde el recibido;
- `registrar_archivo(ruta, nombre, usuario_id, nota, campos)`: un archivo entra por la ficha automática (el chat);
- para la sección «Documentos recibidos y relacionados» de un documento propio (2026-11-12): `de_documento(doc_id, ids)`,
  `buscar_para_vincular(q, doc_id)`, `vincular_documento` y `desvincular_documento` (el mismo servicio que la ficha),
  `registrar_para_documento(archivos, doc_id, vinculo, usuario_id, campos)` (la misma puerta de entrada, ya vinculado; un
  archivo ya registrado vuelve como `duplicado` para vincularlo) y `por_huellas(huellas)` (qué archivos ya están);
- `fuentes()` y `consolidado(clave, filtros)`: lo que aporta al motor de consolidados de Qillqa (2026-11-08; punku/consolidados.py).
- para el bot de la entidad (2026-11-10), la consulta: `listar(filtros, limite, orden)`, `exportar_filas` y `exportar_csv`,
  `ficha_completa(id)`, `casos(filtros)`, `casos_de(id)`, `acciones_pendientes(...)` y `vocabulario()`;
- y la gestión, cada una con el `usuario_id` de quien la pide y por el mismo servicio que la web (un rechazo es un
  `ValueError` con el texto para la persona): `asignar_responsable`, `clasificar_atencion`, `cambiar_plazo`,
  `cambiar_materia`, `anotar`, `archivar`, `reabrir` y `registrar_accion` (de un caso). Eliminar un recibido no se ofrece.

Y escucha «recibidos.conciliar» (Qillqa guardó o cambió de estado un documento propio): concilia sus recibidos en su
transacción y pone al día el grafo de Qillqa por «relaciones.v1».
"""
from __future__ import annotations

import logging
import re
from datetime import date
from types import SimpleNamespace

from sqlalchemy import select

from punku.modelos import Entrada
from punku import entradas as svc
from punku import aviso
from punku import plazos
from punku import puertos
from punku.db import SesionPunku

log = logging.getLogger("qillqa.entradas")


def _remitente(e) -> dict:
    from punku.api_entradas import _remitente_de

    return _remitente_de(e)


def _ficha(e, con_texto: bool = True) -> dict:
    f = {"id": e.id, "registro": _registro(e), "asunto": e.asunto or "", "documento": e.documento or "",
         "nombre_original": e.nombre_original or "",
         "std_numero": e.std_numero or "", "clase": e.clase, "via": e.via, "remitente": e.remitente or "",
         "remitente_cargo": e.remitente_cargo or "", "remitente_persona_id": e.remitente_persona_id,
         "remitente_institucion_id": e.remitente_institucion_id, "fecha": str(e.fecha_documento or e.fecha_recepcion or ""),
         "fecha_documento": e.fecha_documento or "", "fecha_recepcion": e.fecha_recepcion or "", "resumen": e.resumen or "",
         "atencion": e.atencion, "etiqueta_atencion": svc.ETIQUETA_ATENCION.get(e.atencion, "Atender"),
         "abierta": e.estado in svc.ESTADOS_ABIERTOS and bool(e.requiere_atencion), "estado": e.estado, "responsable_id": e.responsable_id,
         "plazo": e.plazo, "respuesta_documento_id": e.respuesta_documento_id, "cita": svc.texto_cita(e),
         # Si venció de verdad, si solo se demoró y la fecha que cuenta (2026-11-25, punku/plazos.py): la Agenda y el bot dicen
         # lo mismo que la pantalla.
         **plazos.de_ficha(e, svc.hoy_lima()),
         # Si responde a lo que enviamos (2026-11-09, el aviso de los temas «Respuestas»): a qué y de qué tipo.
         "tema_chat": svc.tema_chat_de(e), "responde_a_documento_id": e.responde_a_documento_id,
         "pedido": e.pedido or "", "etiqueta_pedido": svc.ETIQUETA_PEDIDO.get(e.pedido or "", ""),
         # Quién envía, su sede, si llegó impreso y por qué ese tema (2026-11-11, el contrato de los temas).
         **_remitente(e),
         # Lo que el aviso necesita y la persona confirmó al registrar (2026-11-14, punku/aviso.py): la naturaleza, a quién va
         # dirigido, el tipo de respuesta, la delegación, la acción, la prioridad y el texto escrito a mano.
         **aviso.claves(e.ficha_extra or {}, getattr(e, "dirigido", "") or "", getattr(e, "destinatarios_total", None),
                        e.remitente or "", e.remitente_cargo or "")}
    if con_texto:
        f["texto"] = e.texto or ""
    return f


async def por_atender() -> list[dict]:
    async with SesionPunku() as sesion:
        return [_ficha(e) for e in (await sesion.execute(
            select(Entrada).where(Entrada.atencion != "conocimiento", Entrada.responsable_id.is_not(None),
                                  Entrada.requiere_atencion.is_(True)))).scalars()]


async def existen(ids) -> set[int]:
    ids = {int(i) for i in ids or () if i}
    if not ids:
        return set()
    async with SesionPunku() as sesion:
        return set((await sesion.execute(select(Entrada.id).where(Entrada.id.in_(ids)))).scalars().all())


async def ficha(entrada_id: int) -> dict | None:
    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, int(entrada_id))
        return _ficha(e) if e is not None else None


async def fichas(ids, con_papelera: bool = False) -> dict[int, dict]:
    """Las fichas de los recibidos pedidos, por su id.

    `con_papelera` es SOLO PARA NOMBRAR lo que ya está vinculado (2026-12-07): un evento de la Agenda ligado a un
    recibido eliminado dibujaba «entrada:268» en crudo, porque aquí no salía nada. Lo que devuelve entonces no es una
    ficha entera —la papelera guarda lo justo para reconocerlo— sino lo necesario para leerlo, con `estado:
    "papelera"` para que quien lo reciba sepa qué tiene. Por omisión NO sale: lo eliminado no se cuela en una lista ni
    en una cuenta por descuido, que es justo lo que la papelera evita."""
    ids = {int(i) for i in ids or () if i}
    if not ids:
        return {}
    async with SesionPunku() as sesion:
        vivas = {e.id: _ficha(e, False) for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(ids)))).scalars()}
        if not con_papelera or len(vivas) == len(ids):
            return {i: _con_titulo(f) for i, f in vivas.items()}
        from punku.modelos import PapeleraEntrada

        faltan = ids - set(vivas)
        # La más reciente de cada una: un mismo id pudo eliminarse, restaurarse y volver a eliminarse.
        filas = (await sesion.execute(select(PapeleraEntrada).where(PapeleraEntrada.entrada_id.in_(faltan))
                                      .order_by(PapeleraEntrada.id))).scalars().all()
    return {i: _con_titulo(f) for i, f in {**vivas, **{f.entrada_id: _ficha_de_papelera(f) for f in filas}}.items()}


def _con_titulo(f: dict) -> dict:
    """La ficha con su `titulo` ya puesto: cómo se llama este recibido, decidido AQUÍ y en un solo sitio.

    Lo trae la ficha porque quien la pide para nombrar algo —«etiquetas.v1» de Qillqa, que pone el nombre de cada
    vínculo— no tiene por qué saber la regla ni volver a escribirla. La tuvo escrita a mano hasta el 2026-12-07, y ese
    mismo día el sufijo de la papelera nació ya duplicado en los dos lados: dos copias que, el día que una cambie,
    nombran el mismo recibido de dos maneras según desde dónde se mire. Una sola regla, la de quien es dueño del
    recibido."""
    donde = {"papelera": " (en la papelera)", "eliminada": " (eliminado)"}.get(f.get("estado") or "", "")
    return {**f, "titulo": titulo_de_recibido(f) + donde}


def _ficha_de_papelera(f) -> dict:
    """Lo que la papelera sabe de un recibido eliminado, con los nombres de una ficha. Pura (no toca la base).

    Los campos del recibido cuelgan de `datos["entrada"]`, no de la raíz de `datos` —ahí están también sus anexos, sus
    archivos y sus versiones (`papelera.a_json`)—. Leerlo un nivel más arriba devolvía siempre vacío y el respaldo a la
    etiqueta de registro tapaba el fallo: el nombre SALÍA, solo que no era el que la persona había leído mientras el
    recibido estaba vivo (2026-12-07: «REC-2026-00265» donde el documento decía «SO-007-CITACION-24-11-2026»)."""
    from punku.papelera import solo_el_nombre

    d = (f.datos or {}).get("entrada") or {} if isinstance(f.datos, dict) else {}
    # «papelera» y «eliminada» no son lo mismo y no se pueden decir igual: de la papelera se vuelve, y quien lea «en la
    # papelera» irá a buscarlo allí para restaurarlo. Lo descartado ya no está ni se puede recuperar (2026-12-07).
    return {"id": f.entrada_id, "documento": d.get("documento") or f.etiqueta or "",
            "nombre_original": d.get("nombre_original") or "", "asunto": f.asunto or d.get("asunto") or "",
            "remitente": f.remitente or "", "estado": "eliminada" if solo_el_nombre(f) else "papelera"}


def titulo_de_recibido(f: dict) -> str:
    """«Recibido: OF-12 — Pedido de información», como lo nombra la plataforma (`etiquetas.py` de Qillqa). Pura."""
    nombre = f.get("documento") or f.get("nombre_original") or f"Recibido {f.get('id')}"
    return f"Recibido: {nombre}" + (f" — {str(f['asunto'])[:80]}" if f.get("asunto") else "")


async def _de_la_papelera(entrada_id: int) -> dict | None:
    """Lo que la papelera sabe de un recibido eliminado, con la forma de `resolver_entrada`: una sola puerta a la
    papelera, la misma que nombra los vínculos."""
    f = (await fichas([entrada_id], con_papelera=True)).get(entrada_id)
    if f is None or f.get("estado") not in ("papelera", "eliminada"):
        return None
    return {"titulo": f["titulo"], "estado": f["estado"]}


async def resolver_entrada(ident: str) -> dict | None:
    """«recibidos:entrada:<id>» → {titulo, estado} (2026-11-12, auditoría de integraciones de Qillqa, pendiente 9: la
    referencia no tenía resolutor; las etiquetas sí, por `fichas`).

    Lo ELIMINADO se responde igual (2026-12-07, visto en la Agenda: un evento vinculado a un recibido que se había ido
    a la papelera dibujaba «entrada:268» en crudo —el identificador interno, que no le dice nada a nadie— porque aquí
    se devolvía None. La papelera guarda su etiqueta y su asunto, así que callar era fingir que no lo sabemos. Y de la
    papelera se VUELVE: mientras el recibido pueda restaurarse, quien lo cita merece leer qué era.)"""
    if not str(ident).isdigit():
        return None
    f = (await fichas([int(ident)])).get(int(ident))
    if f:
        return {"titulo": titulo_de_recibido(f), "estado": f.get("estado") or ""}
    return await _de_la_papelera(int(ident))


async def todas(archivadas: bool = False) -> list[dict]:
    q = select(Entrada).order_by(Entrada.id)
    if not archivadas:
        q = q.where(Entrada.estado != "archivada")
    async with SesionPunku() as sesion:
        return [_ficha(e, False) for e in (await sesion.execute(q)).scalars()]


async def citables(limite: int = 2000, con_texto: bool = False) -> list[dict]:
    """Lo recibido que se puede citar (sin lo archivado); con `con_texto`, también el texto extraído del PDF y sus
    páginas (Inteligencia Legislativa, Yachay Y1, 2026-10-27, que lo indexa)."""
    async with SesionPunku() as sesion:
        filas = (await sesion.execute(
            select(Entrada).where(Entrada.estado != "archivada").order_by(Entrada.id.desc()).limit(limite))).scalars()
        return [{**_ficha(e, con_texto), **({"paginas": e.paginas, "archivo": e.archivo or ""} if con_texto else {})} for e in filas]


async def buscar(std: str = "", documento: str = "", registro: str = "") -> dict | None:
    """Por n.º de registro de la Mesa de Partes («REC-2026-00224», exacto), por n.º STD (exacto, solo cifras) o, si no,
    por el número del documento (el más parecido de los que lo llevan). `registro` llegó el 2026-12-07, con el bloque
    pegado que corrige un recibido ya registrado (Qillqa, «registro.v1»): es como la persona nombra el recibido."""
    import re

    async with SesionPunku() as sesion:
        hallada = None
        m = re.match(r"^REC[-\s]?(\d{4})[-\s]?(\d{1,6})$", str(registro or "").strip(), re.I)
        if m:
            hallada = (await sesion.execute(select(Entrada).where(Entrada.registro_anio == int(m.group(1)),
                                                                  Entrada.registro_numero == int(m.group(2))))).scalars().first()
            if hallada is None:
                return None
        std = "".join(ch for ch in (std or "") if ch.isdigit())
        if hallada is not None:
            return _ficha(hallada, False)
        if std:
            hallada = (await sesion.execute(select(Entrada).where(Entrada.std_numero == std))).scalars().first()
        if hallada is None and documento:
            cifras = re.findall(r"\d{3,}", documento)
            if cifras:
                candidatas = (await sesion.execute(select(Entrada).where(Entrada.documento.ilike(f"%{cifras[0]}%")).limit(10))).scalars().all()
                hallada = max(candidatas, key=lambda e: svc.similitud(e.documento or "", documento), default=None)
        return _ficha(hallada, False) if hallada is not None else None


async def archivos() -> list[dict]:
    """[{id, archivo (relativo), ruta (absoluta)}] de lo recibido cuyo PDF está en disco, en orden de id."""
    async with SesionPunku() as sesion:
        filas = (await sesion.execute(select(Entrada.id, Entrada.archivo).order_by(Entrada.id))).all()
    salida = []
    for eid, archivo in filas:
        ruta = svc.ruta_de(archivo)
        if ruta is not None:
            salida.append({"id": eid, "archivo": archivo, "ruta": str(ruta)})
    return salida


async def vincular(entrada_id: int, doc: dict, usuario_id: int | None, contexto: str) -> bool:
    """El documento propio `doc` ({id, estado}) responde el recibido: la entrada (con su evento y su aviso) y la relación
    en el grafo de Qillqa. → si el recibido existe."""
    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, int(entrada_id))
        if e is None:
            return False
        await svc.vincular(sesion, e, doc, usuario_id, contexto)
        await sesion.commit()
    await puertos.registrar_relaciones([svc.relacion_respuesta(e, doc["id"], contexto, usuario_id)])
    return True


async def registrar_archivo(ruta, nombre: str, usuario_id: int, nota: str, campos: dict | None = None) -> tuple[int | None, str]:
    """El archivo entra por la ficha automática; `campos` (de un pegado) pisan lo que la ficha leyó. → (id de la
    entrada o None, texto para la persona). Con su sesión y su commit (el chat; el núcleo es `_registrar_envio`)."""
    cuenta = await puertos.identidad.cuenta(int(usuario_id))
    usuario = SimpleNamespace(**cuenta) if cuenta else SimpleNamespace(id=usuario_id, nombre_completo="", rol="")
    r = await _registrar_envio([(ruta, nombre)], usuario, campos, nota, "pegado")
    return r["id"], r["texto"]


async def _registrar_envio(archivos, usuario, campos: dict | None, nota: str, origen_extra: str,
                           documento: dict | None = None, vinculo: str = "") -> dict:
    """El núcleo de la puerta de entrada por contrato: el primer archivo de `archivos` ([(ruta, nombre)]) entra por la
    ficha automática como principal y los demás, como sus anexos, en la misma transacción; `campos` pisan lo que la
    ficha leyó (su origen, `origen_extra`). Con `documento` ({id, estado}) y `vinculo`, el recibido nace vinculado a ese
    documento propio: «respondido» (el recibido responde al documento) o «responde» (el documento atiende el recibido).
    → {id, texto, duplicado ({id, motivo} del recibido que ya estaba, o None), rechazos (anexos que no se leyeron)}."""
    import asyncio
    import shutil
    import tempfile
    from pathlib import Path

    from punku import formatos
    from punku.api_entradas import (Confirmar, FichaEntrada, Parte, _analizar_uno, _contexto, _huellas, _registrar,
                                    _sumar_anexos, despues_de_registrar)

    salida = {"id": None, "texto": "", "duplicado": None, "rechazos": []}
    if not archivos:
        salida["texto"] = "No llegó ningún archivo."
        return salida
    ruta, nombre = archivos[0]
    relaciones: list[dict] = []
    async with SesionPunku() as sesion:
        directorio, existentes, previas, hoy = await _contexto(sesion)
        # Cualquier formato que reciba la Mesa de Partes (2026-11-07): el original se conserva, el PDF es su copia de lectura.
        tmp = Path(tempfile.mkdtemp(prefix=".contrato-"))
        try:
            trabajo = tmp / f"original{Path(nombre).suffix.lower()}"
            shutil.copyfile(ruta, trabajo)
            try:
                prep = await asyncio.to_thread(formatos.preparar, trabajo, nombre, tmp)
            except formatos.ErrorFormato as err:
                salida["texto"] = f"No se pudo leer {nombre}: {err}"
                return salida
            a = await _analizar_uno(sesion, nombre, prep.pdf, directorio, existentes, previas, hoy, prep, await _huellas(sesion))
            if a.get("error"):
                salida["texto"] = f"No se pudo leer {nombre}: {a['error']}"
                return salida
            if a.get("duplicado"):
                salida["duplicado"] = a["duplicado"]
                salida["texto"] = f"{nombre}: ya estaba registrado ({a['duplicado'].get('motivo', 'el mismo archivo')})."
                return salida
            f = {k: v for k, v in a["ficha"].items() if k in FichaEntrada.model_fields}
            extra = {k: v for k, v in (campos or {}).items() if k in FichaEntrada.model_fields and v not in (None, "", [])}
            origen = {**{k: "documento" for k, v in f.items() if v}, **{k: origen_extra for k in extra}}
            if documento is not None and vinculo == "respondido":
                extra["responde_a_documento_id"] = int(documento["id"])
                extra.pop("responde_a_propuesto", None)
                origen["responde_a"] = "persona"
            via = str((campos or {}).get("via") or "otro")
            item = Confirmar(token=a["token"], nombre=a["nombre"], identificadores=a.get("identificadores") or [],
                             **{**f, "via": via if via in svc.VIAS else "otro", **{k: v for k, v in extra.items() if k != "via"},
                             "nota": "\n".join(x for x in (extra.get("nota", ""), nota) if x), "origen_campos": origen})
            e, dup = await _registrar(sesion, item, usuario, existentes)
            if e is None:
                salida["duplicado"] = dup if (dup or {}).get("id") else None
                salida["texto"] = f"{nombre}: ya estaba registrado ({(dup or {}).get('motivo', 'duplicado')})."
                return salida
            # Los demás archivos del envío, como sus anexos (el oficio del ministro y, aparte, su paquete de anexos).
            partes = []
            for i, (ruta_anexo, nombre_anexo) in enumerate(archivos[1:], 1):
                copia = tmp / f"anexo-{i}{Path(nombre_anexo).suffix.lower()}"
                shutil.copyfile(ruta_anexo, copia)
                try:
                    p = await asyncio.to_thread(formatos.preparar, copia, nombre_anexo, tmp)
                except formatos.ErrorFormato as err:
                    salida["rechazos"].append(f"{nombre_anexo}: {err}")
                    continue
                partes.append(Parte(p.pdf, nombre_anexo, "", p.original, p.formato, p.texto))
            await _sumar_anexos(sesion, e, partes, usuario.id)
            # El documento propio que lo atiende (Gestión documental, «Documento al que responde»): el efecto en el
            # recibido, aquí; la relación del grafo, después del commit.
            if documento is not None and vinculo == "responde":
                await svc.vincular(sesion, e, documento, usuario.id, "manual")
                relaciones.append(svc.relacion_respuesta(e, documento["id"], "manual", usuario.id))
            await sesion.commit()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    await despues_de_registrar(e, usuario.id)
    await puertos.registrar_relaciones(relaciones)
    from punku import archivo as arch

    arch.ocr_despues(e.id)
    # El nombre del archivo nunca hace de asunto (2026-11-10): sin asunto, se dice que falta.
    que = f"«{(e.asunto or e.documento)[:80]}»" if (e.asunto or e.documento) else "sin asunto, por completar en la ficha"
    numero = _registro(e) or f"n.º {e.id}"
    salida["id"], salida["texto"] = e.id, f"Registrado en Mesa de Partes ({numero}): {que}."
    return salida


# --- Gestión documental: los recibidos de un documento propio (2026-11-12) ---------------------------------------
# Edison: «las respuestas ingresan por nuestra mesa de partes… otra forma de subir documentos relacionados o recibidos
# sería por gestión documental, pero esa opción sería una extensión o complemento de la misma mesa de partes». La sección
# «Documentos recibidos y relacionados» del documento lee, registra y vincula lo recibido solo por aquí.

VINCULOS_DOCUMENTO = ("respondido", "responde")


def _registro(e) -> str:
    """«REC-2026-00039»: el número de registro del recibido ('' si aún no lo tiene)."""
    from punku import archivo as arch

    return arch.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else ""


def vinculo_con(e, doc_id: int) -> str:
    """Cómo se vincula el recibido `e` con el documento propio `doc_id`, leído desde el documento (pura): «respondido»
    (el recibido responde al documento: la entidad lo contestó), «responde» (el documento atiende el recibido: lo
    responde, lo traslada o consulta), «propuesto» (la Mesa de Partes cree que responde, por confirmar) o ''."""
    doc_id = int(doc_id)
    if e.responde_a_documento_id == doc_id:
        return "respondido"
    if e.respuesta_documento_id == doc_id or doc_id in svc.roles_vinculo(e):
        return "responde"
    if e.responde_a_propuesto == doc_id:
        return "propuesto"
    return ""


def _ficha_de_documento(e, doc_id: int | None, registro: str | None = None) -> dict:
    """La ficha del recibido tal como la lista un documento propio: su número (`registro`: el expediente MPV o el
    registro REC; sin él, el REC), su vínculo, su PDF (la ruta de la API para el visor) y su ficha en la Mesa de Partes
    (la ruta de la web)."""
    return {**_ficha(e, False), "registro": _registro(e) if registro is None else registro,
            "vinculo": vinculo_con(e, doc_id) if doc_id else "",
            "rol": svc.rol_de(e, doc_id) if doc_id else "", "pdf": f"/api/entradas/{e.id}/pdf" if e.archivo else "",
            "enlace": f"/recibidos?ver={e.id}"}


async def _fichas_de_documento(sesion, filas, doc_id: int | None) -> list[dict]:
    """`_ficha_de_documento` de cada recibido con su número de archivo (lo de la mesa virtual, su expediente MPV)."""
    from punku import archivo as arch

    return [_ficha_de_documento(e, doc_id, await arch.expediente_de(sesion, e)) for e in filas]


async def de_documento(doc_id: int, ids=()) -> list[dict]:
    """Los recibidos vinculados al documento propio `doc_id` por la Mesa de Partes (los que le responden, los que él
    atiende y las propuestas por confirmar), más los de `ids` (los que el grafo de Gestión documental vincula), cada
    uno con `_ficha_de_documento` y sus `anexos`; del más reciente al más antiguo."""
    from sqlalchemy import or_

    did = _numero(doc_id, "El documento")
    extra = {int(i) for i in ids or () if str(i).isdigit()}
    cond = [Entrada.responde_a_documento_id == did, Entrada.respuesta_documento_id == did,
            Entrada.responde_a_propuesto == did, Entrada.ficha_extra["roles_vinculo"].has_key(str(did))]
    if extra:
        cond.append(Entrada.id.in_(extra))
    async with SesionPunku() as sesion:
        filas = (await sesion.execute(select(Entrada).where(or_(*cond)).order_by(Entrada.id.desc()))).scalars().all()
        salida = await _fichas_de_documento(sesion, filas, did)
    por_anexos = await anexos([f["id"] for f in salida])
    for f in salida:
        f["anexos"] = por_anexos.get(f["id"], [])
    return salida


async def buscar_para_vincular(q: str, doc_id: int | None = None, limite: int = 10) -> list[dict]:
    """Los recibidos que ya están en la Mesa de Partes y responden a `q` (su número de registro, su n.º STD, el número
    de su documento, su asunto o su remitente), para VINCULARLOS en vez de registrarlos otra vez; los más recientes."""
    from sqlalchemy import and_, or_

    q = " ".join((q or "").split())[:120]
    if len(q) < 2:
        return []
    cond = [Entrada.documento.ilike(f"%{q}%"), Entrada.asunto.ilike(f"%{q}%"), Entrada.remitente.ilike(f"%{q}%")]
    cifras = "".join(ch for ch in q if ch.isdigit())
    if cifras:
        cond.append(Entrada.std_numero == cifras)
    m = re.search(r"(\d{4})\D+(\d{1,5})\s*$", q)
    if m and q.upper().startswith(("REC", "MPV")):
        cond.append(and_(Entrada.registro_anio == int(m.group(1)), Entrada.registro_numero == int(m.group(2))))
    async with SesionPunku() as sesion:
        filas = (await sesion.execute(select(Entrada).where(or_(*cond)).order_by(Entrada.id.desc())
                                      .limit(_limite(limite)))).scalars().all()
        return await _fichas_de_documento(sesion, filas, doc_id)


async def vincular_documento(entrada_id: int, documento_id: int, vinculo: str, usuario_id: int) -> dict:
    """Vincula un recibido que YA está en la Mesa de Partes con un documento propio, por el mismo servicio que su ficha:
    «respondido» = el recibido responde al documento (su «Responde a nuestro documento», con la actuación en el
    seguimiento); «responde» = el documento atiende el recibido (su «Vincular un documento»: el estado del recibido sigue
    al del oficio). Un recibido que ya responde a OTRO documento propio no se cambia desde aquí. → la ficha del recibido
    como la lista el documento. Un rechazo, `ValueError` con el texto para la persona."""
    from punku.api_entradas import despues_de_vincular

    if vinculo not in VINCULOS_DOCUMENTO:
        raise ValueError(f"El vínculo es {' o '.join(VINCULOS_DOCUMENTO)}.")
    eid, did = _numero(entrada_id, "El recibido"), _numero(documento_id, "El documento")
    usuario = await _quien(usuario_id)
    doc = (await puertos.breves([did])).get(did)
    if doc is None:
        raise ValueError("El documento propio no existe.")
    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, eid)
        if e is None:
            raise ValueError("El documento recibido no existe.")
        if vinculo == "respondido":
            antes = e.responde_a_documento_id
            if antes and antes != did:
                otro = (await puertos.breves([antes])).get(antes) or {}
                raise ValueError(f"Ese recibido ya responde a {otro.get('numero') or f'otro documento (n.º {antes})'}: "
                                 "cámbielo en su ficha de la Mesa de Partes.")
            e.responde_a_documento_id, e.responde_a_propuesto, e.responde_a_motivo = did, None, ""
            e.origen_campos = {**(e.origen_campos or {}), "responde_a": "persona"}
            await sesion.commit()
            await despues_de_vincular(e, antes, usuario.id)
        else:
            await svc.vincular(sesion, e, doc, usuario.id, "manual")
            await sesion.commit()
            await puertos.registrar_relaciones([svc.relacion_respuesta(e, did, "manual", usuario.id)])
        return (await _fichas_de_documento(sesion, [e], did))[0]


async def desvincular_documento(entrada_id: int, documento_id: int, usuario_id: int) -> dict:
    """Quita el vínculo del recibido con el documento propio, sea cual sea (que le responde, que lo atiende o la
    propuesta), por el mismo servicio que su ficha. El recibido sigue en la Mesa de Partes: no se borra. → {ok, estado}."""
    from punku.api_entradas import _guardar_rol, _recalcular_atencion, _vinculos, despues_de_vincular

    eid, did = _numero(entrada_id, "El recibido"), _numero(documento_id, "El documento")
    usuario = await _quien(usuario_id)
    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, eid)
        if e is None:
            raise ValueError("El documento recibido no existe.")
        antes = e.responde_a_documento_id
        if did in (e.responde_a_documento_id, e.responde_a_propuesto):
            e.responde_a_documento_id, e.responde_a_propuesto, e.responde_a_motivo, e.responde_a_destinatario = None, None, "", ""
            e.origen_campos = {**(e.origen_campos or {}), "responde_a": "persona"}
        vinculos = await _vinculos(sesion, e)
        atiende = e.respuesta_documento_id == did or did in svc.roles_vinculo(e) or any(v["id"] == did for v in vinculos)
        if atiende:
            await puertos.quitar_relacion(f"doc:{did}", f"entrada:{e.id}", "responde")
            if did in svc.roles_vinculo(e):
                _guardar_rol(e, did, "respuesta")
            if e.respuesta_documento_id == did:
                e.respuesta_documento_id = None
            _recalcular_atencion(e, [v for v in vinculos if v["id"] != did])
        await sesion.commit()
        if antes == did:
            await despues_de_vincular(e, antes, usuario.id)
        return {"ok": True, "estado": e.estado}


async def registrar_para_documento(archivos, documento_id: int, vinculo: str, usuario_id: int,
                                   campos: dict | None = None, nota: str = "") -> dict:
    """La puerta de entrada de la Mesa de Partes desde un documento propio (Gestión documental, «Agregar documento →
    respuesta de una entidad» o «documento al que responde»): `archivos` ([(ruta, nombre)]; el primero es el principal,
    los demás sus anexos) entran por la ficha automática, con su número de registro, su aviso y sus reglas, ya vinculados
    al documento (`vincular_documento`). `campos` (lo que la persona escribió: documento, fecha_documento, remitente,
    asunto…) pisan lo que la ficha leyó. Si el archivo ya estaba registrado, nada se crea: vuelve `duplicado` con la
    ficha del que ya está, para ofrecer vincularlo. → {id, texto, ficha, duplicado, rechazos}."""
    if vinculo not in VINCULOS_DOCUMENTO:
        raise ValueError(f"El vínculo es {' o '.join(VINCULOS_DOCUMENTO)}.")
    did = _numero(documento_id, "El documento")
    usuario = await _quien(usuario_id)
    doc = (await puertos.breves([did])).get(did)
    if doc is None:
        raise ValueError("El documento propio no existe.")
    r = await _registrar_envio(list(archivos or []), usuario, campos, nota, "persona", doc, vinculo)
    r["ficha"] = None
    if r["id"]:
        async with SesionPunku() as sesion:
            e = await sesion.get(Entrada, r["id"])
            r["ficha"] = (await _fichas_de_documento(sesion, [e], did))[0] if e is not None else None
    dup = r.get("duplicado") or {}
    if dup.get("id"):
        async with SesionPunku() as sesion:
            e = await sesion.get(Entrada, int(dup["id"]))
            r["duplicado"] = {**dup, "ficha": (await _fichas_de_documento(sesion, [e], did))[0]} if e is not None else None
    return r


async def por_huellas(huellas) -> dict[str, dict]:
    """{huella sha256: ficha del recibido que tiene ese archivo (principal o anexo)}: para saber, sin registrar nada, qué
    archivos ya están en la Mesa de Partes (la simulación del paso de los registros externos de Gestión documental)."""
    from punku.modelos import EntradaArchivo

    huellas = {str(h) for h in huellas or () if h}
    if not huellas:
        return {}
    async with SesionPunku() as sesion:
        de = {sha: eid for eid, sha in (await sesion.execute(
            select(Entrada.id, Entrada.sha256).where(Entrada.sha256.in_(huellas)))).all()}
        for eid, sha in (await sesion.execute(
                select(EntradaArchivo.entrada_id, EntradaArchivo.sha256).where(EntradaArchivo.sha256.in_(huellas)))).all():
            de.setdefault(sha, eid)
        filas = {e.id: e for e in (await sesion.execute(select(Entrada).where(Entrada.id.in_(set(de.values()))))).scalars()} if de else {}
        return {sha: _ficha_de_documento(filas[eid], None) for sha, eid in de.items() if eid in filas}


# --- lo que llega por el bus ------------------------------------------------------------------------------------


async def al_conciliar(evento) -> None:
    """«recibidos.conciliar» (Qillqa guardó o cambió de estado un documento propio, ya con su commit): sus recibidos al
    día y el grafo con ellos (las relaciones automáticas por referencia que ya no cita salen; las nuevas entran)."""
    d = evento.datos or {}
    doc, uid = dict(d.get("documento") or {}), d.get("usuario_id")
    if not doc.get("id"):
        return
    async with SesionPunku() as sesion:
        r = await svc.conciliar_documento(sesion, doc, uid)
        await sesion.commit()
    origen = f"doc:{doc['id']}"
    for rel in await puertos.relaciones_de(origen):
        if rel["origen"] == origen and rel["destino"].startswith("entrada:") and rel["fuente"] == "auto" \
                and rel["contexto"] == "referencia":
            eid = rel["destino"].split(":", 1)[1]
            if eid.isdigit() and int(eid) not in r["citadas"]:
                await puertos.quitar_relacion(origen, rel["destino"], rel["tipo"], contexto="referencia", fuente="auto")
    await puertos.registrar_relaciones(r["relaciones"])


class _Superficie:
    """Resuelve cada nombre al usarlo y rechaza lo que no está en la lista (el contrato se cumple)."""

    def __init__(self, nombre: str, funciones: tuple[str, ...]) -> None:
        self._nombre, self._funciones = nombre, funciones

    def __getattr__(self, nombre: str):
        if nombre in self._funciones:
            return globals()[nombre]
        raise AttributeError(f"«{nombre}» no es parte de «{self._nombre}» (servicios/punku_contrato.py)")

    def __dir__(self):
        return sorted(self._funciones)


async def resumen() -> dict:
    """Las cifras de la Mesa de Partes para un canal externo (2026-11-07, el puente de Telegram): cuántos recibidos esperan
    atención, cuántos vencieron, cuántas acciones de casos están pendientes y los cinco plazos más cercanos (solo número,
    remitente breve y plazo: nada del contenido)."""
    from punku.modelos import CasoAccion

    async with SesionPunku() as sesion:
        hoy = svc.hoy_lima()
        # Lo abierto que requiere atención (2026-11-09): una respuesta que no pide nada no es trabajo pendiente.
        abiertas = (await sesion.execute(select(Entrada).where(Entrada.estado.in_(svc.ESTADOS_ABIERTOS),
                                                               Entrada.requiere_atencion.is_(True)))).scalars().all()
        pendientes = (await sesion.execute(select(CasoAccion.id).where(CasoAccion.estado == "pendiente"))).all()
        sit = [plazos.situacion(e, hoy) for e in abiertas]
        # Los próximos, no lo más viejo (2026-11-25): lo que vence de hoy en adelante, con la fecha que cuenta.
        proximos = sorted((e for e in abiertas if plazos.limite(e)[0] >= hoy), key=lambda e: (plazos.limite(e)[0], e.id))[:5]
        return {"nuevas": sum(1 for e in abiertas if e.estado == "nueva"),
                "en_atencion": sum(1 for e in abiertas if e.estado == "en_atencion"),
                "vencidas": sit.count("vencida"), "por_vencer": sit.count("por_vencer"), "demoradas": sit.count("demorada"),
                "acciones_pendientes": len(pendientes),
                "proximos": [{"id": e.id, "remitente": (e.remitente or "")[:60], "plazo": plazos.limite(e)[0]} for e in proximos]}


async def caso_por_clave(tipo_identificador: str, valor: str) -> dict | None:
    """La ficha de caso por su clave (un CUI, un proyecto de ley), en breve, para un canal externo (2026-11-07): su título,
    su situación oficial con su fuente, cuántos documentos y acciones pendientes. None si no existe."""
    from punku import casos as casos_svc
    from punku import identificadores as idents
    from punku.modelos import Caso, CasoAccion, CasoVinculo

    tipo = casos_svc.tipos_por_identificador().get(tipo_identificador)
    if not tipo:
        return None
    async with SesionPunku() as sesion:
        c = (await sesion.execute(select(Caso).where(Caso.tipo == tipo, Caso.clave == idents.normalizar(tipo_identificador, valor)))).scalar()
        if c is None:
            return None
        docs = len((await sesion.execute(select(CasoVinculo.id).where(CasoVinculo.caso_id == c.id))).all())
        pend = len((await sesion.execute(select(CasoAccion.id).where(CasoAccion.caso_id == c.id, CasoAccion.estado == "pendiente"))).all())
        return {"id": c.id, "titulo": c.titulo, "clave": c.clave, "semaforo": c.semaforo, "situacion": c.situacion,
                "situacion_fuente": c.situacion_fuente, "documentos": docs, "pendientes": pend}


async def extraccion(entrada_id: int) -> dict | None:
    """LA EXTRACCIÓN de un recibido y su MAPA (2026-11-14; punku/extraccion.py), para Yachay, el Observatorio, el
    Directorio y la Agenda: {id, documento, asunto, fecha_recepcion, extraccion: {montos, plazos, normas, cuis,
    instituciones, documentos_citados}, personas, codigos: [{tipo, valor}], mapa: [{destino, tipo, texto}]}. None si no
    existe."""
    from punku import extraccion as extr
    from punku.modelos import EntradaIdentificador

    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, int(entrada_id))
        if e is None:
            return None
        codigos = [{"tipo": t, "valor": v, "texto": x} for t, v, x in (await sesion.execute(select(
            EntradaIdentificador.tipo, EntradaIdentificador.valor, EntradaIdentificador.texto).where(
            EntradaIdentificador.entrada_id == e.id))).all()]
    extra = e.ficha_extra or {}
    ex = extra.get("extraccion") or {}
    personas = [p for p in extra.get("personas") or [] if isinstance(p, dict)]
    origen = f"entrada:{e.id}"
    mapa = [{"destino": r["destino"], "tipo": r["tipo"], "texto": r.get("texto") or ""}
            for r in await puertos.relaciones_de(origen) if r.get("origen") == origen]
    return {"id": e.id, "documento": e.documento, "asunto": e.asunto, "fecha_recepcion": e.fecha_recepcion,
            "extraccion": ex, "personas": personas, "codigos": [{"tipo": c["tipo"], "valor": c["valor"]} for c in codigos],
            "mapa": mapa or [{k: r[k] for k in ("destino", "tipo", "texto")} for r in extr.mapa(e.id, ex, codigos, personas)]}


async def mencionan(nodo: str, limite: int = 200) -> list[dict]:
    """LOS RECIBIDOS QUE CITAN algo (2026-11-14), por el id del Mapa: `norma:ley-27444`, `cui:2312187`, `inst:4`,
    `persona:7`, `pl:123-2026`. → [{id, documento, asunto, fecha_recepcion, tipo, texto}] (el más reciente primero). Los CUI
    y los proyectos de ley se buscan también en los códigos del recibido (lo registrado antes del mapa)."""
    from punku.modelos import EntradaIdentificador

    nodo = (nodo or "").strip()
    por_id: dict[int, dict] = {}
    for r in await puertos.relaciones_de(nodo):
        if r.get("destino") == nodo and str(r.get("origen") or "").startswith("entrada:"):
            eid = int(r["origen"].split(":")[1])
            por_id.setdefault(eid, {"tipo": r["tipo"], "texto": r.get("texto") or ""})
    tipo, _, valor = nodo.partition(":")
    from punku.modelos import Caso, CasoVinculo

    async with SesionPunku() as sesion:
        if tipo in ("cui", "pl") and valor:
            for (eid,) in (await sesion.execute(select(EntradaIdentificador.entrada_id).where(
                    EntradaIdentificador.tipo == tipo, EntradaIdentificador.valor == valor))).all():
                por_id.setdefault(eid, {"tipo": "menciona", "texto": f"{tipo.upper()} {valor}"})
        if not por_id:
            return []
        filas = (await sesion.execute(select(Entrada).where(Entrada.id.in_(por_id), Entrada.unida_a.is_(None))
                                      .order_by(Entrada.id.desc()).limit(max(1, min(int(limite), 1000))))).scalars().all()
        # Sus casos (2026-11-14): Yachay ve si lo que cita una ley está en el caso de su implementación, en un conflicto…
        casos_de_e: dict[int, list[dict]] = {}
        refs = [f"entrada:{e.id}" for e in filas]
        for ref, c in (await sesion.execute(select(CasoVinculo.ref, Caso).join(Caso, Caso.id == CasoVinculo.caso_id)
                                            .where(CasoVinculo.ref.in_(refs)))).all() if refs else ():
            casos_de_e.setdefault(int(ref.split(":")[1]), []).append(_caso_breve(c))
    return [{"id": e.id, "documento": e.documento, "asunto": e.asunto, "fecha_recepcion": e.fecha_recepcion, **por_id[e.id],
             "casos": casos_de_e.get(e.id, [])} for e in filas]


def _caso_breve(c) -> dict:
    from punku import tipologia

    return {"id": c.id, "tipo": c.tipo, "tipo_etiqueta": (tipologia.casos().get(c.tipo) or {}).get("etiqueta", c.tipo),
            "clave": c.clave or "", "titulo": c.titulo or "", "estado": c.estado}


def nodo_de_clave(tipo_caso: str, clave: str) -> str:
    """El nodo del Mapa que es la CLAVE de un caso (pura): el CUI (`cui:2312187`), el proyecto de ley (`pl:123-2026`), la
    ley de una implementación (`norma:ley-32537`); '' si su clave no es un nodo del Mapa."""
    from punku import casos as casos_svc
    from punku import extraccion as extr

    ident = casos_svc.clave_de_tipo(tipo_caso)
    if not clave or ident not in ("cui", "pl", "norma"):
        return ""
    if ident == "norma":
        k = extr.clave_norma(clave)
        return f"norma:{k}" if k else ""
    return f"{ident}:{clave}"


async def mapa_casos() -> dict:
    """LOS CASOS EN EL MAPA DE RELACIONES (2026-11-14): {nodos: [{id: "caso:N", tipo, tipo_etiqueta, clave, titulo, estado,
    ruta}], aristas: [{origen, destino: "caso:N", tipo: "en_caso", rol}]}: cada ficha de caso de cualquier tipo, unida a los
    recibidos, archivos y documentos propios que reúne y a su clave cuando es un nodo del Mapa (su CUI, su proyecto de ley,
    su ley). Un tipo nuevo de la tipología entra solo. Solo lectura."""
    from punku.modelos import Caso, CasoVinculo, EntradaArchivo

    async with SesionPunku() as sesion:
        casos = (await sesion.execute(select(Caso))).scalars().all()
        vinculos = (await sesion.execute(select(CasoVinculo.caso_id, CasoVinculo.ref, CasoVinculo.rol))).all()
        de_archivo = dict((await sesion.execute(select(EntradaArchivo.id, EntradaArchivo.entrada_id))).all())
    nodos = [{**_caso_breve(c), "id": f"caso:{c.id}", "caso_id": c.id, "ruta": f"/recibidos?vista=casos&caso={c.id}"} for c in casos]
    aristas = []
    for cid, ref, rol in vinculos:
        clase, _, num = ref.partition(":")
        if clase == "archivo" and num.isdigit() and int(num) in de_archivo:   # el Mapa dibuja el recibido, no su archivo
            ref = f"entrada:{de_archivo[int(num)]}"
        aristas.append({"origen": ref, "destino": f"caso:{cid}", "tipo": "en_caso", "rol": rol or "documento"})
    for c in casos:
        nodo = nodo_de_clave(c.tipo, c.clave)
        if nodo:
            aristas.append({"origen": f"caso:{c.id}", "destino": nodo, "tipo": "clave_caso", "rol": "clave"})
    return {"nodos": nodos, "aristas": aristas}


async def cuis_del_texto(texto: str) -> list[dict]:
    """LOS CUI DE UN TEXTO con su ficha (2026-11-14; un oficio de Gestión documental, un mensaje): [{cui, texto, ficha:
    {id, titulo, departamento, provincia} | None}], en el orden en que aparecen. No escribe nada: la ficha se crea con
    `agregar("casos", cui, …)`."""
    from punku import identificadores as idents
    from punku.modelos import Caso
    from punku.priorizacion import TIPO

    hallados = [x for x in idents.extraer(texto or "") if x["tipo"] == "cui"]
    if not hallados:
        return []
    async with SesionPunku() as sesion:
        fichas = {c.clave: c for c in (await sesion.execute(select(Caso).where(
            Caso.tipo == TIPO, Caso.clave.in_([x["valor"] for x in hallados])))).scalars()}
    return [{"cui": x["valor"], "texto": x["texto"],
             "ficha": ({"id": c.id, "titulo": c.titulo, "departamento": c.departamento or "", "provincia": c.provincia or ""}
                       if (c := fichas.get(x["valor"])) else None)} for x in hallados]


async def prompts() -> list[dict]:
    """Lo que la Mesa de Partes aporta al CATÁLOGO DE PROMPTS de Qillqa (2026-11-07): un prompt especializado por perfil
    de la tipología (`punku/tipologia.yml`), con su categoría, su finalidad, los tipos documentales que atienden, lo que
    necesita del contexto y la ficha que alimenta; más el motor (prompt 26). Las entradas son las del formato
    `analisis-documental`: `variante` es el perfil. Puro salvo la lectura del YAML."""
    from punku import tipologia

    tipos_por_perfil: dict[str, list[str]] = {}
    for clave, tp in tipologia.tipos().items():
        if tp.get("perfil"):
            tipos_por_perfil.setdefault(tp["perfil"], []).append(clave)
    salida = [{"clave": "analisis-documental", "nombre": "Análisis documental (elige el perfil)",
               "categoria": "correspondencia", "finalidad": "Elige el análisis que corresponde cuando no se sabe cuál cabe.", "objeto": "recibido", "tipos_documentales": [], "necesita": ["ficha", "texto", "caso"],
               "ficha": "", "variante": "", "prompt": "prompts/06 legislativo/prompt_26_analisis_documental.md", "modulo": "entradas",
               "recomendable": False}]
    for clave, pf in tipologia.perfiles().items():
        salida.append({"clave": f"analisis-documental:{clave}", "nombre": pf.get("etiqueta", clave), "categoria": pf.get("categoria", "correspondencia"),
                       "finalidad": pf.get("finalidad", ""), "objeto": "recibido", "tipos_documentales": sorted(tipos_por_perfil.get(clave, [])),
                       "necesita": list(pf.get("necesita") or []), "ficha": pf.get("ficha") or "", "variante": clave,
                       "prompt": pf.get("prompt", ""), "modulo": "entradas", "tambien": list(pf.get("tambien") or []),
                       "establece": list(pf.get("establece") or [])})
    return salida


async def fuentes() -> list[dict]:
    """Lo que la Mesa de Partes aporta al MOTOR DE CONSOLIDADOS de Qillqa (2026-11-08; tiqsi/consolidados.py): sus fuentes
    con sus campos (recibidos, casos, acciones, análisis, enviados y respuestas)."""
    from punku import consolidados

    return await consolidados.fuentes()


async def consolidado(clave: str, filtros: list[dict] | None = None) -> list[dict]:
    """Las filas de una fuente de la Mesa de Partes para el motor de consolidados (todas; el motor filtra)."""
    from punku import consolidados

    return await consolidados.consolidado(clave, filtros)


async def agregar(clave: str, texto: str, confirmar: bool = False, extra: dict | None = None, usuario_id: int | None = None) -> dict:
    """AGREGAR a mano un registro a un consolidado escribiendo su código (2026-11-10): en las fichas de caso, un CUI (lo crea
    con los datos del MEF si no tiene ficha). Sin `confirmar` no escribe nada."""
    from punku import consolidados

    return await consolidados.agregar(clave, texto, confirmar, extra, usuario_id)


async def respuestas_por_destinatario(doc_ids) -> dict[int, dict[int, str]]:
    """{documento propio: {recibido: destinatario}}: a qué destinatario de nuestro oficio corresponde cada respuesta, por la
    misma regla (o la elección de una persona) del control «quién respondió y quién falta» (2026-11-08: el mapa dibuja cada
    respuesta saliendo del cargo de recepción de su destinatario). El destinatario es el nombre de su línea, sin la entidad."""
    from punku import puertos
    from punku.api_entradas import _cruce

    docs = []
    for i in {int(x) for x in doc_ids or () if x}:
        d = await puertos.destinatarios_de(i)
        if d is not None:
            docs.append(d)
    if not docs:
        return {}
    async with SesionPunku() as sesion:
        cruce = await _cruce(docs, sesion)
    # Las copias también (2026-11-08): su respuesta sale del cargo de esa copia.
    return {did: {r["id"]: dest["nombre"] for dest in [*c["destinatarios"], *c.get("copias", [])] for r in dest["respuestas"]}
            for did, c in cruce.items()}


async def anexos(entrada_ids) -> dict[int, list[dict]]:
    """{recibido: [{id, titulo, nombre, paginas, ruta}]}: los anexos de cada recibido, con el nombre del documento que es (el
    mapa los muestra después de su recibido, 2026-11-08)."""
    from punku.api_entradas import titulo_de_archivo
    from punku.modelos import EntradaArchivo

    ids = sorted({int(x) for x in entrada_ids or () if x})
    if not ids:
        return {}
    async with SesionPunku() as sesion:
        filas = (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id.in_(ids))
                                      .order_by(EntradaArchivo.entrada_id, EntradaArchivo.orden))).scalars().all()
    salida: dict[int, list[dict]] = {}
    for a in filas:
        salida.setdefault(a.entrada_id, []).append({
            "id": a.id, "titulo": titulo_de_archivo((a.ficha or {}).get("documento", ""), a.descripcion or "", a.nombre or ""),
            "nombre": a.nombre or "", "paginas": a.paginas, "ruta": f"/api/entradas/{a.entrada_id}/archivos/{a.id}/pdf",
            "fecha": (a.ficha or {}).get("fecha_documento", ""),
        })
    return salida


async def adjuntos(entrada_id: int) -> list[dict]:
    """[{nombre, ruta (absoluta)}]: los archivos de UN recibido tal como llegaron, para que su aviso los lleve en el grupo de
    Telegram (2026-11-09, Edison: «el aviso de un documento recibido por Mesa de Partes debería incluir los archivos que lo
    acompañan»): el principal y cada anexo, en su orden; de lo que llegó en Word, Excel u otro formato, ese original
    (el PDF es su copia para leer). Solo lo que está en disco."""
    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, int(entrada_id))
        if e is None:
            return []
        return await _adjuntos(sesion, e)


async def _adjuntos(sesion, e) -> list[dict]:
    """Los archivos de `adjuntos` de un recibido ya leído, con la sesión abierta (los usa también `ficha_completa`)."""
    from punku.modelos import EntradaArchivo

    filas = (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id)
                                  .order_by(EntradaArchivo.orden, EntradaArchivo.id))).scalars().all()
    salida: list[dict] = []
    # Con el nombre que tiene en el archivo (REC-2026-00039_OF-11-CGGP.pdf), no con el que llegó: «Oficio N° 411-2026-GRA/GR.pdf»
    # salía en Telegram como «GR.pdf» (la barra) y sin la convención (2026-11-09, Edison: «nombres no sistematizados»).
    for original, pdf in [(e.original, e.archivo), *((a.original, a.archivo) for a in filas)]:
        for rel in (original, pdf):
            ruta = svc.ruta_de(rel) if rel else None
            if ruta is not None and ruta.is_file():
                if all(x["ruta"] != str(ruta) for x in salida):
                    salida.append({"nombre": ruta.name, "ruta": str(ruta)})
                break
    return salida


# Los temas que muestran un recibido por lo que ES, además del tema que le da la Mesa de Partes (2026-11-09, Edison: «manda
# a cada tema un aviso con datos reales»): la materia (`tipo_documental`), la forma de atenderlo y la vía.
MUESTRA_POR_MATERIA = {
    "analisis-presupuestal": ("ejecucion_presupuestal", "presupuestal"),
    "inversion-cui": ("proyecto_inversion", "obra_publica"),
    "denuncias": ("denuncia", "fiscalizacion", "informe_control"),
}


def tema_de_muestra(e) -> list[str]:
    """Los temas en que un recibido sirve de muestra, del más propio al más general (puro)."""
    temas = [t for t, materias in MUESTRA_POR_MATERIA.items() if (e.tipo_documental or "") in materias]
    if e.via == "mesa_virtual" or (e.clase or "") == "solicitud":
        temas.append("atencion")                              # lo que pide la ciudadanía o el acceso a la información
    if e.estado == "archivada" and (e.atencion or "") == "conocimiento":
        temas.append("atendidos-conocimiento")
    if (e.atencion or "") == "agendar":
        temas.append("atendidos-agendados")
    if e.estado == "respondida":
        temas.append("recibidos-atendidos")
    return temas


async def muestras_chat(cuantos: int = 5000) -> dict[str, int]:
    """{tema del chat: id del recibido más reciente que va a él} entre los últimos `cuantos` (todos, en la práctica): el
    tema que le da la Mesa de Partes y los de `tema_de_muestra` (2026-11-09: los mensajes de prueba de cada tema, con datos
    reales). Solo lectura."""
    async with SesionPunku() as sesion:
        filas = (await sesion.execute(select(Entrada).order_by(Entrada.id.desc()).limit(cuantos))).scalars().all()
    salida: dict[str, int] = {}
    for e in filas:
        salida.setdefault(svc.tema_chat_de(e), e.id)
        for tema in tema_de_muestra(e):
            salida.setdefault(tema, e.id)
    return salida


# --- consulta y gestión para el bot (2026-11-10) ------------------------------------------------------------------
# El bot de la entidad (Telegram y el chat de Qillqa) consulta y gestiona lo recibido por tema. Aquí no hay regla nueva:
# cada lectura y cada cambio pasa por el servicio que ya usa la web (punku/api_analitica.py, api_entradas.py y
# api_casos.py), con su validación, sus eventos y sus avisos. Lo que no procede se rechaza con un `ValueError` cuyo
# texto se le muestra a la persona tal cual. Resolver a la persona («Rosa» → su cuenta) y confirmar en dos pasos es de
# quien llama. Eliminar un recibido no se ofrece.

# Cómo se dice un filtro en el bot → cómo se llama en la analítica.
_FILTRO_PROPIO = {"materia": "tipo_documental", "texto": "q", "vencidos": "vencidas", "canal": "via"}
ORDENES_LISTA = ("recientes", "plazo")
_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


def _numero(valor, que: str) -> int:
    """El número (mayor que cero) de un recibido, un caso o una cuenta; `que` lo nombra en el rechazo (pura)."""
    texto = "" if valor is None or isinstance(valor, bool) else str(valor).strip()
    if not svc.es_numero(texto) or int(texto) <= 0:   # «²» pasa `isdigit()` y rompe `int()` en inglés
        raise ValueError(f"{que} se indica con su número: «{valor}» no lo es.")
    return int(texto)


def _limite(valor) -> int:
    """Cuántas filas como mucho (de 1 a 5000; más de 5000 se queda en 5000); un número o el rechazo (pura)."""
    return min(_numero(valor, "El límite"), 5000)


def _diccionario(filtros, de: str) -> dict:
    """Los filtros como diccionario (None es ninguno); otra cosa, el rechazo con su texto (pura)."""
    if filtros is None:
        return {}
    if not isinstance(filtros, dict):
        raise ValueError(f"Los filtros {de} van como pares nombre y valor: «{filtros}» no lo es.")
    return dict(filtros)


def _fecha_de(valor, que: str) -> str:
    """Una fecha AAAA-MM-DD que existe en el calendario; `que` la nombra en el rechazo (pura)."""
    texto = str(valor if valor is not None else "").strip()
    try:
        if not _FECHA.fullmatch(texto):
            raise ValueError
        date.fromisoformat(texto)
    except ValueError:
        raise ValueError(f"{que}: «{valor}» no es una fecha; va como AAAA-MM-DD.") from None
    return texto


def _atencion_de(texto) -> str:
    """La clave del tipo de atención que una persona escribió: su clave o su etiqueta, sin mayúsculas ni tildes (pura)."""
    opciones = "; ".join(f"{k} ({v})" for k, v in svc.ETIQUETA_ATENCION.items())
    buscado = svc.normalizar(str(texto or ""))
    if not buscado:
        raise ValueError(f"Diga el tipo de atención. Opciones: {opciones}.")
    for clave in svc.ATENCIONES:
        if buscado in (svc.normalizar(clave), svc.normalizar(svc.ETIQUETA_ATENCION.get(clave, ""))):
            return clave
    raise ValueError(f"El tipo de atención «{texto}» no existe. Opciones: {opciones}.")


def _filtros_de(filtros: dict | None):
    """Los filtros como los dice el bot → (los de la analítica, el tema del chat, el lugar). Además de los de
    `Filtros` (punku/api_analitica.py) admite `materia` (su clave, su etiqueta o un trozo), `texto`, `vencidos`, `canal`,
    `sin_responsable`, `tema_chat` (el tema al que va el recibido) y `lugar` (un trozo del departamento, la provincia o
    el distrito). Un filtro o un valor que no existe, `ValueError` (pura salvo la lectura de la tipología)."""
    from punku import tipologia
    from punku.api_analitica import Filtros

    datos = _diccionario(filtros, "de los recibidos")
    tema = str(datos.pop("tema_chat", None) or "").strip()
    from punku import remitente as rem

    tipo_rem = str(datos.pop("tipo_remitente", None) or "").strip()
    tipo_rem = rem.tipo_de_filtro(tipo_rem) if tipo_rem else ""
    if tema and tema not in svc.TEMAS_CHAT:
        raise ValueError(f"El tema «{tema}» no es de la Mesa de Partes. Temas: {', '.join(svc.TEMAS_CHAT)}.")
    lugar = svc.normalizar(str(datos.pop("lugar", None) or ""))
    sin_responsable = svc.si_no(datos.pop("sin_responsable", False), "sin_responsable")
    for dicho, propio in _FILTRO_PROPIO.items():
        if dicho in datos:
            if propio in datos:
                raise ValueError(f"«{dicho}» y «{propio}» son el mismo filtro: mande uno solo.")
            datos[propio] = datos.pop(dicho)
            if propio in Filtros._DE_SI_NO:   # el rechazo nombra el filtro como lo dijo quien llama
                datos[propio] = svc.si_no(datos[propio], dicho)
    if sin_responsable:
        if str(datos.get("responsable") or "").strip() not in ("", "sin"):
            raise ValueError("«Sin responsable» y un responsable no van juntos: mande uno de los dos filtros.")
        datos["responsable"] = "sin"
    materia = str(datos.get("tipo_documental") or "").strip()
    if materia and materia not in tipologia.tipos():   # una clave de la tipología (también las de los datos viejos) pasa tal cual
        datos["tipo_documental"] = tipologia.resolver_materia(materia)
    return Filtros.de(datos), tema, lugar, tipo_rem


async def _listado(filtros: dict | None) -> list[dict]:
    """Los recibidos que cumplen los filtros, del más reciente al más antiguo: las filas de la analítica con sus etiquetas."""
    from punku import api_analitica as analitica

    f, tema, lugar, tipo_rem = _filtros_de(filtros)
    async with SesionPunku() as sesion:
        filas = analitica._legibles(await analitica._filas(sesion, f))
    if tema:
        filas = [x for x in filas if x["tema_chat"] == tema]
    if lugar:
        filas = [x for x in filas if lugar in svc.normalizar(f"{x['departamento']} {x['provincia']} {x['distrito']}")]
    if tipo_rem:
        filas = [x for x in filas if x["tipo_remitente"] == tipo_rem]
    return [con_temas(x) for x in filas]


def con_temas(fila: dict) -> dict:
    """La fila con el nombre de sus tipos de caso y los TEMAS del Observatorio que activan (2026-11-14; `temas` de la
    tipología): Qhawana elige con ellos qué indicadores enviar, además de lo que dice el asunto (pura)."""
    from punku import tipologia

    tipos = fila.get("caso_tipo") or []
    defs = tipologia.casos()
    return {**fila, "caso_tipo_etiqueta": [(defs.get(t) or {}).get("etiqueta", t) for t in tipos],
            "temas": tipologia.temas_de_casos(tipos)}


def _ordenadas(filas: list[dict], orden: str) -> list[dict]:
    """`recientes` (como llegan) o `plazo` (primero los que tienen plazo, el más próximo arriba) (pura)."""
    if orden not in ORDENES_LISTA:
        raise ValueError(f"El orden «{orden}» no existe. Órdenes: {', '.join(ORDENES_LISTA)}.")
    return sorted(filas, key=lambda x: (not x["plazo"], x["plazo"] or "", -x["id"])) if orden == "plazo" else filas


async def listar(filtros: dict | None = None, limite: int = 50, orden: str = "recientes") -> dict:
    """{total, items}: los recibidos que cumplen `filtros` (los de `_filtros_de`; sin filtros, todos), `limite` como mucho.
    Cada fila es la de la tabla «Registros» de la analítica (registro, documento, asunto, entidad, materia, lugar, vía,
    estado, atención, responsable, plazo, vencida, por vencer, tema del chat, casos…) con sus etiquetas. `orden`:
    «recientes» o «plazo». Solo lectura."""
    cuantos = _limite(limite)
    filas = _ordenadas(await _listado(filtros), orden)
    return {"total": len(filas), "items": filas[:cuantos]}


async def exportar_filas(filtros: dict | None = None, orden: str = "recientes") -> dict:
    """{total, columnas: [título], filas: [[valor simple]]}: TODO el listado de `listar(filtros)` con las columnas de la
    exportación de la analítica, cada celda un texto o un número (las listas, unidas con «; »; un texto que empieza como
    fórmula, «=», «+», «-» o «@», con un apóstrofo delante: `exportar.celda_segura`). Solo lectura."""
    from punku import exportar as exp
    from punku.api_analitica import COLUMNAS_REGISTROS

    filas = _ordenadas(await _listado(filtros), orden)
    return {"total": len(filas), "columnas": [titulo for _, titulo in COLUMNAS_REGISTROS],
            "filas": [[exp.celda_segura(exp._valor(x, clave)) for clave, _ in COLUMNAS_REGISTROS] for x in filas]}


async def exportar_csv(filtros: dict | None = None, orden: str = "recientes") -> dict:
    """{total, nombre, contenido (bytes)}: el listado de `listar(filtros)` en el CSV de la analítica (con BOM y punto y
    coma, el que abre bien el Excel en español), listo para adjuntar, con las celdas de `exportar_filas` (ninguna se abre
    como fórmula). Solo lectura."""
    from datetime import datetime

    from punku import exportar as exp
    from punku.api_analitica import COLUMNAS_REGISTROS

    filas = _ordenadas(await _listado(filtros), orden)
    seguras = [{clave: exp.celda_segura(exp._valor(x, clave)) for clave, _ in COLUMNAS_REGISTROS} for x in filas]
    return {"total": len(filas), "nombre": f"mesa-de-partes-{datetime.now().strftime('%Y%m%d-%H%M')}.csv",
            "contenido": exp.a_csv(COLUMNAS_REGISTROS, seguras)}


async def _ficha_completa(sesion, e) -> dict:
    """La ficha de `_ficha` (sin el texto) con lo que el bot muestra y decide: el registro, la materia, el lugar, el
    responsable por su nombre, si venció o está por vencer, la nota, la historia, sus casos con sus códigos, las acciones
    pendientes de esos casos y los archivos con su ruta."""
    from punku import api_casos, tipologia

    requiere = bool(e.requiere_atencion)
    de_casos = await api_casos.casos_de(sesion, e.id)
    acciones = await api_casos.acciones_pendientes(sesion, caso_ids=[c["id"] for c in de_casos["casos"]])
    usuarios = await puertos.nombres_de({e.responsable_id, e.creado_por, *(a.get("usuario_id") for a in e.ampliaciones or [])})
    return {
        **_ficha(e, False),
        # Entró por la mesa virtual: su remitente sigue el trámite en público (lee el `motivo_publico` de `archivar`).
        "seguimiento_publico": e.via == "mesa_virtual",
        "registro": f"REC-{e.registro_anio}-{e.registro_numero:05d}" if e.registro_numero else "",
        "etiqueta_estado": svc.ETIQUETA_ESTADO.get(e.estado, e.estado), "requiere_atencion": requiere,
        "tipo_documental": e.tipo_documental or "",
        "etiqueta_materia": tipologia.etiqueta_tipo(e.tipo_documental) if e.tipo_documental else "",
        "categoria": e.categoria or "", "referencia": e.referencia or "",
        "departamento": e.departamento or "", "provincia": e.provincia or "", "distrito": e.distrito or "",
        "responsable": usuarios.get(e.responsable_id, "") if e.responsable_id else "",
        "nota": e.nota or "", "historia": svc.historia(e, usuarios),
        "casos": de_casos["casos"], "identificadores": de_casos["identificadores"], "acciones": acciones,
        "adjuntos": await _adjuntos(sesion, e),
    }


async def ficha_completa(entrada_id: int) -> dict | None:
    """La ficha de un recibido para el bot (`_ficha_completa`), o None si no existe. Solo lectura."""
    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, _numero(entrada_id, "El recibido"))
        return await _ficha_completa(sesion, e) if e is not None else None


async def casos(filtros: dict | None = None, limite: int = 50) -> dict:
    """{total, items}: el cuadro de casos (cada uno con `n_documentos` y `n_pendientes`), del que cambió más
    recientemente al más antiguo. `filtros`: `tipo`, `estado` («abiertos», que es lo que se lista si no viaja, «todos» o
    uno), `texto`, `provincia`, `distrito`, `semaforo` y `pendientes` (solo los que tienen acciones pendientes). Solo lectura."""
    from punku import api_casos, tipologia
    from punku import casos as casos_svc

    cuantos = _limite(limite)
    datos = {"tipo": "", "estado": "abiertos", "texto": "", "provincia": "", "distrito": "", "semaforo": "", "pendientes": False}
    for clave, valor in _diccionario(filtros, "de los casos").items():
        if clave not in datos:
            raise ValueError(f"El filtro «{clave}» no existe. Filtros de los casos: {', '.join(datos)}.")
        datos[clave] = svc.si_no(valor, clave) if clave == "pendientes" else str(valor if valor is not None else "").strip()
    datos["estado"] = datos["estado"] or "abiertos"
    for clave, rotulo, permitidos in (("tipo", "El tipo de caso", ("", *tipologia.casos())),
                                      ("estado", "El estado", ("abiertos", "todos", *casos_svc.ESTADOS)),
                                      ("semaforo", "El semáforo", casos_svc.SEMAFOROS)):
        if datos[clave] not in permitidos:
            raise ValueError(f"{rotulo} «{datos[clave]}» no existe. Opciones: {', '.join(x for x in permitidos if x)}.")
    async with SesionPunku() as sesion:
        filas = await api_casos._filtrar(sesion, datos["tipo"], datos["estado"], datos["texto"], datos["provincia"],
                                         datos["distrito"], datos["semaforo"], datos["pendientes"], 5000)
    return {"total": len(filas), "items": filas[:cuantos]}


async def casos_de(entrada_id: int) -> dict | None:
    """{casos, identificadores, por_vincular, por_crear} de un recibido (lo mismo que su sección «Casos» de la web), o
    None si no existe. Solo lectura."""
    from punku import api_casos

    async with SesionPunku() as sesion:
        eid = _numero(entrada_id, "El recibido")
        if await sesion.get(Entrada, eid) is None:
            return None
        return await api_casos.casos_de(sesion, eid)


async def acciones_pendientes(responsable_id: int | None = None, entrada_id: int | None = None, limite: int = 50) -> dict:
    """{total, items}: las acciones pendientes de los casos, primero las que tienen plazo (la más próxima arriba): todas,
    las que tiene encargadas una cuenta o las de los casos de un recibido. Cada una con su caso (`caso_clave`,
    `caso_titulo`…), el nombre de su responsable y si venció. Solo lectura."""
    from punku import api_casos

    cuantos = _limite(limite)
    de_quien = None if responsable_id is None else _numero(responsable_id, "El responsable")
    async with SesionPunku() as sesion:
        de_casos = None
        if entrada_id is not None:
            eid = _numero(entrada_id, "El recibido")
            if await sesion.get(Entrada, eid) is None:
                raise ValueError("El documento recibido no existe.")
            de_casos = [c["id"] for c in (await api_casos.casos_de(sesion, eid))["casos"]]
        filas = await api_casos.acciones_pendientes(sesion, responsable_id=de_quien, caso_ids=de_casos, limite=5000)
    return {"total": len(filas), "items": filas[:cuantos]}


async def vocabulario() -> dict:
    """Las opciones que el bot ofrece y con las que valida, cada una {clave: etiqueta}: `estados`, `atenciones`, `vias`,
    `materias`, `tipos_accion` y `tipos_caso`; más `temas_chat`, `ordenes` y `filtros` (los nombres que admite `listar`),
    que son listas. Solo lectura."""
    from punku import casos as casos_svc
    from punku import tipologia
    from punku import remitente as rem
    from punku.api_analitica import ETIQUETAS_VALOR, Filtros

    return {"estados": dict(svc.ETIQUETA_ESTADO), "atenciones": dict(svc.ETIQUETA_ATENCION),
            "vias": {v: ETIQUETAS_VALOR["via"].get(v, v) for v in svc.VIAS}, "materias": tipologia.materias(),
            "tipos_accion": {t: casos_svc.ETIQUETA_ACCION.get(t, t) for t in casos_svc.TIPOS_ACCION},
            "tipos_caso": {k: (v or {}).get("etiqueta", k) for k, v in tipologia.casos().items()},
            # Los temas del Observatorio de cada tipo de caso (2026-11-14).
            "temas_caso": {k: list((v or {}).get("temas") or []) for k, v in tipologia.casos().items() if (v or {}).get("temas")},
            "temas_chat": list(svc.TEMAS_CHAT), "ordenes": list(ORDENES_LISTA),
            "tipos_remitente": {k: v for k, v in rem.ETIQUETA_TIPO.items()},
            "filtros": [*Filtros._DE_TEXTO, *Filtros._DE_SI_NO, "caso_id", *_FILTRO_PROPIO, "sin_responsable", "tema_chat", "lugar",
                        "tipo_remitente"]}


async def _quien(usuario_id) -> SimpleNamespace:
    """La cuenta que pide un cambio, si puede hacerlo: existe, está activa y no es de invitado (lo que la web comprueba
    con la sesión y `_puede_escribir`)."""
    cuenta = await puertos.identidad.cuenta(_numero(usuario_id, "Quien pide el cambio"))
    if not cuenta or not cuenta.get("activo"):
        raise ValueError("Su cuenta no existe o está desactivada: no puede cambiar lo recibido.")
    if cuenta.get("rol") == "invitado":
        raise ValueError("La cuenta de invitado solo puede consultar.")
    return SimpleNamespace(**cuenta)


async def _gestionar(entrada_id, usuario_id, paso) -> dict:
    """Un cambio de un recibido pedido por `usuario_id`: comprueba la cuenta y que el recibido existe, corre
    `paso(sesion, e, usuario)` (que llama al servicio de la web, con su commit) y devuelve la ficha completa ya
    cambiada. Todo rechazo sale como `ValueError` con el texto para la persona (el de la web, si lo dio ella)."""
    from fastapi import HTTPException

    eid = _numero(entrada_id, "El recibido")
    usuario = await _quien(usuario_id)
    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, eid)
        if e is None:
            raise ValueError("El documento recibido no existe.")
        try:
            await paso(sesion, e, usuario)
        except HTTPException as error:
            raise ValueError(str(error.detail)) from None
        return await _ficha_completa(sesion, e)


async def asignar_responsable(entrada_id: int, responsable_id: int | None, usuario_id: int) -> dict:
    """Pone (o cambia) el responsable de un recibido; con `responsable_id=None`, lo deja sin responsable. Como en la web:
    uno «nuevo» pasa a «en atención», el responsable recibe su aviso y sale el evento «entrada.asignada». Solo toca ese
    campo. → la ficha completa."""
    from punku.api_entradas import aplicar_cambio

    nuevo = None if responsable_id is None else _numero(responsable_id, "El responsable")

    async def paso(sesion, e, usuario):
        if nuevo is None and not e.responsable_id:
            raise ValueError("El recibido no tiene responsable que quitar.")
        if nuevo is not None and nuevo == e.responsable_id:
            raise ValueError("Esa persona ya es la responsable del recibido.")
        await aplicar_cambio(sesion, e, {"responsable_id": nuevo}, usuario)

    return await _gestionar(entrada_id, usuario_id, paso)


async def clasificar_atencion(entrada_id: int, atencion: str, usuario_id: int) -> dict:
    """Pone el tipo de atención de un recibido (responder, agendar, emitir opinión, interceder o para conocimiento; se
    acepta la clave o la etiqueta) y lo marca como decidido por una persona. Solo toca ese campo. → la ficha completa."""
    from punku.api_entradas import aplicar_cambio

    clave = _atencion_de(atencion)

    async def paso(sesion, e, usuario):
        await aplicar_cambio(sesion, e, {"atencion": clave, "origen_campos": {"atencion": "persona"}}, usuario)

    return await _gestionar(entrada_id, usuario_id, paso)


async def cambiar_plazo(entrada_id: int, plazo: str | None, usuario_id: int) -> dict:
    """Pone el plazo de un recibido (AAAA-MM-DD); con `plazo=None`, lo quita. Un plazo nuevo vuelve a avisar si vence.
    Solo toca ese campo. → la ficha completa."""
    from punku.api_entradas import aplicar_cambio

    nuevo = "" if plazo is None else _fecha_de(plazo, "El plazo")

    async def paso(sesion, e, usuario):
        if not nuevo and not e.plazo:
            raise ValueError("El recibido no tiene plazo que quitar.")
        await aplicar_cambio(sesion, e, {"plazo": nuevo, "origen_campos": {"plazo": "persona"}}, usuario)

    return await _gestionar(entrada_id, usuario_id, paso)


async def cambiar_materia(entrada_id: int, materia: str | None, usuario_id: int) -> dict:
    """Pone la materia de un recibido (de qué trata: su clave, su etiqueta o un trozo que solo una tenga,
    `tipologia.resolver_materia`); con `materia=None`, la quita. Queda como decidida por una persona. Solo toca ese
    campo. → la ficha completa."""
    from punku import tipologia
    from punku.api_entradas import aplicar_cambio

    clave = "" if materia is None else tipologia.resolver_materia(str(materia))

    async def paso(sesion, e, usuario):
        if not clave and not e.tipo_documental:
            raise ValueError("El recibido no tiene materia que quitar.")
        await aplicar_cambio(sesion, e, {"tipo_documental": clave}, usuario)

    return await _gestionar(entrada_id, usuario_id, paso)


# Lo que un resultado de prompt pegado NO cambia nunca, lo diga quien lo diga (2026-12-07, con la actualización de un
# recibido desde un bloque pegado): lo asignó el sistema al recibir, o lo decide una persona por su propia puerta
# (archivar, asignar, vincular, ampliar el plazo). La puerta lo rechaza aunque el llamador lo mande.
NO_DESDE_PEGADO = ("registro_anio", "registro_numero", "serie", "estado", "atencion", "expediente", "expediente_id",
                   "responsable_id", "responde_a_documento_id", "respuesta_documento_id", "fecha_recepcion", "via",
                   "requiere_atencion", "archivada_en", "respondida_en", "ampliaciones", "creado_por", "creado_en")


async def actualizar_por_pegado(entrada_id: int, campos: dict, usuario_id: int, pegado: dict | None = None,
                                de_donde: str = "un resultado de prompt pegado") -> dict:
    """Corrige la ficha de un recibido YA REGISTRADO con lo que trae un resultado de prompt, por la misma puerta que usa
    la web al volver a pegar (`aplicar_cambio`, 2026-11-17): guarda solo los campos de `campos`, deja lo del pegado
    anterior reemplazado (`pegado`: `ficha_extra`, `identificadores`, `fichas_anexos`) y anota en la nota y en la
    bitácora quién lo hizo y cuándo. Lo que el sistema asignó no se toca (`NO_DESDE_PEGADO`): si viene, se rechaza
    entero y no se escribe nada. → la ficha completa ya cambiada.

    Lo usa Qillqa por «recibidos.v1» cuando un bloque `documento-recibido` dice a qué recibido corrige
    (`app/servicios/pegado/actualizar.py`): así se actualiza en su sitio en vez de borrar el registro y subirlo de nuevo
    (2026-12-07, Edison)."""
    from punku import eventos as punku_eventos
    from punku.api_entradas import aplicar_cambio

    dados = {k: v for k, v in (campos or {}).items()}
    prohibidos = [k for k in dados if k in NO_DESDE_PEGADO]
    if prohibidos:
        raise ValueError("Esto no se cambia desde un resultado pegado: " + ", ".join(sorted(prohibidos))
                         + ". Hágalo en la Mesa de Partes.")
    if not dados:
        raise ValueError("El resultado no cambia ningún dato del recibido.")

    async def paso(sesion, e, usuario):
        quien = usuario.nombre_completo or f"cuenta {usuario.id}"
        linea = f"{svc.hoy_lima()} {quien}: ficha actualizada desde {de_donde} ({len(dados)} dato(s): {', '.join(sorted(dados))})."
        datos = {**dados, "nota": (f"{e.nota}\n" if e.nota else "") + linea}
        await aplicar_cambio(sesion, e, datos, usuario, pegado=pegado or None)
        punku_eventos.bitacora(sesion, usuario.id, "entradas",
                               f"Recibido {e.id}: ficha actualizada desde {de_donde} ({', '.join(sorted(dados))})")
        await sesion.commit()

    return await _gestionar(entrada_id, usuario_id, paso)


async def anotar(entrada_id: int, texto: str, usuario_id: int) -> dict:
    """Añade una nota de seguimiento a un recibido: una línea «AAAA-MM-DD Nombre: texto» al final de su nota, sin pisar
    lo que ya dice. Solo toca ese campo. → la ficha completa."""
    from punku.api_entradas import aplicar_cambio

    dicho = " ".join(str(texto or "").split())
    if not dicho:
        raise ValueError("Diga la nota que quiere dejar en el recibido.")
    if len(dicho) > 2000:
        raise ValueError("La nota es muy larga: 2000 caracteres como mucho.")

    async def paso(sesion, e, usuario):
        linea = f"{svc.hoy_lima()} {usuario.nombre_completo or f'cuenta {usuario.id}'}: {dicho}"
        await aplicar_cambio(sesion, e, {"nota": (f"{e.nota}\n" if e.nota else "") + linea}, usuario)

    return await _gestionar(entrada_id, usuario_id, paso)


async def archivar(entrada_id: int, usuario_id: int, motivo: str = "", motivo_publico: str = "") -> dict:
    """Archiva un recibido (atendido sin oficio, solo para conocimiento, repetido…). No borra nada: se reabre con
    `reabrir`. El `motivo` es interno: queda en su nota como «Archivada: …» y nadie de fuera lo lee. `motivo_publico`
    solo procede si el recibido entró por la mesa virtual (`ficha_completa(id)["seguimiento_publico"]`): lo lee el
    remitente en el seguimiento de su trámite y también queda en la nota (si no viaja `motivo`). Sin `motivo_publico`,
    el remitente solo ve que se archivó. → la ficha completa."""
    from punku.api_entradas import archivar_recibido

    interno, publico = (" ".join(str(x or "").split()) for x in (motivo, motivo_publico))

    async def paso(sesion, e, usuario):
        if e.estado == "archivada":
            raise ValueError("El recibido ya está archivado.")
        if publico and e.via != "mesa_virtual":
            raise ValueError("El recibido no entró por la mesa virtual: no tiene seguimiento público donde el remitente lea "
                             "el motivo. Mándelo como motivo interno.")
        await archivar_recibido(sesion, e, usuario, interno or publico, nota_publica=publico)

    return await _gestionar(entrada_id, usuario_id, paso)


async def reabrir(entrada_id: int, usuario_id: int) -> dict:
    """Reabre un recibido archivado: vuelve a «en atención» si tiene responsable o respuesta, a «nueva» si no. → la
    ficha completa."""
    from punku.api_entradas import reabrir_recibido

    async def paso(sesion, e, usuario):
        if e.estado != "archivada":
            raise ValueError("El recibido no está archivado: no hay nada que reabrir.")
        await reabrir_recibido(sesion, e, usuario)

    return await _gestionar(entrada_id, usuario_id, paso)


async def registrar_accion(caso_id: int, descripcion: str, usuario_id: int, tipo: str = "accion", plazo: str = "",
                           responsable_id: int | None = None, quien: str = "") -> dict:
    """Registra una acción, un compromiso o una solicitud en un CASO (las acciones son de los casos; las de un recibido
    son las de sus casos, `ficha_completa(id)["casos"]`), como «Añadir» de la ficha del caso: queda pendiente, con su
    línea en el historial y su aviso a quien se le encarga. → la acción (`casos.accion_dict`) con `caso_tipo`,
    `caso_clave` y `caso_titulo`."""
    from fastapi import HTTPException

    from punku import api_casos
    from punku import casos as casos_svc
    from punku.modelos import Caso

    cid = _numero(caso_id, "El caso")
    dicho = str(descripcion or "").strip()
    if len(dicho) < 2:
        raise ValueError("Diga qué hay que hacer: la acción necesita su descripción.")
    if len(dicho) > 4000:
        raise ValueError("La descripción es muy larga: 4000 caracteres como mucho.")
    if tipo not in casos_svc.TIPOS_ACCION:
        raise ValueError(f"El tipo de acción «{tipo}» no existe. Tipos: {', '.join(casos_svc.TIPOS_ACCION)}.")
    datos = api_casos.NuevaAccion(tipo=tipo, descripcion=dicho, quien=" ".join(str(quien or "").split())[:300],
                                  responsable_id=None if responsable_id is None else _numero(responsable_id, "El responsable"),
                                  plazo=_fecha_de(plazo, "El plazo") if str(plazo or "").strip() else "")
    usuario = await _quien(usuario_id)
    async with SesionPunku() as sesion:
        c = await sesion.get(Caso, cid)
        if c is None:
            raise ValueError("El caso no existe.")
        try:
            a = await api_casos.registrar_accion(sesion, c, datos, usuario)
        except HTTPException as error:
            raise ValueError(str(error.detail)) from None
        return {**casos_svc.accion_dict(a), "caso_tipo": c.tipo, "caso_clave": c.clave, "caso_titulo": c.titulo}


async def parece_escaneo(entrada_id: int) -> bool:
    """¿Hay que preguntar si el recibido llegó impreso? (2026-11-11): un PDF sin texto propio en la primera página, un nombre
    de escáner o de celular («Scan…», «IMG_…»), una foto, la pista del prompt (`indicio_impreso`) o la vía (mano, mesa de
    partes). False si ya lo confirmó una persona o si el recibido no existe. Solo lectura."""
    from punku.api_entradas import _parece_escaneo

    async with SesionPunku() as sesion:
        e = await sesion.get(Entrada, _numero(entrada_id, "El recibido"))
        if e is None or "recibido_impreso" in (e.ficha_extra or {}):
            return False
        return _parece_escaneo(e)[0]


async def confirmar_impreso(entrada_id: int, impreso: bool, usuario_id: int) -> dict:
    """Lo que confirma quien registra: ¿el documento se recibió impreso? (`impreso`: sí o no; sin respuesta es no). Lo guarda,
    recalcula el tema (solo con sí va a «En físico») y, si cambia, el aviso pasa al tema nuevo (los mensajes del chat sobre
    el recibido, al día). → la ficha completa con `tema_antes`, `tema_chat`, `tema_motivo` y `tema_cambio`."""
    from punku import temas

    valor = svc.si_no(impreso, "impreso")
    cambio: dict = {}

    async def paso(sesion, e, usuario):
        cambio.update(await temas.confirmar_impreso(sesion, e, valor, usuario.id))
        await sesion.commit()

    ficha_nueva = await _gestionar(entrada_id, usuario_id, paso)
    if cambio.get("cambio"):
        await puertos.propagar(f"entrada:{ficha_nueva['id']}")
    return {**ficha_nueva, "tema_antes": cambio.get("tema_antes", ""), "tema_motivo": cambio.get("motivo", ""),
            "tema_cambio": bool(cambio.get("cambio"))}


async def institucion_unida(desde, hacia: int, simular: bool = True) -> dict:
    """El directorio unió las instituciones `desde` en `hacia` (duplicados, 2026-11-12): los recibidos que las tienen por
    remitente y los casos que las nombran pasan a `hacia`, para no perder el vínculo. Con `simular`, solo los cuenta.
    → {entradas: [ids], casos: [ids]}. No avisa por el chat: el remitente no cambia, solo su ficha del directorio."""
    from punku.db import SesionPunku
    from punku.modelos import Caso, Entrada

    desde = [int(x) for x in desde or () if x and int(x) != int(hacia)]
    if not desde:
        return {"entradas": [], "casos": []}
    async with SesionPunku() as sesion:
        entradas = list((await sesion.execute(select(Entrada).where(Entrada.remitente_institucion_id.in_(desde)))).scalars())
        casos = list((await sesion.execute(select(Caso).where(Caso.institucion_id.in_(desde)))).scalars())
        if not simular:
            for e in entradas:
                e.remitente_institucion_id = int(hacia)
            for c in casos:
                c.institucion_id = int(hacia)
            await sesion.commit()
    return {"entradas": [e.id for e in entradas], "casos": [c.id for c in casos]}


# --- los archivos de lo recibido que ninguna fila nombra («Datos y almacenamiento» de Qillqa, 2026-11-23) ------------


def columnas_con_rutas() -> list[tuple[type, str]]:
    """[(modelo, columna)] de texto que guardan la ruta de un archivo (por su nombre: `archivo`, `original`, `ruta…`,
    `…_archivo`), en todas las tablas de Punku. Por nombre y no por lista: una tabla nueva con archivos entra sola."""
    from sqlalchemy import String, Text

    from punku.modelos import BasePunku

    salida = []
    for m in BasePunku.registry.mappers:
        for c in m.columns:
            if isinstance(c.type, (String, Text)) and (c.key in ("archivo", "original") or c.key.startswith("ruta")
                                                       or c.key.endswith("_archivo")):
                salida.append((m.class_, c.key))
    return salida


async def archivos_sin_ficha() -> dict:
    """{raiz, archivos: [{ruta, bytes, fecha, certeza, motivo}]}: lo que hay en `recibidos/` y ninguna fila de Punku nombra
    (ni en la papelera de recibidos, ni como original del OCR). Certeza «revisar» siempre: un falso huérfano sería un
    documento recibido perdido. Solo lee."""
    import asyncio
    import os
    from datetime import datetime

    from punku import archivo as arch

    nombrados: set[str] = set()
    async with SesionPunku() as sesion:
        for modelo, columna in columnas_con_rutas():
            for valor in (await sesion.execute(select(getattr(modelo, columna)).where(getattr(modelo, columna) != ""))).scalars():
                if valor:
                    nombrados |= {str(valor), arch.original_de(str(valor))}
    raiz = arch.raiz()
    base = raiz / "recibidos"

    def en_disco() -> list[dict]:
        salida = []
        for actual, _dirs, archivos in os.walk(base):
            for nombre in archivos:
                ruta = os.path.join(actual, nombre)
                rel = os.path.relpath(ruta, raiz)
                if rel in nombrados or os.path.islink(ruta):
                    continue
                st = os.stat(ruta)
                salida.append({"ruta": rel, "bytes": st.st_size, "fecha": datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(),
                               "certeza": "revisar", "motivo": "Está en la carpeta de recibidos y ninguna ficha lo nombra"})
        return salida

    return {"raiz": str(raiz), "archivos": await asyncio.to_thread(en_disco) if base.is_dir() else []}


async def almacenamiento(limite: int = 25) -> dict:
    """Lo que ocupa lo recibido, para «Datos y almacenamiento» (2026-11-30, Edison: «el tamaño de todos los archivos que
    entraron; necesitamos revisar para comprimir»): el total de `recibidos/`, el desglose por año y por rol, los envíos
    más pesados y qué conviene comprimir (`punku/almacenamiento.py`). Solo lee."""
    from punku import almacenamiento as almacen

    async with SesionPunku() as sesion:
        return await almacen.resumen(sesion, limite)


async def caducidad(hoy: str = "") -> dict:
    """QUÉ DEJÓ DE SERVIR y cuándo se va, para «Datos y almacenamiento» (2026-12-03, Edison: «las invitaciones, que se
    eliminen automáticamente… solo mantener la información realmente importante»): lo caducado, lo que caduca pronto y
    lo que una regla alcanza pero una ancla conserva (`punku/caducidad.py`). Solo lee: la pasada que escribe es la del
    manifiesto y el botón de la pantalla."""
    from punku import caducidad as cad

    async with SesionPunku() as sesion:
        return (await cad.revisar(sesion, hoy))[1]


RECIBIDOS_V1 = _Superficie("recibidos.v1", ("por_atender", "existen", "ficha", "fichas", "todas", "citables", "buscar",
                                            "archivos", "vincular", "registrar_archivo", "resumen", "caso_por_clave", "prompts",
                                            "fuentes", "consolidado", "agregar", "respuestas_por_destinatario", "anexos", "adjuntos",
                                            "muestras_chat",
                                            # Lo de recibidos/ que ninguna fila nombra (Datos y almacenamiento, 2026-11-23)
                                            # y lo que ocupa lo recibido, para revisar qué comprimir (2026-11-30), y qué
                                            # dejó de servir y cuándo se va solo (2026-12-03).
                                            "archivos_sin_ficha", "almacenamiento", "caducidad",
                                            # Consulta y gestión para el bot (2026-11-10).
                                            "listar", "exportar_filas", "exportar_csv", "ficha_completa", "casos", "casos_de",
                                            "acciones_pendientes", "vocabulario", "asignar_responsable", "clasificar_atencion",
                                            "cambiar_plazo", "cambiar_materia", "anotar", "archivar", "reabrir", "registrar_accion",
                                            # El remitente y el impreso (2026-11-11).
                                            "parece_escaneo", "confirmar_impreso",
                                            # El directorio unió instituciones repetidas (2026-11-12).
                                            "institucion_unida",
                                            # Los recibidos de un documento propio, desde Gestión documental (2026-11-12).
                                            "de_documento", "buscar_para_vincular", "vincular_documento",
                                            "desvincular_documento", "registrar_para_documento", "por_huellas",
                                            # La extracción, su mapa y los CUI de un texto (2026-11-14).
                                            "extraccion", "mencionan", "cuis_del_texto",
                                            # Los casos en el Mapa de relaciones (2026-11-14).
                                            "mapa_casos",
                                            # Un bloque pegado que CORRIGE un recibido ya registrado (2026-12-07).
                                            "actualizar_por_pegado"))
