import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import { useState } from 'react'

import {
  ACCOUNT_TYPES,
  createAccount,
  type Account,
  type AccountType,
} from '../api/accounts'
import { t } from '../i18n'
import ErrorAlert from './ErrorAlert'

// The same bound as in the backend.
const MAX_NAME_LENGTH = 100

interface Props {
  onCreated: (account: Account) => void
  onClose: () => void
}

export default function AccountDialog({ onCreated, onClose }: Props) {
  const [name, setName] = useState('')
  const [type, setType] = useState<AccountType>('checking')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function save() {
    setSaving(true)
    setError(null)
    try {
      onCreated(await createAccount(name.trim(), type))
      onClose()
    } catch (failure) {
      setError(failure)
      setSaving(false)
    }
  }

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs">
      <form
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <DialogTitle>{t('accounts.create')}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error !== null && (
              <ErrorAlert subject={t('accounts.create')} error={error} />
            )}
            <TextField
              label={t('accounts.name')}
              value={name}
              onChange={(event) => setName(event.target.value)}
              required
              autoFocus
              slotProps={{ htmlInput: { maxLength: MAX_NAME_LENGTH } }}
            />
            <TextField
              select
              label={t('accounts.type')}
              value={type}
              onChange={(event) => setType(event.target.value as AccountType)}
              slotProps={{ select: { native: true } }}
            >
              {ACCOUNT_TYPES.map((option) => (
                <option key={option} value={option}>
                  {t(`accounts.type.${option}`)}
                </option>
              ))}
            </TextField>
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>{t('dialog.cancel')}</Button>
          <Button
            type="submit"
            variant="contained"
            disabled={saving || name.trim() === ''}
          >
            {t('accounts.create')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
