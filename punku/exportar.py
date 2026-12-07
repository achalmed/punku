"""EXPORTAR lo sistematizado (2026-11-07): los cuadros a Excel o CSV con los filtros que se aplicaron, y la ficha de un caso
completa (Excel con una hoja por sección, o Markdown). Edison: «la exportación debe respetar los filtros aplicados» y
«debe ser posible exportar la información completa de una ficha».

El Excel lleva la fila de títulos fija, el ancho de cada columna a su contenido, filtros automáticos y, en una hoja
«Acerca de», qué se exportó, cuándo y con qué filtros (para que el archivo se entienda fuera de Qillqa). PURO salvo la
respuesta HTTP; lo prueba tests/test_exportar.py.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime

from fastapi.responses import Response

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _valor(fila: dict, clave: str):
    v = fila.get(clave, "")
    if isinstance(v, (list, tuple)):
        return "; ".join(str(x) for x in v)
    if isinstance(v, dict):
        return "; ".join(f"{k}: {x}" for k, x in v.items())
    return "" if v is None else v


_INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def celda_segura(v):
    """Un texto que empieza como fórmula («=», «+», «-», «@», tabulador o retorno) con un apóstrofo delante, para que la
    hoja de cálculo lo muestre y no lo ejecute (2026-11-10: el CSV que el bot adjunta lleva asuntos y remitentes que
    escribió un tercero, también por la mesa virtual pública). Los números y lo demás pasan tal cual (pura)."""
    return f"'{v}" if isinstance(v, str) and v.startswith(_INICIO_FORMULA) else v


def a_csv(columnas: list[tuple[str, str]], filas: list[dict]) -> bytes:
    """CSV con BOM y punto y coma (lo abre bien el Excel en español)."""
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";")
    w.writerow([t for _, t in columnas])
    for f in filas:
        w.writerow([_valor(f, c) for c, _ in columnas])
    return ("﻿" + salida.getvalue()).encode("utf-8")


def _hoja(libro, titulo: str, columnas: list[tuple[str, str]], filas: list[dict], primera: bool = False):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    h = libro.active if primera else libro.create_sheet()
    h.title = titulo[:31]
    h.append([t for _, t in columnas])
    for celda in h[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="5B2333")
        celda.alignment = Alignment(vertical="center", wrap_text=True)
    for f in filas:
        h.append([_valor(f, c) for c, _ in columnas])
    for i, (c, t) in enumerate(columnas, start=1):
        largo = max([len(str(t))] + [len(str(_valor(f, c))) for f in filas[:300]])
        h.column_dimensions[get_column_letter(i)].width = max(8, min(60, largo + 2))
    h.freeze_panes = "A2"
    if filas:
        h.auto_filter.ref = h.dimensions
    for fila in h.iter_rows(min_row=2):
        for celda in fila:
            celda.alignment = Alignment(vertical="top", wrap_text=isinstance(celda.value, str) and len(celda.value) > 60)
    return h


def a_xlsx(hojas: list[tuple[str, list[tuple[str, str]], list[dict]]], acerca: dict | None = None) -> bytes:
    from openpyxl import Workbook

    libro = Workbook()
    for i, (titulo, columnas, filas) in enumerate(hojas):
        _hoja(libro, titulo, columnas, filas, primera=i == 0)
    if acerca:
        _hoja(libro, "Acerca de", [("clave", "Dato"), ("valor", "Valor")],
              [{"clave": k, "valor": v} for k, v in {"Exportado": datetime.now().strftime("%Y-%m-%d %H:%M"), **acerca}.items()])
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def respuesta(formato: str, nombre: str, titulo: str, columnas: list[tuple[str, str]], filas: list[dict],
              acerca: dict | None = None) -> Response:
    if formato == "csv":
        return Response(a_csv(columnas, filas), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{nombre}.csv"'})
    return Response(a_xlsx([(titulo, columnas, filas)], {"Registros": len(filas), **(acerca or {})}), media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="{nombre}.xlsx"'})


def _ficha_filas(f: dict) -> list[dict]:
    filas = [{"campo": "Tipo", "valor": f.get("tipo_etiqueta")}, {"campo": "Clave", "valor": f.get("clave")},
             {"campo": "Título", "valor": f.get("titulo")}, {"campo": "Entidad", "valor": f.get("entidad")},
             {"campo": "Ubicación", "valor": ", ".join(x for x in (f.get("distrito"), f.get("provincia"), f.get("departamento")) if x)},
             {"campo": "Estado (de la entidad)", "valor": f.get("estado")}, {"campo": "Semáforo", "valor": f.get("semaforo")},
             {"campo": "Situación oficial", "valor": f.get("situacion")}, {"campo": "Fuente de la situación", "valor": f.get("situacion_fuente")}]
    for clave, etiqueta in (f.get("campos") or {}).items():
        filas.append({"campo": etiqueta, "valor": (f.get("datos") or {}).get(clave, "")})
    filas += [{"campo": "Resumen", "valor": f.get("resumen")}, {"campo": "Nota", "valor": f.get("nota")}]
    return filas


def caso_xlsx(f: dict, nombre: str) -> Response:
    hojas = [
        ("Ficha", [("campo", "Campo"), ("valor", "Valor")], _ficha_filas(f)),
        ("Documentos", [("fecha", "Fecha"), ("ref", "Referencia"), ("rol", "Rol"), ("titulo", "Documento"), ("detalle", "Detalle"),
                        ("resumen", "Resumen"), ("origen", "Vinculado por"), ("motivo", "Motivo")], f.get("documentos") or []),
        ("Acciones", [("tipo_etiqueta", "Tipo"), ("descripcion", "Descripción"), ("quien", "Quién"), ("responsable", "Responsable"),
                      ("plazo", "Plazo"), ("estado", "Estado"), ("fuente_ref", "Fuente"), ("origen", "Origen")], f.get("acciones") or []),
        ("Análisis", [("creado_en", "Fecha"), ("perfil_etiqueta", "Perfil"), ("estado", "Estado"), ("resumen", "Resumen"),
                      ("usuario", "Por")], f.get("analisis") or []),
        ("Historial", [("creado_en", "Cuándo"), ("campo", "Campo"), ("antes", "Antes"), ("despues", "Después"), ("fuente", "Fuente"),
                       ("usuario", "Quién")], f.get("historial") or []),
    ]
    return Response(a_xlsx(hojas, {"Caso": f"{f.get('tipo_etiqueta')} {f.get('clave') or ''}".strip(), "Título": f.get("titulo")}),
                    media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{nombre}.xlsx"'})


def caso_markdown(f: dict) -> str:
    l = [f"# {f.get('titulo') or 'Caso'}", "", f"**{f.get('tipo_etiqueta')}**" + (f" · clave {f['clave']}" if f.get("clave") else ""), ""]
    for x in _ficha_filas(f)[3:]:
        if x["valor"]:
            l.append(f"- **{x['campo']}**: {x['valor']}")
    l += ["", "## Documentos", ""]
    l += [f"- {d.get('fecha') or 's/f'} · {d.get('titulo')} ({d.get('rol')}) — {d.get('detalle')}" for d in f.get("documentos") or []] or ["- Ninguno."]
    l += ["", "## Acciones", ""]
    l += [f"- [{'x' if a['estado'] == 'hecha' else ' '}] {a['tipo_etiqueta']}: {a['descripcion']}"
          + (f" (plazo {a['plazo']})" if a.get("plazo") else "") + (f" — {a['estado']}" if a["estado"] == "descartada" else "")
          for a in f.get("acciones") or []] or ["- Ninguna."]
    if f.get("analisis"):
        l += ["", "## Análisis", ""]
        l += [f"- {a.get('creado_en', '')[:10]} · {a['perfil_etiqueta']} ({a['estado']}): {a.get('resumen', '')}" for a in f["analisis"]]
    return "\n".join(l) + "\n"
