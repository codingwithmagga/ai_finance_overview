import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import {
  FIELD_NAMES,
  getDocumentFields,
  type DocumentFields,
  type FieldName,
  type FieldSuggestions,
} from '../api/contractDocuments'
import { changeContract, type Contract } from '../api/contracts'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import {
  applyFields,
  compare,
  currentText,
  valueText,
} from './documentFields'
import { formOf, toData } from './form'

interface Props {
  contract: Contract
  documentId: number
  onSaved: () => void
  onClose: () => void
}

/** Text from a document, never rendered as HTML. */
function Passage({ text }: { text: string }) {
  return (
    <Typography
      variant="body2"
      component="blockquote"
      aria-label={t('suggestions.passage')}
      sx={{
        m: 0,
        pl: 1,
        borderLeft: 2,
        borderColor: 'divider',
        overflowWrap: 'anywhere',
        fontFamily: 'monospace',
      }}
    >
      {text}
    </Typography>
  )
}

/** Values a linked contract document states; each one is taken over only when chosen. */
export default function DocumentFieldsDialog({
  contract,
  documentId,
  onSaved,
  onClose,
}: Props) {
  const loaded = useRequest(
    useCallback(
      (signal: AbortSignal) =>
        getDocumentFields(contract.id, documentId, signal),
      [contract.id, documentId],
    ),
  )
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle>
        {t('documentFields.heading', {
          name:
            loaded.value?.title ?? t('documents.untitled', { id: documentId }),
        })}
      </DialogTitle>
      {loaded.value ? (
        <FieldChoice
          contract={contract}
          found={loaded.value}
          onSaved={onSaved}
          onClose={onClose}
        />
      ) : (
        <>
          <DialogContent>
            {loaded.error ? (
              <ErrorAlert
                subject={t('documentFields.loadFailed')}
                error={loaded.error}
              />
            ) : (
              <Stack direction="row" spacing={1} role="status">
                <CircularProgress size={16} />
                <Typography variant="body2">
                  {t('documentFields.loading')}
                </Typography>
              </Stack>
            )}
          </DialogContent>
          <DialogActions>
            <Button onClick={onClose}>{t('documentFields.cancel')}</Button>
          </DialogActions>
        </>
      )}
    </Dialog>
  )
}

function FieldChoice({
  contract,
  found,
  onSaved,
  onClose,
}: {
  contract: Contract
  found: FieldSuggestions
  onSaved: () => void
  onClose: () => void
}) {
  const form = formOf(contract)
  const fields: DocumentFields = found.fields
  const offered = FIELD_NAMES.filter(
    (name) =>
      fields[name].status === 'found' &&
      compare(form, fields, name) !== 'same',
  )
  const already = FIELD_NAMES.filter(
    (name) =>
      fields[name].status === 'found' && compare(form, fields, name) === 'same',
  )
  const unclear = FIELD_NAMES.filter((name) => fields[name].status !== 'found')
  // Empty fields are chosen at first; entered values only by the user.
  const [chosen, setChosen] = useState<FieldName[]>(() =>
    offered.filter((name) => compare(form, fields, name) === 'empty'),
  )
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)

  function toggle(name: FieldName, on: boolean) {
    setChosen((previous) =>
      on ? [...previous, name] : previous.filter((other) => other !== name),
    )
  }

  async function save() {
    setSaving(true)
    setError(null)
    try {
      await changeContract(
        contract.id,
        toData(applyFields(form, fields, chosen)),
      )
      onSaved()
    } catch (failure) {
      setError(failure)
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <DialogContent>
        <Stack spacing={2}>
          <Typography>{t('documentFields.hint')}</Typography>
          {offered.length === 0 && (
            <Typography>{t('documentFields.nothing')}</Typography>
          )}
          {offered.length > 0 && (
            <Stack
              component="ul"
              spacing={2}
              aria-label={t('documentFields.found')}
              sx={{ pl: 0, m: 0, listStyle: 'none' }}
            >
              {offered.map((name) => {
                const field = fields[name]
                const value = field.value
                if (value === null) return null
                const current = currentText(form, name)
                const overwrites = compare(form, fields, name) === 'different'
                return (
                  <Stack component="li" key={name} spacing={0.5}>
                    <FormControlLabel
                      control={
                        <Checkbox
                          checked={chosen.includes(name)}
                          onChange={(event) =>
                            toggle(name, event.target.checked)
                          }
                        />
                      }
                      label={t('documentFields.take', {
                        field: t(`documentFields.field.${name}`),
                        value: valueText(name, value),
                      })}
                    />
                    {overwrites && (
                      <Alert severity="warning" sx={{ py: 0 }}>
                        {t('documentFields.overwrites', { current })}
                      </Alert>
                    )}
                    {field.passages.map((passage, index) => (
                      <Passage key={index} text={passage} />
                    ))}
                  </Stack>
                )
              })}
            </Stack>
          )}
          {already.length > 0 && (
            <Typography variant="body2" color="text.secondary">
              {t('documentFields.already', {
                fields: already
                  .map((name) => t(`documentFields.field.${name}`))
                  .join(', '),
              })}
            </Typography>
          )}
          {unclear.length > 0 && (
            <Stack
              component="ul"
              spacing={1}
              aria-label={t('documentFields.unclear')}
              sx={{ pl: 0, m: 0, listStyle: 'none' }}
            >
              {unclear.map((name) => (
                <Stack component="li" key={name} spacing={0.5}>
                  <Typography variant="body2">
                    {t(`documentFields.status.${fields[name].status}`, {
                      field: t(`documentFields.field.${name}`),
                    })}
                  </Typography>
                  {fields[name].passages.map((passage, index) => (
                    <Passage key={index} text={passage} />
                  ))}
                </Stack>
              ))}
            </Stack>
          )}
          {error ? (
            <ErrorAlert subject={t('documentFields.saveFailed')} error={error} />
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('documentFields.cancel')}</Button>
        <Button
          variant="contained"
          disabled={saving || chosen.length === 0}
          onClick={() => void save()}
        >
          {t('documentFields.save')}
        </Button>
      </DialogActions>
    </>
  )
}
