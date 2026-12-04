import { describe, expect, it } from 'vitest'

import { formatDate, formatMoney, formatQuantity, formatSum } from './format'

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

describe('formatQuantity', () => {
  it.each([
    ['1.5', '1,5'],
    ['0', '0'],
    ['-2', '-2'],
    ['1234.123456', '1.234,123456'],
    // A float would show 0.30000000000000004 or round this away.
    ['0.300000001', '0,300000001'],
    ['0.000000001', '0,000000001'],
  ])('shows %s exactly', (quantity, shown) => {
    expect(formatQuantity(quantity)).toBe(shown)
  })
})

describe('formatSum', () => {
  it('shows a sum without a plus sign', () => {
    expect(plain(formatSum(165000, 'EUR', 2))).toBe('1.650,00 €')
    expect(plain(formatSum(0, 'EUR', 2))).toBe('0,00 €')
  })

  it('keeps a minus sign', () => {
    expect(plain(formatSum(-5, 'EUR', 2))).toBe('-0,05 €')
  })
})
