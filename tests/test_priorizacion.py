"""tests/test_priorizacion.py — la priorización de los CUI (punku/priorizacion.py): el semáforo de viabilidad, la urgencia,
la región y el orden del cuadro (primero la región, de verde a rojo y de más a menos urgente; al final, las otras regiones de
interés; sin prioridad, las demás). Las fichas son como las que deja la consulta del MEF."""
import pytest

from punku import priorizacion as p


def _fila(clave, departamento="Ayacucho", semaforo="", n_pendientes=0, tipo="proyecto_inversion", **datos):
    base = {"situacion_invierte": "Activo · viable", "fase": "Ejecución", "estado_expediente": "Expediente técnico registrado"}
    base.update(datos)
    return {"tipo": tipo, "clave": clave, "departamento": departamento, "semaforo": semaforo, "n_pendientes": n_pendientes,
            **{f"datos_{k}": v for k, v in base.items() if v is not None}}


def test_lee_los_textos_del_mef():
    assert p.monto("S/ 31,335,705.20") == 31335705.2
    assert p.monto("S/ 88,624.00 (2025)") == 88624.0 and p.anio_entre_parentesis("S/ 88,624.00 (2025)") == 2025
    assert p.monto("") is None and p.monto(None) is None
    assert p.porcentaje("83.5 % del PIM 2026") == 83.5 and p.porcentaje("") is None
    assert p.es_de_interes("Sí") and p.es_de_interes("si") and not p.es_de_interes("no") and not p.es_de_interes(None)


def test_el_semaforo_de_viabilidad():
    v = p.viabilidad_calculada
    assert v({"situacion_invierte": "Activo · viable", "fase": "Ejecución", "estado_expediente": "Expediente técnico registrado"}) == (p.VERDE, "viable, con expediente técnico y en ejecución")
    # Un estado del expediente escrito por el equipo (no «Sin …») cuenta como expediente.
    assert v({"situacion_invierte": "Activo · viable", "fase": "Ejecución", "estado_expediente": "Diseños definitivos al 100 %"})[0] == p.VERDE
    assert v({"situacion_invierte": "ACTIVO · VIABLE", "fase": "Ejecución", "estado_expediente": "Sin expediente técnico registrado"}) == (p.AMBAR, "sin expediente técnico registrado")
    assert v({"situacion_invierte": "Activo · aprobado", "fase": "Formulación y evaluación (aprobado)", "estado_expediente": "Sin expediente técnico registrado"}) == (p.AMBAR, "en formulación y evaluación")
    assert v({}) == (p.AMBAR, "sin consulta al MEF")
    assert v({"situacion_invierte": "Desactivado temporal · viable", "estado_expediente": "Expediente técnico registrado"}) == (p.ROJO, "desactivado en Invierte.pe")
    assert v({"situacion_invierte": "Activo · viable · PARALIZADA", "fase": "Ejecución", "estado_expediente": "Expediente técnico registrado"}) == (p.ROJO, "obra paralizada")
    assert v({"situacion_invierte": "Cerrado · viable"})[0] == p.ROJO
    assert v({"situacion_invierte": "Activo · no viable"})[0] == p.ROJO


def test_el_semaforo_del_equipo_manda_y_el_calculo_se_anota():
    d = {"situacion_invierte": "Activo · viable", "fase": "Ejecución", "estado_expediente": "Sin expediente técnico registrado"}
    assert p.viabilidad("verde", d) == (p.VERDE, "puesto por el equipo; el cálculo da ámbar (sin expediente técnico registrado)")
    assert p.viabilidad("ambar", d) == (p.AMBAR, "puesto por el equipo")
    assert p.viabilidad("", d) == (p.AMBAR, "sin expediente técnico registrado")


def test_la_urgencia():
    assert p.urgencia({"presupuesto_propuesto": "2027"}, 0, 2026) == (40, ["propuesto para el Presupuesto 2027"])
    assert p.urgencia({"presupuesto_propuesto": "2025"}, 0, 2026) == (0, [])   # un Presupuesto pasado no apura
    # La fecha de la condición no es el año propuesto.
    assert p.urgencia({"presupuesto_propuesto": "2027 (desactivado temporal · viable según el MEF, 2026-11-07)"}, 0, 2026)[1] == ["propuesto para el Presupuesto 2027"]
    # PIM del año en curso con poco devengado: puede revertir. El de un año pasado no cuenta.
    assert p.urgencia({"pim": "S/ 25,693,902.00 (2026)", "avance_financiero": "32.6 % del PIM 2026"}, 0, 2026) == (30, ["PIM 2026 con 32,6 % devengado (puede revertir)"])
    assert p.urgencia({"pim": "S/ 87,702.00 (2026)", "avance_financiero": "0.0 % del PIM 2026"}, 0, 2026)[0] == 30
    assert p.urgencia({"pim": "S/ 3,924,708.00 (2026)", "avance_financiero": "88.1 % del PIM 2026"}, 0, 2026) == (0, [])
    assert p.urgencia({"pim": "S/ 88,624.00 (2025)", "avance_financiero": "0.0 % del PIM 2025"}, 0, 2026) == (0, [])
    assert p.urgencia({"situacion_invierte": "Activo · viable · PARALIZADA"}, 3, 2026) == (50, ["obra paralizada", "3 acciones pendientes de la entidad"])
    assert p.urgencia({}, 1, 2026) == (10, ["1 acción pendiente de la entidad"])


def test_la_region_configurada_o_la_de_la_mayoria():
    filas = [_fila("1"), _fila("2"), _fila("3", departamento="Lima"), _fila("4", departamento="Lima", tipo="proyecto_ley"), _fila("5", departamento="Lima", tipo="proyecto_ley")]
    assert p.region_del_despacho(filas) == "Ayacucho"          # solo cuentan las fichas de CUI
    assert p.region_del_despacho(filas, "Cusco") == "Cusco"
    assert p.region_del_despacho([]) == ""


def test_el_orden_del_cuadro():
    filas = [
        _fila("rojo", situacion_invierte="Desactivado temporal · viable", presupuesto_propuesto="2027"),
        _fila("ambar-urgente", estado_expediente="Sin expediente técnico registrado", presupuesto_propuesto="2027", monto_despacho="S/ 1,000.00"),
        _fila("verde-poco", monto_despacho="S/ 9,000,000.00"),
        _fila("verde-urgente", presupuesto_propuesto="2027", monto_despacho="S/ 5.00"),
        _fila("verde-urgente-mayor", presupuesto_propuesto="2027", monto_despacho="S/ 50.00"),
        _fila("lima-interes", departamento="Lima", interes_despacho="sí"),
        _fila("lima-sin-marca", departamento="Lima"),
        _fila("pl", tipo="proyecto_ley"),
    ]
    p.priorizar(filas, "Ayacucho", 2026)
    por = {f["clave"]: f for f in filas}
    orden = [f["clave"] for f in sorted((f for f in filas if f["prioridad"]), key=lambda f: f["prioridad"])]
    assert orden == ["verde-urgente-mayor", "verde-urgente", "verde-poco", "ambar-urgente", "rojo", "lima-interes"]
    assert por["verde-urgente"]["bloque"] == "Ayacucho" and por["lima-interes"]["bloque"] == p.BLOQUE_INTERES
    # Otra región sin marca: sin prioridad (el predefinido no la muestra), pero con su semáforo.
    assert por["lima-sin-marca"]["prioridad"] is None and por["lima-sin-marca"]["bloque"] == p.BLOQUE_FUERA and por["lima-sin-marca"]["viabilidad"] == p.VERDE
    # Lo que no es CUI no lleva nada.
    assert all(por["pl"][k] is None for k in ("prioridad", "bloque", "viabilidad", "urgencia", "interes"))
    assert por["rojo"]["viabilidad_motivo"] == "desactivado en Invierte.pe" and por["rojo"]["urgencia"] == 40
    assert por["verde-poco"]["urgencia_motivo"] is None and por["lima-interes"]["interes"] is True


def test_la_region_sin_tildes_ni_mayusculas():
    filas = [_fila("a", departamento="AYACUCHO"), _fila("b", departamento="Junín", interes_despacho="Sí")]
    p.priorizar(filas, "Ayacucho", 2026)
    assert filas[0]["bloque"] == "Ayacucho" and filas[0]["prioridad"] == 1 and filas[1]["prioridad"] == 2


def test_al_agregar_un_cui_a_mano():
    from punku.priorizacion import al_agregar

    assert al_agregar(False, "", False, "Ayacucho") == "crear"
    assert al_agregar(True, "AYACUCHO", False, "Ayacucho") == "listo"          # la región, sin importar mayúsculas
    assert al_agregar(True, "Lima", True, "Ayacucho") == "listo"               # de fuera, pero ya de interés
    assert al_agregar(True, "Lima", False, "Ayacucho") == "marcar_interes"
    assert al_agregar(True, "Ayacucho", False, "") == "marcar_interes"         # sin región conocida, todo es «de fuera»


def test_los_terminos_del_mef_desde_el_resumen_de_una_ficha_vieja():
    from punku.mef import separados_de_resumen

    assert separados_de_resumen({"situacion_invierte": "ACTIVO · VIABLE · PARALIZADA", "fase": "Formulación y evaluación (viable)",
                                 "estado_expediente": "Sin expediente técnico registrado"}) == \
        {"estado_inversion": "Activo", "situacion_viabilidad": "Viable", "paralizada": "Sí", "fase_ciclo": "Formulación y evaluación",
         "expediente_tecnico": "No"}
    assert separados_de_resumen({"situacion_invierte": "DESACTIVADO TEMPORAL · VIABLE", "fase": "Ejecución",
                                 "estado_expediente": "Expediente técnico registrado (aprobado el 2020-04-14)"})["expediente_tecnico"] == "Sí"
    assert separados_de_resumen({}) == {}


def test_lugar_del_nombre_del_mef():
    from punku.priorizacion import lugar_del_nombre

    assert lugar_del_nombre("Recuperación de superficie de rodadura de las vías urbanas del distrito de Jose Leonardo Ortiz, provincia Chiclayo, departamento Lambayeque") == \
        {"departamento": "Lambayeque", "provincia": "Chiclayo", "distrito": "Jose Leonardo Ortiz"}
    assert lugar_del_nombre("Mejoramiento de la I.E. N 86142 del centro poblado San Miguel, distrito de Malvas, provincia de Huarmey - ancash") == \
        {"departamento": "Áncash", "provincia": "Huarmey", "distrito": "Malvas"}
    assert lugar_del_nombre("Mejoramiento del estadio de pampamarca distrito de San Pedro de chaulan , provincia de Huanuco - huanuco") == \
        {"departamento": "Huánuco", "provincia": "Huanuco", "distrito": "San Pedro de Chaulan"}
    assert lugar_del_nombre("CREACION DEL PUENTE EN EL DISTRITO DE SAN JUAN BAUTISTA - PROVINCIA DE HUAMANGA - DEPARTAMENTO DE AYACUCHO") == \
        {"departamento": "Ayacucho", "provincia": "Huamanga", "distrito": "San Juan Bautista"}
    assert lugar_del_nombre("Mejoramiento del servicio educativo") == {"departamento": "", "provincia": "", "distrito": ""}
    assert lugar_del_nombre("Puente en el departamento de Narnia")["departamento"] == ""          # solo departamentos del Perú


def test_codigo_invalido_y_datos_de_la_relacion():
    from punku.priorizacion import datos_de_la_relacion, mensaje_codigo_invalido

    assert "código SNIP" in mensaje_codigo_invalido("326077") and "seis" not in mensaje_codigo_invalido("326077")
    assert mensaje_codigo_invalido("326077").startswith("«326077» tiene 6 cifras")
    assert mensaje_codigo_invalido("") == "Escriba el CUI: siete cifras."
    assert mensaje_codigo_invalido("123") == "«123» tiene 3 cifras; un CUI tiene siete."
    assert datos_de_la_relacion({"monto_despacho": "27,165,634.16.", "presupuesto_propuesto": "Presupuesto 2027"}) == \
        {"monto_despacho": "S/ 27,165,634.16", "presupuesto_propuesto": "2027"}
    assert datos_de_la_relacion({"monto_despacho": "69,562,183.2"}) == {"monto_despacho": "S/ 69,562,183.20"}
    assert datos_de_la_relacion({"monto_despacho": "sin dato", "presupuesto_propuesto": "el próximo"}) == {}


@pytest.mark.parametrize("nombre, esperado", [
    ("Mejoramiento y ampliacion del servicio de educacion primaria en I.E. 24054 Distrito de puquio de la provincia de Lucanas del departamento de Ayacucho",
     ("Ayacucho", "Lucanas", "Puquio")),
    ("“MEJORAMIENTO DEL SERVICIO DE EDUCACIÓN SECUNDARIA DE LA I.E. SAN JUAN, DISTRITO DE SAN JUAN BAUTISTA-HUAMANGA- AYACUCHO,",
     ("Ayacucho", "Huamanga", "San Juan Bautista")),
    ("MEJORAMIENTO DE LOS SERVICIOS DE SALUD DE LOS PUESTOS DE SALUD DE ALCAMENCA, HUAMBO Y CARAMPA, DISTRITO DE ALCAMENCA - VICTOR FAJARDO - AYACUCHO",
     ("Ayacucho", "Victor Fajardo", "Alcamenca")),
    ("MEJORAMIENTO DE LOS SERVICIOS DE SALUD DEL ESTABLECIMIENTO DE SALUD ESTRATÉGICO VILCASHUAMAN, DISTRITO DE VILCAS HUAMAN - PROVINCIA DE VILCAS HUAMAN - REGIÓN AYACUCHO",
     ("Ayacucho", "Vilcas Huaman", "Vilcas Huaman")),
    ("MEJORAMIENTO DEL SERVICIO EDUCATIVO DE LOS NIVELES INICIAL, PRIMARIA Y SECUNDARIA DE LA I.E N° 38582 ABRAHAM VALDELOMAR DISTRITO DE CARMEN ALTO -HUAMANGA- AYACUCHO.",
     ("Ayacucho", "Huamanga", "Carmen Alto")),
    ("CREACION DE LOSA MULTIDEPORTIVA EN LA INSTITUCION EDUCATIVA Nº 18191 EN LA LOCALIDAD SAN FRANCISCO DE TINTIN, DISTRITO DE SANTO TOMAS - LUYA - AMAZONAS",
     ("Amazonas", "Luya", "Santo Tomas")),
    ("MEJORAMIENTO Y AMPLIACION DEL SERVICIO DE SEGURIDAD CIUDADANA LOCAL EN LA LOCALIDAD DE SANCOS DISTRITO DE SANCOS DE LA PROVINCIA DE HUANCA SANCOS DEL DEPARTAMENTO DE AYACUCHO",
     ("Ayacucho", "Huanca Sancos", "Sancos")),
    ("RENOVACION DE PUENTE; EN EL(LA) CAMINO VECINAL TRAMO: EMP. AY-730-(PUENTE SAN JUAN DE LA FRONTERA)-CHIWANPATA-VIÑA CHIQUITA-EMP. PE-3S EN EL CENTRO POBLADO SAN JUAN DE LA FRONTERA DISTRITO DE TAMBILLO, PROVINCIA HUAMANGA, DEPARTAMENTO AYACUCHO",
     ("Ayacucho", "Huamanga", "Tambillo")),
])
def test_lugar_del_nombre_de_la_relacion(nombre, esperado):
    from punku.priorizacion import lugar_del_nombre

    d = lugar_del_nombre(nombre)
    assert (d["departamento"], d["provincia"], d["distrito"]) == esperado



def test_que_cui_pasan_solos_al_consolidado():
    from punku.priorizacion import cuis_para_consolidar

    assert cuis_para_consolidar(["2497895", "2620904", "2497895"], "interceder") == ["2497895", "2620904"]
    assert cuis_para_consolidar(["2192844"], "conocimiento") == []                    # una citación al Pleno, para conocimiento
    assert cuis_para_consolidar(["2192844"], "responder", "citacion") == []
    assert cuis_para_consolidar(["2230603"], "conocimiento", "oficio", pedido="atiende") == ["2230603"]   # responde a un pedido nuestro
    muchos = [f"21{i:05d}" for i in range(17)]
    assert cuis_para_consolidar(muchos, "interceder") == []                           # un informe que nombra diecisiete
    assert cuis_para_consolidar(["123", ""], "interceder") == []
