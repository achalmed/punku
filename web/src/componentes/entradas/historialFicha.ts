/**
 * La ficha de un recibido vive en la dirección (`?ver=32`) y por eso entra en el historial. Qué cambio APILA una
 * entrada y cuál reemplaza la actual es lo que decide a dónde lleva Atrás.
 *
 * Abrir una ficha apila: Atrás la cierra y vuelve a la lista. CERRARLA reemplaza (2026-12-09): hasta entonces
 * apilaba, y quien llegaba por un enlace directo a la ficha (los «Abrir en Qillqa» del bot) quedaba en un bucle,
 * porque Atrás la cerraba, la dirección sin `ver` se apilaba encima y el siguiente Atrás volvía a abrirla. Se vio al
 * ensayar la Mini App de Telegram, donde ese botón es la única forma de salir; en la web pasaba igual con el Atrás
 * del navegador tras cerrar con la X.
 */

/** ¿Este cambio de la consulta apila una entrada en el historial? Solo abrir una ficha (pura). */
export function apilaEntrada(cambios: Record<string, string>): boolean {
  return Boolean(cambios.ver)
}
