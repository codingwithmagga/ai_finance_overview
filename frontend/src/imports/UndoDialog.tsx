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

import { previewUndo, undoImport, type ImportBatch } from '../api/imports'
import { t } from '../i18n'
import { useRequest } from '../useRequest'
import ErrorAlert from './ErrorAlert'

interface Props {
  batch: ImportBatch
  onDataChanged: () => void
  onUndone: (importId: number) => void
  onClose: () => void
}

export default function UndoDialog({
  batch,
  onDataChanged,
  onUndone,
  onClose,
}: Props) {
  const load = useCallback(
    (signal: AbortSignal) => previewUndo(batch.id, signal),
    [batch.id],
  )
  const plan = useRequest(load)
  const [discard, setDiscard] = useState(false)
  const [undoing, setUndoing] = useState(false)
  const [undoError, setUndoError] = useState<unknown>(null)
  const error: unknown = undoError ?? plan.error
  const manual = plan.value?.manual_changes ?? 0

  async function undo() {
    setUndoing(true)
    setUndoError(null)
    try {
      await undoImport(batch.id, manual > 0 && discard)
      onUndone(batch.id)
      onDataChanged()
      onClose()
    } catch (failure) {
      setUndoError(failure)
      setUndoing(false)
      onDataChanged()
    }
  }

  return (
    <Dialog open onClose={undoing ? undefined : onClose} fullWidth>
      <DialogTitle>{t('undo.title')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2}>
          <Typography sx={{ overflowWrap: 'anywhere' }}>
            {batch.source_name}
          </Typography>
          {error !== undefined && (
            <ErrorAlert subject={batch.source_name} error={error} />
          )}
          {plan.loading && <CircularProgress aria-label={t('undo.loading')} />}
          {plan.value && (
            <>
              <Typography>{t('undo.effect')}</Typography>
              <Typography>
                {t('undo.removed', { count: plan.value.removed })}
              </Typography>
              <Typography>
                {t('undo.kept', { count: plan.value.kept })}
              </Typography>
              {plan.value.unlinked_contracts.length > 0 && (
                <div role="alert">
                  <Typography>{t('undo.unlinked')}</Typography>
                  <ul>
                    {plan.value.unlinked_contracts.map((contract) => (
                      <li key={contract.id}>{contract.name}</li>
                    ))}
                  </ul>
                </div>
              )}
              {plan.value.series_losing_documents.length > 0 && (
                <div role="alert">
                  <Typography>{t('undo.documents')}</Typography>
                  <ul>
                    {plan.value.series_losing_documents.map((series) => (
                      <li key={series.id}>
                        {t('undo.documents.item', {
                          name: series.name ?? t('recurring.unnamed'),
                          count: series.document_count,
                        })}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
          {manual > 0 && (
            <FormControlLabel
              control={
                <Checkbox
                  checked={discard}
                  onChange={(_, checked) => setDiscard(checked)}
                />
              }
              label={t('undo.discard', { count: manual })}
            />
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={undoing}>
          {t('undo.cancel')}
        </Button>
        <Button
          variant="contained"
          color="error"
          onClick={() => void undo()}
          disabled={undoing || !plan.value || (manual > 0 && !discard)}
        >
          {t('undo.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
