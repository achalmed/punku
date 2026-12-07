"""Hojas infladas (2026-11-09, punku/formatos.py): un Excel con miles de columnas vacías con formato tardaba ~50 s en
leerse; se aligera una COPIA sin perder ningún valor y el original no se toca."""
from __future__ import annotations

from pathlib import Path

import pytest

from punku import formatos as f

openpyxl = pytest.importorskip("openpyxl")


def test_aligerar_hoja_quita_solo_las_vacias_de_mas():
    xml = (b'<sheetData><row r="1" spans="1:16380"><c r="A1" s="1"/><c r="B1" t="s"><v>0</v></c>'
           b'<c r="Z1" s="2"/><c r="AB1" s="2"/><c r="XFA1" s="3"/></row></sheetData>')
    salida = f.aligerar_hoja(xml)
    assert b'<c r="B1" t="s"><v>0</v></c>' in salida
    assert b'<c r="A1" s="1"/>' in salida and b'<c r="Z1" s="2"/>' in salida   # las de la misma anchura de letra quedan
    assert b"AB1" not in salida and b"XFA1" not in salida
    assert b"spans" not in salida


def test_aligerar_hoja_no_toca_lo_que_llega_a_tres_letras():
    xml = b'<row r="1"><c r="AAA1"><v>1</v></c><c r="XFA1" s="3"/></row>'
    assert f.aligerar_hoja(xml) == xml


def _libro(ruta: Path) -> None:
    from openpyxl.styles import Font

    lb = openpyxl.Workbook()
    h = lb.active
    h["A1"], h["B2"], h["C3"] = "Oficio N° 12-2026", 5, "=B2*2"
    for fila in range(1, 4):
        for col in range(800, 900):   # columnas de tres letras, vacías y con formato
            h.cell(row=fila, column=col).font = Font(bold=True)
    lb.save(ruta)


def test_aligerar_xlsx_conserva_los_valores(tmp_path, monkeypatch):
    origen = tmp_path / "inflada.xlsx"
    _libro(origen)
    monkeypatch.setattr(f, "HOJA_INFLADA", 0)
    copia = f.aligerar_xlsx(origen, tmp_path / "ligera.xlsx")
    assert copia != origen and copia.is_file()
    h = openpyxl.load_workbook(copia).active
    assert (h["A1"].value, h["B2"].value, h["C3"].value) == ("Oficio N° 12-2026", 5, "=B2*2")
    assert h.max_column < 800
    assert openpyxl.load_workbook(origen).active.max_column >= 899   # el original, intacto


def test_una_hoja_normal_no_se_copia(tmp_path):
    origen = tmp_path / "normal.xlsx"
    _libro(origen)
    assert f.aligerar_xlsx(origen, tmp_path / "ligera.xlsx") == origen
    assert not (tmp_path / "ligera.xlsx").exists()


def test_reconocer_no_convierte(tmp_path):
    origen = tmp_path / "x.xlsx"
    _libro(origen)
    assert f.reconocer(origen, "Cuadro.xlsx") == (".xlsx", "hoja")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["x.xlsx"]   # ni PDF ni copia: eso va aparte
