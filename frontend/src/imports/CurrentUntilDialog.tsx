import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import { stateCurrentUntil, type Account } from '../api/accounts'
import { formatDate } from '../format'
import { t } from '../i18n'
import ErrorAlert from './ErrorAlert'

interface Props {
  account: Account
  /** The last day that is covered so far. */
  coveredUntil: string
  onSaved: () => void
  onClose: () => void
}

/**
 * Asks until when an account is up to date. No day is preselected, since a
 * wrong one would hide missing data.
 */
export default function CurrentUntilDialog({
  account,
  coveredUntil,
  onSaved,
  onClose,
}: Props) {
  const [until, setUntil] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function save() {
    setSaving(true)
    setError(null)
    try {
      await stateCurrentUntil(account.id, until)
      onSaved()
    } catch (failure) {
      setError(failure)
      setSaving(false)
    }
  }

  return (
    <Dialog
      open
      onClose={saving ? undefined : onClose}
      fullWidth
      maxWidth="xs"
      aria-labelledby="current-until-title"
    >
      <form
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <DialogTitle id="current-until-title">
          {t('accounts.current.title', { account: account.name })}
        </DialogTitle>
        <DialogContent>
          <Stack spacing={2}>
            <Typography variant="body2">
              {t('accounts.current.explain', {
                day: formatDate(coveredUntil),
              })}
            </Typography>
            {error !== null && (
              <ErrorAlert
                subject={t('accounts.current.failed')}
                error={error}
              />
            )}
            <TextField
              label={t('accounts.current.day')}
              type="date"
              value={until}
              onChange={(event) => setUntil(event.target.value)}
              required
              autoFocus
              slotProps={{ inputLabel: { shrink: true } }}
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose} disabled={saving}>
            {t('dialog.cancel')}
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={saving || until === ''}
          >
            {t('accounts.current.save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
