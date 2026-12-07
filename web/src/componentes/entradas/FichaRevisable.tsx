/**
 * LA FICHA COMO LECTURA, NO COMO FORMULARIO (2026-12-07, Edison: «está demasiado abrumado, lleno de formularios… no
 * permite trabajar, revisar correctamente los datos… cuando está así, lleno de formularios, mensajes, letras, no da
 * ganas de revisar ni leer»).
 *
 * El prompt ya llenó la ficha: el trabajo de la persona es COTEJARLA con el PDF, no escribirla. Así que cada dato se
 * lee como texto (rótulo y valor) y un toque —o Intro— lo vuelve su control, y solo ese. Lo que falta se lee «Sin
 * dato» y sigue a un toque; lo que el prompt propuso y nadie confirmó lleva su marca y sale arriba, en «Por
 * confirmar», que es lo único que reclama una decisión.
 *
 * Con el teclado la ficha se recorre entera sin tocar el ratón: Intro abre el dato, Tab pasa al siguiente y lo abre,
 * Esc cierra. El orden es el del documento (se consulta el DOM), así que los datos que aparecen y desaparecen según el
 * caso no lo rompen.
 *
 * La usan la ficha del registro (SubirEntradas) y la del recibido ya registrado (DetalleEntrada), por FormularioFicha.
 */
import { createContext, useContext, useId, useRef, useState, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import { PALETA } from '@qillqa/tiqsi'

/** El borde de lo que falta confirmar. La cáscara mínima no define `avisoBorde`: sin esto el borde cae a negro. */
const bordeAviso = () => PALETA.avisoBorde || PALETA.aviso

export interface OpcionDato {
  v: string
  t: string
  ayuda?: string
}

interface Contexto {
  abierto: string | null
  abrir: (clave: string | null) => void
  mover: (clave: string, paso: 1 | -1) => void
  enfocar: (clave: string) => void
  raiz: React.RefObject<HTMLDivElement | null>
  soloLectura: boolean
}

const CTX = createContext<Contexto | null>(null)

/** El marco de la ficha: guarda qué dato está abierto y recorre los datos en el orden en que se ven. */
export function FichaRevisable({ soloLectura = false, children, sx }: {
  soloLectura?: boolean
  children: ReactNode
  sx?: object
}) {
  const [abierto, setAbierto] = useState<string | null>(null)
  const raiz = useRef<HTMLDivElement | null>(null)
  /** Devuelve el foco al dato: su botón solo existe tras pintarlo, de ahí la espera de un turno. */
  const enfocar = (clave: string) =>
    setTimeout(() => raiz.current?.querySelector<HTMLElement>(`[data-dato="${clave}"]`)?.focus(), 0)
  /** Al siguiente dato (o al anterior) en el orden del documento: lo que se ve es lo que se recorre. */
  const mover = (clave: string, paso: 1 | -1) => {
    const nodos = Array.from(raiz.current?.querySelectorAll<HTMLElement>('[data-dato]') ?? [])
    const i = nodos.findIndex((n) => n.dataset.dato === clave)
    const sig = nodos[i + paso]
    if (sig?.dataset.dato) setAbierto(sig.dataset.dato)
    else {
      setAbierto(null)
      enfocar(clave)
    }
  }
  return (
    <CTX.Provider value={{ abierto, abrir: setAbierto, mover, enfocar, raiz, soloLectura }}>
      <Box ref={raiz} sx={{ display: 'flex', flexDirection: 'column', ...sx }}>{children}</Box>
    </CTX.Provider>
  )
}

/** Un bloque de datos: su nombre en pequeño y sus líneas. Sin caja ni borde: la separación la da el aire. */
export function Grupo({ titulo, children, accion }: { titulo: string; children: ReactNode; accion?: ReactNode }) {
  return (
    <Box sx={{ pt: 2.25, '&:first-of-type': { pt: 0 } }}>
      <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1, pb: 0.25 }}>
        <Typography sx={{ fontSize: 12.5, fontWeight: 600, color: 'text.secondary', letterSpacing: '.01em', flex: 1, minWidth: 0 }}>
          {titulo}
        </Typography>
        {accion}
      </Box>
      <Box>{children}</Box>
    </Box>
  )
}

/** Lo que reclama una decisión, arriba y nada más: un toque lleva al dato y lo abre. Nada si no hay nada pendiente. */
export function PorConfirmar({ puntos }: { puntos: { clave: string; que: string; porque?: string }[] }) {
  const ctx = useContext(CTX)
  if (!puntos.length) return null
  return (
    <Box sx={{ mb: 1.5, borderRadius: 2, border: '1px solid', borderColor: bordeAviso(), bgcolor: PALETA.avisoFondo, px: 1.5, py: 1.25 }}>
      <Typography sx={{ fontSize: 12.5, fontWeight: 600, color: PALETA.avisoOscuro, pb: 0.5 }}>
        {puntos.length === 1 ? 'Falta confirmar un dato' : `Faltan confirmar ${puntos.length} datos`}
      </Typography>
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
        {puntos.map((p) => (
          <Box key={p.clave} sx={{ display: 'flex', gap: 0.75, alignItems: 'baseline', flexWrap: 'wrap' }}>
            <Box
              component="button"
              type="button"
              onClick={() => {
                ctx?.abrir(p.clave)
                ctx?.raiz.current?.querySelector<HTMLElement>(`[data-dato="${p.clave}"]`)?.scrollIntoView({ block: 'nearest' })
              }}
              sx={{ all: 'unset', cursor: 'pointer', fontSize: 13.5, fontWeight: 600, color: PALETA.avisoOscuro,
                textDecoration: 'underline', textDecorationThickness: 1, textUnderlineOffset: 2,
                '&:hover': { textDecorationThickness: 2 }, '&:focus-visible': { outline: '2px solid', outlineOffset: 2 } }}
            >
              {p.que}
            </Box>
            {p.porque && <Typography sx={{ fontSize: 13, color: 'text.secondary', minWidth: 0 }}>{p.porque}</Typography>}
          </Box>
        ))}
      </Box>
    </Box>
  )
}

/**
 * Un dato: rótulo y valor leídos como texto; un toque lo abre en su control. `editor` sirve para el control propio
 * (el directorio del remitente, una campaña con sugerencias); `bajo`, para lo que acompaña al valor (los plazos).
 */
export function Dato({
  clave,
  etiqueta,
  valor,
  texto,
  tipo = 'texto',
  opciones,
  vacio = 'Sin dato',
  porConfirmar = false,
  nota,
  bajo,
  editor,
  alCambiar,
  fuerte = false,
  soloLectura: propioSoloLectura,
  extraEditor,
}: {
  clave: string
  etiqueta: string
  valor?: string | number | null
  /** Cómo se lee el valor, si no es el valor mismo (una fecha en palabras, el rótulo de una opción). */
  texto?: ReactNode
  tipo?: 'texto' | 'parrafo' | 'fecha' | 'numero' | 'select'
  opciones?: OpcionDato[]
  vacio?: string
  porConfirmar?: boolean
  /** Una línea tenue bajo el valor: de dónde salió el dato, qué hay que cotejar. */
  nota?: ReactNode
  /** Lo que va bajo la línea tanto leyendo como editando (los atajos del plazo, un aviso del remitente). */
  bajo?: ReactNode
  /** El control propio, cuando no es una caja ni una lista; `cerrar` lo devuelve a lectura. */
  editor?: (cerrar: () => void) => ReactNode
  alCambiar?: (v: string) => void
  /** El dato que identifica el documento (asunto, remitente): se lee más grande. */
  fuerte?: boolean
  soloLectura?: boolean
  /** Lo que se le pasa al TextField de serie (placeholder, inputProps). */
  extraEditor?: object
}) {
  const ctx = useContext(CTX)
  const propio = useId()
  const id = clave || propio
  const soloLectura = propioSoloLectura ?? ctx?.soloLectura ?? false
  const abierto = ctx?.abierto === id
  const cerrar = () => ctx?.abrir(null)
  const hay = valor !== null && valor !== undefined && String(valor) !== ''
  // El rótulo de la opción manda sobre el código guardado: se lee «Oficio», no «oficio».
  const rotulo = opciones?.find((o) => o.v === String(valor ?? ''))?.t
  const leido = texto ?? rotulo ?? (hay ? String(valor) : null)

  const teclas = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') { e.stopPropagation(); cerrar(); ctx?.enfocar(id) }
    else if (e.key === 'Tab') { e.preventDefault(); ctx?.mover(id, e.shiftKey ? -1 : 1) }
    else if (e.key === 'Enter' && tipo !== 'parrafo') { e.preventDefault(); ctx?.mover(id, 1) }
  }

  const control = editor ? editor(cerrar) : (
    <TextField
      size="small"
      fullWidth
      autoFocus
      select={tipo === 'select'}
      type={tipo === 'fecha' ? 'date' : tipo === 'numero' ? 'number' : undefined}
      multiline={tipo === 'parrafo'}
      minRows={tipo === 'parrafo' ? 2 : undefined}
      maxRows={tipo === 'parrafo' ? 10 : undefined}
      value={(valor as string | number | null) ?? ''}
      label={etiqueta}
      InputLabelProps={tipo === 'fecha' ? { shrink: true } : undefined}
      // Elegir de la lista YA es decidir: se cierra y el ojo sigue bajando.
      SelectProps={tipo === 'select' ? { defaultOpen: true, onClose: () => setTimeout(cerrar, 0) } : undefined}
      onChange={(e) => alCambiar?.(e.target.value)}
      onBlur={tipo === 'select' ? undefined : cerrar}
      {...extraEditor}
    >
      {tipo === 'select' && (opciones ?? []).map((o) => (
        <MenuItem key={o.v} value={o.v}>
          {o.ayuda ? (
            <Box>
              <Typography variant="body2">{o.t}</Typography>
              <Typography variant="caption" color="text.secondary">{o.ayuda}</Typography>
            </Box>
          ) : o.t}
        </MenuItem>
      ))}
    </TextField>
  )

  return (
    <Box sx={{ borderLeft: '3px solid', borderLeftColor: porConfirmar ? bordeAviso() : 'transparent', pl: 1 }}>
      {abierto && !soloLectura ? (
        <Box onKeyDown={teclas} sx={{ py: 0.75 }}>
          {control}
          {nota && <Typography sx={{ fontSize: 12.5, color: 'text.secondary', pt: 0.5 }}>{nota}</Typography>}
          {bajo}
        </Box>
      ) : (
        <Box
          component="button"
          type="button"
          data-dato={id}
          disabled={soloLectura}
          aria-label={`${etiqueta}: ${typeof leido === 'string' ? leido : hay ? String(valor) : vacio}`}
          onClick={() => ctx?.abrir(id)}
          sx={{
            all: 'unset', width: '100%', boxSizing: 'border-box', cursor: soloLectura ? 'default' : 'pointer',
            display: 'grid', gap: { xs: 0, sm: 1.5 }, alignItems: 'baseline', py: 0.6, px: 0.75, mx: -0.75, borderRadius: 1.5,
            gridTemplateColumns: { xs: '1fr', sm: '150px minmax(0, 1fr)' },
            '&:hover': soloLectura ? {} : { bgcolor: PALETA.guindaSuave },
            '&:focus-visible': { outline: '2px solid', outlineColor: 'primary.main', outlineOffset: 1 },
          }}
        >
          <Typography component="span" sx={{ fontSize: 12.5, color: 'text.secondary', lineHeight: 1.5, pt: { sm: 0.25 } }}>
            {etiqueta}
          </Typography>
          <Box sx={{ minWidth: 0 }}>
            {leido ? (
              <Typography component="span" sx={{ display: 'block', fontSize: fuerte ? 15 : 14, fontWeight: fuerte ? 500 : 400,
                lineHeight: 1.45, whiteSpace: 'pre-wrap', wordBreak: 'break-word', color: 'text.primary' }}>
                {leido}
              </Typography>
            ) : (
              <Typography component="span" sx={{ display: 'block', fontSize: 14, fontStyle: 'italic', color: PALETA.apagado }}>
                {vacio}
              </Typography>
            )}
            {nota && <Typography component="span" sx={{ display: 'block', fontSize: 12.5, color: 'text.secondary', pt: 0.25 }}>{nota}</Typography>}
          </Box>
        </Box>
      )}
      {/* Lo que acompaña al dato (pastillas, avisos) va FUERA del botón: un botón no puede llevar otro dentro. */}
      {!abierto && bajo && <Box sx={{ pb: 0.5, pl: { sm: '162px' } }}>{bajo}</Box>}
    </Box>
  )
}
