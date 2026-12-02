import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useState, type ReactNode } from 'react'

import type { Account } from '../api/accounts'
import {
  getTransaction,
  MAX_NOTE_LENGTH,
  saveNote,
  type TransactionDetail,
} from '../api/transactions'
import { formatDate, formatDateTime, formatMoney } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

interface Props {
  transactionId: number
  accounts: Account[]
  onNoteSaved: () => void
  onClose: () => void
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Stack>
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      <Typography component="div" sx={{ overflowWrap: 'anywhere' }}>
        {children ?? t('detail.none')}
      </Typography>
    </Stack>
  )
}

export default function DetailDialog({
  transactionId,
  accounts,
  onNoteSaved,
  onClose,
}: Props) {
  const load = useCallback(
    (signal: AbortSignal) => getTransaction(transactionId, signal),
    [transactionId],
  )
  const loaded = useRequest(load)

  return (
    <Dialog
      open
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      aria-labelledby="detail-title"
    >
      <DialogTitle id="detail-title">{t('detail.title')}</DialogTitle>
      <DialogContent>
        {loaded.error ? (
          <ErrorAlert subject={t('detail.failed')} error={loaded.error} />
        ) : loaded.value ? (
          <Details
            // A fresh form for every transaction.
            key={loaded.value.id}
            detail={loaded.value}
            accounts={accounts}
            onNoteSaved={onNoteSaved}
          />
        ) : (
          <Stack direction="row" spacing={1} role="status">
            <CircularProgress size={20} />
            <Typography>{t('detail.loading')}</Typography>
          </Stack>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('detail.close')}</Button>
      </DialogActions>
    </Dialog>
  )
}

function Details({
  detail,
  accounts,
  onNoteSaved,
}: {
  detail: TransactionDetail
  accounts: Account[]
  onNoteSaved: () => void
}) {
  const [note, setNote] = useState(detail.note ?? '')
  const [saved, setSaved] = useState(detail.note ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [done, setDone] = useState(false)
  const origin = detail.import_origin

  async function save() {
    setSaving(true)
    setError(null)
    setDone(false)
    try {
      const updated = await saveNote(detail.id, note)
      setNote(updated.note ?? '')
      setSaved(updated.note ?? '')
      setDone(true)
      onNoteSaved()
    } catch (failure) {
      setError(failure)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Stack spacing={2}>
      <Field label={t('detail.amount')}>
        {formatMoney(
          detail.amount_minor,
          detail.currency,
          detail.currency_exponent,
        )}
      </Field>
      <Field label={t('detail.status')}>
        {t(`tx.status.${detail.status}`)}
      </Field>
      <Field label={t('detail.account')}>
        {accounts.find((a) => a.id === detail.account_id)?.name ??
          t('accounts.unknown')}
      </Field>
      <Field label={t('detail.booking')}>
        {detail.booking_date ? formatDate(detail.booking_date) : null}
      </Field>
      <Field label={t('detail.value')}>
        {detail.value_date ? formatDate(detail.value_date) : null}
      </Field>
      <Field label={t('detail.counterparty')}>{detail.counterparty_name}</Field>
      <Field label={t('detail.iban')}>{detail.counterparty_iban}</Field>
      <Field label={t('detail.purpose')}>
        {detail.purpose_lines.length === 0
          ? null
          : detail.purpose_lines.map((line, index) => (
              // Lines can repeat, and the list never changes.
              <div key={index}>{line}</div>
            ))}
      </Field>
      {detail.reversal && (
        <Field label={t('detail.reversal')}>{t('detail.reversal.yes')}</Field>
      )}
      <Field label={t('detail.end_to_end')}>
        {detail.end_to_end_reference}
      </Field>
      <Field label={t('detail.mandate')}>{detail.mandate_reference}</Field>
      <Field label={t('detail.creditor')}>{detail.creditor_id}</Field>
      <Field label={t('detail.bank_reference')}>{detail.bank_reference}</Field>
      <Field label={t('detail.origin')}>
        {t('detail.origin.value', {
          file: origin.source_name,
          format: origin.source_format,
          date: formatDateTime(origin.imported_at),
        })}
      </Field>
      <TextField
        label={t('note.label')}
        helperText={t('note.hint')}
        value={note}
        onChange={(event) => {
          setNote(event.target.value)
          setDone(false)
        }}
        multiline
        minRows={2}
        slotProps={{ htmlInput: { maxLength: MAX_NOTE_LENGTH } }}
        fullWidth
      />
      {error ? <ErrorAlert subject={t('note.failed')} error={error} /> : null}
      {done && <Alert severity="success">{t('note.saved')}</Alert>}
      <Button
        variant="outlined"
        onClick={() => void save()}
        disabled={saving || note.trim() === saved}
        sx={{ alignSelf: 'flex-start' }}
      >
        {saving ? t('note.saving') : t('note.save')}
      </Button>
    </Stack>
  )
}
