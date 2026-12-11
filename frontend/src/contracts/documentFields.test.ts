import { describe, expect, it } from 'vitest'

import type { Contract } from '../api/contracts'
import { contract, documentFields } from '../test/data'
import { applyFields, compare, currentText, valueText } from './documentFields'
import { formOf } from './form'

const FIELDS = documentFields({
  end_date: { status: 'found', value: '2027-12-31', passages: ['x'] },
  renewal: {
    status: 'found',
    value: { renewal: 'fixed', period: { count: 12, unit: 'months' } },
    passages: ['x'],
  },
  minimum_term: {
    status: 'found',
    value: { count: 24, unit: 'months' },
    passages: ['x'],
  },
  start_date: { status: 'ambiguous', value: null, passages: ['a', 'b'] },
}).fields as Parameters<typeof applyFields>[1]

const FORM = formOf(contract() as unknown as Contract)

describe('values from a contract document', () => {
  it('takes over only chosen, found values', () => {
    const result = applyFields(FORM, FIELDS, ['end_date', 'renewal', 'start_date'])

    expect(result.manualEnd).toBe('2027-12-31')
    expect(result.renewal).toBe('fixed')
    expect(result.renewalPeriod).toEqual({ count: '12', unit: 'months' })
    // Ambiguous values are never taken over.
    expect(result.startDate).toBe(FORM.startDate)
    expect(result.minimumTerm).toEqual(FORM.minimumTerm)
  })

  it('compares with what the contract holds', () => {
    expect(compare(FORM, FIELDS, 'end_date')).toBe('empty')
    expect(compare(FORM, FIELDS, 'minimum_term')).toBe('same')
    // One year entered, twelve months found: a different entry.
    expect(compare(FORM, FIELDS, 'renewal')).toBe('different')
  })

  it('describes values in German', () => {
    expect(valueText('end_date', '2027-12-31')).toBe('31.12.2027')
    expect(
      valueText('renewal', {
        renewal: 'indefinite',
        period: null,
      }),
    ).toBe('Läuft unbefristet weiter, jederzeit kündbar')
    expect(currentText(FORM, 'renewal')).toBe(
      'Verlängert sich automatisch: 1 Jahre',
    )
    expect(currentText(FORM, 'price')).toBe('')
  })
})
