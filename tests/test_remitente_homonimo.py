"""El remitente con un nombre que llevan unidades de entidades distintas (2026-11-12): la regla de la mesa de partes."""

from punku.entradas import cruzar_remitente, institucion_nombrada, normalizar, ruta_institucion

# (id, nombre, siglas, parent_id): datos inventados con la forma del directorio.
INSTS = [
    (1, "Ministerio de Educación", "MINEDU", None),
    (2, "Programa Nacional de Becas y Crédito Educativo", "PRONABEC", 1),
    (3, "Dirección Ejecutiva", "", 2),
    (4, "Tribunal Constitucional", "TC", None),
    (5, "Dirección Ejecutiva", "", 4),
    (6, "Gobierno Regional de Ayacucho", "GRA", None),
    (7, "Dirección Regional de Salud de Ayacucho", "DIRESA", 6),
    (8, "Red de Salud San Francisco", "", 7),
    (9, "Dirección Ejecutiva", "", 8),
    (10, "Federación Nacional de Docentes", "FENADUP", None),
]


def _n(texto):
    return normalizar(texto)


def test_homonimo_suelto_no_adivina():
    iid, cand = institucion_nombrada(_n("DIRECCIÓN EJECUTIVA\nOficio N.º 12-2026"), INSTS)
    assert iid is None and set(cand) == {3, 5, 9}


def test_homonimo_con_su_entidad():
    iid, cand = institucion_nombrada(_n("Red de Salud San Francisco\nDirección Ejecutiva"), INSTS)
    assert iid == 9 and cand == []


def test_homonimo_con_siglas_de_su_entidad():
    iid, _ = institucion_nombrada(_n("PRONABEC\nDirección Ejecutiva"), INSTS)
    assert iid == 3


def test_cadena_gana_la_mas_especifica():
    iid, _ = institucion_nombrada(_n("Gobierno Regional de Ayacucho\nDirección Regional de Salud de Ayacucho"), INSTS)
    assert iid == 7


def test_entidades_sin_parentesco_no_se_adivinan():
    iid, cand = institucion_nombrada(_n("Federación Nacional de Docentes\nTribunal Constitucional"), INSTS)
    assert iid is None and set(cand) == {4, 10}


def test_tuplas_de_tres_siguen_valiendo():
    viejas = [x[:3] for x in INSTS]
    iid, _ = institucion_nombrada(_n("Federación Nacional de Docentes"), viejas)
    assert iid == 10


def test_cruce_deja_candidatas_y_no_asigna():
    r = cruzar_remitente("DIRECCIÓN EJECUTIVA\nOficio N.º 12-2026\nAsunto: pedido", INSTS, [])
    assert r.institucion_id is None and set(r.candidatas) == {3, 5, 9}
    assert "elija" in r.motivo


def test_persona_del_directorio_decide_la_entidad():
    personas = [(50, "María Elena Quispe Rojas", 9, "Directora Ejecutiva")]
    r = cruzar_remitente("DIRECCIÓN EJECUTIVA\nOficio N.º 12-2026\n\nMaría Elena Quispe Rojas\nDirectora", INSTS, personas)
    assert r.persona_id == 50 and r.institucion_id == 9 and r.candidatas == []


def test_ruta_para_elegir():
    assert ruta_institucion(9, INSTS) == "Dirección Ejecutiva · Red de Salud San Francisco · DIRESA · GRA"


def test_homonimo_bajo_otro_homonimo_vale_con_su_ministerio():
    insts = INSTS + [(20, "Ministerio de Economía y Finanzas", "MEF", None), (21, "Despacho Ministerial", "", 20),
                     (22, "Secretaría General", "", 21), (23, "Despacho Ministerial", "", 1), (24, "Secretaría General", "", 23)]
    iid, _ = institucion_nombrada(_n("Ministerio de Economía y Finanzas\nSecretaría General"), insts)
    assert iid == 22


def test_el_nombre_del_std_tampoco_es_asunto_del_prompt():
    from punku.entradas import asunto_es_nombre
    nombre = "2469499-OFICIO-001102-2026-JEF-20261015 (2).pdf"
    assert asunto_es_nombre("Oficio 001102 2026 JEF 20261015", nombre, "pegado")
    assert not asunto_es_nombre("Respuesta a solicitud de información", nombre, "pegado")
    assert not asunto_es_nombre("Pedido de agua potable", "Pedido de agua potable.pdf", "pegado")
