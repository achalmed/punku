"""LA RECLASIFICACIÓN DE LO YA REGISTRADO EN LOS TIPOS DE CASO (2026-11-14, Edison: «ampliar los tipos de las Fichas de caso
con todos los que le sirvan al despacho los próximos cinco años»; qillqa docs/plataforma/propuesta-tipos-de-caso.md).

Los recibidos que no están en ningún caso (o solo en uno «general») pasan por la regla que propone el caso
(`casos.proponer_casos`): a qué tipo irían, con qué clave y por qué. Por omisión SIMULA: no escribe nada y devuelve el
informe. Con `aplicar` (un administrador, y en producción con el «sí» de Edison y un respaldo de la base antes) crea las
fichas que faltan y suma cada recibido a la suya, con origen «regla» y su motivo en el historial; nada se borra ni se
mueve de otro caso.

- `filas(entradas, ...)`: la propuesta de cada recibido (pura).
- `grupos(filas)`: qué recibidos van a la misma ficha (pura): los de un tipo con clave, a la de su clave; los de un tipo sin
  clave, uno por ficha salvo los del mismo envío (el mismo registro del STD), que van juntos.
- `reclasificar(sesion, aplicar, usuario_id)`: lo anterior sobre la base.

Lo puro lo prueba tests/test_tipos_de_caso.py.
"""
from __future__ import annotations

from collections import Counter

from punku import casos as svc
from punku import tipologia


def fila(e, propuestas: list[dict], existentes: dict[tuple[str, str], int], codigo: str) -> dict:
    """La fila del informe de un recibido (pura): su propuesta principal, si la ficha ya existe y las demás que caben."""
    principal = propuestas[0] if propuestas else None
    caso_id = existentes.get((principal["tipo"], principal["clave"])) if principal and principal["clave"] else None
    return {"id": e.id, "codigo": codigo, "asunto": e.asunto or "", "remitente": e.remitente or "",
            "std_numero": e.std_numero or "", "tipo": principal["tipo"] if principal else "",
            "etiqueta": principal["etiqueta"] if principal else "", "clave": principal["clave"] if principal else "",
            "motivo": principal["motivo"] if principal else "ninguna señal basta: queda sin caso (agenda, cortesía o asunto sin tipo)",
            "fuente": principal["fuente"] if principal else "", "puntos": principal["puntos"] if principal else 0,
            "accion": ("vincular" if caso_id else "crear") if principal else "", "caso_id": caso_id,
            "tambien": [{k: p[k] for k in ("tipo", "etiqueta", "clave", "motivo")} for p in propuestas[1:]]}


def grupos(filas: list[dict]) -> list[dict]:
    """Las fichas que resultan (pura): [{tipo, clave, caso_id, ids}] en el orden en que aparecen."""
    salida: dict[tuple, dict] = {}
    for f in filas:
        if not f["tipo"]:
            continue
        if f["clave"]:
            llave = (f["tipo"], "clave", f["clave"])
        elif f["std_numero"]:
            llave = (f["tipo"], "std", f["std_numero"])
        else:
            llave = (f["tipo"], "recibido", str(f["id"]))
        g = salida.setdefault(llave, {"tipo": f["tipo"], "clave": f["clave"], "caso_id": f["caso_id"], "ids": []})
        g["ids"].append(f["id"])
    return list(salida.values())


def resumen(filas: list[dict], grupos_: list[dict]) -> dict:
    """Las cuentas del informe (pura): por tipo, cuántos recibidos, cuántas fichas nuevas y cuántas que ya existían."""
    por_tipo = Counter(f["tipo"] or "sin_caso" for f in filas)
    etiquetas = {k: (v or {}).get("etiqueta", k) for k, v in tipologia.casos().items()}
    return {"por_tipo": [{"tipo": t, "etiqueta": etiquetas.get(t, "Sin caso"), "recibidos": n,
                          "fichas_nuevas": sum(1 for g in grupos_ if g["tipo"] == t and not g["caso_id"]),
                          "fichas_existentes": sum(1 for g in grupos_ if g["tipo"] == t and g["caso_id"])}
                         for t, n in por_tipo.most_common()],
            "con_propuesta": sum(1 for f in filas if f["tipo"]), "sin_propuesta": sum(1 for f in filas if not f["tipo"]),
            "fichas_nuevas": sum(1 for g in grupos_ if not g["caso_id"]),
            "vinculos": sum(len(g["ids"]) for g in grupos_)}


async def reclasificar(sesion, aplicar: bool = False, usuario_id: int | None = None) -> dict:
    """{total, aplicado, resumen, filas, creados, vinculados}: los recibidos sin caso (o solo en «general») con la regla
    nueva. Por omisión no escribe; con `aplicar`, crea las fichas y los vínculos (sin commit: lo hace quien llama) y deja
    constancia en la bitácora. `creados` y `vinculados` son los ids de lo escrito: con ellos se deshace."""
    from sqlalchemy import select

    from punku import api_casos
    from punku import archivo as arch
    from punku import eventos
    from punku.modelos import Caso, CasoHistorial, CasoVinculo, Entrada, EntradaArchivo

    entradas = (await sesion.execute(select(Entrada).where(Entrada.unida_a.is_(None)).order_by(Entrada.id))).scalars().all()
    # Los tipos de caso en que ya está cada recibido (por él o por uno de sus archivos).
    de_archivo = dict((await sesion.execute(select(EntradaArchivo.id, EntradaArchivo.entrada_id))).all())
    tipos_de: dict[int, set[str]] = {}
    for ref, tipo in (await sesion.execute(select(CasoVinculo.ref, Caso.tipo).join(Caso, Caso.id == CasoVinculo.caso_id))).all():
        clase, _, num = ref.partition(":")
        eid = int(num) if clase == "entrada" and num.isdigit() else de_archivo.get(int(num)) if clase == "archivo" and num.isdigit() else None
        if eid:
            tipos_de.setdefault(eid, set()).add(tipo)
    existentes = await api_casos.casos_existentes(sesion)
    filas = []
    for e in entradas:
        ya = tipos_de.get(e.id, set())
        if ya - {"general"}:
            continue
        propuestas = await api_casos.propuestas_de(sesion, e, ya)
        codigo = arch.texto_registro(e.registro_anio, e.registro_numero) if e.registro_numero else f"n.º {e.id}"
        filas.append(fila(e, propuestas, existentes, codigo))
    gs = grupos(filas)
    creados, vinculados = [], []
    if aplicar:
        por_id = {e.id: e for e in entradas}
        motivo_de = {f["id"]: f["motivo"] for f in filas}
        for g in gs:
            c = await sesion.get(Caso, g["caso_id"]) if g["caso_id"] else None
            if c is None:
                primero = por_id[g["ids"][0]]
                asuntos = [{"asunto": por_id[i].asunto or por_id[i].documento or ""} for i in g["ids"]]
                c = Caso(tipo=g["tipo"], clave=svc.normalizar_clave(g["tipo"], g["clave"]),
                         titulo=svc.titulo_sugerido(g["tipo"], g["clave"], asuntos) if g["clave"] else (primero.asunto or primero.documento or "")[:300],
                         # La entidad que escribe (su institución), no la persona que firma, si se sabe.
                         entidad=(str((primero.ficha_extra or {}).get("remitente_institucion") or "") or primero.remitente or "")[:300],
                         institucion_id=primero.remitente_institucion_id,
                         departamento=primero.departamento or "", provincia=primero.provincia or "", distrito=primero.distrito or "",
                         creado_por=usuario_id)
                sesion.add(c)
                await sesion.flush()
                sesion.add(CasoHistorial(caso_id=c.id, campo="creado", despues=c.titulo, fuente="regla", usuario_id=usuario_id))
                creados.append(c.id)
            for eid in g["ids"]:
                v = await api_casos._vincular(sesion, c, f"entrada:{eid}", "documento", "regla",
                                              f"reclasificación 2026-11-14: {motivo_de[eid]}", usuario_id)
                if v is not None:
                    await sesion.flush()
                    vinculados.append(v.id)
        eventos.bitacora(sesion, usuario_id, "casos",
                         f"Recibidos reclasificados en los tipos de caso de 2026-11-14: {len(creados)} fichas nuevas, "
                         f"{len(vinculados)} vínculos")
    return {"total": len(filas), "aplicado": aplicar, "resumen": resumen(filas, gs), "filas": filas, "grupos": gs,
            "creados": creados, "vinculados": vinculados}
