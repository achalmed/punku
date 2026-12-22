/**
 * FOTOGRAFIAR PÁGINAS (2026-12-19, Fase 13, M1 paso 1 de Qillqa: «escanear a la Mesa de Partes»): las fotos de las páginas
 * de un documento en papel, tomadas con la cámara del celular, se vuelven UN PDF de varias páginas antes de subirlo. Si
 * subieran sueltas, cada foto sería un archivo y la Mesa de Partes las tomaría por un documento con anexos.
 *
 * Se arma en el equipo, sin dependencias: cada foto pasa por un lienzo (orientación de la cámara, giro elegido, lado mayor
 * acotado) a un JPEG, y los JPEG van tal cual al PDF (DCTDecode), sin volver a comprimirlos. La página toma la proporción
 * de la foto con el lado corto de una A4, para que se imprima y se lea como el papel. El texto lo pone después el servidor
 * (el OCR del recibido escaneado, `punku/archivo.py`), como a cualquier escaneo.
 *
 * `pdfDeJpegs` y `tamanoPagina` son puros (las prueba `web/pruebas/escaneo.test.ts`); `jpegDeFoto` necesita el navegador.
 */

/** Una página lista para el PDF: el JPEG y su tamaño en píxeles. */
export interface PaginaJpeg {
  jpeg: Uint8Array
  ancho: number
  alto: number
}

export type Giro = 0 | 90 | 180 | 270

/** El lado corto de una A4, en puntos. */
const LADO_A4 = 595.28

/** El tamaño de la página en puntos: la proporción de la foto, con su lado corto igual al de una A4. */
export function tamanoPagina(ancho: number, alto: number): [number, number] {
  if (ancho <= 0 || alto <= 0) throw new Error('La foto no tiene tamaño.')
  return ancho <= alto ? [LADO_A4, (LADO_A4 * alto) / ancho] : [(LADO_A4 * ancho) / alto, LADO_A4]
}

/** El giro siguiente al tocar «Girar» (un cuarto a la derecha). */
export const girarDerecha = (g: Giro): Giro => (((g + 90) % 360) as Giro)

/** Mueve el elemento `i` a `i + paso` (si cabe) y devuelve la lista nueva. */
export function mover<T>(lista: T[], i: number, paso: number): T[] {
  const j = i + paso
  if (i < 0 || i >= lista.length || j < 0 || j >= lista.length) return lista
  const nueva = [...lista]
  ;[nueva[i], nueva[j]] = [nueva[j], nueva[i]]
  return nueva
}

/** El nombre del PDF: «Escaneo-AAAA-MM-DD-HHMM.pdf», con la hora local de quien fotografía. */
export function nombreEscaneo(fecha = new Date()): string {
  const d = (n: number) => String(n).padStart(2, '0')
  return `Escaneo-${fecha.getFullYear()}-${d(fecha.getMonth() + 1)}-${d(fecha.getDate())}-${d(fecha.getHours())}${d(fecha.getMinutes())}.pdf`
}

const numero = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(2))

/** Un PDF 1.4 con una página por JPEG, en el orden dado: catálogo, árbol de páginas y, por página, la página, su
 *  contenido (dibujar la imagen a página completa) y la imagen. */
export function pdfDeJpegs(paginas: PaginaJpeg[], productor = 'Qillqa, Mesa de Partes'): Uint8Array<ArrayBuffer> {
  if (!paginas.length) throw new Error('No hay páginas.')
  const ascii = new TextEncoder()
  const partes: Uint8Array[] = []
  const desplazamientos: number[] = []
  let largo = 0
  const poner = (b: Uint8Array) => {
    partes.push(b)
    largo += b.length
  }
  const texto = (s: string) => poner(ascii.encode(s))
  const objeto = (n: number, cuerpo: string) => {
    desplazamientos[n] = largo
    texto(`${n} 0 obj\n${cuerpo}\nendobj\n`)
  }

  // La cabecera, con la línea de bytes altos que dice «este archivo es binario».
  texto('%PDF-1.4\n')
  poner(new Uint8Array([0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a]))

  const total = 3 + paginas.length * 3 // 1 catálogo, 2 páginas, 3 información; luego tres por página
  const idPagina = (i: number) => 4 + i * 3
  objeto(1, '<< /Type /Catalog /Pages 2 0 R >>')
  objeto(2, `<< /Type /Pages /Kids [${paginas.map((_, i) => `${idPagina(i)} 0 R`).join(' ')}] /Count ${paginas.length} >>`)
  // Solo ASCII: una cadena literal de PDF no es UTF-8 (un «·» saldría «Â·»).
  objeto(3, `<< /Producer (${productor.replace(/[^ -~]|[()\\]/g, '')}) >>`)

  paginas.forEach((p, i) => {
    if (!(p.ancho > 0 && p.alto > 0) || !p.jpeg.length) throw new Error(`La página ${i + 1} está vacía.`)
    const [w, h] = tamanoPagina(p.ancho, p.alto)
    const pag = idPagina(i)
    const contenido = `q ${numero(w)} 0 0 ${numero(h)} 0 0 cm /Im Do Q`
    objeto(pag, `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${numero(w)} ${numero(h)}] ` +
      `/Resources << /XObject << /Im ${pag + 2} 0 R >> >> /Contents ${pag + 1} 0 R >>`)
    objeto(pag + 1, `<< /Length ${contenido.length} >>\nstream\n${contenido}\nendstream`)
    desplazamientos[pag + 2] = largo
    texto(`${pag + 2} 0 obj\n<< /Type /XObject /Subtype /Image /Width ${p.ancho} /Height ${p.alto} ` +
      `/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${p.jpeg.length} >>\nstream\n`)
    poner(p.jpeg)
    texto('\nendstream\nendobj\n')
  })

  // La tabla de referencias: cada entrada mide exactamente 20 bytes.
  const xref = largo
  let tabla = `xref\n0 ${total + 1}\n0000000000 65535 f \n`
  for (let n = 1; n <= total; n++) tabla += `${String(desplazamientos[n]).padStart(10, '0')} 00000 n \n`
  texto(`${tabla}trailer\n<< /Size ${total + 1} /Root 1 0 R /Info 3 0 R >>\nstartxref\n${xref}\n%%EOF\n`)

  const salida: Uint8Array<ArrayBuffer> = new Uint8Array(largo)
  let en = 0
  for (const b of partes) {
    salida.set(b, en)
    en += b.length
  }
  return salida
}

/** El lado mayor de cada página en píxeles: un oficio se lee bien y la página pesa unos cientos de KB. */
export const LADO_MAXIMO = 2200

/** Una foto (con la orientación que guardó la cámara) girada `giro` grados y acotada a `ladoMax`, como JPEG. */
export async function jpegDeFoto(foto: Blob, giro: Giro = 0, ladoMax = LADO_MAXIMO, calidad = 0.85): Promise<PaginaJpeg> {
  let imagen: ImageBitmap
  try {
    imagen = await createImageBitmap(foto, { imageOrientation: 'from-image' })
  } catch {
    throw new Error('Una de las fotos no se pudo leer.')
  }
  try {
    const escala = Math.min(1, ladoMax / Math.max(imagen.width, imagen.height))
    const w = Math.max(1, Math.round(imagen.width * escala))
    const h = Math.max(1, Math.round(imagen.height * escala))
    const de_lado = giro === 90 || giro === 270
    const lienzo = document.createElement('canvas')
    lienzo.width = de_lado ? h : w
    lienzo.height = de_lado ? w : h
    const ctx = lienzo.getContext('2d')
    if (!ctx) throw new Error('El navegador no deja dibujar la foto.')
    // Fondo blanco: un PNG con transparencia no sale negro en el JPEG.
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, lienzo.width, lienzo.height)
    ctx.translate(lienzo.width / 2, lienzo.height / 2)
    ctx.rotate((giro * Math.PI) / 180)
    ctx.imageSmoothingQuality = 'high'
    ctx.drawImage(imagen, -w / 2, -h / 2, w, h)
    const blob = await new Promise<Blob | null>((ok) => lienzo.toBlob(ok, 'image/jpeg', calidad))
    if (!blob) throw new Error('No se pudo preparar la foto.')
    return { jpeg: new Uint8Array(await blob.arrayBuffer()), ancho: lienzo.width, alto: lienzo.height }
  } finally {
    imagen.close()
  }
}

/** Las fotos, en orden y con su giro, como un solo PDF listo para subir. */
export async function pdfDeFotos(fotos: { foto: Blob; giro: Giro }[], fecha = new Date()): Promise<File> {
  const paginas: PaginaJpeg[] = []
  for (const f of fotos) paginas.push(await jpegDeFoto(f.foto, f.giro))
  return new File([pdfDeJpegs(paginas)], nombreEscaneo(fecha), { type: 'application/pdf', lastModified: fecha.getTime() })
}
