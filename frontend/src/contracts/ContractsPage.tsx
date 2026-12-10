import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogContentText from '@mui/material/DialogContentText'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useState, type FormEvent } from 'react'

import { listCategories } from '../api/categories'
import {
  deleteContract,
  listContracts,
  MAX_LEAD_DAYS,
  setLeadDays,
  type Contract,
  type ContractList,
} from '../api/contracts'
import { saveFile } from '../download'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import {
  buildCalendar,
  CALENDAR_FILE_NAME,
  calendarContracts,
} from './calendar'
import ContractCard from './ContractCard'
import ContractDialog from './ContractDialog'

type Editing = { contract?: Contract } | null

const LEAD_DAYS = /^\d{1,3}$/

function LeadTimeForm({
  leadDays,
  onSaved,
}: {
  leadDays: number
  onSaved: () => void
}) {
  const [value, setValue] = useState(String(leadDays))
  const [problem, setProblem] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    const text = value.trim()
    const invalid = !LEAD_DAYS.test(text) || Number(text) > MAX_LEAD_DAYS
    setProblem(invalid)
    setSaved(false)
    setError(null)
    if (invalid) return
    try {
      await setLeadDays(Number(text))
      setSaved(true)
      onSaved()
    } catch (failure) {
      setError(failure)
    }
  }

  return (
    <Stack
      component="form"
      aria-label={t('contracts.lead')}
      spacing={1}
      onSubmit={submit}
      noValidate
    >
      <Typography variant="h5" component="h2">
        {t('contracts.lead')}
      </Typography>
      <Typography variant="body2">{t('contracts.lead.hint')}</Typography>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
        <TextField
          label={t('contracts.lead.days')}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          error={problem}
          helperText={
            problem ? t('contracts.lead.problem', { max: MAX_LEAD_DAYS }) : ' '
          }
          slotProps={{ htmlInput: { inputMode: 'numeric', maxLength: 3 } }}
        />
        <Button type="submit" sx={{ mt: 1 }}>
          {t('contracts.lead.save')}
        </Button>
      </Stack>
      {saved && <Alert severity="success">{t('contracts.lead.saved')}</Alert>}
      {error !== null && (
        <ErrorAlert subject={t('contracts.action.failed')} error={error} />
      )}
    </Stack>
  )
}

function CalendarExport({ found }: { found: ContractList }) {
  const [withNames, setWithNames] = useState(false)
  const [saved, setSaved] = useState<number | null>(null)
  const count = calendarContracts(found.items).length

  function download() {
    const content = buildCalendar(found.items, {
      withNames,
      leadDays: found.lead_days,
      now: new Date(),
    })
    saveFile(
      CALENDAR_FILE_NAME,
      new Blob([content], { type: 'text/calendar;charset=utf-8' }),
    )
    setSaved(count)
  }

  return (
    <Stack spacing={1}>
      <Typography variant="h5" component="h2">
        {t('contracts.export')}
      </Typography>
      <Typography variant="body2">{t('contracts.export.description')}</Typography>
      {count === 0 ? (
        <Typography>{t('contracts.export.none')}</Typography>
      ) : (
        <>
          <FormControlLabel
            control={
              <Checkbox
                checked={withNames}
                onChange={(event) => setWithNames(event.target.checked)}
              />
            }
            label={t('contracts.export.names')}
          />
          <Button
            variant="outlined"
            onClick={download}
            sx={{ alignSelf: 'flex-start' }}
          >
            {t('contracts.export.download')}
          </Button>
        </>
      )}
      {saved !== null && (
        <Alert severity="success">
          {t('contracts.export.saved', {
            count: saved,
            name: CALENDAR_FILE_NAME,
          })}
        </Alert>
      )}
    </Stack>
  )
}

export default function ContractsPage() {
  // Counts up when something changed, so that everything is loaded again.
  const [revision, setRevision] = useState(0)
  const [editing, setEditing] = useState<Editing>(null)
  const [deleting, setDeleting] = useState<Contract | null>(null)
  const [error, setError] = useState<unknown>(null)
  const result = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return listContracts(signal)
      },
      [revision],
    ),
  )
  const categories = useRequest(
    useCallback((signal: AbortSignal) => listCategories(signal), []),
  )
  const found = result.value
  const reload = () => setRevision((r) => r + 1)

  async function remove(contract: Contract) {
    setError(null)
    try {
      await deleteContract(contract.id)
      reload()
    } catch (failure) {
      setError(failure)
    } finally {
      setDeleting(null)
    }
  }

  const taken = (current?: Contract) =>
    (found?.items ?? [])
      .filter((c) => c.id !== current?.id)
      .flatMap((c) => c.series.map((s) => s.id))

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('contracts.heading')}
      </Typography>
      <Typography>{t('contracts.description')}</Typography>
      {result.error ? (
        <ErrorAlert subject={t('contracts.failed')} error={result.error} />
      ) : null}
      {error !== null && (
        <ErrorAlert subject={t('contracts.action.failed')} error={error} />
      )}
      {result.loading && !found && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('contracts.loading')}</Typography>
        </Stack>
      )}
      {found && (
        <>
          <Button
            variant="contained"
            onClick={() => setEditing({})}
            sx={{ alignSelf: 'flex-start' }}
          >
            {t('contracts.create')}
          </Button>
          <Stack spacing={1}>
            {found.items.length === 0 ? (
              <Typography>{t('contracts.none')}</Typography>
            ) : (
              found.items.map((contract) => (
                <ContractCard
                  key={contract.id}
                  contract={contract}
                  onEdit={() => setEditing({ contract })}
                  onDelete={() => setDeleting(contract)}
                  onDocumentsChanged={reload}
                />
              ))
            )}
          </Stack>
          <LeadTimeForm
            key={found.lead_days}
            leadDays={found.lead_days}
            onSaved={reload}
          />
          <CalendarExport found={found} />
        </>
      )}
      {editing && (
        <ContractDialog
          contract={editing.contract}
          categories={categories.value ?? []}
          taken={taken(editing.contract)}
          onSaved={() => {
            setEditing(null)
            reload()
          }}
          onClose={() => setEditing(null)}
        />
      )}
      {deleting && (
        <Dialog open onClose={() => setDeleting(null)}>
          <DialogTitle>{t('contracts.delete.title')}</DialogTitle>
          <DialogContent>
            <DialogContentText>
              {t('contracts.delete.text', { name: deleting.name })}
            </DialogContentText>
            {deleting.document_count > 0 && (
              <DialogContentText>
                {t('contracts.delete.documents', {
                  count: deleting.document_count,
                })}
              </DialogContentText>
            )}
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setDeleting(null)}>
              {t('contracts.cancel')}
            </Button>
            <Button color="error" onClick={() => void remove(deleting)}>
              {t('contracts.delete.confirm')}
            </Button>
          </DialogActions>
        </Dialog>
      )}
    </Stack>
  )
}
