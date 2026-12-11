import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import CircularProgress from '@mui/material/CircularProgress'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import Switch from '@mui/material/Switch'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState, type FormEvent } from 'react'

import {
  deletePaperlessToken,
  getPaperless,
  MAX_TOKEN_LENGTH,
  MAX_URL_LENGTH,
  savePaperless,
  testPaperless,
  type ConnectionTest,
  type PaperlessSettings as Settings,
  type SettingsChange,
} from '../api/paperless'
import { t, type MessageKey } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { refusalCode } from '../imports/messages'
import { useRequest } from '../useRequest'
import ContractDocumentSettings from './ContractDocumentSettings'
import SuggestionSettings from './SuggestionSettings'

/** The Paperless section: loads the stored settings, then shows the form. */
export default function PaperlessSettings() {
  const { loading, value, error } = useRequest(getPaperless)
  return (
    <Stack component="section" spacing={2} aria-labelledby="paperless-heading">
      <Typography id="paperless-heading" variant="h5" component="h2">
        {t('paperless.heading')}
      </Typography>
      <Typography>{t('paperless.description')}</Typography>
      {loading ? (
        <CircularProgress aria-label={t('paperless.heading')} />
      ) : value ? (
        <PaperlessForm initial={value} />
      ) : (
        <ErrorAlert subject={t('paperless.loadFailed')} error={error} />
      )}
      <SuggestionSettings />
      <ContractDocumentSettings />
    </Stack>
  )
}

type Outcome =
  | { kind: 'done'; message: MessageKey }
  | { kind: 'failed'; subject: MessageKey; error: unknown }
  | { kind: 'tested'; result: ConnectionTest }

function PaperlessForm({ initial }: { initial: Settings }) {
  const [saved, setSaved] = useState(initial)
  const [enabled, setEnabled] = useState(initial.enabled)
  const [url, setUrl] = useState(initial.base_url ?? '')
  const [confirmed, setConfirmed] = useState(initial.remote)
  // Asked for once the server says the address is another computer.
  const [askConfirmation, setAskConfirmation] = useState(initial.remote)
  const [token, setToken] = useState('')
  const [busy, setBusy] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>()

  const trimmedUrl = url.trim()
  const urlChanged = trimmedUrl !== (saved.base_url ?? '')
  const unsaved = enabled !== saved.enabled || urlChanged || token !== ''

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setOutcome(undefined)
    try {
      await action()
    } finally {
      setBusy(false)
    }
  }

  function save(event: FormEvent) {
    event.preventDefault()
    const change: SettingsChange = {
      enabled,
      base_url: trimmedUrl === '' ? null : trimmedUrl,
      confirm_remote: confirmed,
    }
    if (token !== '') change.token = token
    void run(async () => {
      try {
        const next = await savePaperless(change)
        setSaved(next)
        setUrl(next.base_url ?? '')
        setToken('')
        setOutcome({ kind: 'done', message: 'paperless.saved' })
      } catch (error) {
        if (refusalCode(error) === 'remote_not_confirmed') {
          setAskConfirmation(true)
        }
        setOutcome({ kind: 'failed', subject: 'paperless.saveFailed', error })
      }
    })
  }

  function removeToken() {
    void run(async () => {
      try {
        await deletePaperlessToken()
        setSaved((previous) => ({ ...previous, token_stored: false }))
        setOutcome({ kind: 'done', message: 'paperless.tokenDeleted' })
      } catch (error) {
        setOutcome({ kind: 'failed', subject: 'paperless.deleteFailed', error })
      }
    })
  }

  function test() {
    void run(async () => {
      try {
        setOutcome({ kind: 'tested', result: await testPaperless() })
      } catch (error) {
        setOutcome({ kind: 'failed', subject: 'paperless.test.failed', error })
      }
    })
  }

  return (
    <Stack spacing={2}>
      {!saved.enabled && <Alert severity="info">{t('paperless.off')}</Alert>}
      <Stack
        component="form"
        aria-label={t('paperless.form')}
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
          label={t('paperless.enabled')}
        />
        <TextField
          label={t('paperless.url')}
          type="url"
          value={url}
          onChange={(event) => {
            setUrl(event.target.value)
            // A confirmation holds for the address it was given for only.
            setConfirmed(false)
          }}
          slotProps={{ htmlInput: { maxLength: MAX_URL_LENGTH } }}
          helperText={
            urlChanged && saved.token_stored && token === ''
              ? t('paperless.url.forgetsToken')
              : t('paperless.url.hint')
          }
        />
        {askConfirmation && (
          <FormControlLabel
            control={
              <Checkbox
                checked={confirmed}
                onChange={(event) => setConfirmed(event.target.checked)}
              />
            }
            label={t('paperless.confirmRemote')}
          />
        )}
        <TextField
          label={t('paperless.token')}
          type="password"
          autoComplete="off"
          value={token}
          onChange={(event) => setToken(event.target.value)}
          slotProps={{ htmlInput: { maxLength: MAX_TOKEN_LENGTH } }}
          helperText={
            saved.token_stored
              ? t('paperless.token.stored')
              : t('paperless.token.hint')
          }
        />
        <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
          <Button type="submit" variant="contained" disabled={busy}>
            {t('paperless.save')}
          </Button>
          <Button
            variant="outlined"
            onClick={test}
            disabled={busy || unsaved || !saved.enabled}
          >
            {t('paperless.test')}
          </Button>
          {saved.token_stored && (
            <Button color="error" onClick={removeToken} disabled={busy}>
              {t('paperless.deleteToken')}
            </Button>
          )}
        </Stack>
        {saved.enabled && unsaved && (
          <Typography variant="body2" color="text.secondary">
            {t('paperless.test.unsaved')}
          </Typography>
        )}
      </Stack>
      {outcome?.kind === 'done' && (
        <Alert severity="success">{t(outcome.message)}</Alert>
      )}
      {outcome?.kind === 'tested' && (
        <Alert severity="success">
          {outcome.result.version === null
            ? t('paperless.test.successWithoutVersion', {
                count: outcome.result.document_count,
              })
            : t('paperless.test.success', {
                version: outcome.result.version,
                count: outcome.result.document_count,
              })}
        </Alert>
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
