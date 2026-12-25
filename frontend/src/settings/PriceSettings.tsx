import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import Switch from '@mui/material/Switch'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState, type FormEvent } from 'react'

import {
  deletePriceKey,
  getPriceSettings,
  MAX_PRICE_KEY_LENGTH,
  savePriceSettings,
  type PriceSettings as Settings,
  type PriceSettingsChange,
} from '../api/securities'
import { t, type MessageKey } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

/** The connection to the market price service: loads, then shows the form. */
export default function PriceSettings() {
  const { loading, value, error } = useRequest(getPriceSettings)
  return (
    <Stack component="section" spacing={2} aria-labelledby="prices-heading">
      <Typography id="prices-heading" variant="h5" component="h2">
        {t('prices.heading')}
      </Typography>
      <Typography>{t('prices.description')}</Typography>
      <Typography variant="body2">{t('prices.privacy')}</Typography>
      {loading ? (
        <CircularProgress aria-label={t('prices.heading')} />
      ) : value ? (
        <PriceForm initial={value} />
      ) : (
        <ErrorAlert subject={t('prices.loadFailed')} error={error} />
      )}
    </Stack>
  )
}

type Outcome =
  | { kind: 'done'; message: MessageKey }
  | { kind: 'failed'; subject: MessageKey; error: unknown }

function PriceForm({ initial }: { initial: Settings }) {
  const [saved, setSaved] = useState(initial)
  const [enabled, setEnabled] = useState(initial.enabled)
  const [daily, setDaily] = useState(initial.daily)
  const [key, setKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>()

  async function run(
    action: () => Promise<Settings>,
    message: MessageKey,
    subject: MessageKey,
  ) {
    setBusy(true)
    setOutcome(undefined)
    try {
      const next = await action()
      setSaved(next)
      setEnabled(next.enabled)
      setDaily(next.daily)
      setKey('')
      setOutcome({ kind: 'done', message })
    } catch (error) {
      setOutcome({ kind: 'failed', subject, error })
    } finally {
      setBusy(false)
    }
  }

  function save(event: FormEvent) {
    event.preventDefault()
    const change: PriceSettingsChange = { enabled, daily }
    if (key.trim() !== '') change.key = key.trim()
    void run(
      () => savePriceSettings(change),
      'prices.saved',
      'prices.saveFailed',
    )
  }

  return (
    <Stack spacing={2}>
      {!saved.enabled && <Alert severity="info">{t('prices.off')}</Alert>}
      <Stack
        component="form"
        aria-label={t('prices.form')}
        spacing={2}
        onSubmit={save}
        noValidate
        sx={{ maxWidth: 560 }}
      >
        <FormControlLabel
          control={
            <Switch
              checked={enabled}
              onChange={(event) => setEnabled(event.target.checked)}
            />
          }
          label={t('prices.enabled')}
        />
        <FormControlLabel
          control={
            <Switch
              checked={daily}
              disabled={!enabled}
              onChange={(event) => setDaily(event.target.checked)}
            />
          }
          label={t('prices.daily')}
        />
        <TextField
          label={t('prices.key')}
          type="password"
          autoComplete="off"
          value={key}
          onChange={(event) => setKey(event.target.value)}
          slotProps={{ htmlInput: { maxLength: MAX_PRICE_KEY_LENGTH } }}
          helperText={
            saved.key_stored ? t('prices.key.stored') : t('prices.key.hint')
          }
        />
        <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
          <Button type="submit" variant="contained" disabled={busy}>
            {t('prices.save')}
          </Button>
          {saved.key_stored && (
            <Button
              color="error"
              disabled={busy}
              onClick={() =>
                void run(
                  deletePriceKey,
                  'prices.keyDeleted',
                  'prices.deleteFailed',
                )
              }
            >
              {t('prices.deleteKey')}
            </Button>
          )}
        </Stack>
      </Stack>
      {outcome?.kind === 'done' && (
        <Alert severity="success">{t(outcome.message)}</Alert>
      )}
      {outcome?.kind === 'failed' && (
        <ErrorAlert
          subject={t(outcome.subject)}
          error={outcome.error}
          severity="warning"
        />
      )}
    </Stack>
  )
}
