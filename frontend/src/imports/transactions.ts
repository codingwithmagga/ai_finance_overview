import type { TransactionDetails } from '../api/imports'
import { formatDate, formatMoney } from '../format'

/** The booking date, or the value date of an entry that is not booked yet. */
export function dayOf(transaction: TransactionDetails): string {
  const day = transaction.booking_date ?? transaction.value_date
  return day === null ? '–' : formatDate(day)
}

export function amountOf(transaction: TransactionDetails): string {
  return formatMoney(
    transaction.amount_minor,
    transaction.currency,
    transaction.currency_exponent,
  )
}

/** One transaction in a single line. */
export function summaryOf(transaction: TransactionDetails): string {
  return [
    dayOf(transaction),
    transaction.counterparty_name ?? transaction.counterparty_iban,
    amountOf(transaction),
    transaction.purpose,
  ]
    .filter(Boolean)
    .join(' · ')
}
