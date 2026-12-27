import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import { saveIsin, type Holding } from '../api/securities'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'

// The same bound as in the backend, which checks the ISIN itself.
const MAX_ISIN_LENGTH = 30

interface Props {
  holding: Holding
  onSaved: () => void
  onClose: () => void
}

/** The ISIN of a security whose export only has the WKN. Empty removes it. */
export default function IsinDialog({ holding, onSaved, onClose }: Props) {
  const [isin, setIsin] = useState(holding.isin ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const value = isin.trim()

  async function save() {
    setSaving(true)
    setError(null)
    try {
      await saveIsin(holding.symbol, value || null)
      onSaved()
      onClose()
    } catch (failure) {
      setError(failure)
      setSaving(false)
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      fullWidth
      maxWidth="xs"
      aria-labelledby="isin-title"
    >
      <form
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <DialogTitle id="isin-title">{t('isin.title')}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error !== null && (
              <ErrorAlert subject={t('isin.failed')} error={error} />
            )}
            <Typography>
              {t('isin.security', {
                name: holding.name ?? holding.symbol,
                wkn: holding.symbol,
              })}
            </Typography>
            <TextField
              label={t('isin.label')}
              helperText={t('isin.hint')}
              value={isin}
              onChange={(event) => setIsin(event.target.value)}
              autoFocus
              slotProps={{ htmlInput: { maxLength: MAX_ISIN_LENGTH } }}
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>{t('dialog.cancel')}</Button>
          <Button
            type="submit"
            variant="contained"
            disabled={saving || value === (holding.isin ?? '')}
          >
            {t('isin.save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
