/**
 * LAS PIEZAS DE LECTURA DE LA FICHA DE UN CASO (2026-11-12, Edison: «moderna, interactiva y limpia… datos fáciles de
 * copiar, no una montaña de formularios»).
 *
 * - `FilaDato`: un dato en una fila de lectura (rótulo tenue y valor), con su botón «Copiar»; se edita en línea solo al
 *   tocar el valor (Intro o salir del campo lo deja en el borrador de la ficha; Esc lo deshace).
 * - `SeccionFicha`: un encabezado con «Copiar» para toda la sección y sus filas; lo vacío no se muestra (se completa con
 *   «Completar n datos vacíos» cuando se puede editar).
 * - `textoDeSeccion`: la sección en texto plano («Rótulo: valor» por línea), el mismo que copia la ficha entera.
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import InputBase from '@mui/material/InputBase'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import CheckIcon from '@mui/icons-material/Check'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import { PALETA } from '@qillqa/tiqsi'
import { copiarTexto } from '../mesa/modelo'

export interface DatoFicha {
  clave: string
  etiqueta: string
  valor: string
  /** El valor se escribe en varias líneas (un resumen, una descripción). */
  largo?: boolean
  /** El valor es un enlace: se muestra como tal y no se edita. */
  enlace?: { href?: string; alAbrir?: () => void }
  /** Una línea tenue bajo el campo mientras se escribe (el ejemplo de cómo se escribe; 2026-11-16, la fuente en APA). */
  ayuda?: string
  /** Una advertencia suave bajo el valor (no bloquea): la da quien arma el dato según lo escrito. */
  aviso?: (valor: string) => string
}

/** La sección en texto plano: el título en una línea y cada dato con valor como «Rótulo: valor». */
export function textoDeSeccion(titulo: string, datos: DatoFicha[]): string {
  const llenos = datos.filter((d) => d.valor.trim())
  if (!llenos.length) return ''
  return [titulo.toUpperCase(), ...llenos.map((d) => `${d.etiqueta}: ${d.valor.trim()}`)].join('\n')
}

/** El botón «Copiar» de una fila o de una sección: el icono pasa a ✓ un momento cuando el texto ya está copiado. */
export function BotonCopiar({ texto, etiqueta, alAvisar, visible }: { texto: string; etiqueta: string; alAvisar?: (ok: boolean) => void; visible?: boolean }) {
  const [hecho, setHecho] = useState(false)
  useEffect(() => { if (!hecho) return; const t = setTimeout(() => setHecho(false), 1400); return () => clearTimeout(t) }, [hecho])
  return (
    <Tooltip title={hecho ? 'Copiado' : `Copiar ${etiqueta.toLowerCase()}`}>
      <IconButton size="small" aria-label={`Copiar ${etiqueta.toLowerCase()}`} className="copiar-fila"
        onClick={async (e) => { e.stopPropagation(); const ok = await copiarTexto(texto); setHecho(ok); alAvisar?.(ok) }}
        sx={{ color: hecho ? 'success.main' : 'text.secondary', opacity: visible ? 1 : undefined, p: 0.5 }}>
        {hecho ? <CheckIcon sx={{ fontSize: 16 }} /> : <ContentCopyIcon sx={{ fontSize: 16 }} />}
      </IconButton>
    </Tooltip>
  )
}

/** Un dato en una fila de lectura. Se edita al tocar el valor; lo escrito queda en el borrador de la ficha. */
export function FilaDato({ dato, editable, cambiado, alCambiar }: {
  dato: DatoFicha
  editable: boolean
  /** El valor difiere de lo guardado: se marca con un punto del acento. */
  cambiado?: boolean
  alCambiar: (valor: string) => void
}) {
  const [editando, setEditando] = useState(false)
  const [borrador, setBorrador] = useState(dato.valor)
  const ref = useRef<HTMLInputElement | HTMLTextAreaElement>(null)
  const largo = dato.largo || dato.valor.length > 90
  const vacio = !dato.valor.trim()
  const puedeEditar = editable && !dato.enlace
  const abrir = () => { if (!puedeEditar) return; setBorrador(dato.valor); setEditando(true) }
  const cerrar = (guardar: boolean) => { if (guardar && borrador !== dato.valor) alCambiar(borrador); setEditando(false) }
  useEffect(() => { if (editando) ref.current?.focus() }, [editando])

  const valor = editando ? (
    <InputBase inputRef={ref} fullWidth multiline={largo} minRows={largo ? 2 : undefined} maxRows={12} value={borrador}
      onChange={(e) => setBorrador(e.target.value)} onBlur={() => cerrar(true)}
      onKeyDown={(e) => {
        if (e.key === 'Escape') { e.preventDefault(); cerrar(false) }
        if (e.key === 'Enter' && (!largo || e.ctrlKey || e.metaKey)) { e.preventDefault(); cerrar(true) }
      }}
      inputProps={{ 'aria-label': dato.etiqueta }}
      sx={{ fontSize: 14, lineHeight: 1.5, px: 1, py: 0.25, mx: -1, borderRadius: 1.5, bgcolor: 'background.paper', boxShadow: `0 0 0 2px ${PALETA.acento}55` }} />
  ) : dato.enlace ? (
    <Typography variant="body2" component={dato.enlace.href ? 'a' : 'button'} href={dato.enlace.href} target={dato.enlace.href ? '_blank' : undefined}
      rel={dato.enlace.href ? 'noopener noreferrer' : undefined} onClick={dato.enlace.alAbrir}
      sx={{ color: PALETA.acento, textAlign: 'left', background: 'none', border: 0, p: 0, font: 'inherit', cursor: 'pointer', textDecoration: 'none', '&:hover': { textDecoration: 'underline' } }}>
      {dato.valor}
    </Typography>
  ) : (
    <Typography variant="body2" role={puedeEditar ? 'button' : undefined} tabIndex={puedeEditar ? 0 : undefined}
      onClick={abrir} onKeyDown={(e) => { if (e.key === 'Enter') abrir() }}
      title={puedeEditar ? 'Tocar para editar' : undefined}
      sx={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', color: vacio ? 'text.disabled' : 'text.primary', cursor: puedeEditar ? 'text' : 'default',
        px: 1, mx: -1, borderRadius: 1.5, '&:hover': puedeEditar ? { bgcolor: 'action.hover' } : undefined }}>
      {vacio ? 'Tocar para escribir' : dato.valor}
    </Typography>
  )

  // El rótulo encima del valor en una tarjeta angosta (celular, tres columnas); al lado, cuando la tarjeta es ancha y el
  // valor es corto. Se decide por el ancho de la TARJETA (consulta de contenedor), no por el de la ventana.
  return (
    <Box sx={{
      display: 'flex', alignItems: 'flex-start', gap: 0.5, py: 0.75, borderBottom: '1px solid', borderColor: 'divider',
      '&:last-of-type': { borderBottom: 0 },
      '& .copiar-fila': { opacity: { xs: 0.55, md: 0 }, transition: 'opacity .15s' },
      '&:hover .copiar-fila, & .copiar-fila:focus-visible': { opacity: 1 },
      // Sin ratón no hay «pasar por encima» (2026-11-13, un día solo con el celular): en un táctil se ve siempre.
      '@media (hover: none)': { '& .copiar-fila': { opacity: 1 } },
    }}>
      <Box sx={{ flex: 1, minWidth: 0, display: 'grid', rowGap: 0.125,
        ...(largo ? {} : { '@container ficha (min-width: 440px)': { gridTemplateColumns: 'minmax(120px, 36%) minmax(0, 1fr)', columnGap: 1.5, alignItems: 'baseline' } }) }}>
        <Typography variant="caption" color="text.secondary" sx={{ lineHeight: 1.45, display: 'flex', alignItems: 'center', gap: 0.5, minWidth: 0 }}>
          {dato.etiqueta}
          {cambiado && <Box component="span" title="Sin guardar" sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: PALETA.acento, flexShrink: 0 }} />}
        </Typography>
        <Box sx={{ minWidth: 0 }}>
          {valor}
          {editando && dato.ayuda && <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.25, overflowWrap: 'anywhere' }}>{dato.ayuda}</Typography>}
          {!editando && !vacio && dato.aviso?.(dato.valor) && (
            <Typography variant="caption" component="div" sx={{ mt: 0.25, color: PALETA.aviso }}>{dato.aviso(dato.valor)}</Typography>
          )}
        </Box>
      </Box>
      <Box sx={{ width: 26, flexShrink: 0, pt: 0.25 }}>{!vacio && !editando && <BotonCopiar texto={dato.enlace?.href ?? dato.valor} etiqueta={dato.etiqueta} />}</Box>
    </Box>
  )
}

/** Una sección de la ficha: el encabezado con su «Copiar» y las filas con valor; lo vacío, resumido en una línea. */
export function SeccionFicha({ titulo, nota, datos, editable, siempre, cambiados, alCambiar, alAvisar, extra }: {
  titulo: string
  /** Una línea tenue bajo el título (de dónde sale el dato, quién lo pone). */
  nota?: string
  datos: DatoFicha[]
  editable: boolean
  /** Muestra también los vacíos (la situación oficial: se ve que falta). */
  siempre?: boolean
  cambiados?: Set<string>
  alCambiar: (clave: string, valor: string) => void
  alAvisar?: (ok: boolean) => void
  extra?: ReactNode
}) {
  const [completar, setCompletar] = useState(false)
  const llenos = datos.filter((d) => d.valor.trim() || cambiados?.has(d.clave))
  const vacios = datos.filter((d) => !llenos.includes(d))
  const visibles = siempre || completar ? datos : llenos
  const texto = textoDeSeccion(titulo, datos)
  return (
    <Box component="section" aria-label={titulo} sx={{ containerType: 'inline-size', containerName: 'ficha', minWidth: 0, breakInside: 'avoid', mb: 1.5, p: { xs: 1.5, sm: 1.75 }, pt: { xs: 1.25, sm: 1.5 }, borderRadius: 3, bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider' }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: nota ? 0 : 0.5 }}>
        <Typography variant="subtitle2" component="h3" sx={{ fontWeight: 600, flex: 1, minWidth: 0 }}>{titulo}</Typography>
        {texto && <BotonCopiar texto={texto} etiqueta={`la sección «${titulo}»`} alAvisar={alAvisar} visible />}
      </Box>
      {nota && <Typography variant="caption" color="text.secondary" component="p" sx={{ mb: 0.5, lineHeight: 1.4 }}>{nota}</Typography>}
      {visibles.map((d) => <FilaDato key={d.clave} dato={d} editable={editable} cambiado={cambiados?.has(d.clave)} alCambiar={(v) => alCambiar(d.clave, v)} />)}
      {!siempre && vacios.length > 0 && editable && (
        <Button size="small" color="inherit" onClick={() => setCompletar((c) => !c)} sx={{ mt: 0.5, px: 1, ml: -1, color: 'text.secondary', textTransform: 'none', fontWeight: 400 }}>
          {completar ? 'Ocultar los vacíos' : `Completar ${vacios.length} dato${vacios.length === 1 ? '' : 's'} vacío${vacios.length === 1 ? '' : 's'}`}
        </Button>
      )}
      {extra}
    </Box>
  )
}
