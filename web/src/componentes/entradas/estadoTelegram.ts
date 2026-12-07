/**
 * LO QUE LA FICHA DICE DE TELEGRAM, EN PALABRAS (2026-12-07): reglas puras de `EstadoTelegram.tsx`, para probarlas
 * (`web/pruebas/estadoTelegram.test.ts`). La línea no afirma lo que no sabe: solo si el chat informa que un aviso ya no
 * tiene copia en el grupo (`copia`) se dice; si no, se dice dónde está el aviso y desde cuándo.
 */
/** Qué fue de la copia de un aviso en el grupo, según el chat; null (o ausente): el chat no lo sabe decir. */
export type EstadoDeCopia = 'si' | 'quitada' | 'nunca' | null

export interface AvisoEnChat { id: number; tema: string; creado_en: string | null; resumen: string; copia?: EstadoDeCopia }

export interface EstadoEnChat {
  mensajes: AvisoEnChat[]
  programado: { para: string; tema: string } | null
  disponible: boolean
  telegram?: { puede: boolean; motivo: string }
}

/** «07/12, 09:00» en la hora de quien mira; vacío si no hay fecha. Se arma a mano: `toLocaleString` da «7/12, 09:00
 *  a. m.» en unos motores y «07/12, 09:00» en otros, y la línea lleva un punto detrás. */
export function cuando(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const dos = (n: number) => String(n).padStart(2, '0')
  return `${dos(d.getDate())}/${dos(d.getMonth() + 1)}, ${dos(d.getHours())}:${dos(d.getMinutes())}`
}

/** La línea de estado: qué hay de este recibido en el grupo y desde cuándo (pura). */
export function frase(estado: EstadoEnChat): string {
  const ultimo = estado.mensajes[0]
  if (!ultimo) return 'Sin aviso en el grupo de Telegram.'
  const donde = ultimo.tema ? `«${ultimo.tema}»` : 'el chat'
  const base = ultimo.copia === 'quitada'
    ? `El aviso del ${cuando(ultimo.creado_en)} sigue en ${donde}, ya sin copia en Telegram.`
    : ultimo.copia === 'nunca'
      ? `Aviso en ${donde} desde el ${cuando(ultimo.creado_en)}; no salió al grupo.`
      : `Aviso en ${donde} desde el ${cuando(ultimo.creado_en)}.`
  const otros = estado.mensajes.length - 1
  return otros > 0 ? `${base} ${otros} aviso${otros > 1 ? 's' : ''} anterior${otros > 1 ? 'es' : ''}.` : base
}

/** Por qué no se puede quitar del grupo el último aviso, o «» si se puede (pura): es el motivo que lee quien pasa por
 *  encima de la acción apagada. Lo de ESTE aviso manda sobre lo general: «nunca salió al grupo» explica más que «el
 *  puente está apagado». */
export function razonParaNoQuitar(estado: EstadoEnChat): string {
  const ultimo = estado.mensajes[0]
  if (!ultimo) return 'Este recibido no tiene avisos en el grupo.'
  if (ultimo.copia === 'quitada') return 'Ese aviso ya no tiene copia en el grupo.'
  if (ultimo.copia === 'nunca') return 'Ese aviso nunca salió al grupo.'
  if (!estado.telegram?.puede) return estado.telegram?.motivo || 'Desde aquí no se puede tocar la copia de Telegram.'
  return ''
}
