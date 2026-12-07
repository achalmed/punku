/**
 * EL REMITENTE ANTES DE REGISTRAR (2026-11-15, Edison, con el Oficio N° 1153-2026-D-FCSYH: «no sé de dónde salió… el nombre de
 * la decana es otro; en todo caso en el formulario me debe aparecer para actualizar el Directorio, con el dato del
 * documento»). Debajo de «Cómo llegó y para quién»:
 *
 * - si el remitente que trajo el prompt NO se lee en el documento (`propuestas.remitente_en_documento`), lo dice y ofrece usar
 *   a quien firma según la regla (la ficha automática); quien envió el correo va aparte (`enviado_por`);
 * - si la firma digital o su pie dicen OTRO nombre (2026-11-17, REC-2026-00224: Edison, «el remitente es quien firma el
 *   documento, no quien manda por WhatsApp o por correo, ni su secretaria ni su asistente»), lo dice aunque el nombre del
 *   prompt se lea en el texto (el destinatario también se lee) y ofrece a quien firma con su cargo;
 * - si el remitente no está en el Directorio, ofrece crear el contacto con el nombre, el cargo y la institución del
 *   documento, o vincular el que ya está y ponerle el cargo del documento (`POST /api/entradas/contacto`).
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'
import { hayDirectorio } from './piezas'
import type { DatosFicha, RemitenteEnDocumento } from './modelo'

interface Coincidencias {
  coincide: { persona: { id: number; nombre: string; cargo: string; motivo: string } | null }
}

export default function RemitenteRegistro({ datos, comprobado, enviadoPor, alCambiar }: {
  datos: DatosFicha
  /** ¿El remitente es quien firma? Con quien firma según el PDF (`registro.firmante`): la firma digital, su pie o la regla. */
  comprobado?: RemitenteEnDocumento
  enviadoPor?: string
  alCambiar: (c: Partial<DatosFicha>) => void
}) {
  const nombre = (datos.remitente ?? '').trim()
  const noEsta = Boolean(comprobado && !comprobado.esta && comprobado.nombre.trim() === nombre)
  const otro = (comprobado?.firma ?? '').trim()
  const otroCargo = (comprobado?.firma_cargo ?? '').trim()
  const noFirma = comprobado?.motivo === 'no_firma'
  const deLaFirma = comprobado?.firma_fuente === 'firma_digital' ? 'la firma digital' : comprobado?.firma_fuente === 'pie_de_firma' ? 'el pie de firma' : ''
  const [coincide, setCoincide] = useState<Coincidencias['coincide']['persona'] | undefined>(undefined)
  const [hecho, setHecho] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const conDirectorio = hayDirectorio() && Boolean(nombre) && !datos.remitente_persona_id && !noEsta
  useEffect(() => {
    if (!conDirectorio) return
    let vivo = true
    setCoincide(undefined)
    const t = setTimeout(() => {
      api<Coincidencias>('/api/entradas/contacto/propuesta', { method: 'POST', body: JSON.stringify({
        nombre, cargo: datos.remitente_cargo ?? '', institucion_id: datos.remitente_institucion_id ?? null }) })
        .then((r) => { if (vivo) setCoincide(r.coincide.persona) })
        .catch(() => { if (vivo) setCoincide(null) })
    }, 600)
    return () => { vivo = false; clearTimeout(t) }
  }, [conDirectorio, nombre, datos.remitente_cargo, datos.remitente_institucion_id])

  const llevar = async (accion: 'crear' | 'vincular', actualizarCargo = false) => {
    setOcupado(true)
    try {
      const r = await api<{ persona_id: number | null; institucion_id: number | null; hecho: string[] }>('/api/entradas/contacto', {
        method: 'POST', body: JSON.stringify({ nombre, cargo: datos.remitente_cargo ?? '', institucion_id: datos.remitente_institucion_id ?? null,
          persona_id: coincide?.id ?? null, accion, actualizar_cargo: actualizarCargo }),
      })
      if (r.persona_id) alCambiar({ remitente_persona_id: r.persona_id, ...(r.institucion_id ? { remitente_institucion_id: r.institucion_id } : {}) })
      setHecho(`Directorio: ${r.hecho.join('; ')}.`)
    } catch (e) {
      setHecho(e instanceof Error ? e.message : 'No se pudo llevar al Directorio.')
    } finally {
      setOcupado(false)
    }
  }

  const cargoDistinto = Boolean(coincide && datos.remitente_cargo && coincide.cargo.trim().toLowerCase() !== datos.remitente_cargo.trim().toLowerCase())
  if (!noEsta && !conDirectorio && !hecho) return null
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
      {noEsta && (
        <Alert severity="warning" sx={{ py: 0.25, '& .MuiAlert-message': { width: '100%' } }}>
          {noFirma
            ? <>«{nombre}» no es quien firma: según {deLaFirma || 'el documento'}, firma {otro}{otroCargo ? `, ${otroCargo}` : ''}. El remitente es quien firma.</>
            : <>«{nombre}» no aparece en el documento: el remitente es quien firma.</>}
          {enviadoPor && <> Quien envió el correo va aparte: {enviadoPor}.</>}
          {otro && otro !== nombre && (
            <Box sx={{ mt: 0.5 }}>
              <Button size="small" variant="outlined" sx={{ minHeight: 36 }}
                onClick={() => alCambiar({ remitente: otro, remitente_persona_id: null, ...(otroCargo ? { remitente_cargo: otroCargo } : {}) })}>
                Usar «{otro}»{otroCargo ? ` y su cargo` : ''}
              </Button>
            </Box>
          )}
        </Alert>
      )}
      {conDirectorio && coincide !== undefined && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <Typography variant="caption" color="text.secondary" sx={{ flex: '1 1 220px', minWidth: 0 }}>
            {coincide
              ? `En el Directorio como «${coincide.nombre}»${coincide.cargo ? `, ${coincide.cargo}` : ''} (${coincide.motivo}).`
              : `«${nombre}» no está en el Directorio.`}
          </Typography>
          {coincide ? (
            <>
              <Button size="small" disabled={ocupado} onClick={() => void llevar('vincular')}>Vincular</Button>
              {cargoDistinto && <Button size="small" disabled={ocupado} onClick={() => void llevar('vincular', true)}>Vincular y poner el cargo del documento</Button>}
            </>
          ) : (
            <Button size="small" disabled={ocupado} onClick={() => void llevar('crear')}>Crear el contacto</Button>
          )}
        </Box>
      )}
      {hecho && <Typography variant="caption" color="text.secondary">{hecho}</Typography>}
    </Box>
  )
}
