import Alert from '@mui/material/Alert'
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
  updateAccount,
  type AccountSummary,
  type AccountType,
} from '../api/accounts'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { canChangeType } from './types'

// The same bound as in the backend.
const MAX_NAME_LENGTH = 100

interface Props {
  account: AccountSummary
  onSaved: () => void
  onClose: () => void
}

export default function EditAccountDialog({
  account,
  onSaved,
  onClose,
}: Props) {
  const [name, setName] = useState(account.name)
  const [type, setType] = useState<AccountType>(account.type)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const hasTransactions = account.transaction_count > 0
  const losesTerms =
    account.type === 'building_savings' && type !== 'building_savings'

  async function save() {
    setSaving(true)
    setError(null)
    try {
      await updateAccount(account.id, { name: name.trim(), type })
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
      aria-labelledby="edit-account-title"
    >
      <form
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <DialogTitle id="edit-account-title">
          {t('accountsPage.edit.title')}
        </DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error !== null && (
              <ErrorAlert
                subject={t('accountsPage.edit.failed')}
                error={error}
              />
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
              helperText={
                hasTransactions ? t('accountsPage.edit.locked') : undefined
              }
              slotProps={{ select: { native: true } }}
            >
              {ACCOUNT_TYPES.map((option) => (
                <option
                  key={option}
                  value={option}
                  disabled={
                    !canChangeType(account.type, option, hasTransactions)
                  }
                >
                  {t(`accounts.type.${option}`)}
                </option>
              ))}
            </TextField>
            {losesTerms && (
              <Alert severity="warning">{t('accountsPage.edit.terms')}</Alert>
            )}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose} disabled={saving}>
            {t('dialog.cancel')}
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={saving || name.trim() === ''}
          >
            {t('accountsPage.edit.save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
