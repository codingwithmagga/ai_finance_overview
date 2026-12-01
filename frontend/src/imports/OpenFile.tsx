import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useMemo, useState } from 'react'

import type { Account } from '../api/accounts'
import { confirmImport, previewImport, type ImportBatch } from '../api/imports'
import { t } from '../i18n'
import { useRequest } from '../useRequest'
import AccountDialog from './AccountDialog'
import { validDecisions, type Choices } from './decisions'
import ErrorAlert from './ErrorAlert'
import { mayPass, refusalCode } from './messages'
import PreviewDetails from './PreviewDetails'
import { readUpload } from './upload'

const ACCOUNT_REFUSALS = [
  'account_required',
  'account_mismatch',
  'account_not_found',
]

export interface FileProps {
  file: File
  accounts: Account[]
  /** Changes whenever stored data may have changed. */
  revision: number
  onDataChanged: () => void
  onRemove: () => void
}

interface Props extends FileProps {
  onImported: (batch: ImportBatch) => void
}

/** A file that is not imported yet: its preview and what it still needs. */
export default function OpenFile({
  file,
  accounts,
  revision,
  onDataChanged,
  onRemove,
  onImported,
}: Props) {
  // Null leaves it to the server to find the account by the IBAN.
  const [accountId, setAccountId] = useState<number | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [choices, setChoices] = useState<Choices>({})
  const [confirming, setConfirming] = useState(false)
  const [confirmError, setConfirmError] = useState<unknown>(null)
  const [creating, setCreating] = useState(false)

  const read = useCallback(() => readUpload(file), [file])
  const upload = useRequest(read)

  const content = upload.value
  const compare = useMemo(() => {
    // Compared again after every change of the stored data and on request.
    void revision
    void attempt
    if (!content) return null
    return (signal: AbortSignal) => previewImport(content, accountId, signal)
  }, [content, accountId, revision, attempt])
  const request = useRequest(compare)

  const error: unknown = upload.error ?? request.error
  const loading = error === undefined && request.loading
  const preview = loading || error !== undefined ? undefined : request.value
  const decisions = preview ? validDecisions(preview.entries, choices) : []
  const undecided = preview ? preview.counts.uncertain - decisions.length : 0
  const mismatch = preview?.balances.some((b) => b.status === 'mismatch')
  const needsAccount = ACCOUNT_REFUSALS.includes(refusalCode(error) ?? '')
  const chooseAccount = needsAccount || accountId !== null

  function selectAccount(id: number | null) {
    setConfirmError(null)
    setAccountId(id)
  }

  async function confirm() {
    if (!content || !preview) return
    setConfirming(true)
    setConfirmError(null)
    try {
      onImported(
        await confirmImport(
          content,
          preview.account_id,
          preview.token,
          decisions,
        ),
      )
    } catch (failure) {
      setConfirmError(failure)
    }
    setConfirming(false)
    // Also after a failure: the server may have stored the import all the same.
    onDataChanged()
  }

  const detected = accounts.find((a) => a.id === preview?.account_id)

  return (
    <Stack spacing={2}>
      {confirmError !== null && (
        <ErrorAlert
          subject={file.name}
          error={confirmError}
          hint={
            refusalCode(confirmError) ? undefined : t('card.unconfirmed')
          }
        />
      )}
      {loading && (
        <Typography role="status">{t('card.reading')}</Typography>
      )}
      {error !== undefined && (
        <ErrorAlert
          subject={file.name}
          error={error}
          severity={needsAccount ? 'warning' : 'error'}
          action={
            mayPass(error) && (
              <Button color="inherit" onClick={() => setAttempt(attempt + 1)}>
                {t('card.retry')}
              </Button>
            )
          }
        />
      )}
      {chooseAccount && (
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
          <TextField
            select
            label={t('card.account')}
            value={accountId ?? ''}
            onChange={(event) =>
              selectAccount(Number(event.target.value) || null)
            }
            disabled={confirming}
            slotProps={{
              select: { native: true },
              inputLabel: { shrink: true },
            }}
            sx={{ minWidth: 260 }}
          >
            <option value="">–</option>
            {accounts.map((account) => (
              <option key={account.id} value={account.id}>
                {account.name}
              </option>
            ))}
          </TextField>
          <Button onClick={() => setCreating(true)} disabled={confirming}>
            {t('card.account.new')}
          </Button>
        </Stack>
      )}
      {preview && !chooseAccount && (
        <Typography>
          {t('card.account.detected')}{' '}
          <strong>{detected?.name ?? t('accounts.unknown')}</strong>
        </Typography>
      )}
      {preview && (
        <PreviewDetails
          fileName={file.name}
          preview={preview}
          decisions={decisions}
          onChoose={(position, choice) =>
            setChoices((previous) => ({ ...previous, [position]: choice }))
          }
        />
      )}
      {preview && !preview.has_changes && (
        <Alert severity="info" role="status">
          {t('card.nothing')}
        </Alert>
      )}
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
        {preview && (
          <Button
            variant="contained"
            onClick={() => void confirm()}
            disabled={
              confirming || !preview.has_changes || mismatch || undecided > 0
            }
          >
            {t(confirming ? 'card.confirming' : 'card.confirm')}
          </Button>
        )}
        <Button
          onClick={onRemove}
          disabled={confirming}
          aria-label={t('card.cancel.label', { file: file.name })}
        >
          {t('card.cancel')}
        </Button>
        {undecided > 0 && (
          <Typography variant="body2">
            {t('card.undecided', { count: undecided })}
          </Typography>
        )}
        {mismatch && (
          <Typography variant="body2">{t('card.blocked')}</Typography>
        )}
      </Stack>
      {creating && (
        <AccountDialog
          onClose={() => setCreating(false)}
          onCreated={(account) => {
            selectAccount(account.id)
            onDataChanged()
          }}
        />
      )}
    </Stack>
  )
}
