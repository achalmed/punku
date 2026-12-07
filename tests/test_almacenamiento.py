"""LO QUE OCUPA LO RECIBIDO (2026-11-30, punku/almacenamiento.py): el texto del tamaño, qué es cada archivo según su
ruta, el recuento por año, por tipo y por envío, lo que no ocupa (un enlace duro) y qué conviene comprimir.

Sin base de datos: las funciones son puras y el recorrido de disco se prueba con una carpeta de prueba."""
import os

from punku import almacenamiento as alm


# --- el texto del tamaño ---------------------------------------------------------------------------------------


def test_el_peso_se_dice_igual_en_todas_partes():
    assert alm.peso(0) == "0 KB"                       # no está en disco: no se dice «1 KB»
    assert alm.peso(-1) == "0 KB"
    assert alm.peso(900) == "1 KB"
    assert alm.peso(1024) == "1 KB"
    assert alm.peso(640 * 1024) == "640 KB"
    assert alm.peso(1024 * 1024) == "1.0 MB"
    assert alm.peso(3 * 1024 * 1024 // 2) == "1.5 MB"


def test_el_cargo_de_la_mesa_virtual_dice_el_peso_con_el_mismo_texto():
    """Un solo formateador en todo Punku: el cargo lo pide a este módulo (punku/cargo_pdf.py)."""
    from punku.cargo_pdf import _peso

    assert _peso(2 * 1024 * 1024) == alm.peso(2 * 1024 * 1024) == "2.0 MB"


# --- qué es cada archivo y dónde está --------------------------------------------------------------------------


def test_la_ruta_dice_que_es_cada_archivo():
    assert alm.rol_de("recibidos/2026/11/REC-2026-00012/REC202600012_OF-411-GRA.pdf") == "principal"
    assert alm.rol_de("recibidos/2026/11/REC-2026-00012/ADJ-REC202600012_01_INF-108.pdf") == "anexo"
    assert alm.rol_de("recibidos/2026/03/MPV-2026-00001/SUB-MPV202600001_01_dni.pdf") == "subsanacion"
    assert alm.rol_de("recibidos/2026/03/MPV-2026-00001/RESP-MPV202600001_carta.pdf") == "respuesta"
    assert alm.rol_de("recibidos/2026/11/REC-2026-00012/VER-REC202600012_foliado.pdf") == "version"
    assert alm.rol_de("recibidos/2026/11/REC-2026-00012/.original/REC202600012_OF-411-GRA.pdf") == "original"
    assert alm.rol_de("recibidos/.papelera/2026-11-02_88/x.pdf") == "papelera"


def test_la_ruta_dice_el_ano_el_mes_y_el_envio():
    assert alm.ubicacion_de("recibidos/2026/11/REC-2026-00012/x.pdf") == ("2026", "11", "REC-2026-00012")
    # Lo de antes del 2026-11-21 no tiene mes en la ruta y sigue contando por su año (punku/archivo.py carpeta_de).
    assert alm.ubicacion_de("recibidos/2026/REC-2026-00012/x.pdf") == ("2026", "", "REC-2026-00012")
    # El original cuelga del envío: cuenta en el mismo.
    assert alm.ubicacion_de("recibidos/2026/11/REC-2026-00012/.original/x.pdf") == ("2026", "11", "REC-2026-00012")
    # La papelera y lo que no sigue la convención no tienen año ni envío.
    assert alm.ubicacion_de("recibidos/.papelera/2026-11-02_88/x.pdf") == ("", "", "")
    assert alm.ubicacion_de("recibidos/sin-numero/raro/x.pdf") == ("", "", "")
    assert alm.ubicacion_de("otra/carpeta/x.pdf") == ("", "", "")


# --- el recuento -----------------------------------------------------------------------------------------------


def un_mega(n: float = 1) -> int:
    return int(n * 1024 * 1024)


def test_el_total_suma_lo_que_ocupa_y_deja_fuera_lo_enlazado():
    """La norma que ya estaba en la biblioteca Calibre son los MISMOS bytes del libro: no ocupa espacio propio."""
    r = alm.agregar([
        alm.Trozo("recibidos/2026/11/REC-2026-00012/a.pdf", un_mega(2)),
        alm.Trozo("recibidos/2026/11/REC-2026-00012/ADJ-REC202600012_01_ley.pdf", un_mega(8), enlaces=2),
    ])
    assert r["bytes"] == un_mega(2) and r["peso"] == "2.0 MB" and r["archivos"] == 1
    assert r["enlazado"] == {"archivos": 1, "bytes": un_mega(8), "peso": "8.0 MB"}


def test_el_recuento_por_ano_por_tipo_y_por_envio():
    r = alm.agregar([
        alm.Trozo("recibidos/2026/11/REC-2026-00012/a.pdf", un_mega(1)),
        alm.Trozo("recibidos/2026/11/REC-2026-00012/ADJ-REC202600012_01_inf.pdf", un_mega(3)),
        alm.Trozo("recibidos/2025/02/REC-2025-00004/b.pdf", un_mega(5)),
    ])
    assert r["bytes"] == un_mega(9)
    assert r["por_anio"] == [
        {"archivos": 2, "bytes": un_mega(4), "peso": "4.0 MB", "anio": "2026"},
        {"archivos": 1, "bytes": un_mega(5), "peso": "5.0 MB", "anio": "2025"},
    ]
    assert r["por_rol"]["principal"]["bytes"] == un_mega(6)
    assert r["por_rol"]["anexo"]["bytes"] == un_mega(3)
    # Los envíos, del más pesado al menos pesado.
    assert [x["envio"] for x in r["envios"]] == ["REC-2025-00004", "REC-2026-00012"]
    assert r["envios_total"] == 2


def test_lo_que_conviene_comprimir_y_por_que():
    trozos = [
        # Un escaneo: muchos bytes por página.
        alm.Trozo("recibidos/2026/11/REC-2026-00012/a.pdf", un_mega(6), paginas=2),
        # Un PDF de texto, aunque sea grande, no se sugiere: pesa poco por página.
        alm.Trozo("recibidos/2026/11/REC-2026-00013/b.pdf", un_mega(6), paginas=400),
        # El original de antes del OCR: una copia completa.
        alm.Trozo("recibidos/2026/11/REC-2026-00012/.original/a.pdf", un_mega(4)),
        # Una imagen pesada y otra que no lo es.
        alm.Trozo("recibidos/2026/11/REC-2026-00014/foto.jpg", un_mega(3)),
        alm.Trozo("recibidos/2026/11/REC-2026-00014/chica.png", 40 * 1024),
        # Lo eliminado, que se borra solo a los 30 días.
        alm.Trozo("recibidos/.papelera/2026-11-02_88/c.pdf", un_mega(2)),
    ]
    por_motivo = {s["motivo"]: s for s in alm.agregar(trozos)["para_comprimir"]}
    assert set(por_motivo) == {"escaneo", "original", "imagen", "papelera"}
    assert por_motivo["escaneo"]["bytes"] == un_mega(6) and por_motivo["escaneo"]["archivos"] == 1
    assert por_motivo["original"]["bytes"] == un_mega(4)
    assert por_motivo["imagen"]["bytes"] == un_mega(3)
    assert por_motivo["papelera"]["bytes"] == un_mega(2)
    assert por_motivo["original"]["ejemplos"][0]["ruta"].endswith(".original/a.pdf")
    # El motivo se explica con palabras, no con una clave, y nombra los DOS originales que hay en `.original/`:
    # el PDF de antes del OCR y el archivo que no llegó en PDF (2026-11-30, el recorrido en el verde lo destapó).
    texto = por_motivo["original"]["texto"]
    assert "OCR" in texto and "PDF" in texto
    # No invita a recodificarlos: son la constancia de lo que llegó.
    assert "constancia" in texto


def test_un_pdf_sin_paginas_conocidas_no_se_sugiere_como_escaneo():
    """Sin páginas no se sabe cuánto pesa cada una: no se inventa un motivo."""
    assert alm.motivos_de(alm.Trozo("recibidos/2026/11/REC-2026-00012/a.pdf", un_mega(9))) == []


def test_sin_nada_recibido_el_resumen_no_falla():
    r = alm.agregar([])
    assert r["bytes"] == 0 and r["peso"] == "0 KB" and r["archivos"] == 0
    assert r["por_anio"] == [] and r["envios"] == [] and r["para_comprimir"] == []


# --- el recorrido del disco ------------------------------------------------------------------------------------


def test_el_recorrido_pesa_lo_que_hay_y_salta_los_enlaces_simbolicos(tmp_path):
    envio = tmp_path / "recibidos" / "2026" / "11" / "REC-2026-00012"
    envio.mkdir(parents=True)
    (envio / "REC202600012_OF.pdf").write_bytes(b"x" * 2048)
    (envio / ".original").mkdir()
    (envio / ".original" / "REC202600012_OF.pdf").write_bytes(b"y" * 4096)
    # El caso real de un enlace duro: la norma vive en la biblioteca Calibre (FUERA de recibidos) y el anexo es otro
    # nombre de esos mismos bytes, así que no ocupa espacio propio (2026-11-18).
    biblioteca = tmp_path / "biblioteca"
    biblioteca.mkdir()
    (biblioteca / "ley.pdf").write_bytes(b"z" * 9000)
    os.link(biblioteca / "ley.pdf", envio / "ADJ-REC202600012_01_ley.pdf")
    # Un enlace simbólico no se cuenta (no es un archivo de lo recibido).
    (envio / "atajo.pdf").symlink_to(envio / "REC202600012_OF.pdf")

    trozos = alm._en_disco(tmp_path / "recibidos", tmp_path)
    # El original se llama igual que el principal a propósito (vive en su `.original/`): la clave es la ruta.
    por_ruta = {t.ruta: t for t in trozos}
    base = "recibidos/2026/11/REC-2026-00012"
    assert f"{base}/atajo.pdf" not in por_ruta
    assert por_ruta[f"{base}/REC202600012_OF.pdf"].bytes == 2048
    assert por_ruta[f"{base}/.original/REC202600012_OF.pdf"].bytes == 4096
    assert por_ruta[f"{base}/ADJ-REC202600012_01_ley.pdf"].enlazado

    r = alm.agregar(trozos)
    assert r["bytes"] == 2048 + 4096                       # el principal y su original de antes del OCR
    assert r["enlazado"] == {"archivos": 1, "bytes": 9000, "peso": "9 KB"}
    assert r["por_rol"]["original"]["bytes"] == 4096
    assert r["envios"][0]["envio"] == "REC-2026-00012"


def test_un_archivo_con_dos_nombres_dentro_de_recibidos_se_cuenta_una_vez(tmp_path):
    """Dos nombres del mismo inodo no ocupan el doble: se cuenta uno (su inodo)."""
    envio = tmp_path / "recibidos" / "2026" / "11" / "REC-2026-00012"
    envio.mkdir(parents=True)
    (envio / "a.pdf").write_bytes(b"x" * 3000)
    os.link(envio / "a.pdf", envio / "b.pdf")
    r = alm.agregar(alm._en_disco(tmp_path / "recibidos", tmp_path))
    assert r["bytes"] + r["enlazado"]["bytes"] == 3000


# --- cómo se pide y quién lo ofrece ------------------------------------------------------------------------------


def test_la_ruta_del_resumen_va_antes_de_la_ficha_de_un_recibido():
    """`/api/entradas/almacenamiento` es una ruta FIJA: si quedara después de `/{eid}`, la ficha se la comería."""
    from punku import api_entradas

    caminos = [r.path for r in api_entradas.router.routes]
    assert "/api/entradas/almacenamiento" in caminos
    assert caminos.index("/api/entradas/almacenamiento") < caminos.index("/api/entradas/{eid}")


def test_el_contrato_lo_ofrece_y_sigue_sin_ofrecer_borrar():
    """«Datos y almacenamiento» de Qillqa lo pide por «recibidos.v1», no entrando a la base de Punku."""
    import asyncio

    from punku import contrato

    ofrecidas = dir(contrato.RECIBIDOS_V1)
    assert "almacenamiento" in ofrecidas and asyncio.iscoroutinefunction(contrato.RECIBIDOS_V1.almacenamiento)
    assert not any("comprim" in n for n in ofrecidas)      # medir sí; comprimir no lo hace Punku


def test_el_peso_de_la_ficha_es_el_de_disco_y_dice_cuando_falta(tmp_path, monkeypatch):
    """El tamaño que muestra la ficha sale del disco: el de la base se queda atrás cuando el OCR reescribe el PDF."""
    import asyncio

    from punku import api_entradas
    from punku import archivo as arch

    (tmp_path / "crecido.pdf").write_bytes(b"x" * 9000)
    enlazado = tmp_path / "ley.pdf"
    enlazado.write_bytes(b"z" * 5000)
    os.link(enlazado, tmp_path / "anexo-ley.pdf")
    monkeypatch.setattr(arch, "absoluta", lambda r: (tmp_path / r) if (tmp_path / r).is_file() else None)

    filas = [{"bytes": 1000}, {"bytes": 5000}, {"bytes": 4321}]
    asyncio.run(api_entradas._pesar_en_disco(filas, ["crecido.pdf", "anexo-ley.pdf", "se-perdio.pdf"]))
    # Creció con el OCR: manda el disco y queda dicho lo que guardaba la base.
    assert filas[0] == {"bytes": 9000, "bytes_base": 1000}
    # El anexo enlazado a la biblioteca: su tamaño es el del libro y queda marcado para no sumarlo dos veces.
    assert filas[1]["enlazado"] is True and filas[1]["bytes"] == 5000
    # Lo que la ficha nombra y no está en disco: 0 y dicho, no un tamaño inventado.
    assert filas[2] == {"bytes": 0, "bytes_base": 4321, "falta": True}
