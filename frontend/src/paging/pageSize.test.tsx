import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { DEFAULT_PAGE_SIZE, usePageSize } from './pageSize'

const NAME = 'finance-overview.transactions.pageSize'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('remembered page size', () => {
  it('starts with the default when nothing is stored', () => {
    const { result } = renderHook(() => usePageSize('transactions'))

    expect(result.current[0]).toBe(DEFAULT_PAGE_SIZE)
  })

  it('stores only the number and reads it back', () => {
    const first = renderHook(() => usePageSize('transactions'))
    act(() => first.result.current[1](25))

    expect(first.result.current[0]).toBe(25)
    expect(Object.keys(localStorage)).toEqual([NAME])
    expect(localStorage.getItem(NAME)).toBe('25')

    first.unmount()
    const again = renderHook(() => usePageSize('transactions'))
    expect(again.result.current[0]).toBe(25)
  })

  it('keeps one choice per list', () => {
    const transactions = renderHook(() => usePageSize('transactions'))
    act(() => transactions.result.current[1](10))

    const transfers = renderHook(() => usePageSize('transfers'))
    expect(transfers.result.current[0]).toBe(DEFAULT_PAGE_SIZE)
  })

  it.each(['7', '', 'abc', '25.0', ' 25', '1000', '-5'])(
    'ignores the stored value %j',
    (stored) => {
      localStorage.setItem(NAME, stored)

      const { result } = renderHook(() => usePageSize('transactions'))
      expect(result.current[0]).toBe(DEFAULT_PAGE_SIZE)
    },
  )

  it('works without storage', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })

    const { result } = renderHook(() => usePageSize('transactions'))
    expect(result.current[0]).toBe(DEFAULT_PAGE_SIZE)

    act(() => result.current[1](100))
    expect(result.current[0]).toBe(100)
  })
})
