import { describe, expect, it } from 'vitest'

import { formatDate, formatMoney } from './format'

// The formatter separates number and currency with a no-break space.
const plain = (text: string) => text.replace(/\s/g, ' ')

describe('formatMoney', () => {
  it.each([
    [-1990, 'EUR', 2, '-19,90 €'],
    [285000, 'EUR', 2, '+2.850,00 €'],
    [0, 'EUR', 2, '0,00 €'],
    [-5, 'EUR', 2, '-0,05 €'],
    [1500, 'JPY', 0, '+1.500 ¥'],
    [-1234, 'KWD', 3, '-1,234 KWD'],
    [9007199254740991, 'EUR', 2, '+90.071.992.547.409,91 €'],
  ])('shows %i %s exactly and with its sign', (minor, currency, exponent, shown) => {
    expect(plain(formatMoney(minor, currency, exponent))).toBe(shown)
  })
})

describe('formatDate', () => {
  it('keeps the day as the bank states it', () => {
    expect(formatDate('2026-01-04')).toBe('04.01.2026')
  })
})
