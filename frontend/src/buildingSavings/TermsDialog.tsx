import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import { useState } from 'react'

import {
  MAX_TARIFF_LENGTH,
  saveTerms,
  type BuildingSavings,
} from '../api/buildingSavings'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { formOf, problems, toData, type TermsForm, type TermsProblem } from './form'

interface Props {
  savings: BuildingSavings
  onSaved: () => void
  onClose: () => void
}

function problemText(problem: TermsProblem | undefined): string | undefined {
  return problem ? t(`savings.problem.${problem}`) : undefined
}

export default function TermsDialog({ savings, onSaved, onClose }: Props) {
  const [form, setForm] = useState<TermsForm>(() => formOf(savings))
  const [checked, setChecked] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const found = checked ? problems(form) : {}

  function change(key: keyof TermsForm, value: string) {
    setForm((previous) => ({ ...previous, [key]: value }))
  }

  async function save() {
    setChecked(true)
    if (Object.keys(problems(form)).length > 0) return
    setSaving(true)
    setError(null)
    try {
      await saveTerms(savings.account_id, toData(form))
      onSaved()
    } catch (failure) {
      setError(failure)
      setSaving(false)
    }
  }

  const title = t('savings.dialog', { account: savings.name })
  const field = (key: keyof TermsForm, label: string) => ({
    label,
    value: form[key],
    onChange: (event: { target: { value: string } }) =>
      change(key, event.target.value),
    error: found[key] !== undefined,
    helperText: problemText(found[key]),
  })
  const dateSlot = { inputLabel: { shrink: true } }

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <form
        aria-label={title}
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <DialogTitle>{title}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error !== null && <ErrorAlert subject={title} error={error} />}
            <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
              <TextField
                {...field('sum', t('savings.field.sum'))}
                autoFocus
                slotProps={{ htmlInput: { inputMode: 'decimal', maxLength: 25 } }}
                sx={{ flex: 2 }}
              />
              <TextField
                {...field('currency', t('savings.field.currency'))}
                slotProps={{ htmlInput: { maxLength: 3 } }}
                sx={{ flex: 1 }}
              />
            </Stack>
            <TextField
              {...field('tariff', t('savings.field.tariff'))}
              slotProps={{ htmlInput: { maxLength: MAX_TARIFF_LENGTH } }}
            />
            <TextField
              {...field('start', t('savings.field.start'))}
              type="date"
              slotProps={dateSlot}
            />
            <TextField
              {...field('rate', t('savings.field.rate'))}
              slotProps={{ htmlInput: { inputMode: 'decimal', maxLength: 10 } }}
            />
            <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
              <TextField
                {...field('rating', t('savings.field.rating'))}
                slotProps={{ htmlInput: { inputMode: 'decimal', maxLength: 20 } }}
                sx={{ flex: 1 }}
              />
              <TextField
                {...field('ratingDate', t('savings.field.ratingDate'))}
                type="date"
                slotProps={dateSlot}
                sx={{ flex: 1 }}
              />
            </Stack>
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>{t('savings.cancel')}</Button>
          <Button type="submit" variant="contained" disabled={saving}>
            {t('savings.save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
