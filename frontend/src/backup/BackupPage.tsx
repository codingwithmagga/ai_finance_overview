import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState, type FormEvent } from 'react'

import {
  downloadBackup,
  MAX_PASSPHRASE_LENGTH,
  MIN_PASSPHRASE_LENGTH,
} from '../api/backup'
import { t, type MessageKey } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'

type Outcome =
  | { kind: 'saved'; name: string }
  | { kind: 'failed'; error: unknown }

function problemOf(passphrase: string, repeated: string): MessageKey | null {
  if (passphrase.trim() === '') {
    return passphrase === '' ? 'backup.problem.short' : 'backup.problem.blank'
  }
  if (passphrase.length < MIN_PASSPHRASE_LENGTH) return 'backup.problem.short'
  if (passphrase !== repeated) return 'backup.problem.different'
  return null
}

function save(name: string, content: Blob) {
  const url = URL.createObjectURL(content)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  URL.revokeObjectURL(url)
}

/** Download an encrypted backup, and say how to restore one. */
export default function BackupPage() {
  const [passphrase, setPassphrase] = useState('')
  const [repeated, setRepeated] = useState('')
  const [problem, setProblem] = useState<MessageKey | null>(null)
  const [busy, setBusy] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>()

  async function submit(event: FormEvent) {
    event.preventDefault()
    const found = problemOf(passphrase, repeated)
    setProblem(found)
    setOutcome(undefined)
    if (found) return
    setBusy(true)
    try {
      const { name, content } = await downloadBackup(passphrase)
      save(name, content)
      setOutcome({ kind: 'saved', name })
      setPassphrase('')
      setRepeated('')
    } catch (error) {
      setOutcome({ kind: 'failed', error })
    } finally {
      setBusy(false)
    }
  }

  const minimum = { count: MIN_PASSPHRASE_LENGTH }
  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('backup.heading')}
      </Typography>
      <Typography>{t('backup.description')}</Typography>
      <Alert severity="warning">{t('backup.warning')}</Alert>
      <Stack
        component="form"
        aria-label={t('backup.form')}
        spacing={2}
        onSubmit={submit}
        noValidate
        sx={{ maxWidth: 480 }}
      >
        <TextField
          label={t('backup.passphrase')}
          type="password"
          autoComplete="new-password"
          value={passphrase}
          onChange={(event) => setPassphrase(event.target.value)}
          slotProps={{ htmlInput: { maxLength: MAX_PASSPHRASE_LENGTH } }}
          helperText={t('backup.passphrase.hint', minimum)}
        />
        <TextField
          label={t('backup.repeat')}
          type="password"
          autoComplete="new-password"
          value={repeated}
          onChange={(event) => setRepeated(event.target.value)}
          slotProps={{ htmlInput: { maxLength: MAX_PASSPHRASE_LENGTH } }}
          error={problem !== null}
          helperText={problem ? t(problem, minimum) : ' '}
        />
        <Button type="submit" variant="contained" disabled={busy}>
          {t('backup.download')}
        </Button>
      </Stack>
      {outcome?.kind === 'saved' && (
        <Alert severity="success">
          {t('backup.saved', { name: outcome.name })}
        </Alert>
      )}
      {outcome?.kind === 'failed' && (
        <ErrorAlert subject={t('backup.failed')} error={outcome.error} />
      )}
      <Typography variant="h5" component="h2">
        {t('backup.restore.heading')}
      </Typography>
      <Typography>{t('backup.restore.description')}</Typography>
      <Typography component="pre" sx={{ fontFamily: 'monospace' }}>
        {t('backup.restore.command')}
      </Typography>
      <Typography>{t('backup.restore.previous')}</Typography>
    </Stack>
  )
}
