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
  deleteAccount,
  planDeletion,
  type AccountSummary,
  type DeletionPlan,
} from '../api/accounts'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

interface Props {
  account: AccountSummary
  onDeleted: () => void
  onClose: () => void
}

/** Shows what goes with the account and deletes it only when confirmed. */
export default function DeleteAccountDialog({
  account,
  onDeleted,
  onClose,
}: Props) {
  const [revision, setRevision] = useState(0)
  const load = useCallback(
    (signal: AbortSignal) => {
      void revision
      return planDeletion(account.id, signal)
    },
    [account.id, revision],
  )
  const plan = useRequest(load)
  const [understood, setUnderstood] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState<unknown>(null)
  const error: unknown = deleteError ?? plan.error
  const shown = plan.loading ? undefined : plan.value

  async function remove(token: string) {
    setDeleting(true)
    setDeleteError(null)
    try {
      await deleteAccount(account.id, token)
      onDeleted()
    } catch (failure) {
      setDeleteError(failure)
      setDeleting(false)
      // Something may have changed: show what deleting would do now.
      setUnderstood(false)
      setRevision((r) => r + 1)
    }
  }

  return (
    <Dialog
      open
      onClose={deleting ? undefined : onClose}
      fullWidth
      aria-labelledby="delete-account-title"
    >
      <DialogTitle id="delete-account-title">
        {t('accountsPage.delete.title', { account: account.name })}
      </DialogTitle>
      <DialogContent>
        <Stack spacing={2}>
          {error !== undefined && error !== null && (
            <ErrorAlert
              subject={t('accountsPage.delete.failed')}
              error={error}
            />
          )}
          {plan.loading && (
            <CircularProgress aria-label={t('accountsPage.delete.loading')} />
          )}
          {shown && (
            <>
              <Effects plan={shown} />
              <FormControlLabel
                control={
                  <Checkbox
                    checked={understood}
                    onChange={(_, checked) => setUnderstood(checked)}
                  />
                }
                label={t('accountsPage.delete.understood')}
              />
            </>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={deleting}>
          {t('dialog.cancel')}
        </Button>
        <Button
          variant="contained"
          color="error"
          disabled={deleting || !shown || !understood}
          onClick={() => {
            if (shown) void remove(shown.token)
          }}
        >
          {t('accountsPage.delete.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

function Effects({ plan }: { plan: DeletionPlan }) {
  const lines = [
    t('accountsPage.delete.imports', { count: plan.imports }),
    t('accountsPage.delete.transactions', { count: plan.transactions }),
    plan.manual_changes > 0 &&
      t('accountsPage.delete.manual', { count: plan.manual_changes }),
    plan.transfers > 0 &&
      t('accountsPage.delete.transfers', { count: plan.transfers }),
    plan.series > 0 && t('accountsPage.delete.series', { count: plan.series }),
    plan.document_links > 0 &&
      t('accountsPage.delete.documents', { count: plan.document_links }),
    plan.has_terms && t('accountsPage.delete.terms'),
  ].filter((line): line is string => typeof line === 'string')

  return (
    <>
      <Typography id="delete-account-effect">
        {t('accountsPage.delete.effect')}
      </Typography>
      <ul aria-labelledby="delete-account-effect">
        {lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {plan.unlinked_contracts.length > 0 && (
        <div role="alert">
          <Typography>{t('undo.unlinked')}</Typography>
          <ul>
            {plan.unlinked_contracts.map((contract) => (
              <li key={contract.id}>{contract.name}</li>
            ))}
          </ul>
        </div>
      )}
      {plan.series_losing_documents.length > 0 && (
        <div role="alert">
          <Typography>{t('undo.documents')}</Typography>
          <ul>
            {plan.series_losing_documents.map((series) => (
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
      <Typography>{t('accountsPage.delete.final')}</Typography>
    </>
  )
}
