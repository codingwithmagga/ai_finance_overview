import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState, type FormEvent } from 'react'

import {
  getChoices,
  getContractDocumentSettings,
  saveContractDocumentSettings,
  type ContractDocumentSettings as Settings,
} from '../api/paperless'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import ChoiceList from './ChoiceList'

/** Which Paperless tags and document types mark contract documents. */
export default function ContractDocumentSettings() {
  const { loading, value, error } = useRequest(getContractDocumentSettings)
  return (
    <Stack
      component="section"
      spacing={2}
      aria-labelledby="contract-document-settings-heading"
    >
      <Typography
        id="contract-document-settings-heading"
        variant="h6"
        component="h3"
      >
        {t('contractDocumentSettings.heading')}
      </Typography>
      <Typography>{t('contractDocumentSettings.description')}</Typography>
      {loading ? (
        <CircularProgress aria-label={t('contractDocumentSettings.heading')} />
      ) : value ? (
        <SettingsForm initial={value} />
      ) : (
        <ErrorAlert
          subject={t('contractDocumentSettings.loadFailed')}
          error={error}
        />
      )}
    </Stack>
  )
}

type Outcome = { kind: 'saved' } | { kind: 'failed'; error: unknown }

function SettingsForm({ initial }: { initial: Settings }) {
  const choices = useRequest(getChoices)
  const [tags, setTags] = useState(initial.tags)
  const [types, setTypes] = useState(initial.document_types)
  const [busy, setBusy] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>()

  function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setOutcome(undefined)
    saveContractDocumentSettings({ tags, document_types: types })
      .then(
        (saved) => {
          setTags(saved.tags)
          setTypes(saved.document_types)
          setOutcome({ kind: 'saved' })
        },
        (error: unknown) => setOutcome({ kind: 'failed', error }),
      )
      .finally(() => setBusy(false))
  }

  return (
    <Stack
      component="form"
      aria-label={t('contractDocumentSettings.form')}
      spacing={2}
      onSubmit={save}
      noValidate
      sx={{ maxWidth: 560 }}
    >
      {choices.error ? (
        <ErrorAlert
          subject={t('suggestionSettings.choicesFailed')}
          error={choices.error}
          severity="warning"
        />
      ) : null}
      {choices.loading && !choices.value ? (
        <CircularProgress
          size={20}
          aria-label={t('suggestionSettings.choicesLoading')}
        />
      ) : (
        <>
          <ChoiceList
            label={t('contractDocumentSettings.tags')}
            available={choices.value?.tags ?? []}
            chosen={tags}
            onChange={setTags}
          />
          <ChoiceList
            label={t('contractDocumentSettings.documentTypes')}
            available={choices.value?.document_types ?? []}
            chosen={types}
            onChange={setTypes}
          />
        </>
      )}
      <Box>
        <Button type="submit" variant="contained" disabled={busy}>
          {t('contractDocumentSettings.save')}
        </Button>
      </Box>
      {outcome?.kind === 'saved' && (
        <Alert severity="success">{t('contractDocumentSettings.saved')}</Alert>
      )}
      {outcome?.kind === 'failed' && (
        <ErrorAlert
          subject={t('contractDocumentSettings.saveFailed')}
          error={outcome.error}
          severity="warning"
        />
      )}
    </Stack>
  )
}
