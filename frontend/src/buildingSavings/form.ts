/** The terms form: from stored terms, checks, and to the request. */

import type { BuildingSavings, TermsData } from '../api/buildingSavings'
import { priceInput } from '../contracts/form'

export interface TermsForm {
  sum: string
  currency: string
  tariff: string
  start: string
  rate: string
  rating: string
  ratingDate: string
}

export type TermsProblem =
  | 'amount'
  | 'currency'
  | 'rate'
  | 'rating'
  | 'ratingDate'
  | 'ratingFigure'

const AMOUNT = /^\d{1,3}(\.?\d{3})*(,\d{1,3})?$/
const CURRENCY = /^[A-Z]{3}$/
// As the backend accepts them, with a comma as in German.
const RATE = /^\d{1,3}(,\d{1,4})?$/
const FIGURE = /^\d{1,9}(,\d{1,6})?$/

/** "0.1" becomes "0,1" for German input. */
function germanDecimal(value: string | null): string {
  return value === null ? '' : value.replace('.', ',')
}

export function formOf(savings: BuildingSavings): TermsForm {
  return {
    sum:
      savings.contract_sum_minor !== null &&
      savings.contract_sum_exponent !== null
        ? priceInput(savings.contract_sum_minor, savings.contract_sum_exponent)
        : '',
    currency: savings.contract_sum_currency ?? 'EUR',
    tariff: savings.tariff ?? '',
    start: savings.contract_start ?? '',
    rate: germanDecimal(savings.interest_rate),
    rating: germanDecimal(savings.rating_figure),
    ratingDate: savings.rating_date ?? '',
  }
}

/** What is wrong with the form, by field. The backend checks again. */
export function problems(
  form: TermsForm,
): Partial<Record<keyof TermsForm, TermsProblem>> {
  const found: Partial<Record<keyof TermsForm, TermsProblem>> = {}
  const sum = form.sum.trim()
  if (sum !== '') {
    if (!AMOUNT.test(sum) || !/[1-9]/.test(sum)) found.sum = 'amount'
    if (!CURRENCY.test(form.currency.trim().toUpperCase())) {
      found.currency = 'currency'
    }
  }
  const rate = form.rate.trim()
  if (rate !== '' && (!RATE.test(rate) || Number(rate.replace(',', '.')) > 100)) {
    found.rate = 'rate'
  }
  const rating = form.rating.trim()
  if (rating !== '' && !FIGURE.test(rating)) found.rating = 'rating'
  if (rating !== '' && form.ratingDate === '') found.ratingDate = 'ratingDate'
  if (rating === '' && form.ratingDate !== '') found.rating = 'ratingFigure'
  return found
}

function decimalText(value: string): string | null {
  const trimmed = value.trim()
  return trimmed === '' ? null : trimmed.replace(',', '.')
}

/** The request for a form without problems. */
export function toData(form: TermsForm): TermsData {
  const sum = form.sum.trim()
  return {
    // "30.000,00" becomes "30000.00", which the backend reads exactly.
    contract_sum: sum
      ? {
          amount: sum.replaceAll('.', '').replace(',', '.'),
          currency: form.currency.trim().toUpperCase(),
        }
      : null,
    tariff: form.tariff.trim() || null,
    contract_start: form.start || null,
    interest_rate: decimalText(form.rate),
    rating_figure: decimalText(form.rating),
    rating_date: form.ratingDate || null,
  }
}
