/**
 * FOTOGRAFIAR PÁGINAS (2026-12-19, Fase 13, M1 paso 1 de Qillqa): un documento que llegó en papel se registra con la
 * cámara del celular. Una foto por página; aquí se ordenan, se giran y se quitan, y al terminar se arma UN PDF en el
 * equipo (`escaneo.ts`) que entra a la subida como cualquier otro: el servidor lee su ficha y le pone el texto (OCR).
 * En la computadora, el mismo botón une varias imágenes en un PDF.
 */
import { useEffect, useRef, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import LinearProgress from '@mui/material/LinearProgress'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import PhotoCameraOutlinedIcon from '@mui/icons-material/PhotoCameraOutlined'
import CollectionsOutlinedIcon from '@mui/icons-material/CollectionsOutlined'
import RotateRightIcon from '@mui/icons-material/RotateRight'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import { PALETA } from '@qillqa/tiqsi'
import { girarDerecha, mover, pdfDeFotos, type Giro } from './escaneo'

interface Pagina {
  id: number
  foto: File
  url: string
  giro: Giro
}

let siguiente = 1

/** El botón que abre la ventana: delineado, junto a la zona de soltar (la acción rellena es «Registrar»). */
export function BotonFotografiar({ alListo, compacto = false }: { alListo: (pdf: File) => void; compacto?: boolean }) {
  const [abierto, setAbierto] = useState(false)
  return (
    <>
      <Button variant="outlined" size={compacto ? 'small' : 'medium'} startIcon={<PhotoCameraOutlinedIcon />}
        onClick={() => setAbierto(true)} sx={{ alignSelf: compacto ? 'flex-start' : 'center', mt: 1 }}>
        Fotografiar páginas
      </Button>
      <FotografiarPaginas abierto={abierto} alCerrar={() => setAbierto(false)}
        alListo={(pdf) => { setAbierto(false); alListo(pdf) }} />
    </>
  )
}

export default function FotografiarPaginas({ abierto, alCerrar, alListo }: {
  abierto: boolean
  alCerrar: () => void
  /** El PDF armado, con todas las páginas en orden. */
  alListo: (pdf: File) => void
}) {
  const [paginas, setPaginas] = useState<Pagina[]>([])
  const [armando, setArmando] = useState(false)
  const [error, setError] = useState('')
  const vivas = useRef<Pagina[]>([])
  vivas.current = paginas

  // Al cerrar se sueltan las vistas previas (cada una retiene su foto en memoria).
  const vaciar = () => {
    vivas.current.forEach((p) => URL.revokeObjectURL(p.url))
    setPaginas([])
    setError('')
  }
  useEffect(() => {
    if (!abierto) vaciar()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto])
  useEffect(() => () => vivas.current.forEach((p) => URL.revokeObjectURL(p.url)), [])

  const sumar = (lista: FileList | null) => {
    const fotos = Array.from(lista ?? []).filter((f) => f.type.startsWith('image/') || /\.(jpe?g|png|webp|heic|heif)$/i.test(f.name))
    if (!fotos.length) return
    setError('')
    setPaginas((ps) => [...ps, ...fotos.map((foto) => ({ id: siguiente++, foto, url: URL.createObjectURL(foto), giro: 0 as Giro }))])
  }

  const quitar = (id: number) => setPaginas((ps) => {
    const p = ps.find((x) => x.id === id)
    if (p) URL.revokeObjectURL(p.url)
    return ps.filter((x) => x.id !== id)
  })

  const listo = async () => {
    setArmando(true)
    setError('')
    try {
      alListo(await pdfDeFotos(paginas.map((p) => ({ foto: p.foto, giro: p.giro }))))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo armar el PDF.')
    } finally {
      setArmando(false)
    }
  }

  // Un toque fuera no tira las fotos ya tomadas.
  const cerrar = (_: unknown, motivo?: string) => {
    if (armando || (motivo === 'backdropClick' && paginas.length)) return
    alCerrar()
  }

  const entrada = (camara: boolean) => (
    <input type="file" hidden accept="image/*" multiple={!camara} {...(camara ? { capture: 'environment' } : {})}
      onChange={(e) => { sumar(e.target.files); e.target.value = '' }} />
  )

  return (
    <Dialog open={abierto} onClose={cerrar} maxWidth="md" fullWidth>
      <DialogTitle>Fotografiar páginas</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Una foto por página, de frente y con buena luz. Se arma un solo PDF en este equipo y la Mesa de Partes lee su ficha.
        </Typography>
        {/* minmax(0, 1fr): en el celular las dos columnas no se salen por la derecha con sus cuatro botones. */}
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: 'repeat(2, minmax(0, 1fr))', sm: 'repeat(4, minmax(0, 1fr))' }, gap: 1.5 }}>
          {paginas.map((p, i) => (
            <Box key={p.id} sx={{ display: 'flex', flexDirection: 'column', gap: 0.5, minWidth: 0 }}>
              <Box sx={{ position: 'relative', aspectRatio: '3 / 4', borderRadius: 1.5, overflow: 'hidden', bgcolor: PALETA.superficieTenue,
                border: '1px solid', borderColor: 'divider', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                {/* Girada un cuarto, la foto cabe con el ancho y el alto de la casilla cruzados (3:4 ↔ 4:3). */}
                <Box component="img" src={p.url} alt={`Página ${i + 1}`}
                  sx={{ maxWidth: p.giro % 180 ? '133%' : '100%', maxHeight: p.giro % 180 ? '75%' : '100%', objectFit: 'contain',
                    transform: `rotate(${p.giro}deg)`, transition: 'transform .2s' }} />
                <Typography variant="caption" sx={{ position: 'absolute', top: 6, left: 6, px: 0.75, borderRadius: 1, fontWeight: 600,
                  bgcolor: 'background.paper', boxShadow: 1 }}>{i + 1}</Typography>
              </Box>
              <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <Tooltip title="Antes"><span>
                  <IconButton size="small" aria-label="Mover antes" disabled={i === 0 || armando}
                    onClick={() => setPaginas((ps) => mover(ps, i, -1))}><ArrowBackIcon fontSize="small" /></IconButton>
                </span></Tooltip>
                <Tooltip title="Después"><span>
                  <IconButton size="small" aria-label="Mover después" disabled={i === paginas.length - 1 || armando}
                    onClick={() => setPaginas((ps) => mover(ps, i, 1))}><ArrowForwardIcon fontSize="small" /></IconButton>
                </span></Tooltip>
                <Tooltip title="Girar"><span>
                  <IconButton size="small" aria-label="Girar a la derecha" disabled={armando}
                    onClick={() => setPaginas((ps) => ps.map((x) => (x.id === p.id ? { ...x, giro: girarDerecha(x.giro) } : x)))}>
                    <RotateRightIcon fontSize="small" />
                  </IconButton>
                </span></Tooltip>
                <Tooltip title="Quitar"><span>
                  <IconButton size="small" aria-label="Quitar la página" disabled={armando} onClick={() => quitar(p.id)}>
                    <DeleteOutlineIcon fontSize="small" />
                  </IconButton>
                </span></Tooltip>
              </Box>
            </Box>
          ))}
          <Box component="label" sx={{ aspectRatio: '3 / 4', borderRadius: 1.5, cursor: armando ? 'default' : 'pointer',
            border: '2px dashed', borderColor: PALETA.bordeFuerte, bgcolor: PALETA.superficieTenue,
            display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 1, textAlign: 'center', p: 1 }}>
            <PhotoCameraOutlinedIcon sx={{ fontSize: 40, color: 'primary.main' }} />
            <Typography variant="body2" sx={{ fontWeight: 600 }}>{paginas.length ? 'Otra página' : 'Tomar foto'}</Typography>
            {!armando && entrada(true)}
          </Box>
        </Box>
        <Button component="label" size="small" startIcon={<CollectionsOutlinedIcon />} disabled={armando} sx={{ mt: 1.5 }}>
          Elegir de la galería
          {entrada(false)}
        </Button>
        {armando && <LinearProgress sx={{ mt: 2 }} />}
        {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => cerrar(null)} disabled={armando}>Cancelar</Button>
        <Button variant="contained" disabled={!paginas.length || armando} onClick={() => void listo()}>
          {armando ? 'Armando el PDF…' : paginas.length === 1 ? 'Listo, 1 página' : `Listo, ${paginas.length} páginas`}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
