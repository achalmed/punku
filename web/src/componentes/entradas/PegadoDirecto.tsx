/**
 * EL RESULTADO DEL PROMPT, EN UNA SOLA ACCIÓN (2026-10-31; `POST /api/entradas/pegar`).
 *
 * Edison: «cuando subo un documento no se están reconociendo o no se están guardando los resultados del prompt». En la
 * subida había que pegar, pulsar «Leer», revisar la tabla y pulsar «Aplicar»; quien registraba antes de «Aplicar»
 * perdía el resultado sin aviso. Aquí, pegar ya lee y aplica a la ficha; lo que se registra sin haberse aplicado se
 * aplica antes de guardar (SubirEntradas); lo que no se reconoce dice por qué, nunca falla en silencio.
 *
 * 2026-11-13 (Edison: «basta con un botón que abra una mini ventana»): en la ficha de un recibido ya registrado la caja
 * no ocupa la pantalla; quedan «Copiar el prompt» y «Pegar el resultado», que abre una ventana pequeña con el campo y su
 * ayuda. Leer, aplicar y guardar no cambian, y pegar en cualquier parte de la ficha sigue aplicándolo.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import ContentPasteIcon from '@mui/icons-material/ContentPaste'
import { tipologia, tipologiaParaPrompt } from './modelo'
import { api } from '@qillqa/tiqsi'

/** Copia al portapapeles el prompt de recepción con la tipología vigente al final (2026-11-07: un tipo nuevo de
 *  `tipologia.yml` llega al prompt sin editarlo) → qué decirle a la persona. Es UN SOLO prompt: el de la ficha, el de la
 *  subida y el de un anexo suelto son el mismo; lo que cambia es sobre cuántos documentos se corre (2026-12-07). */
export async function copiarPromptRecibido(): Promise<string> {
  try {
    const p = await api<{ texto: string }>('/api/pegar/prompt/documento-recibido')
    const t = await tipologia().then(tipologiaParaPrompt).catch(() => '')
    await navigator.clipboard.writeText(p.texto + t)
    return 'Prompt copiado.'
  } catch {
    return 'No se pudo copiar el prompt.'
  }
}

export interface EstadoPegado {
  fase: 'vacio' | 'pendiente' | 'leyendo' | 'aplicado' | 'error'
  /** El error en palabras, o el resumen de lo aplicado. */
  mensaje?: string
  /** El error es que el resultado describe OTRO documento (2026-11-17, `pegado_ajeno`): no es cosa de formato. */
  ajeno?: boolean
  avisos?: string[]
}

export default function PegadoDirecto({ texto, estado, alCambiar, alAplicar, varios, enFicha = false }: {
  texto: string
  estado: EstadoPegado
  alCambiar: (texto: string) => void
  /** Lee y aplica a la ficha el texto dado (el pegado recién soltado o lo escrito en la caja). */
  alAplicar: (texto: string) => void
  /** Cuántos archivos tiene el envío (la ayuda lo dice). */
  varios: number
  /** En la ficha de un recibido ya registrado (2026-11-03): pegar lee, aplica y GUARDA. */
  enFicha?: boolean
}) {
  const [copiado, setCopiado] = useState('')
  const copiarPrompt = () => void copiarPromptRecibido().then(setCopiado)
  // En la ficha, la caja va en una ventana pequeña; se cierra sola cuando el resultado quedó guardado.
  const [abierta, setAbierta] = useState(false)
  // En la subida, tras aplicar, lo pegado se esconde en una línea; se vuelve a ver para corregirlo.
  const [verTexto, setVerTexto] = useState(false)
  useEffect(() => { if (estado.fase !== 'aplicado') setVerTexto(false) }, [estado.fase])
  useEffect(() => { if (estado.fase === 'aplicado') setAbierta(false) }, [estado.fase])
  const caja = (
    <TextField
      size="small" multiline minRows={3} maxRows={8} value={texto} inputProps={{ 'data-pegado': '1' }} autoFocus={enFicha} fullWidth
      placeholder="El bloque que empieza por «tipo: documento-recibido»"
      onChange={(e) => alCambiar(e.target.value)}
      onPaste={(e) => {
        // Pegar es aplicar: se lee lo que quedará en la caja.
        const pegado = e.clipboardData.getData('text')
        if (!pegado.trim()) return
        const caja = e.target as HTMLTextAreaElement
        const nuevo = texto.slice(0, caja.selectionStart ?? texto.length) + pegado + texto.slice(caja.selectionEnd ?? texto.length)
        setTimeout(() => alAplicar(nuevo), 0)
      }}
    />
  )
  const error = estado.fase === 'error' && (
    <Alert severity="error" sx={{ py: 0 }}>
      {estado.ajeno ? <>No se aplicó. {estado.mensaje}</>
        : <>No se pudo leer: {estado.mensaje} Revise que pegó el bloque completo, desde «tipo: documento-recibido».</>}
    </Alert>
  )

  if (enFicha) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', '@media (pointer: coarse)': { '& .MuiButton-root': { minHeight: 40 } } }}>
          <Button size="small" variant="outlined" startIcon={<ContentPasteIcon fontSize="small" />} onClick={() => setAbierta(true)}
            title="También se puede pegar en cualquier parte de esta ficha">Pegar el resultado</Button>
          <Button size="small" startIcon={<ContentCopyIcon fontSize="small" />} onClick={copiarPrompt}>Copiar el prompt</Button>
          {copiado && <Typography variant="caption" color="text.secondary">{copiado}</Typography>}
        </Box>
        {/* Lo pegado en cualquier parte de la ficha también pasa por aquí: se ve leyendo, el error o lo guardado. */}
        {estado.fase === 'leyendo' && !abierta && <LinearProgress />}
        {!abierta && error}
        {estado.fase === 'aplicado' && <Alert severity="success" sx={{ py: 0 }}>{estado.mensaje}</Alert>}
        {(estado.avisos ?? []).map((a) => <Alert key={a} severity="info" sx={{ py: 0 }}>{a}</Alert>)}
        <Dialog open={abierta} onClose={() => setAbierta(false)} fullWidth maxWidth="sm">
          <DialogTitle sx={{ pb: 0.5 }}>Resultado del prompt</DialogTitle>
          <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            <Typography variant="body2" color="text.secondary">
              Dele a la IA el prompt con el PDF y pegue aquí lo que devuelva: se aplica y se guarda solo.
            </Typography>
            {caja}
            {estado.fase === 'leyendo' && <LinearProgress />}
            {error}
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setAbierta(false)}>Cerrar</Button>
            <Button variant="contained" disableElevation disabled={!texto.trim() || estado.fase === 'leyendo'} onClick={() => alAplicar(texto)}>Leer y aplicar</Button>
          </DialogActions>
        </Dialog>
      </Box>
    )
  }

  // Ya aplicado (2026-11-15, Edison: «ya copié el prompt y pegué el resultado: “Copiar el prompt” ya no sería necesario» y
  // «antes había un botón Leer»): una línea con lo aplicado, «Volver a leer» y «Ver lo pegado»; «Copiar el prompt», discreto.
  const enLinea = estado.fase === 'aplicado' && !verTexto
  const discreto = { minWidth: 0, px: 0.75, color: 'text.secondary', fontWeight: 500, fontSize: 12.5 }
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75, p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider' }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, flexWrap: 'wrap' }}>
        <Typography variant="subtitle2" sx={{ flex: 1, minWidth: 0 }}>Resultado del prompt</Typography>
        {enLinea && <Button size="small" sx={discreto} onClick={() => setVerTexto(true)}>Ver lo pegado</Button>}
        {enLinea && <Button size="small" sx={discreto} onClick={() => alAplicar(texto)}>Volver a leer</Button>}
        <Button size="small" sx={estado.fase === 'aplicado' ? discreto : undefined} startIcon={estado.fase === 'aplicado' ? undefined : <ContentCopyIcon fontSize="small" />}
          onClick={copiarPrompt}>Copiar el prompt</Button>
      </Box>
      {!enLinea && (
        <Typography variant="caption" color="text.secondary">
          {varios > 1
            ? `Dele a la IA el prompt con los ${varios} archivos y pegue aquí (o en cualquier parte de esta ventana) lo que devuelva: se aplica solo. Si son documentos distintos, cada uno queda con su ficha.`
            : 'Dele a la IA el prompt con el archivo y pegue aquí (o en cualquier parte de esta ventana) lo que devuelva: se aplica solo a la ficha.'}
          {copiado && ` ${copiado}`}
        </Typography>
      )}
      {enLinea && copiado && <Typography variant="caption" color="text.secondary">{copiado}</Typography>}
      {!enLinea && caja}
      {estado.fase === 'leyendo' && <LinearProgress />}
      {(estado.fase === 'pendiente' || (estado.fase === 'aplicado' && verTexto)) && texto.trim() && (
        <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
          <Typography variant="caption" color="text.secondary" sx={{ flex: 1 }}>
            {estado.fase === 'pendiente' ? 'Aún no se aplicó: se aplicará al registrar.' : 'Si lo corrige, vuelva a leerlo.'}
          </Typography>
          {estado.fase === 'aplicado' && <Button size="small" sx={discreto} onClick={() => setVerTexto(false)}>Ocultar</Button>}
          <Button size="small" variant="contained" disableElevation onClick={() => alAplicar(texto)}>Leer y aplicar</Button>
        </Box>
      )}
      {estado.fase === 'aplicado' && <Alert severity="success" sx={{ py: 0 }}>{estado.mensaje}</Alert>}
      {error}
      {(estado.avisos ?? []).map((a) => <Alert key={a} severity="info" sx={{ py: 0 }}>{a}</Alert>)}
    </Box>
  )
}
