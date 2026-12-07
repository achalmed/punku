/**
 * COMPARTIR UNA RESPUESTA con quien la pidió (2026-11-14; punku/api_hilo.py, punku/compartir.py).
 *
 * Edison: al volver a la institución, desde el celular, costó encontrar la respuesta y compartirla (descargar, buscar el
 * número de la encargada, escribir el mensaje). Aquí, en pocos toques: el contacto ya viene del Directorio (o se escribe
 * otro), el mensaje ya está escrito y se corrige, y una salida: WhatsApp con el enlace temporal al PDF (la recomendada),
 * el PDF por el menú de compartir del celular, el correo o su mesa de partes. Cada salida queda registrada; abrir WhatsApp
 * no prueba que llegó, así que el registro dice «compartido», no «recibido».
 *
 * El enlace se crea al abrir (el navegador del celular no deja abrir WhatsApp tras esperar al servidor): si no se usa,
 * vence solo, y se puede retirar desde la lista de lo compartido.
 */
import { useEffect, useRef, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Dialog from '@mui/material/Dialog'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import LinearProgress from '@mui/material/LinearProgress'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import AccountBalanceOutlinedIcon from '@mui/icons-material/AccountBalanceOutlined'
import CloseIcon from '@mui/icons-material/Close'
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined'
import IosShareOutlinedIcon from '@mui/icons-material/IosShareOutlined'
import MailOutlineIcon from '@mui/icons-material/MailOutline'
import WhatsAppIcon from '@mui/icons-material/WhatsApp'
import InboxOutlinedIcon from '@mui/icons-material/InboxOutlined'
import { PALETA, api, descargarArchivo, descargarBlob } from '@qillqa/tiqsi'
import { numeroWhatsapp, type Beneficiario, type ContactoBeneficiario } from './casoCompleto'

interface Preparacion {
  texto: string
  asunto_correo: string
  archivo: { id: number; nombre: string; ruta: string }
  enlace: { id: number; ruta: string; url: string; vence_en: string; vence_texto: string } | null
  base: string
}

type Via = 'whatsapp' | 'pdf' | 'correo' | 'mesa_partes' | 'enlace' | 'tramite'

const DIAS = [{ v: 1, t: 'Enlace por 1 día' }, { v: 7, t: 'Enlace por 7 días' }, { v: 30, t: 'Enlace por 30 días' }, { v: 0, t: 'Sin enlace' }]

/** Una fila elegible de contacto: lo que es y el dato, en dos líneas; 44 px para el dedo. */
function FilaContacto({ c, elegido, alElegir }: { c: ContactoBeneficiario; elegido: boolean; alElegir: () => void }) {
  return (
    <ButtonBase onClick={alElegir} aria-pressed={elegido}
      sx={{ display: 'flex', justifyContent: 'flex-start', textAlign: 'left', width: '100%', minHeight: 44, px: 1.25, py: 0.75,
        borderRadius: 1.5, border: '1px solid', borderColor: elegido ? 'text.primary' : 'divider' }}>
      <Box sx={{ minWidth: 0 }}>
        <Typography variant="body2" sx={{ fontWeight: elegido ? 600 : 400, overflowWrap: 'anywhere' }}>{c.valor}</Typography>
        <Typography variant="caption" color="text.secondary">{c.etiqueta}</Typography>
      </Box>
    </ButtonBase>
  )
}

export default function CompartirRespuesta({ abierto, entradaId, titulo, pedidoId, beneficiario, alCerrar, alCompartido, alAvisar, queEs = 'respuesta' }: {
  abierto: boolean
  /** El recibido que se comparte (la respuesta). */
  entradaId: number
  /** Cómo se nombra en el título («Oficio N° 0456 de la UGEL»). */
  titulo: string
  pedidoId: number | null
  beneficiario: Beneficiario
  alCerrar: () => void
  alCompartido: () => void
  alAvisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
  /** «documento» (2026-11-15): «Compartir» desde la cabecera de cualquier recibido; el mensaje no habla de una respuesta. */
  queEs?: 'respuesta' | 'documento'
}) {
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))
  const [prep, setPrep] = useState<Preparacion | null>(null)
  const [error, setError] = useState('')
  const [dias, setDias] = useState(7)
  const [texto, setTexto] = useState('')
  const [elegido, setElegido] = useState<number>(0)
  const [otro, setOtro] = useState('')
  const urlEnlace = useRef('')
  const pdf = useRef<File | null>(null)
  const puedeCompartir = typeof navigator !== 'undefined' && typeof navigator.share === 'function'
  const contactos = beneficiario.contactos

  const completar = (t: string) => t.split('{enlace}').join(urlEnlace.current)

  const preparar = async (d: number, anterior: Preparacion | null) => {
    setError('')
    try {
      // Cambiar los días retira el enlace anterior: no quedan dos vigentes del mismo envío.
      if (anterior?.enlace) await api(`/api/entradas/compartidos/enlaces/${anterior.enlace.id}/retirar`, { method: 'POST' }).catch(() => {})
      const p = await api<Preparacion>(`/api/entradas/${entradaId}/compartir/preparar`, {
        method: 'POST', body: JSON.stringify({ archivo_id: 0, pedido_id: pedidoId, destinatario: beneficiario.nombre, dias: d, que_es: queEs }),
      })
      urlEnlace.current = p.enlace ? (p.enlace.url || `${p.base || window.location.origin}${p.enlace.ruta}`) : ''
      setPrep(p)
      setTexto(completar(p.texto))
      // El PDF se baja ya, para que «Enviar el PDF» no espere (el menú de compartir pide el archivo al tocar).
      pdf.current = null
      if (puedeCompartir) {
        descargarBlob(p.archivo.ruta).then((b) => { pdf.current = new File([b], p.archivo.nombre.replace(/\.[^.]+$/, '') + '.pdf', { type: 'application/pdf' }) }).catch(() => {})
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo preparar el mensaje.')
    }
  }

  useEffect(() => {
    if (!abierto) return
    setPrep(null)
    usado.current = false
    setDias(7)
    setOtro('')
    setElegido(0)
    void preparar(7, null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto, entradaId])

  // El destino: lo que se escribió en «Otro» manda; si no, el contacto elegido.
  const escrito = otro.trim()
  const destino: ContactoBeneficiario | null = escrito
    ? { via: escrito.includes('@') ? 'correo' : 'whatsapp', valor: escrito, etiqueta: 'Escrito a mano' }
    : contactos[elegido] ?? null
  const numero = destino && destino.via === 'whatsapp' ? numeroWhatsapp(destino.valor) : ''
  const correo = destino && destino.valor.includes('@') ? destino.valor : ''
  const mesa = contactos.find((c) => c.via === 'mesa_partes')

  // Si se cierra sin compartir, el enlace que se creó al abrir se retira (2026-11-14: quedaba vigente sin que nadie
  // lo enviara).
  const usado = useRef(false)
  const cerrar = () => {
    if (!usado.current && prep?.enlace) void api(`/api/entradas/compartidos/enlaces/${prep.enlace.id}/retirar`, { method: 'POST' }).catch(() => {})
    alCerrar()
  }
  const registrar = (via: Via, contacto: string) => {
    usado.current = true
    void api(`/api/entradas/${entradaId}/compartir`, {
      method: 'POST',
      body: JSON.stringify({ via, archivo_id: 0, pedido_id: pedidoId, persona_id: beneficiario.persona_id, institucion_id: beneficiario.institucion_id,
        destinatario: beneficiario.nombre, contacto, texto, enlace_id: prep?.enlace?.id ?? null }),
    }).then(() => alCompartido()).catch(() => alAvisar('error', 'Se abrió, pero no se pudo registrar lo compartido.'))
  }

  // Cada salida abre ANTES de hablar con el servidor (en el mismo toque), o el celular bloquea la ventana.
  const porWhatsapp = () => {
    window.open(`https://wa.me/${numero}?text=${encodeURIComponent(texto)}`, '_blank', 'noopener')
    registrar('whatsapp', numero)
  }
  const porCorreo = (a: string) => {
    window.location.href = `mailto:${a}?subject=${encodeURIComponent(prep?.asunto_correo ?? '')}&body=${encodeURIComponent(texto)}`
    registrar(a === mesa?.valor ? 'mesa_partes' : 'correo', a)
  }
  const elPdf = async () => {
    if (!prep) return
    try {
      const archivo = pdf.current ?? new File([await descargarBlob(prep.archivo.ruta)], prep.archivo.nombre, { type: 'application/pdf' })
      const datos: ShareData = { files: [archivo], text: texto }
      if (navigator.canShare && !navigator.canShare(datos)) {
        await descargarArchivo(prep.archivo.ruta, prep.archivo.nombre)
        return
      }
      await navigator.share(datos)
      registrar('pdf', destino?.valor ?? '')
    } catch (e) {
      if ((e as Error)?.name !== 'AbortError') alAvisar('error', 'No se pudo compartir el PDF.')
    }
  }
  const suMesa = () => {
    if (!mesa || !prep) return
    if (mesa.valor.includes('@')) { porCorreo(mesa.valor); return }
    window.open(mesa.valor, '_blank', 'noopener')
    void descargarArchivo(prep.archivo.ruta, prep.archivo.nombre)
    registrar('mesa_partes', mesa.valor)
    alAvisar('info', 'Se abrió su mesa de partes y se descargó el PDF para adjuntarlo.')
  }
  // C4 (2026-11-14): el pedido llegó por nuestra mesa virtual: la respuesta queda en su trámite y la descarga desde su
  // seguimiento. Entregarla deja el trámite atendido, como «Atender»; por eso se confirma.
  const [entregando, setEntregando] = useState(false)
  const [confirmarTramite, setConfirmarTramite] = useState(false)
  const alTramite = async () => {
    const t = beneficiario.tramite
    if (!t || !prep) return
    setConfirmarTramite(false)
    setEntregando(true)
    try {
      await api(`/api/entradas/${entradaId}/compartir/tramite`, { method: 'POST', body: JSON.stringify({ pedido_id: pedidoId, archivo_id: 0, texto }) })
      usado.current = true
      alAvisar('success', `La respuesta quedó en el trámite ${t.expediente}.`)
      alCompartido()
    } catch (e) {
      alAvisar('error', e instanceof Error && e.message ? e.message : 'No se pudo dejar la respuesta en el trámite.')
    } finally {
      setEntregando(false)
    }
  }
  const copiarEnlace = async () => {
    try {
      await navigator.clipboard.writeText(urlEnlace.current)
      alAvisar('success', 'Enlace copiado.')
    } catch {
      // Sin permiso de portapapeles (algunos navegadores dentro de otra app): se muestra para copiarlo a mano.
      window.prompt('Copie el enlace:', urlEnlace.current)
    }
    registrar('enlace', '')
  }

  const grande = { minHeight: 44, justifyContent: 'flex-start', px: 1.5, textTransform: 'none' } as const

  return (
    <Dialog open={abierto} onClose={cerrar} fullWidth maxWidth="sm" fullScreen={celular}>
      <DialogTitle sx={{ display: 'flex', alignItems: 'center', gap: 1, pr: 1 }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography variant="h6" component="div" sx={{ fontSize: 18 }}>{queEs === 'documento' ? 'Compartir el documento' : 'Compartir la respuesta'}</Typography>
          <Typography variant="body2" color="text.secondary" noWrap title={titulo}>{titulo}</Typography>
        </Box>
        <IconButton onClick={cerrar} aria-label="Cerrar" sx={{ width: 44, height: 44 }}><CloseIcon /></IconButton>
      </DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        {!prep && !error && <LinearProgress />}
        {error && <Alert severity="error">{error}</Alert>}
        {prep && (
          <>
            <Box>
              <Typography variant="overline" color="text.secondary">Para</Typography>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>{beneficiario.nombre || 'Quien lo pidió'}</Typography>
              {(beneficiario.cargo || beneficiario.institucion) && (
                <Typography variant="body2" color="text.secondary">{[beneficiario.cargo, beneficiario.institucion].filter(Boolean).join(' · ')}</Typography>
              )}
            </Box>
            {contactos.filter((c) => c.via !== 'mesa_partes').length > 0 && (
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
                {contactos.map((c, i) => c.via === 'mesa_partes' ? null : (
                  <FilaContacto key={`${c.via}-${c.valor}`} c={c} elegido={!escrito && elegido === i} alElegir={() => { setOtro(''); setElegido(i) }} />
                ))}
              </Box>
            )}
            <TextField size="small" label={contactos.length ? 'Otro celular o correo' : 'Celular o correo'} value={otro}
              onChange={(e) => setOtro(e.target.value)} placeholder="987 654 321 o nombre@institucion.gob"
              helperText={!contactos.length ? 'Su ficha del Directorio no tiene celular ni correo.' : ' '} />
            <TextField select size="small" label="El PDF" value={dias} onChange={(e) => { const d = Number(e.target.value); setDias(d); void preparar(d, prep) }}
              helperText={prep.enlace ? `El enlace abre solo este PDF y vence el ${prep.enlace.vence_texto}.` : 'Va como archivo, por el menú de compartir o adjunto.'}>
              {DIAS.map((d) => <MenuItem key={d.v} value={d.v}>{d.t}</MenuItem>)}
            </TextField>
            <TextField label="Mensaje" multiline minRows={5} maxRows={12} value={texto} onChange={(e) => setTexto(e.target.value)} />
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, pb: 1 }}>
              <Button variant="contained" disableElevation startIcon={<WhatsAppIcon />} sx={grande} disabled={!numero}
                onClick={porWhatsapp}>
                {numero ? `WhatsApp a ${destino?.valor}` : 'WhatsApp (elija un celular)'}
              </Button>
              {puedeCompartir && (
                <Button variant="outlined" startIcon={<IosShareOutlinedIcon />} sx={grande} onClick={() => void elPdf()}>Enviar el PDF</Button>
              )}
              <Button variant="outlined" startIcon={<MailOutlineIcon />} sx={grande} disabled={!correo} onClick={() => porCorreo(correo)}>
                {correo ? `Correo a ${correo}` : 'Correo (elija un correo)'}
              </Button>
              {mesa && (
                <Button variant="outlined" startIcon={<AccountBalanceOutlinedIcon />} sx={grande} onClick={suMesa}>
                  {mesa.valor.includes('@') ? 'Al correo de su mesa de partes' : 'A su mesa de partes virtual'}
                </Button>
              )}
              {beneficiario.tramite && pedidoId != null && (
                <Button variant="outlined" startIcon={<InboxOutlinedIcon />} sx={grande} disabled={entregando} onClick={() => setConfirmarTramite(true)}>
                  {`En su trámite ${beneficiario.tramite.expediente} de la mesa virtual`}
                </Button>
              )}
              {confirmarTramite && beneficiario.tramite && (
                <Alert severity="info" action={
                  <Box sx={{ display: 'flex', gap: 0.5 }}>
                    <Button size="small" onClick={() => setConfirmarTramite(false)}>Cancelar</Button>
                    <Button size="small" variant="contained" disableElevation onClick={() => void alTramite()}>Dejarla</Button>
                  </Box>
                }>
                  La descargará desde su seguimiento.{beneficiario.tramite.estado === 'atendido' ? '' : ' El trámite quedará atendido.'}
                </Alert>
              )}
              {prep.enlace && (
                <Button startIcon={<ContentCopyOutlinedIcon />} sx={{ ...grande, color: PALETA.textoSecundario }} onClick={() => void copiarEnlace()}>
                  Copiar el enlace
                </Button>
              )}
            </Box>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}
