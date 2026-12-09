/** The contract form: from a stored contract, checks, and to the request. */

import type {
  Contract,
  ContractData,
  ContractStatus,
  Duration,
  PaymentInterval,
  Renewal,
  Unit,
} from '../api/contracts'
import type { Series } from '../api/recurring'

export interface DurationForm {
  count: string
  unit: Unit
}

export interface ContractForm {
  name: string
  provider: string
  contractNumber: string
  categoryId: string
  startDate: string
  minimumTerm: DurationForm
  renewal: Renewal | ''
  renewalPeriod: DurationForm
  noticePeriod: DurationForm
  price: string
  currency: string
  paymentInterval: PaymentInterval | ''
  manualEnd: string
  manualDeadline: string
  status: ContractStatus
  cancelledOn: string
  seriesIds: number[]
}

export type FormProblem =
  | 'required'
  | 'count'
  | 'renewal_count'
  | 'amount'
  | 'currency'
  | 'manual_end'
  | 'manual_order'

const COUNT = /^\d{1,5}$/
const AMOUNT = /^\d{1,15}([.,]\d{1,3})?$/
const CURRENCY = /^[A-Z]{3}$/

function durationForm(duration: Duration | null, unit: Unit): DurationForm {
  return duration
    ? { count: String(duration.count), unit: duration.unit }
    : { count: '', unit }
}

/** "1250" with two decimal places becomes "12,50", without a float. */
export function priceInput(minor: number, exponent: number): string {
  const digits = String(minor).padStart(exponent + 1, '0')
  if (exponent === 0) return digits
  const split = digits.length - exponent
  return `${digits.slice(0, split)},${digits.slice(split)}`
}

export function formOf(contract?: Contract): ContractForm {
  return {
    name: contract?.name ?? '',
    provider: contract?.provider ?? '',
    contractNumber: contract?.contract_number ?? '',
    categoryId: contract?.category_id ? String(contract.category_id) : '',
    startDate: contract?.start_date ?? '',
    minimumTerm: durationForm(contract?.minimum_term ?? null, 'months'),
    renewal: contract?.renewal ?? '',
    renewalPeriod: durationForm(contract?.renewal_period ?? null, 'months'),
    noticePeriod: durationForm(contract?.notice_period ?? null, 'months'),
    price:
      contract?.price_minor != null && contract.currency_exponent != null
        ? priceInput(contract.price_minor, contract.currency_exponent)
        : '',
    currency: contract?.currency ?? 'EUR',
    paymentInterval: contract?.payment_interval ?? '',
    manualEnd: contract?.manual_end_date ?? '',
    manualDeadline: contract?.manual_notice_deadline ?? '',
    status: contract?.status ?? 'active',
    cancelledOn: contract?.cancelled_on ?? '',
    seriesIds: contract?.series.map((s) => s.id) ?? [],
  }
}

/**
 * A new contract with what the bank data of a series contains. Terms the bank
 * data cannot know stay empty, so the contract shows as incomplete.
 */
export function formOfSeries(series: Series): ContractForm {
  // The newest categorized payment says how the user sees the series now.
  const category = series.transactions.find((t) => t.category)?.category
  return {
    ...formOf(),
    name: series.name ?? '',
    provider: series.name ?? '',
    categoryId: category ? String(category.category_id) : '',
    // Only money that goes out is a price; incoming money stays unpriced.
    price:
      series.amount_minor < 0
        ? priceInput(-series.amount_minor, series.currency_exponent)
        : '',
    currency: series.currency,
    paymentInterval: series.interval,
    seriesIds: [series.id],
  }
}

/** What is wrong with the form, by field. The backend checks again. */
export function problems(
  form: ContractForm,
): Partial<Record<keyof ContractForm, FormProblem>> {
  const found: Partial<Record<keyof ContractForm, FormProblem>> = {}
  if (form.name.trim() === '') found.name = 'required'
  for (const field of ['minimumTerm', 'noticePeriod'] as const) {
    const count = form[field].count.trim()
    if (count !== '' && !COUNT.test(count)) found[field] = 'count'
  }
  if (form.renewal === 'fixed') {
    const count = form.renewalPeriod.count.trim()
    if (count !== '' && (!COUNT.test(count) || Number(count) < 1)) {
      found.renewalPeriod = 'renewal_count'
    }
  }
  if (form.price.trim() !== '') {
    if (!AMOUNT.test(form.price.trim())) found.price = 'amount'
    if (!CURRENCY.test(form.currency.trim().toUpperCase())) {
      found.currency = 'currency'
    }
  }
  if (form.manualDeadline !== '') {
    if (form.manualEnd === '') found.manualEnd = 'manual_end'
    else if (form.manualDeadline > form.manualEnd) {
      found.manualDeadline = 'manual_order'
    }
  }
  return found
}

function text(value: string): string | null {
  return value.trim() === '' ? null : value.trim()
}

function duration(form: DurationForm): Duration | null {
  const count = form.count.trim()
  return count === '' ? null : { count: Number(count), unit: form.unit }
}

/** The request for a form without problems. */
export function toData(form: ContractForm): ContractData {
  const price = form.price.trim()
  return {
    name: form.name.trim(),
    provider: text(form.provider),
    contract_number: text(form.contractNumber),
    category_id: form.categoryId ? Number(form.categoryId) : null,
    start_date: form.startDate || null,
    minimum_term: duration(form.minimumTerm),
    renewal: form.renewal || null,
    renewal_period:
      form.renewal === 'fixed' ? duration(form.renewalPeriod) : null,
    notice_period: duration(form.noticePeriod),
    // "12,50" becomes "12.50", which the backend reads exactly.
    price: price
      ? {
          amount: price.replace(',', '.'),
          currency: form.currency.trim().toUpperCase(),
        }
      : null,
    payment_interval: form.paymentInterval || null,
    manual_end_date: form.manualEnd || null,
    manual_notice_deadline: form.manualDeadline || null,
    status: form.status,
    cancelled_on:
      form.status === 'cancelled' ? form.cancelledOn || null : null,
    series_ids: form.seriesIds,
  }
}
