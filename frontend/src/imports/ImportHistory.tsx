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

import type { Account } from '../api/accounts'
import type { ImportBatch } from '../api/imports'
import { formatDateTime } from '../format'
import { t } from '../i18n'
import UndoDialog from './UndoDialog'

interface Props {
  imports: ImportBatch[]
  accounts: Account[]
  onDataChanged: () => void
  onUndone: (importId: number) => void
}

export default function ImportHistory({
  imports,
  accounts,
  onDataChanged,
  onUndone,
}: Props) {
  const [undoing, setUndoing] = useState<ImportBatch | null>(null)

  return (
    <Stack spacing={2}>
      <Typography variant="h5" component="h2">
        {t('history.heading')}
      </Typography>
      {imports.length === 0 ? (
        <Typography>{t('history.empty')}</Typography>
      ) : (
        <TableContainer>
          <Table size="small" aria-label={t('history.heading')}>
            <TableHead>
              <TableRow>
                <TableCell>{t('column.account')}</TableCell>
                <TableCell>{t('column.file')}</TableCell>
                <TableCell>{t('column.imported')}</TableCell>
                <TableCell align="right">{t('column.transactions')}</TableCell>
                <TableCell>{t('column.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {imports.map((batch) => (
                <TableRow key={batch.id}>
                  <TableCell>
                    {accounts.find((a) => a.id === batch.account_id)?.name ??
                      t('accounts.unknown')}
                  </TableCell>
                  <TableCell sx={{ overflowWrap: 'anywhere' }}>
                    {batch.source_name}
                  </TableCell>
                  <TableCell>{formatDateTime(batch.imported_at)}</TableCell>
                  <TableCell align="right">{batch.transaction_count}</TableCell>
                  <TableCell>
                    <Button
                      size="small"
                      onClick={() => setUndoing(batch)}
                      aria-label={t('history.undo.label', {
                        file: batch.source_name,
                        date: formatDateTime(batch.imported_at),
                      })}
                    >
                      {t('history.undo')}
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      {undoing && (
        <UndoDialog
          batch={undoing}
          onDataChanged={onDataChanged}
          onUndone={onUndone}
          onClose={() => setUndoing(null)}
        />
      )}
    </Stack>
  )
}
