import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TableSortLabel from '@mui/material/TableSortLabel'
import Typography from '@mui/material/Typography'

import type { Account } from '../api/accounts'
import type { Category } from '../api/categories'
import { categoryPath } from '../categories/conditions'
import type { SortField, SortOrder, TransactionItem } from '../api/transactions'
import {
  formatDate,
  formatMoney,
  formatOriginal,
  formatQuantity,
} from '../format'
import { t } from '../i18n'

interface Props {
  items: TransactionItem[]
  accounts: Account[]
  categories: Category[]
  selected: ReadonlySet<number>
  onSelect: (ids: number[], selected: boolean) => void
  sort: SortField
  order: SortOrder
  onSort: (field: SortField) => void
  onOpen: (id: number) => void
}

function Header({
  field,
  label,
  align,
  ...props
}: Pick<Props, 'sort' | 'order' | 'onSort'> & {
  field: SortField
  label: string
  align?: 'right'
}) {
  const active = props.sort === field
  return (
    <TableCell
      align={align}
      sortDirection={
        active ? (props.order === 'ascending' ? 'asc' : 'desc') : false
      }
    >
      <TableSortLabel
        active={active}
        direction={props.order === 'ascending' ? 'asc' : 'desc'}
        onClick={() => props.onSort(field)}
      >
        {label}
      </TableSortLabel>
    </TableCell>
  )
}

export default function TransactionList({
  items,
  accounts,
  categories,
  selected,
  onSelect,
  sort,
  order,
  onSort,
  onOpen,
}: Props) {
  const sorting = { sort, order, onSort }
  return (
    <TableContainer>
      <Table size="small" aria-label={t('tx.table')}>
        <TableHead>
          <TableRow>
            <TableCell padding="checkbox">
              <Checkbox
                checked={
                  items.length > 0 && items.every((i) => selected.has(i.id))
                }
                indeterminate={
                  items.some((i) => selected.has(i.id)) &&
                  !items.every((i) => selected.has(i.id))
                }
                onChange={(event) =>
                  onSelect(
                    items.map((i) => i.id),
                    event.target.checked,
                  )
                }
                slotProps={{ input: { 'aria-label': t('tx.select.page') } }}
              />
            </TableCell>
            <Header
              field="booking_date"
              label={t('column.date')}
              {...sorting}
            />
            <TableCell>{t('column.account')}</TableCell>
            <Header
              field="counterparty"
              label={t('column.counterparty')}
              {...sorting}
            />
            <TableCell>{t('column.purpose')}</TableCell>
            <Header
              field="amount"
              label={t('column.amount')}
              align="right"
              {...sorting}
            />
            <TableCell>{t('tx.column.category')}</TableCell>
            <TableCell>{t('tx.column.details')}</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {items.map((item) => {
            const name = item.counterparty_name ?? t('tx.details.unnamed')
            return (
              <TableRow key={item.id} selected={selected.has(item.id)}>
                <TableCell padding="checkbox">
                  <Checkbox
                    checked={selected.has(item.id)}
                    onChange={(event) =>
                      onSelect([item.id], event.target.checked)
                    }
                    slotProps={{
                      input: { 'aria-label': t('tx.select', { name }) },
                    }}
                  />
                </TableCell>
                <TableCell>
                  {item.booking_date
                    ? formatDate(item.booking_date)
                    : t('tx.pending.date')}
                  {item.status === 'pending' && (
                    <Typography variant="caption" sx={{ display: 'block' }}>
                      {t('tx.status.pending')}
                    </Typography>
                  )}
                </TableCell>
                <TableCell>
                  {accounts.find((a) => a.id === item.account_id)?.name ??
                    t('accounts.unknown')}
                </TableCell>
                <TableCell sx={{ overflowWrap: 'anywhere' }}>
                  {item.counterparty_name}
                  {item.kind && (
                    <Typography variant="caption" sx={{ display: 'block' }}>
                      {t(`tx.kind.${item.kind}`)}
                      {item.quantity !== null &&
                        ` · ${formatQuantity(item.quantity)} ${t('detail.quantity')}`}
                    </Typography>
                  )}
                </TableCell>
                <TableCell sx={{ overflowWrap: 'anywhere' }}>
                  {item.purpose?.split('\n')[0]}
                  {item.note && (
                    <Typography variant="caption" sx={{ display: 'block' }}>
                      {t('tx.note.marker')}
                    </Typography>
                  )}
                </TableCell>
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  {formatMoney(
                    item.amount_minor,
                    item.currency,
                    item.currency_exponent,
                  )}
                  {formatOriginal(item) && (
                    <Typography variant="caption" sx={{ display: 'block' }}>
                      {t('tx.original', { amount: formatOriginal(item) ?? '' })}
                    </Typography>
                  )}
                </TableCell>
                <TableCell>
                  {item.transfer
                    ? t(
                        item.transfer.paired
                          ? 'transfer.mark'
                          : 'transfer.mark.single',
                      )
                    : item.category
                      ? categoryPath(categories, item.category.category_id)
                      : t('tx.uncategorized')}
                </TableCell>
                <TableCell>
                  <Button
                    size="small"
                    onClick={() => onOpen(item.id)}
                    aria-label={t('tx.details', { name })}
                  >
                    {t('tx.column.details')}
                  </Button>
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
