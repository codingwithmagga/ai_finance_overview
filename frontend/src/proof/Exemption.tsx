import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import {
  exemptFromProof,
  MAX_PROOF_REASON_LENGTH,
  removeExemption,
  type ProofExemption,
} from '../api/proof'
import { formatDateTime } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'

/** Asks why a transaction needs no proof, and saves it. */
export function ExemptDialog({
  transactionId,
  onClose,
  onSaved,
}: {
  transactionId: number
  onClose: () => void
  onSaved: (exemption: ProofExemption) => void
}) {
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function save() {
    setSaving(true)
    setError(null)
    try {
      onSaved(await exemptFromProof(transactionId, reason.trim()))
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
      aria-labelledby="exempt-title"
    >
      <DialogTitle id="exempt-title">{t('proof.exempt.title')}</DialogTitle>
      <DialogContent>
        <Stack
          spacing={2}
          sx={{ pt: 1 }}
          component="form"
          id="exempt-form"
          onSubmit={(event) => {
            event.preventDefault()
            void save()
          }}
        >
          <Typography>{t('proof.exempt.explain')}</Typography>
          <TextField
            label={t('proof.exempt.reason')}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            slotProps={{ htmlInput: { maxLength: MAX_PROOF_REASON_LENGTH } }}
            required
            autoFocus
            fullWidth
          />
          {error ? (
            <ErrorAlert subject={t('proof.exempt.failed')} error={error} />
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('category.cancel')}</Button>
        <Button
          type="submit"
          form="exempt-form"
          variant="contained"
          disabled={saving || reason.trim() === ''}
        >
          {t('proof.exempt.save')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

/** In the details of a transaction: whether it needs proof, and changing it. */
export function ProofSection({
  transactionId,
  initial,
  onChanged,
}: {
  transactionId: number
  initial: ProofExemption | null
  onChanged: () => void
}) {
  const [exemption, setExemption] = useState(initial)
  const [asking, setAsking] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function undo() {
    setError(null)
    try {
      await removeExemption(transactionId)
      setExemption(null)
      onChanged()
    } catch (failure) {
      setError(failure)
    }
  }

  return (
    <Stack spacing={1}>
      <Typography variant="caption" color="text.secondary">
        {t('proof.detail.label')}
      </Typography>
      <Typography sx={{ overflowWrap: 'anywhere' }}>
        {exemption
          ? t('proof.detail.exempt', {
              reason: exemption.reason,
              date: formatDateTime(exemption.exempted_at),
            })
          : t('proof.detail.needed')}
      </Typography>
      {error ? (
        <ErrorAlert subject={t('proof.exempt.failed')} error={error} />
      ) : null}
      <Button
        variant="outlined"
        onClick={() => (exemption ? void undo() : setAsking(true))}
        sx={{ alignSelf: 'flex-start' }}
      >
        {exemption ? t('proof.exempt.undo') : t('proof.exempt')}
      </Button>
      {asking && (
        <ExemptDialog
          transactionId={transactionId}
          onClose={() => setAsking(false)}
          onSaved={(saved) => {
            setAsking(false)
            setExemption(saved)
            onChanged()
          }}
        />
      )}
    </Stack>
  )
}
