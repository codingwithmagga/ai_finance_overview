import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { listSummaries, type AccountSummary } from '../api/accounts'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import CreateAccountDialog from './CreateAccountDialog'
import DeleteAccountDialog from './DeleteAccountDialog'
import EditAccountDialog from './EditAccountDialog'

type Open =
  | { action: 'create' }
  | { action: 'edit' | 'delete'; account: AccountSummary }

/** Every account with what it holds, to create, rename, retype, or delete one. */
export default function AccountsPage() {
  const [revision, setRevision] = useState(0)
  const [open, setOpen] = useState<Open | null>(null)
  const result = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return listSummaries(signal)
      },
      [revision],
    ),
  )
  const list = result.value

  function changed() {
    setOpen(null)
    setRevision((r) => r + 1)
  }

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('accountsPage.heading')}
      </Typography>
      <Typography>{t('accountsPage.description')}</Typography>
      {result.error ? (
        <ErrorAlert subject={t('accountsPage.failed')} error={result.error} />
      ) : null}
      {result.loading && !list && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('accountsPage.loading')}</Typography>
        </Stack>
      )}
      {list && list.length === 0 && (
        <Typography>{t('accounts.empty')}</Typography>
      )}
      {list && list.length > 0 && (
        <TableContainer>
          <Table size="small" aria-label={t('accountsPage.heading')}>
            <TableHead>
              <TableRow>
                <TableCell>{t('column.account')}</TableCell>
                <TableCell>{t('column.type')}</TableCell>
                <TableCell align="right">
                  {t('accountsPage.column.imports')}
                </TableCell>
                <TableCell align="right">
                  {t('accountsPage.column.transactions')}
                </TableCell>
                <TableCell>{t('accountsPage.column.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {list.map((account) => (
                <TableRow key={account.id}>
                  <TableCell sx={{ overflowWrap: 'anywhere' }}>
                    {account.name}
                  </TableCell>
                  <TableCell>{t(`accounts.type.${account.type}`)}</TableCell>
                  <TableCell align="right">{account.import_count}</TableCell>
                  <TableCell align="right">
                    {account.transaction_count}
                  </TableCell>
                  <TableCell>
                    <Stack direction="row" spacing={1}>
                      <Button
                        size="small"
                        aria-label={t('accountsPage.edit.label', {
                          account: account.name,
                        })}
                        onClick={() => setOpen({ action: 'edit', account })}
                      >
                        {t('accountsPage.edit')}
                      </Button>
                      <Button
                        size="small"
                        color="error"
                        aria-label={t('accountsPage.delete.label', {
                          account: account.name,
                        })}
                        onClick={() => setOpen({ action: 'delete', account })}
                      >
                        {t('accountsPage.delete')}
                      </Button>
                    </Stack>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      <Button
        variant="outlined"
        onClick={() => setOpen({ action: 'create' })}
        sx={{ alignSelf: 'flex-start' }}
      >
        {t('accounts.create')}
      </Button>
      {open?.action === 'create' && (
        <CreateAccountDialog
          onCreated={changed}
          onClose={() => setOpen(null)}
        />
      )}
      {open?.action === 'edit' && (
        <EditAccountDialog
          account={open.account}
          onSaved={changed}
          onClose={() => setOpen(null)}
        />
      )}
      {open?.action === 'delete' && (
        <DeleteAccountDialog
          account={open.account}
          onDeleted={changed}
          onClose={() => setOpen(null)}
        />
      )}
    </Stack>
  )
}
