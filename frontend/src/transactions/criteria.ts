import type {
  Direction,
  SearchRequest,
  SortField,
  SortOrder,
  TransactionStatus,
} from '../api/transactions'
import { PAGE_SIZE } from '../api/transactions'

/** The filter fields as the user typed them. */
export interface FilterForm {
  text: string
  accountId: string
  from: string
  to: string
  status: '' | TransactionStatus
  direction: '' | Direction
  currency: string
  min: string
  max: string
  /** Empty for all, "none" for the uncategorized, else a category ID. */
  categoryId: string
  /** Empty for all, "only" for transfers, "none" for everything else. */
  transfer: '' | 'only' | 'none'
}

export const EMPTY_FORM: FilterForm = {
  text: '',
  accountId: '',
  from: '',
  to: '',
  status: '',
  direction: '',
  currency: '',
  min: '',
  max: '',
  categoryId: '',
  transfer: '',
}

export type FormProblem = 'amount' | 'currency' | 'period' | 'range'

const AMOUNT = /^\d+([.,]\d+)?$/
const CURRENCY = /^[A-Z]{3}$/

/** "12,50" becomes "12.50", which the backend reads exactly. */
function decimal(input: string): string {
  return input.trim().replace(',', '.')
}

function isAmount(input: string): boolean {
  return AMOUNT.test(input.trim())
}

/** What is wrong with the form, by field. The backend checks again. */
export function problems(
  form: FilterForm,
): Partial<Record<keyof FilterForm, FormProblem>> {
  const found: Partial<Record<keyof FilterForm, FormProblem>> = {}
  for (const field of ['min', 'max'] as const) {
    if (form[field].trim() !== '' && !isAmount(form[field])) {
      found[field] = 'amount'
    }
  }
  const hasAmount = form.min.trim() !== '' || form.max.trim() !== ''
  const currency = form.currency.trim().toUpperCase()
  if ((hasAmount || currency !== '') && !CURRENCY.test(currency)) {
    found.currency = 'currency'
  }
  if (form.from !== '' && form.to !== '' && form.from > form.to) {
    found.to = 'period'
  }
  // Compared as digits so that no float is involved.
  if (!found.min && !found.max && form.min.trim() && form.max.trim()) {
    if (compareDecimals(decimal(form.min), decimal(form.max)) > 0) {
      found.max = 'range'
    }
  }
  return found
}

function compareDecimals(left: string, right: string): number {
  const [leftWhole, leftFraction = ''] = left.split('.')
  const [rightWhole, rightFraction = ''] = right.split('.')
  const places = Math.max(leftFraction.length, rightFraction.length)
  const a = BigInt(leftWhole + leftFraction.padEnd(places, '0'))
  const b = BigInt(rightWhole + rightFraction.padEnd(places, '0'))
  return a < b ? -1 : a > b ? 1 : 0
}

export interface Arrangement {
  sort: SortField
  order: SortOrder
  page: number
}

export function toRequest(
  form: FilterForm,
  arrangement: Arrangement,
): SearchRequest {
  const request: SearchRequest = {
    ...arrangement,
    page_size: PAGE_SIZE,
  }
  const text = form.text.trim()
  if (text) request.text = text
  if (form.accountId) request.account_ids = [Number(form.accountId)]
  if (form.from) request.booked_from = form.from
  if (form.to) request.booked_to = form.to
  if (form.status) request.status = form.status
  if (form.direction) request.direction = form.direction
  const currency = form.currency.trim().toUpperCase()
  if (currency) request.currency = currency
  if (form.min.trim()) request.min_amount = decimal(form.min)
  if (form.max.trim()) request.max_amount = decimal(form.max)
  if (form.transfer) request.transfer = form.transfer === 'only'
  if (form.categoryId === 'none') request.uncategorized = true
  else if (form.categoryId) request.category_id = Number(form.categoryId)
  return request
}
