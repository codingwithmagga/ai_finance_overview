import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import CircularProgress from '@mui/material/CircularProgress'
import FormControlLabel from '@mui/material/FormControlLabel'
import FormGroup from '@mui/material/FormGroup'
import FormLabel from '@mui/material/FormLabel'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState, type FormEvent } from 'react'

import {
  getChoices,
  getSuggestionSettings,
  MAX_EXCLUDED,
  MAX_WINDOW_DAYS,
  saveSuggestionSettings,
  type Choice,
  type SuggestionSettings as Settings,
} from '../api/paperless'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

/** What receipt suggestions leave out, and how many days they look around. */
export default function SuggestionSettings() {
  const { loading, value, error } = useRequest(getSuggestionSettings)
  return (
    <Stack
      component="section"
      spacing={2}
      aria-labelledby="suggestion-settings-heading"
    >
      <Typography id="suggestion-settings-heading" variant="h6" component="h3">
        {t('suggestionSettings.heading')}
      </Typography>
      <Typography>{t('suggestionSettings.description')}</Typography>
      {loading ? (
        <CircularProgress aria-label={t('suggestionSettings.heading')} />
      ) : value ? (
        <SuggestionForm initial={value} />
      ) : (
        <ErrorAlert subject={t('suggestionSettings.loadFailed')} error={error} />
      )}
    </Stack>
  )
}

function parseDays(text: string): number | null {
  if (!/^\d{1,3}$/.test(text.trim())) return null
  const days = Number(text.trim())
  return days >= 1 && days <= MAX_WINDOW_DAYS ? days : null
}

type Outcome = { kind: 'saved' } | { kind: 'failed'; error: unknown }

function SuggestionForm({ initial }: { initial: Settings }) {
  const choices = useRequest(getChoices)
  const [tags, setTags] = useState(initial.excluded_tags)
  const [types, setTypes] = useState(initial.excluded_document_types)
  const [days, setDays] = useState(String(initial.window_days))
  const [yearlyDays, setYearlyDays] = useState(String(initial.yearly_window_days))
  const [busy, setBusy] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>()
  const parsedDays = parseDays(days)
  const parsedYearly = parseDays(yearlyDays)

  function save(event: FormEvent) {
    event.preventDefault()
    if (parsedDays === null || parsedYearly === null) return
    setBusy(true)
    setOutcome(undefined)
    saveSuggestionSettings({
      excluded_tags: tags,
      excluded_document_types: types,
      window_days: parsedDays,
      yearly_window_days: parsedYearly,
    })
      .then(
        (saved) => {
          setTags(saved.excluded_tags)
          setTypes(saved.excluded_document_types)
          setOutcome({ kind: 'saved' })
        },
        (error: unknown) => setOutcome({ kind: 'failed', error }),
      )
      .finally(() => setBusy(false))
  }

  return (
    <Stack
      component="form"
      aria-label={t('suggestionSettings.form')}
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
          <Exclusions
            label={t('suggestionSettings.tags')}
            available={choices.value?.tags ?? []}
            chosen={tags}
            onChange={setTags}
          />
          <Exclusions
            label={t('suggestionSettings.documentTypes')}
            available={choices.value?.document_types ?? []}
            chosen={types}
            onChange={setTypes}
          />
        </>
      )}
      <TextField
        label={t('suggestionSettings.window')}
        value={days}
        onChange={(event) => setDays(event.target.value)}
        error={parsedDays === null}
        helperText={t('suggestionSettings.window.hint', {
          max: MAX_WINDOW_DAYS,
        })}
        slotProps={{ htmlInput: { inputMode: 'numeric' } }}
      />
      <TextField
        label={t('suggestionSettings.yearlyWindow')}
        value={yearlyDays}
        onChange={(event) => setYearlyDays(event.target.value)}
        error={parsedYearly === null}
        helperText={t('suggestionSettings.yearlyWindow.hint')}
        slotProps={{ htmlInput: { inputMode: 'numeric' } }}
      />
      <Box>
        <Button
          type="submit"
          variant="contained"
          disabled={busy || parsedDays === null || parsedYearly === null}
        >
          {t('suggestionSettings.save')}
        </Button>
      </Box>
      {outcome?.kind === 'saved' && (
        <Alert severity="success">{t('suggestionSettings.saved')}</Alert>
      )}
      {outcome?.kind === 'failed' && (
        <ErrorAlert
          subject={t('suggestionSettings.saveFailed')}
          error={outcome.error}
          severity="warning"
        />
      )}
    </Stack>
  )
}

/**
 * Checkboxes for the tags or document types of Paperless. Chosen ones that
 * Paperless did not list, for example while it is off, stay shown by number.
 */
function Exclusions({
  label,
  available,
  chosen,
  onChange,
}: {
  label: string
  available: Choice[]
  chosen: number[]
  onChange: (ids: number[]) => void
}) {
  const listed = new Set(available.map((choice) => choice.id))
  const options: Choice[] = [
    ...available,
    ...chosen
      .filter((id) => !listed.has(id))
      .map((id) => ({ id, name: t('suggestionSettings.unknown', { id }) })),
  ]
  const full = chosen.length >= MAX_EXCLUDED

  function toggle(id: number, checked: boolean) {
    onChange(
      checked
        ? [...chosen, id].sort((a, b) => a - b)
        : chosen.filter((other) => other !== id),
    )
  }

  return (
    <Box component="fieldset" sx={{ border: 0, p: 0, m: 0 }}>
      <FormLabel component="legend">{label}</FormLabel>
      {options.length === 0 ? (
        <Typography variant="body2" color="text.secondary">
          {t('suggestionSettings.noChoices')}
        </Typography>
      ) : (
        <FormGroup sx={{ maxHeight: 240, overflowY: 'auto', flexWrap: 'nowrap' }}>
          {options.map((option) => {
            const checked = chosen.includes(option.id)
            return (
              <FormControlLabel
                key={option.id}
                control={
                  <Checkbox
                    checked={checked}
                    disabled={!checked && full}
                    onChange={(event) => toggle(option.id, event.target.checked)}
                  />
                }
                label={option.name}
              />
            )
          })}
        </FormGroup>
      )}
    </Box>
  )
}
