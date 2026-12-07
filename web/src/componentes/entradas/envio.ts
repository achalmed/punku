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
