// El orden de partida de los archivos que llegan juntos (2026-11-18). Puro, sin dependencias: lo prueba
// web/pruebas/ordenEnvio.test.ts.

/** Los archivos que llegan juntos, con el que remite a los demás primero (2026-11-18, Edison: la matriz de aportes llegó
 *  primero y quedó de principal; el oficio que la remitía, de anexo): de más a menos `principal_puntaje`
 *  (`registro.puntaje_principal` del servidor) y, a igual puntaje, como llegaron. El resultado del prompt y las flechas lo
 *  corrigen después. */
export const ordenDeLlegada = <T extends { principal_puntaje?: number }>(lista: T[]): T[] =>
  lista.map((a, i) => ({ a, i }))
    .sort((x, y) => (y.a.principal_puntaje ?? 0) - (x.a.principal_puntaje ?? 0) || x.i - y.i)
    .map((x) => x.a)

/** Las claves de la ficha propia de un archivo (las mismas de `FichaDeArchivo` y de `svc.CAMPOS_FICHA_ARCHIVO`). */
const CAMPOS_FICHA = ['documento', 'clase', 'tipo_documental', 'categoria', 'fecha_documento', 'remitente',
  'remitente_cargo', 'remitente_institucion', 'dirigido_a', 'asunto', 'referencia', 'resumen', 'accion_requerida',
  'plazo', 'observaciones'] as const

/** Un valor de la ficha como texto; una lista, unida con « · » (igual que `svc.ficha_de_documento`). */
const comoTexto = (v: unknown): string => {
  const t = Array.isArray(v) ? v.map((x) => String(x ?? '').trim()).filter(Boolean).join(' · ') : String(v ?? '')
  return t.trim()
}

/**
 * LA FICHA PROPIA DE UN ARCHIVO CON LO QUE EL PROMPT YA LEYÓ DE ÉL (2026-12-08, Edison, con un envío de tres archivos:
 * «cuando es documentos con tres archivos los anexos no tienen datos, o sea no lee el resultado del prompt
 * adecuadamente»).
 *
 * Cuando el resultado lista los archivos como documentos distintos, cada uno queda con su ficha en SU fila
 * (`SubirEntradas.repartir`). Si después la persona dice «esto es un solo documento con sus anexos», lo leído de cada
 * anexo vivía en un sitio —los campos de su fila— y la ficha del anexo se leía de otro —`fichas_anexos`—, así que la
 * pantalla mostraba once líneas vacías y al registrar se perdía. Aquí se juntan los dos sitios: la ficha propia manda,
 * y lo que falte sale de los campos que el prompt dejó en la fila y de lo que fue a `ficha_extra` (a quién va, qué
 * pide, las observaciones). Lo vacío no viaja: no borra lo que una persona escribió a mano. Pura.
 */
export const fichaDeLoLeido = (...fuentes: (object | null | undefined)[]): Record<string, string> => {
  const donde = fuentes.map((x) => (x ?? {}) as Record<string, unknown>)
  const salida: Record<string, string> = {}
  for (const c of CAMPOS_FICHA) {
    const v = donde.map((f) => comoTexto(f[c])).find(Boolean)
    if (v) salida[c] = v
  }
  return salida
}

// Qué clase de documento REMITE a las demás (el oficio, la carta, la solicitud) y cuál es lo remitido (el informe, la
// resolución, el cuadro). Lo demás no dice nada: ni suma ni resta.
const CLASES_REMITE = ['oficio', 'carta', 'solicitud', 'memorando', 'invitacion', 'citacion']
const CLASES_REMITIDA = ['informe', 'informe_tecnico', 'resolucion', 'acta', 'expediente_tecnico', 'proyecto_ley',
  'hoja_calculo', 'presentacion', 'fotografia']

/** Cuál de los archivos encabeza el envío cuando se juntan en UN recibido (2026-12-08, Edison: «este es el doc
 *  principal pero lo puso como anexo 2»): el que remite a los demás según la CLASE que el prompt leyó de cada uno, no
 *  el que ganó el puntaje por el nombre del archivo antes de leer nada («Informe-1052…» puntuaba como el que remite).
 *  A igual señal, el que ya estaba primero; las flechas lo corrigen. → su posición. Pura. */
export const principalDelEnvio = (fichas: { clase?: string }[]): number => {
  const punto = (f: { clase?: string }) => {
    const c = String(f?.clase ?? '').trim().toLowerCase()
    return CLASES_REMITE.includes(c) ? 1 : CLASES_REMITIDA.includes(c) ? -1 : 0
  }
  return fichas.reduce((mejor, f, k) => (punto(f) > punto(fichas[mejor]) ? k : mejor), 0)
}
