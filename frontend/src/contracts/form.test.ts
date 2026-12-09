import { describe, expect, it } from 'vitest'

import type { Contract } from '../api/contracts'
import type { Series } from '../api/recurring'
import { contract, item, series } from '../test/data'
import { formOf, formOfSeries, priceInput, problems, toData } from './form'

describe('contract form', () => {
  it('turns a stored contract into the same request again', () => {
    const stored = contract({
      price_minor: 1250,
      currency: 'EUR',
      currency_exponent: 2,
      payment_interval: 'monthly',
      series: [
        {
          id: 4,
          name: 'Muster',
          interval: 'monthly',
          currency: 'EUR',
          currency_exponent: 2,
          yearly_minor: -15000,
          ended: false,
        },
      ],
    }) as Contract

    const data = toData(formOf(stored))

    expect(data).toEqual({
      name: 'Hausrat Beispiel',
      provider: 'Muster Versicherung',
      contract_number: 'VN-0000-1',
      category_id: null,
      start_date: '2025-01-01',
      minimum_term: { count: 24, unit: 'months' },
      renewal: 'fixed',
      renewal_period: { count: 1, unit: 'years' },
      notice_period: { count: 3, unit: 'months' },
      price: { amount: '12.50', currency: 'EUR' },
      payment_interval: 'monthly',
      manual_end_date: null,
      manual_notice_deadline: null,
      status: 'active',
      cancelled_on: null,
      series_ids: [4],
    })
  })

  it.each([
    [5, 2, '0,05'],
    [123456, 2, '1234,56'],
    [1500, 0, '1500'],
    [1, 3, '0,001'],
  ])('shows %i minor units with %i places as %s', (minor, exponent, shown) => {
    expect(priceInput(minor, exponent)).toBe(shown)
  })

  it('sends empty fields as absent terms', () => {
    const form = { ...formOf(), name: '  Neuer Vertrag ' }

    expect(problems(form)).toEqual({})
    expect(toData(form)).toMatchObject({
      name: 'Neuer Vertrag',
      provider: null,
      start_date: null,
      minimum_term: null,
      renewal: null,
      renewal_period: null,
      notice_period: null,
      price: null,
    })
  })

  it('sends a renewal period and a day of notice only where they apply', () => {
    const form = {
      ...formOf(contract() as Contract),
      renewal: 'indefinite' as const,
      cancelledOn: '2026-01-01',
    }

    expect(toData(form).renewal_period).toBeNull()
    expect(toData(form).cancelled_on).toBeNull()
    expect(toData({ ...form, status: 'cancelled' }).cancelled_on).toBe(
      '2026-01-01',
    )
  })

  it('names every problem by field', () => {
    const form = {
      ...formOf(),
      name: ' ',
      minimumTerm: { count: '1.5', unit: 'months' as const },
      renewal: 'fixed' as const,
      renewalPeriod: { count: '0', unit: 'years' as const },
      noticePeriod: { count: '-1', unit: 'days' as const },
      price: '12,505,0',
      currency: 'EU',
      manualDeadline: '2026-01-01',
    }

    expect(problems(form)).toEqual({
      name: 'required',
      minimumTerm: 'count',
      renewalPeriod: 'renewal_count',
      noticePeriod: 'count',
      price: 'amount',
      currency: 'currency',
      manualEnd: 'manual_end',
    })
    expect(
      problems({
        ...formOf(),
        name: 'x',
        manualEnd: '2026-01-01',
        manualDeadline: '2026-01-02',
      }),
    ).toEqual({ manualDeadline: 'manual_order' })
  })

  it('takes from a series only what the bank data contains', () => {
    const paid = series({
      interval: 'quarterly',
      amount_minor: -4500,
      transactions: [
        item({ id: 3, amount_minor: -4500, category: null }),
        item({
          id: 2,
          amount_minor: -4000,
          category: { category_id: 2, source: 'manual', rule_id: null },
        }),
        item({
          id: 1,
          amount_minor: -4000,
          category: { category_id: 4, source: 'rule', rule_id: 1 },
        }),
      ],
    }) as Series

    const data = toData(formOfSeries(paid))

    expect(data).toEqual({
      name: 'Streamfabrik',
      provider: 'Streamfabrik',
      contract_number: null,
      category_id: 2,
      start_date: null,
      minimum_term: null,
      renewal: null,
      renewal_period: null,
      notice_period: null,
      price: { amount: '45.00', currency: 'EUR' },
      payment_interval: 'quarterly',
      manual_end_date: null,
      manual_notice_deadline: null,
      status: 'active',
      cancelled_on: null,
      series_ids: [5],
    })
  })

  it('leaves out what a series cannot say', () => {
    const form = formOfSeries(
      series({ name: null, amount_minor: 2500, currency: 'JPY' }) as Series,
    )

    expect(form.name).toBe('')
    expect(form.provider).toBe('')
    // Money that comes in is no price that is paid.
    expect(form.price).toBe('')
    expect(form.currency).toBe('JPY')
    expect(form.categoryId).toBe('')
  })
})
