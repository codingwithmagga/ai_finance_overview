import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import type { Account, Coverage } from '../api/accounts'
import { formatDateTime } from '../format'
import { t } from '../i18n'
import AccountDialog from './AccountDialog'
import { ConfirmedEmpty, GapWarning } from './EmptyPeriods'
import { range } from './range'

interface Props {
  accounts: Account[]
  coverage: Coverage[]
  onDataChanged: () => void
}

export default function AccountOverview({
  accounts,
  coverage,
  onDataChanged,
}: Props) {
  const [creating, setCreating] = useState(false)
  const rows = accounts.map((account) => ({
    account,
    covered: coverage.find((c) => c.account_id === account.id),
  }))

  return (
    <Stack spacing={2} sx={{ alignItems: 'flex-start' }}>
      <Typography variant="h5" component="h2">
        {t('accounts.heading')}
      </Typography>
      {rows.length === 0 ? (
        <Typography>{t('accounts.empty')}</Typography>
      ) : (
        <TableContainer>
          <Table size="small" aria-label={t('accounts.heading')}>
            <TableHead>
              <TableRow>
                <TableCell>{t('column.account')}</TableCell>
                <TableCell>{t('column.type')}</TableCell>
                <TableCell>{t('column.lastImport')}</TableCell>
                <TableCell>{t('column.periods')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map(({ account, covered }) => (
                <TableRow key={account.id}>
                  <TableCell>{account.name}</TableCell>
                  <TableCell>{t(`accounts.type.${account.type}`)}</TableCell>
                  <TableCell>
                    {covered?.last_imported_at
                      ? formatDateTime(covered.last_imported_at)
                      : t('accounts.never')}
                  </TableCell>
                  <TableCell>
                    {covered?.periods.length
                      ? covered.periods.map((period) => (
                          <div key={period.start}>{range(period)}</div>
                        ))
                      : '–'}
                    {covered && covered.confirmed_empty.length > 0 && (
                      <ConfirmedEmpty
                        periods={covered.confirmed_empty}
                        onDataChanged={onDataChanged}
                      />
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      {rows.map(
        ({ account, covered }) =>
          covered &&
          covered.gaps.length > 0 && (
            <GapWarning
              key={account.id}
              account={account}
              gaps={covered.gaps}
              onDataChanged={onDataChanged}
            />
          ),
      )}
      <Button variant="outlined" onClick={() => setCreating(true)}>
        {t('accounts.create')}
      </Button>
      {creating && (
        <AccountDialog
          onClose={() => setCreating(false)}
          onCreated={onDataChanged}
        />
      )}
    </Stack>
  )
}
