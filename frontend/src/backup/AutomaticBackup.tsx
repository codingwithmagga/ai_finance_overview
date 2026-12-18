import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import Switch from '@mui/material/Switch'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useState, type FormEvent } from 'react'

import {
  changeAutomaticBackup,
  INTERVALS,
  MAX_KEEP,
  MAX_PASSPHRASE_LENGTH,
  MIN_PASSPHRASE_LENGTH,
  readAutomaticBackup,
  runAutomaticBackup,
  type AutomaticBackup as Automatic,
  type Interval,
} from '../api/backup'
import { formatDateTime } from '../format'
import { t, type MessageKey } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

/** Settings and status of the backups that the app writes on its own. */
export default function AutomaticBackup() {
  const [revision, setRevision] = useState(0)
  const loaded = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return readAutomaticBackup(signal)
      },
      [revision],
    ),
  )

  return (
    <Stack spacing={2}>
      <Typography variant="h5" component="h2">
        {t('autoBackup.heading')}
      </Typography>
      <Typography>{t('autoBackup.description')}</Typography>
      {loaded.error ? (
        <ErrorAlert subject={t('autoBackup.failed')} error={loaded.error} />
      ) : null}
      {loaded.loading && !loaded.value && (
        <CircularProgress aria-label={t('autoBackup.loading')} />
      )}
      {loaded.value && (
        <>
          <Status
            automatic={loaded.value}
            onRun={() => setRevision((r) => r + 1)}
          />
          <SettingsForm
            // A new form after every save, so that it starts from what is stored.
            key={revision}
            automatic={loaded.value}
            onSaved={() => setRevision((r) => r + 1)}
          />
        </>
      )}
    </Stack>
  )
}

function Status({
  automatic,
  onRun,
}: {
  automatic: Automatic
  onRun: () => void
}) {
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function run() {
    setRunning(true)
    setError(null)
    try {
      await runAutomaticBackup()
      onRun()
    } catch (failure) {
      setError(failure)
    } finally {
      setRunning(false)
    }
  }

  if (!automatic.enabled) {
    return <Typography>{t('autoBackup.off')}</Typography>
  }
  return (
    <Stack spacing={1} sx={{ alignItems: 'flex-start' }}>
      <Typography>
        {automatic.last_backup_at
          ? t('autoBackup.last', {
              time: formatDateTime(automatic.last_backup_at),
              file: automatic.last_backup_file ?? '',
            })
          : t('autoBackup.none')}
      </Typography>
      {automatic.current_at &&
        automatic.current_at !== automatic.last_backup_at && (
          <Typography>
            {t('autoBackup.current', {
              time: formatDateTime(automatic.current_at),
            })}
          </Typography>
        )}
      {automatic.last_problem && (
        <Alert severity="error">
          {t('autoBackup.problem', {
            time: automatic.last_attempt_at
              ? formatDateTime(automatic.last_attempt_at)
              : '',
            problem: t(`error.${automatic.last_problem}.message`),
          })}
        </Alert>
      )}
      {automatic.stale && !automatic.last_problem && (
        <Alert severity="warning">{t('autoBackup.stale')}</Alert>
      )}
      {automatic.same_filesystem && (
        <Alert severity="warning">{t('autoBackup.sameDisk')}</Alert>
      )}
      <Button variant="outlined" disabled={running} onClick={() => void run()}>
        {t('autoBackup.run')}
      </Button>
      {error ? (
        <ErrorAlert subject={t('autoBackup.runFailed')} error={error} />
      ) : null}
    </Stack>
  )
}

function SettingsForm({
  automatic,
  onSaved,
}: {
  automatic: Automatic
  onSaved: () => void
}) {
  const [enabled, setEnabled] = useState(automatic.enabled)
  const [folder, setFolder] = useState(automatic.folder ?? '')
  const [interval, setChosenInterval] = useState<Interval>(automatic.interval)
  const [keep, setKeep] = useState(String(automatic.keep))
  const [passphrase, setPassphrase] = useState('')
  const [repeated, setRepeated] = useState('')
  const [problem, setProblem] = useState<MessageKey | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  // A stored passphrase may stay; a new one replaces it.
  const needsPassphrase = enabled && !automatic.passphrase_stored

  function problemOf(): MessageKey | null {
    const count = Number(keep)
    if (!/^\d+$/.test(keep) || count < 1 || count > MAX_KEEP) {
      return 'autoBackup.problem.keep'
    }
    if (!enabled || (passphrase === '' && !needsPassphrase)) return null
    if (passphrase.trim() === '') {
      return passphrase === '' ? 'backup.problem.short' : 'backup.problem.blank'
    }
    if (passphrase.length < MIN_PASSPHRASE_LENGTH) return 'backup.problem.short'
    if (passphrase !== repeated) return 'backup.problem.different'
    return null
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const found = problemOf()
    setProblem(found)
    if (found) return
    setSaving(true)
    setError(null)
    try {
      await changeAutomaticBackup({
        enabled,
        folder: folder.trim() === '' ? null : folder.trim(),
        interval,
        keep: Number(keep),
        ...(enabled && passphrase !== '' ? { passphrase } : {}),
      })
      onSaved()
    } catch (failure) {
      setError(failure)
      setSaving(false)
    }
  }

  const minimum = { count: MIN_PASSPHRASE_LENGTH }
  return (
    <Stack
      component="form"
      aria-label={t('autoBackup.form')}
      spacing={2}
      onSubmit={submit}
      noValidate
      sx={{ maxWidth: 480 }}
    >
      <FormControlLabel
        control={
          <Switch
            checked={enabled}
            onChange={(_, checked) => setEnabled(checked)}
          />
        }
        label={t('autoBackup.enabled')}
      />
      <TextField
        label={t('autoBackup.folder')}
        value={folder}
        onChange={(event) => setFolder(event.target.value)}
        disabled={!enabled}
        helperText={t('autoBackup.folder.hint')}
        slotProps={{ htmlInput: { maxLength: 4096 } }}
      />
      <TextField
        select
        label={t('autoBackup.interval')}
        value={interval}
        onChange={(event) => setChosenInterval(event.target.value as Interval)}
        disabled={!enabled}
        slotProps={{ select: { native: true } }}
      >
        {INTERVALS.map((option) => (
          <option key={option} value={option}>
            {t(`autoBackup.interval.${option}`)}
          </option>
        ))}
      </TextField>
      <TextField
        label={t('autoBackup.keep')}
        type="number"
        value={keep}
        onChange={(event) => setKeep(event.target.value)}
        disabled={!enabled}
        slotProps={{ htmlInput: { min: 1, max: MAX_KEEP } }}
      />
      {enabled && (
        <>
          <Alert severity="warning">{t('autoBackup.passphrase.warning')}</Alert>
          <TextField
            label={t('backup.passphrase')}
            type="password"
            autoComplete="new-password"
            value={passphrase}
            onChange={(event) => setPassphrase(event.target.value)}
            required={needsPassphrase}
            helperText={
              automatic.passphrase_stored
                ? t('autoBackup.passphrase.stored')
                : t('backup.passphrase.hint', minimum)
            }
            slotProps={{ htmlInput: { maxLength: MAX_PASSPHRASE_LENGTH } }}
          />
          <TextField
            label={t('backup.repeat')}
            type="password"
            autoComplete="new-password"
            value={repeated}
            onChange={(event) => setRepeated(event.target.value)}
            slotProps={{ htmlInput: { maxLength: MAX_PASSPHRASE_LENGTH } }}
          />
        </>
      )}
      {problem && <Alert severity="error">{t(problem, minimum)}</Alert>}
      {error ? (
        <ErrorAlert subject={t('autoBackup.saveFailed')} error={error} />
      ) : null}
      <Button type="submit" variant="contained" disabled={saving}>
        {t('autoBackup.save')}
      </Button>
    </Stack>
  )
}
