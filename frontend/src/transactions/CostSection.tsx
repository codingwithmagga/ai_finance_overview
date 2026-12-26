import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import { useState } from 'react'

import { saveCost, type TransactionDetail } from '../api/transactions'
import { priceInput } from '../contracts/form'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'

const MAX_COST_LENGTH = 25
// Thousands may be grouped with points, as in German.
const COST = /^(\d{1,3}(\.\d{3})+|\d+)(,\d{1,3})?$/

function inputOf(detail: TransactionDetail): string {
  return detail.cost_minor === null
    ? ''
    : priceInput(detail.cost_minor, detail.currency_exponent)
}

/** The cost of securities that came from another bank, which no export states. */
export default function CostSection({
  detail,
  onChanged,
}: {
  detail: TransactionDetail
  onChanged: () => void
}) {
  const [input, setInput] = useState(() => inputOf(detail))
  const [saved, setSaved] = useState(() => inputOf(detail))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [done, setDone] = useState(false)
  const value = input.trim()
  const invalid = value !== '' && !COST.test(value)

  async function save() {
    setSaving(true)
    setError(null)
    setDone(false)
    try {
      const updated = await saveCost(
        detail.id,
        // "1.234,50" becomes "1234.50", which the backend reads exactly.
        value === '' ? null : value.replaceAll('.', '').replace(',', '.'),
      )
      setInput(inputOf(updated))
      setSaved(inputOf(updated))
      setDone(true)
      onChanged()
    } catch (failure) {
      setError(failure)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Stack spacing={1}>
      <TextField
        label={t('cost.label', { currency: detail.currency })}
        helperText={t(invalid ? 'cost.invalid' : 'cost.hint')}
        error={invalid}
        value={input}
        onChange={(event) => {
          setInput(event.target.value)
          setDone(false)
        }}
        slotProps={{
          htmlInput: { inputMode: 'decimal', maxLength: MAX_COST_LENGTH },
        }}
        fullWidth
      />
      {error ? <ErrorAlert subject={t('cost.failed')} error={error} /> : null}
      {done && <Alert severity="success">{t('cost.saved')}</Alert>}
      <Button
        variant="outlined"
        onClick={() => void save()}
        disabled={saving || invalid || value === saved}
        sx={{ alignSelf: 'flex-start' }}
      >
        {t(saving ? 'cost.saving' : 'cost.save')}
      </Button>
    </Stack>
  )
}
