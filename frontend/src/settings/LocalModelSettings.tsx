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
  getModelSettings,
  MAX_MODEL_NAME_LENGTH,
  saveModelSettings,
  type ModelSettings,
} from '../api/categorySuggestions'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

/** The local language model for category suggestions. */
export default function LocalModelSettings() {
  const { loading, value, error } = useRequest(getModelSettings)
  return (
    <Stack component="section" spacing={2} aria-labelledby="model-heading">
      <Typography id="model-heading" variant="h5" component="h2">
        {t('localModel.heading')}
      </Typography>
      <Typography>{t('localModel.description')}</Typography>
      <Typography variant="body2">{t('localModel.privacy')}</Typography>
      {loading ? (
        <CircularProgress aria-label={t('localModel.heading')} />
      ) : value ? (
        <ModelForm initial={value} />
      ) : (
        <ErrorAlert subject={t('localModel.loadFailed')} error={error} />
      )}
    </Stack>
  )
}

function ModelForm({ initial }: { initial: ModelSettings }) {
  const [enabled, setEnabled] = useState(initial.enabled)
  const [model, setModel] = useState(initial.model)
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setSaved(false)
    setError(null)
    try {
      const next = await saveModelSettings({ enabled, model: model.trim() })
      setEnabled(next.enabled)
      setModel(next.model)
      setSaved(true)
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Stack
      component="form"
      aria-label={t('localModel.heading')}
      spacing={2}
      onSubmit={(event) => void save(event)}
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
        label={t('localModel.enabled')}
      />
      <TextField
        label={t('localModel.model')}
        value={model}
        onChange={(event) => setModel(event.target.value)}
        helperText={t('localModel.model.hint')}
        slotProps={{ htmlInput: { maxLength: MAX_MODEL_NAME_LENGTH } }}
      />
      <Button
        type="submit"
        variant="contained"
        disabled={busy || model.trim() === ''}
        sx={{ alignSelf: 'flex-start' }}
      >
        {t('localModel.save')}
      </Button>
      {saved && <Alert severity="success">{t('localModel.saved')}</Alert>}
      {error ? (
        <ErrorAlert
          subject={t('localModel.saveFailed')}
          error={error}
          severity="warning"
        />
      ) : null}
    </Stack>
  )
}
