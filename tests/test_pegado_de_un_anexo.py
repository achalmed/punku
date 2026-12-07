"""PEGAR EL RESULTADO DE UN SOLO ANEXO (2026-12-07).

Edison, con un envío de un oficio y dos informes del MEF: «podemos tener una opción aquí de pegar prompt, un solo botón
que abra una ventana para pegar resultado de prompt, pero para documentos específicos… así de esa manera pueda
actualizar datos faltantes uno por uno, cuando son demasiado extensos y no fueron leídos por completo».

Una corrida del prompt sobre todo el envío deja huecos en los anexos largos; una corrida sobre el anexo solo, no. El
resultado se lee aquí como la ficha de ESE archivo y no toca el envío ni registra nada.

Pruebas puras: el puerto «pegado.v1» es de mentira.
Uso: .venv/bin/python -m pytest -q tests/test_pegado_de_un_anexo.py
"""
import asyncio
import os
from types import SimpleNamespace as N

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from fastapi import HTTPException  # noqa: E402

from punku import api_entradas, puertos  # noqa: E402
from punku import entradas as svc  # noqa: E402

ESCRIBE = N(id=1, rol="asesor", activo=True)
# Lo que el prompt devuelve al correrlo sobre el informe solo: todo lo que el anexo dice de sí mismo.
INFORME = {
    "documento": "Informe N° 0587-2025-EF/53.04", "clase": "informe", "tipo_documental": "informe_tecnico",
    "fecha_documento": "2025-02-10", "remitente": "Rosana María Portocarrero Méndez",
    "remitente_cargo": "Directora General", "remitente_institucion": "Ministerio de Economía y Finanzas",
    "dirigido_a": "Miguel Ángel Cárdenas Huayllasco", "asunto": "Consulta sobre pago de la asignación familiar",
    "referencia": "Oficio N° 000006-2025-SERVIR-GG-ORH", "resumen": "El MEF concluye que el incremento de la RMV no es extensivo.",
    "accion_requerida": "Responder la consulta", "plazo": "", "observaciones": "",
    "principal": "INFORME_MEF_CONTRA_LA_APLICACION.pdf", "archivos": ["INFORME_MEF_CONTRA_LA_APLICACION.pdf"],
}


class Pegado:
    """«pegado.v1» de mentira: devuelve lo que se le diga, válido o no."""

    def __init__(self, valores=None, valido=True):
        self._v, self._ok = valores or {}, valido

    def interpretar(self, _texto, _tipos):
        return N(valido=self._ok, valores=self._v, crudo=self._v, avisos=[], errores=["no es el formato"], dudas=set())

    def formatos(self):
        return [{"tipo": "documento-recibido"}]


@pytest.fixture
def pegado(monkeypatch):
    def poner(valores=None, valido=True):
        monkeypatch.setattr(puertos, "pegado", lambda: Pegado(valores, valido))

    return poner


def llamar(nombre=""):
    return asyncio.run(api_entradas.pegar_anexo(
        api_entradas.PegadoDeAnexo(texto="bloque", nombre=nombre), usuario=ESCRIBE))


def test_el_resultado_de_un_anexo_vuelve_como_su_ficha(pegado):
    """Los quince campos que la ficha del anexo muestra, no los seis de antes."""
    pegado(INFORME)
    r = llamar("INFORME_MEF_CONTRA_LA_APLICACION.pdf")
    assert r["documento"] == "Informe N° 0587-2025-EF/53.04"
    assert r["ficha"]["remitente"] == "Rosana María Portocarrero Méndez"
    assert r["ficha"]["remitente_institucion"] == "Ministerio de Economía y Finanzas"
    assert r["ficha"]["dirigido_a"] == "Miguel Ángel Cárdenas Huayllasco"
    assert r["ficha"]["referencia"] == "Oficio N° 000006-2025-SERVIR-GG-ORH"
    assert r["ficha"]["accion_requerida"] == "Responder la consulta"
    # Lo vacío no viaja: no borra lo que una persona ya escribió a mano.
    assert "plazo" not in r["ficha"] and "observaciones" not in r["ficha"]
    assert r["avisos"] == []


def test_el_resultado_de_otro_archivo_se_avisa_pero_se_aplica(pegado):
    """Avisar, no rechazar: el prompt a veces nombra el adjunto por su documento y no por su archivo."""
    pegado(INFORME)
    r = llamar("Informe-1052-2022-EF-53.04-LPDerecho.pdf")
    assert r["ficha"]["documento"] == "Informe N° 0587-2025-EF/53.04"
    assert len(r["avisos"]) == 1 and "revise que sea el mismo documento" in r["avisos"][0]
    # Sin nombre que comparar, no se inventa la duda.
    assert llamar()["avisos"] == []


def test_un_resultado_sin_datos_lo_dice(pegado):
    pegado({"principal": "x.pdf"})
    r = llamar("x.pdf")
    assert r["ficha"] == {}
    assert r["avisos"] == ["El resultado no trae ningún dato de la ficha de este documento."]


def test_lo_que_no_es_el_formato_no_se_aplica(pegado):
    pegado({}, valido=False)
    with pytest.raises(HTTPException) as e:
        llamar("x.pdf")
    assert e.value.status_code == 422 and e.value.detail["codigo"] == "pegado_invalido"


def test_el_comparador_de_nombres_es_puro():
    """Casa sin mayúsculas, tildes, signos ni extensión, entero o contenido: avisa de lo distinto, no de lo escrito de
    otra forma."""
    assert svc.parecen_el_mismo_archivo("Informe-1052.pdf", ["Informe-1052.pdf"]) is True
    # El mismo archivo escrito de otra manera no levanta una falsa alarma.
    assert svc.parecen_el_mismo_archivo("Informe 1052.pdf", ["informe-1052.pdf"]) is True
    assert svc.parecen_el_mismo_archivo("Informe-1052.pdf", ["Informe-1052 (1).pdf"]) is True
    # Dos archivos de verdad distintos, sí.
    assert svc.parecen_el_mismo_archivo("Informe-1052.pdf", ["Oficio-025-2026.pdf"]) is False
    # Sin con qué comparar, no hay duda que avisar.
    assert svc.parecen_el_mismo_archivo("x.pdf", []) is True
    assert svc.parecen_el_mismo_archivo("", ["x.pdf"]) is True
