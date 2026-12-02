/** Display formats. Calculations are the backend's job. */

const LOCALE = 'de-DE'

/** Places the decimal separator in the digits, so that no float is involved. */
function decimalString(
  amountMinor: number,
  exponent: number,
): Intl.StringNumericLiteral {
  const digits = String(Math.abs(amountMinor)).padStart(exponent + 1, '0')
  const split = digits.length - exponent
  const fraction = exponent > 0 ? `.${digits.slice(split)}` : ''
  const sign = amountMinor < 0 ? '-' : ''
  return `${sign}${digits.slice(0, split)}${fraction}` as Intl.StringNumericLiteral
}

/** An amount with its sign, so that direction never depends on color. */
export function formatMoney(
  amountMinor: number,
  currency: string,
  exponent: number,
): string {
  return new Intl.NumberFormat(LOCALE, {
    style: 'currency',
    currency,
    minimumFractionDigits: exponent,
    maximumFractionDigits: exponent,
    signDisplay: 'exceptZero',
  }).format(decimalString(amountMinor, exponent))
}

/** A bank date such as "2026-01-04", without any time zone conversion. */
export function formatDate(isoDate: string): string {
  return isoDate.split('-').reverse().join('.')
}

/** A point in time in the local time zone. */
export function formatDateTime(isoDateTime: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(isoDateTime))
}

/** "Jan. 2026" for a month given by its first day. */
export function formatMonth(firstDay: string): string {
  const [year = 0, month = 1] = firstDay.split('-').map(Number)
  return new Intl.DateTimeFormat(LOCALE, {
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(Date.UTC(year, month - 1, 1)))
}

/** "01/26" for a month given by its first day, short enough for a chart axis. */
export function formatMonthCompact(firstDay: string): string {
  const [year = '', month = ''] = firstDay.split('-')
  return `${month}/${year.slice(2)}`
}
