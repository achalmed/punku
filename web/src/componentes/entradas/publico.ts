/**
 * Lo que la web de la Mesa de Partes ofrece a otros (proyecto Punku; fase 10.2b P4, 2026-10-20): el equivalente web de
 * «recibidos.v1». Nadie fuera de la Mesa de Partes importa sus archivos internos; solo esto y su `modulo.ts` (lo
 * comprueba backend/tests/test_fronteras.py). Lo usan el Inicio de Qillqa (la tarjeta de lo recibido) y Administración
 * (la configuración de la mesa virtual, debajo de su interruptor) y Consolidados («Generar oficio» de un CUI, 2026-11-08).
 * Al extraer Punku, es lo que exporta su paquete web.
 */
export { default as ResumenRecibidos } from './ResumenRecibidos'
export type { ResumenEntradas } from './modelo'
// Desde qué día un recibido cuenta como nuevo (2026-12-13): el Inicio cuenta «Nuevas» con la misma consulta de la lista.
export { desdeNuevas } from './apoyo'
export { default as AdminMesaVirtual } from '../AdminMesaVirtual'
export { default as OficioCui, itemsDeModelos, type ModeloOficio } from '../casos/OficioCui'
export { default as OficioVariosCui, type CuiElegible } from '../casos/OficioVariosCui'
// El laboratorio de varios CUI (2026-11-11): la pestaña «Tablero» del Generador de consolidados.
export { default as TableroCuis } from '../casos/TableroCuis'
export { default as EstadoTerritorio } from '../casos/EstadoTerritorio'
// El mismo laboratorio para los oficios enviados y los recibidos (2026-11-11, etapa 4).
export { default as TableroRegistros } from '../casos/TableroRegistros'
// El laboratorio del Presupuesto (2026-11-12): los pedidos de articulado, el oficio a la Comisión y la ayuda memoria.
export { default as LaboratorioPresupuesto } from '../casos/LaboratorioPresupuesto'
// Compartir desde el celular (2026-12-16, Qillqa src/paginas/Compartir.tsx): un PDF o un Word compartido a Qillqa se
// registra con la MISMA ventana de revisión de la Mesa de Partes, con los archivos ya cargados (nada se registra sin ver).
export { default as SubirEntradas } from './SubirEntradas'
export type { MiembroEquipo } from './apoyo'
