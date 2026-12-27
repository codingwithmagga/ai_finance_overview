import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useMemo, useState } from 'react'

import type { Account } from '../api/accounts'
import type { SavedProfile } from '../api/csv'
import { confirmImport, previewImport, type ImportBatch } from '../api/imports'
import { formatMonth } from '../format'
import { t } from '../i18n'
import { useRequest } from '../useRequest'
import CsvProfileChoice from './CsvProfileChoice'
import { validDecisions, type Choices } from './decisions'
import ErrorAlert from './ErrorAlert'
import { mayPass, refusalCode } from './messages'
import PreviewDetails from './PreviewDetails'
import Select from './Select'
import { readUpload } from './upload'

const PROFILE_REFUSALS = [
  'profile_required',
  'several_profiles',
  'profile_not_found',
]
const ACCOUNT_REFUSALS = [
  'account_required',
  'account_mismatch',
  'account_not_found',
]

export interface FileProps {
  file: File
  accounts: Account[]
  profiles: SavedProfile[]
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
  profiles,
  revision,
  onDataChanged,
  onRemove,
  onImported,
}: Props) {
  // Null leaves it to the server to find the account by the IBAN.
  const [accountId, setAccountId] = useState<number | null>(null)
  // Null leaves it to the server to find the profile of a CSV file.
  const [profileId, setProfileId] = useState<number | null>(null)
  const [chosenMonth, setChosenMonth] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [choices, setChoices] = useState<Choices>({})
  const [confirming, setConfirming] = useState(false)
  const [confirmError, setConfirmError] = useState<unknown>(null)

  const read = useCallback(() => readUpload(file), [file])
  const upload = useRequest(read)

  const content = upload.value
  const compare = useMemo(() => {
    // Compared again after every change of the stored data and on request.
    void revision
    void attempt
    if (!content) return null
    return (signal: AbortSignal) =>
      previewImport(content, accountId, profileId, signal)
  }, [content, accountId, profileId, revision, attempt])
  const request = useRequest(compare)

  const error: unknown = upload.error ?? request.error
  const loading = error === undefined && request.loading
  const preview = loading || error !== undefined ? undefined : request.value
  const decisions = preview ? validDecisions(preview.entries, choices) : []
  const undecided = preview ? preview.counts.uncertain - decisions.length : 0
  const mismatch = preview?.balances.some((b) => b.status === 'mismatch')
  // Another profile or a change of day may no longer offer the chosen one.
  const month = preview?.months.find((m) => m === chosenMonth) ?? null
  const needsAccount = ACCOUNT_REFUSALS.includes(refusalCode(error) ?? '')
  const chooseAccount = needsAccount || accountId !== null
  const needsProfile = PROFILE_REFUSALS.includes(refusalCode(error) ?? '')
  // The same rule as in the backend: both are read with a profile.
  const name = file.name.toLowerCase()
  const csv = name.endsWith('.csv') || name.endsWith('.xlsx')

  function selectAccount(id: number | null) {
    setConfirmError(null)
    setAccountId(id)
  }

  function selectProfile(id: number | null) {
    setConfirmError(null)
    // Another profile reads other entries.
    setChoices({})
    setProfileId(id)
    // Also if it is the same one as before.
    setAttempt((previous) => previous + 1)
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
          preview.profile_id,
          month,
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
          severity={needsAccount || needsProfile ? 'warning' : 'error'}
          action={
            mayPass(error) && (
              <Button color="inherit" onClick={() => setAttempt(attempt + 1)}>
                {t('card.retry')}
              </Button>
            )
          }
        />
      )}
      {csv && content && (
        <CsvProfileChoice
          upload={content}
          profiles={profiles}
          profileId={profileId}
          detected={preview?.profile_id ?? null}
          disabled={confirming}
          onSelect={selectProfile}
          onSaved={(saved) => {
            selectProfile(saved.id)
            onDataChanged()
          }}
        />
      )}
      {chooseAccount && (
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
          sx={{ minWidth: 260, alignSelf: 'flex-start' }}
        >
          <option value="">–</option>
          {accounts.map((account) => (
            <option key={account.id} value={account.id}>
              {account.name}
            </option>
          ))}
        </TextField>
      )}
      {preview && !chooseAccount && (
        <Typography>
          {t('card.account.detected')}{' '}
          <strong>{detected?.name ?? t('accounts.unknown')}</strong>
        </Typography>
      )}
      {preview && preview.has_changes && preview.months.length > 0 && (
        <Stack sx={{ maxWidth: 480 }}>
          <Select
            label={t('card.month')}
            value={month ?? ''}
            onChange={(value) => {
              setConfirmError(null)
              setChosenMonth(value || null)
            }}
            disabled={confirming}
            helperText={t('card.month.help')}
          >
            <option value="">{t('card.month.none')}</option>
            {preview.months.map((offered) => (
              <option key={offered} value={offered}>
                {formatMonth(`${offered}-01`)}
              </option>
            ))}
          </Select>
        </Stack>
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
    </Stack>
  )
}
