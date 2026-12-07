"""Pone al día lo YA REGISTRADO con el laboratorio documental (2026-11-07): el tipo documental que dicen sus señales, sus
códigos (CUI, proyecto de ley, expediente…), la huella de su contenido y, en cada anexo, su texto, su huella, su tipo y sus
códigos. Solo LLENA lo vacío: lo que puso una persona o el prompt no se toca. Después vincula por su clave a los casos que
ya existen (la regla verificable de api_casos.vincular_por_regla).

    python -m punku.laboratorio rellenar            # simula: qué llenaría en cada recibido
    python -m punku.laboratorio rellenar --aplicar  # lo hace y deja el registro para deshacer en $RESPALDOS_DIR/punku/
    python -m punku.laboratorio deshacer <registro.json> [--aplicar]

Se corre una vez tras publicar; es idempotente (una segunda pasada no encuentra nada que llenar).
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, select

from punku import duplicados as dupl
from punku import entradas as svc
from punku import identificadores as idents
from punku import tipologia


def _respaldos() -> Path:
    base = Path(os.environ.get("RESPALDOS_DIR") or Path.home() / "respaldos") / "punku"
    base.mkdir(parents=True, exist_ok=True)
    return base


async def rellenar(aplicar: bool = False) -> dict:
    from punku.api_casos import vincular_por_regla
    from punku.api_entradas import guardar_identificadores
    from punku.db import SesionPunku
    from punku.modelos import Entrada, EntradaArchivo, EntradaIdentificador

    plan: list[dict] = []
    deshacer: list[dict] = []
    async with SesionPunku() as sesion:
        entradas = (await sesion.execute(select(Entrada).order_by(Entrada.id))).scalars().all()
        for e in entradas:
            cambios: dict = {}
            principal = (e.texto or "").split("\n\n\x1e", 1)[0]
            if not e.tipo_documental:
                tipo = tipologia.proponer(principal, e.asunto or "", e.clase or "", e.documento or "")[0]
                if tipo:
                    cambios["tipo_documental"] = tipo
            if not e.texto_huella and principal:
                h = dupl.huella_texto(principal)
                if h:
                    cambios["texto_huella"] = h
            ya = {(t, v) for t, v in (await sesion.execute(select(EntradaIdentificador.tipo, EntradaIdentificador.valor)
                                                          .where(EntradaIdentificador.entrada_id == e.id,
                                                                 EntradaIdentificador.archivo_id.is_(None)))).all()}
            nuevos = [i for i in idents.extraer(principal) if (i["tipo"], i["valor"]) not in ya]
            anexos = []
            for a in (await sesion.execute(select(EntradaArchivo).where(EntradaArchivo.entrada_id == e.id))).scalars().all():
                ca: dict = {}
                if not a.texto:
                    ruta = svc.ruta_de(a.archivo)
                    t = svc.texto_pdf(ruta, 30) if ruta is not None else ""
                    if t.strip():
                        ca["texto"] = t
                texto_a = ca.get("texto") or a.texto or ""
                if not a.texto_huella and texto_a:
                    h = dupl.huella_texto(texto_a)
                    if h:
                        ca["texto_huella"] = h
                if not (a.ficha or {}).get("tipo_documental"):
                    tipo = tipologia.proponer(texto_a, a.descripcion or "", "", str((a.ficha or {}).get("documento") or ""))[0]
                    if tipo:
                        ca["tipo_documental"] = tipo
                ya_a = {(t, v) for t, v in (await sesion.execute(select(EntradaIdentificador.tipo, EntradaIdentificador.valor)
                                                                .where(EntradaIdentificador.archivo_id == a.id))).all()}
                ids_a = [i for i in idents.extraer(texto_a) if (i["tipo"], i["valor"]) not in ya_a]
                if ca or ids_a:
                    anexos.append({"archivo_id": a.id, "cambios": {k: (v[:60] + "…" if k == "texto" else v) for k, v in ca.items()},
                                   "identificadores": [f"{i['tipo']}:{i['valor']}" for i in ids_a]})
                    if aplicar:
                        deshacer.append({"tabla": "entrada_archivos", "id": a.id, "antes": {"texto": a.texto, "texto_huella": a.texto_huella,
                                                                                            "ficha": a.ficha or {}}})
                        if "texto" in ca:
                            a.texto = ca["texto"][:200_000]
                        if "texto_huella" in ca:
                            a.texto_huella = ca["texto_huella"]
                        if "tipo_documental" in ca:
                            a.ficha = {**(a.ficha or {}), "tipo_documental": ca["tipo_documental"]}
                        await guardar_identificadores(sesion, e.id, ids_a, archivo_id=a.id)
            if cambios or nuevos or anexos:
                plan.append({"id": e.id, "asunto": (e.asunto or e.documento or "")[:80], "cambios": cambios,
                             "identificadores": [f"{i['tipo']}:{i['valor']}" for i in nuevos], "anexos": anexos})
                if aplicar:
                    deshacer.append({"tabla": "entradas", "id": e.id, "antes": {"tipo_documental": e.tipo_documental,
                                                                                "texto_huella": e.texto_huella}})
                    for k, v in cambios.items():
                        setattr(e, k, v)
                    if "tipo_documental" in cambios:
                        e.origen_campos = {**(e.origen_campos or {}), "tipo_documental": "documento"}
                    await guardar_identificadores(sesion, e.id, nuevos)
        if aplicar:
            await sesion.flush()
            vinculos = 0
            for e in entradas:
                vinculos += await vincular_por_regla(sesion, e.id)
            await sesion.commit()
            registro = _respaldos() / f"laboratorio-rellenar-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
            registro.write_text(json.dumps({"filas": deshacer, "nota": "los identificadores de origen «documento» creados por "
                                            "esta pasada se quitan con «deshacer»"}, ensure_ascii=False, indent=1), encoding="utf-8")
            return {"plan": plan, "aplicado": True, "registro": str(registro), "vinculos": vinculos}
    return {"plan": plan, "aplicado": False}


async def deshacer(registro: Path, aplicar: bool = False) -> int:
    """Devuelve las columnas que la pasada llenó a como estaban y quita los identificadores de origen «documento» que
    creó (los que ya existían antes no los tenía la fila de antes: se recalculan si se vuelve a pasar)."""
    from punku.db import SesionPunku
    from punku.modelos import Entrada, EntradaArchivo, EntradaIdentificador

    datos = json.loads(registro.read_text(encoding="utf-8"))
    n = 0
    async with SesionPunku() as sesion:
        for f in datos["filas"]:
            fila = await sesion.get(Entrada if f["tabla"] == "entradas" else EntradaArchivo, f["id"])
            if fila is None:
                continue
            n += 1
            if aplicar:
                for k, v in f["antes"].items():
                    setattr(fila, k, v)
                if f["tabla"] == "entradas":
                    await sesion.execute(delete(EntradaIdentificador).where(EntradaIdentificador.entrada_id == f["id"],
                                                                            EntradaIdentificador.origen == "documento"))
        if aplicar:
            await sesion.commit()
    return n


def _principal(argv: list[str]) -> int:
    import argparse
    import asyncio

    p = argparse.ArgumentParser(prog="python -m punku.laboratorio", description="Lo ya registrado, al día con el laboratorio.")
    sub = p.add_subparsers(dest="orden", required=True)
    r = sub.add_parser("rellenar", help="llena lo vacío (simula sin --aplicar)")
    r.add_argument("--aplicar", action="store_true")
    d = sub.add_parser("deshacer", help="vuelve atrás una pasada")
    d.add_argument("registro")
    d.add_argument("--aplicar", action="store_true")
    a = p.parse_args(argv)
    if a.orden == "deshacer":
        n = asyncio.run(deshacer(Path(a.registro), a.aplicar))
        print(f"{n} filas {'devueltas' if a.aplicar else 'se devolverían (--aplicar para hacerlo)'}.")
        return 0
    r = asyncio.run(rellenar(a.aplicar))
    for x in r["plan"]:
        print(f"  n.º {x['id']:>4} {x['asunto'][:60]:<60} {x['cambios'] or ''} {' '.join(x['identificadores'])}"
              + (f" · {len(x['anexos'])} anexo(s)" if x["anexos"] else ""))
    print(f"{len(r['plan'])} recibido(s) con algo que llenar. "
          + (f"Aplicado; {r['vinculos']} vínculo(s) a casos; registro para deshacer: {r['registro']}" if r["aplicado"]
             else "Simulación: nada cambió (--aplicar para hacerlo)."))
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(_principal(sys.argv[1:]))
