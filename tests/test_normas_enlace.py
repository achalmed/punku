"""La norma que ya está en la biblioteca Calibre se guarda como enlace duro (2026-11-18): cero espacio, los mismos bytes,
y nada escribe dentro del archivo enlazado (el OCR lo salta; reemplazar suelta el enlace sin tocar el libro)."""
import hashlib
import os

import pytest

from punku import api_entradas as api
from punku import archivo as arch
from punku import puertos

PERUANO = "NORMAS LEGALES\nEl Peruano\nPODER LEGISLATIVO\nLEY Nº 32568\nLA PRESIDENTA DE LA REPÚBLICA\n"


@pytest.fixture()
def disco(tmp_path, monkeypatch):
    """Una raíz documental y una «biblioteca» con la ley, en el mismo disco."""
    from punku import config as cfg

    monkeypatch.setattr(cfg, "raiz", lambda: tmp_path / "docs")
    (tmp_path / "docs" / "recibidos").mkdir(parents=True)
    libro = tmp_path / "biblioteca" / "Congreso" / "Ley 32568 (10)" / "ley.pdf"
    libro.parent.mkdir(parents=True)
    libro.write_bytes(b"%PDF-1.7 la ley 32568 de El Peruano")
    return libro


class _Biblioteca:
    """«biblioteca.v1» de mentira: lo que daría Qillqa (servicios/biblioteca.py)."""

    def __init__(self, libro):
        self.libro, self.pedidos = libro, []

    def norma(self, clave, sha256="", tamano=0):
        self.pedidos.append(clave)
        if clave != "ley_32568":
            return []
        mismo = hashlib.sha256(self.libro.read_bytes()).hexdigest() == sha256
        return [{"calibre_id": 10, "titulo": "Ley N.° 32568", "ruta": str(self.libro), "identico": mismo,
                 "por": "huella" if mismo else "identificador"}]

    def pdf(self, calibre_id):
        return {"calibre_id": 10, "titulo": "Ley N.° 32568", "ruta": str(self.libro)} if calibre_id == 10 else None


def _con_biblioteca(monkeypatch, b):
    monkeypatch.setattr(puertos, "opcional", lambda nombre: b if nombre == "biblioteca.v1" else None)


def test_enlazar_no_ocupa_espacio_ni_toca_la_biblioteca(disco):
    antes = disco.read_bytes()
    rel = arch.enlazar_a(disco, "recibidos/2026/REC-2026-00001/ADJ-1.pdf")
    enlace = arch.raiz() / rel
    assert enlace.read_bytes() == antes and os.path.samefile(enlace, disco)
    assert arch.enlazado(enlace) and arch.enlazado(disco) and disco.stat().st_nlink == 2
    # Otro con el mismo nombre no pisa al primero.
    assert arch.enlazar_a(disco, "recibidos/2026/REC-2026-00001/ADJ-1.pdf") != rel
    assert arch.por_que_no_enlazar(disco) == ""
    assert "no está" in arch.por_que_no_enlazar(disco.parent / "otro.pdf")


def test_otro_disco_no_se_enlaza_y_se_dice_por_que(disco, monkeypatch):
    real = os.stat

    class Otro:
        def __init__(self, st):
            self.st = st

        def __getattr__(self, k):
            return 999999 if k == "st_dev" else getattr(self.st, k)

    monkeypatch.setattr(arch.Path, "stat", lambda self, **kw: Otro(real(self)) if "biblioteca" in str(self) else real(self))
    assert "discos distintos" in arch.por_que_no_enlazar(disco)


def test_reemplazar_suelta_el_enlace_y_el_libro_queda_igual(disco, tmp_path):
    antes = disco.read_bytes()
    enlace = arch.raiz() / arch.enlazar_a(disco, "recibidos/2026/REC-2026-00001/ADJ-1.pdf")
    nuevo = tmp_path / "nuevo.pdf"
    nuevo.write_bytes(b"%PDF-1.7 lo que dejo el OCR o separar")
    arch.reemplazar(nuevo, enlace)
    assert enlace.read_bytes() == b"%PDF-1.7 lo que dejo el OCR o separar"
    assert disco.read_bytes() == antes and disco.stat().st_nlink == 1 and not arch.enlazado(enlace)
    assert not list(enlace.parent.glob(".~reemplazo-*"))


def test_el_ocr_salta_lo_enlazado(disco, monkeypatch):
    rel = arch.enlazar_a(disco, "recibidos/2026/REC-2026-00001/ADJ-1.pdf")
    monkeypatch.setattr(arch, "hay_ocr", lambda: True)
    monkeypatch.setattr(arch, "necesita_ocr", lambda ruta: True)   # aunque pareciera un escaneo
    llamado = []
    monkeypatch.setattr(arch.subprocess, "run", lambda *a, **k: llamado.append(a))
    assert arch.ocr_en_sitio(rel) is False and not llamado
    assert not (arch.raiz() / rel).parent.joinpath(".original").exists()


def test_el_analisis_busca_solo_las_normas(disco, monkeypatch):
    b = _Biblioteca(disco)
    _con_biblioteca(monkeypatch, b)
    sha = hashlib.sha256(disco.read_bytes()).hexdigest()
    norma, libros = api.norma_y_biblioteca("LEY 32568 -EL PERUANO.PDF", PERUANO, sha, disco.stat().st_size)
    assert norma["clave"] == "ley_32568"
    assert libros == [{"calibre_id": 10, "titulo": "Ley N.° 32568", "identico": True, "por": "huella", "enlazable": True, "motivo": ""}]
    # La ruta del disco no sale a la web.
    assert "ruta" not in libros[0]
    # Otros bytes: la misma norma, no idéntica (la persona elige).
    assert api.norma_y_biblioteca("LEY 32568 -EL PERUANO.PDF", PERUANO, "0" * 64, 10)[1][0]["identico"] is False
    # Un oficio no es una norma: ni se pregunta a la biblioteca.
    b.pedidos.clear()
    assert api.norma_y_biblioteca("OFICIO 031-2026.pdf", "OFICIO N° 031-2026\nRef.: Ley N° 32568, que autoriza...", "", 0) == (None, [])
    assert b.pedidos == []


def test_sin_biblioteca_todo_sigue_igual(disco, monkeypatch):
    _con_biblioteca(monkeypatch, None)
    norma, libros = api.norma_y_biblioteca("LEY 32568 -EL PERUANO.PDF", PERUANO, "", 0)
    assert norma["clave"] == "ley_32568" and libros == []
    p = api.Parte(disco, "LEY 32568.pdf", calibre_id=10)
    assert api._libro_para_enlazar(p) == (None, "", "La biblioteca no tiene el PDF del libro 10 (o no está disponible): se guardó la copia recibida.")


def test_la_ruta_del_libro_la_da_la_biblioteca(disco, monkeypatch):
    _con_biblioteca(monkeypatch, _Biblioteca(disco))
    assert api._libro_para_enlazar(api.Parte(disco, "x.pdf", calibre_id=10)) == (disco, "Ley N.° 32568", "")
    # Sin libro elegido, o un original que no llegó en PDF, no se enlaza.
    assert api._libro_para_enlazar(api.Parte(disco, "x.pdf")) == (None, "", "")
    assert api._libro_para_enlazar(api.Parte(disco, "x.pdf", original=disco, formato="docx", calibre_id=10))[0] is None
