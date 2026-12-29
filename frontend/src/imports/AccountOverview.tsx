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
import CurrentUntilDialog from './CurrentUntilDialog'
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
  const [stating, setStating] = useState<number | null>(null)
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
                    {covered && covered.periods.length > 0 && (
                      <Button
                        size="small"
                        aria-label={t('accounts.current.button.label', {
                          account: account.name,
                        })}
                        onClick={() => setStating(account.id)}
                      >
                        {t('accounts.current.button')}
                      </Button>
                    )}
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
      {rows.map(({ account, covered }) => {
        const last = covered?.periods.at(-1)
        return (
          account.id === stating &&
          last && (
            <CurrentUntilDialog
              key={account.id}
              account={account}
              coveredUntil={last.end}
              onSaved={() => {
                setStating(null)
                onDataChanged()
              }}
              onClose={() => setStating(null)}
            />
          )
        )
      })}
    </Stack>
  )
}
