import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import {
  createProfile,
  DELIMITERS,
  ENCODINGS,
  inspectFile,
  type Delimiter,
  type Encoding,
  type Inspection,
  type SavedProfile,
} from '../api/csv'
import type { Upload } from '../api/imports'
import { t } from '../i18n'
import { useRequest } from '../useRequest'
import ErrorAlert from './ErrorAlert'
import { emptyDraft, toProfile, type Draft } from './mapping'
import MappingFields from './MappingFields'
import SampleTable from './SampleTable'
import Select from './Select'

// The same bound as in the backend.
const MAX_NAME_LENGTH = 100
const DELIMITER_NAMES = {
  ';': 'semicolon',
  ',': 'comma',
  '\t': 'tab',
  '|': 'pipe',
} as const

interface Settings {
  encoding?: Encoding
  delimiter?: Delimiter
  sheet?: string
}

/** The names of a header row, as the profile will state them. */
function namesOf(inspection: Inspection | undefined, line: string) {
  const row = inspection?.rows.find((r) => String(r.line) === line)
  return row?.fields.map((field) => field.trim())
}

interface Props {
  upload: Upload
  onSaved: (profile: SavedProfile) => void
  onClose: () => void
}

export default function MappingDialog({ upload, onSaved, onClose }: Props) {
  // Empty until the user changes them: the server suggests them.
  const [settings, setSettings] = useState<Settings>({})
  const [name, setName] = useState('')
  const [headerLine, setHeaderLine] = useState('')
  const [draft, setDraft] = useState<Draft>(emptyDraft)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<unknown>(null)

  const load = useCallback(
    (signal: AbortSignal) => inspectFile(upload.content, settings, signal),
    [upload.content, settings],
  )
  const request = useRequest(load)
  const inspection =
    request.loading || request.error !== undefined ? undefined : request.value
  // A spreadsheet has sheets instead of an encoding and a delimiter.
  const spreadsheet = upload.fileName.toLowerCase().endsWith('.xlsx')
  const encoding = settings.encoding ?? inspection?.encoding ?? undefined
  const delimiter = settings.delimiter ?? inspection?.delimiter ?? undefined
  const sheet = settings.sheet ?? inspection?.sheet ?? undefined
  const header = namesOf(inspection, headerLine)
  const profile =
    inspection && header && header.length > 1
      ? toProfile(draft, header, inspection)
      : null

  // Chosen columns belong to one way of reading the file.
  function read(changed: Settings) {
    setSettings(
      spreadsheet ? { sheet, ...changed } : { encoding, delimiter, ...changed },
    )
    chooseHeader('')
  }

  function chooseHeader(line: string) {
    setHeaderLine(line)
    setDraft(emptyDraft)
    setSaveError(null)
  }

  async function save() {
    if (!profile) return
    setSaving(true)
    setSaveError(null)
    try {
      onSaved(await createProfile(name.trim(), profile, upload.content))
      onClose()
    } catch (failure) {
      setSaveError(failure)
      setSaving(false)
    }
  }

  return (
    <Dialog open onClose={saving ? undefined : onClose} fullWidth maxWidth="md">
      <form
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
        // The content scrolls, and the buttons stay in view.
        style={{ display: 'flex', flexDirection: 'column', minHeight: 0 }}
      >
        <DialogTitle>{t('mapping.title')}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            <Typography sx={{ overflowWrap: 'anywhere' }}>
              {upload.fileName}
            </Typography>
            <Typography variant="body2">{t('mapping.explanation')}</Typography>
            {spreadsheet && inspection && (
              <Select
                label={t('mapping.sheet')}
                value={sheet ?? ''}
                onChange={(value) => read({ sheet: value })}
              >
                {inspection.sheets.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </Select>
            )}
            {!spreadsheet && (
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
                <Select
                  label={t('mapping.encoding')}
                  value={encoding ?? ''}
                  onChange={(value) => read({ encoding: value as Encoding })}
                >
                  {!encoding && <option value="">–</option>}
                  {ENCODINGS.map((option) => (
                    <option key={option} value={option}>
                      {t(`mapping.encoding.${option}`)}
                    </option>
                  ))}
                </Select>
                <Select
                  label={t('mapping.delimiter')}
                  value={delimiter ?? ''}
                  onChange={(value) => read({ delimiter: value as Delimiter })}
                >
                  {!delimiter && <option value="">–</option>}
                  {DELIMITERS.map((option) => (
                    <option key={option} value={option}>
                      {t(`mapping.delimiter.${DELIMITER_NAMES[option]}`)}
                    </option>
                  ))}
                </Select>
              </Stack>
            )}
            {request.error !== undefined && (
              <ErrorAlert subject={upload.fileName} error={request.error} />
            )}
            {request.loading && (
              <CircularProgress aria-label={t('mapping.loading')} />
            )}
            {inspection && (
              <>
                <SampleTable rows={inspection.rows} headerLine={headerLine} />
                <Select
                  label={t('mapping.header')}
                  value={headerLine}
                  onChange={chooseHeader}
                >
                  <option value="">–</option>
                  {inspection.rows
                    .filter((row) => row.fields.length > 1)
                    .map((row) => (
                      <option key={row.line} value={row.line}>
                        {t('location.line', { value: row.line })}:{' '}
                        {row.fields.join(' | ')}
                      </option>
                    ))}
                </Select>
              </>
            )}
            {header && (
              <>
                <MappingFields
                  header={header}
                  draft={draft}
                  onChange={(changes) => {
                    setDraft((previous) => ({ ...previous, ...changes }))
                    setSaveError(null)
                  }}
                />
                <TextField
                  label={t('mapping.name')}
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  required
                  slotProps={{ htmlInput: { maxLength: MAX_NAME_LENGTH } }}
                />
              </>
            )}
            {saveError !== null && (
              <ErrorAlert subject={upload.fileName} error={saveError} />
            )}
            {header && !profile && (
              <Alert severity="info">{t('mapping.incomplete')}</Alert>
            )}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose} disabled={saving}>
            {t('dialog.cancel')}
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={saving || !profile || name.trim() === ''}
          >
            {t('mapping.save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
