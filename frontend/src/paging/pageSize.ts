import { useState } from 'react'

/** The backend accepts at most 100 entries per page. */
export const PAGE_SIZES = [5, 10, 25, 50, 100] as const
export const DEFAULT_PAGE_SIZE = 50

/** The paged lists that each remember their own page size. */
export type PagedList = 'transactions' | 'transfers' | 'missingProof'

/** How many pages hold `total` entries; an empty list still has one. */
export function pageCount(total: number, pageSize: number): number {
  return Math.max(1, Math.ceil(total / pageSize))
}

// Only the number is kept, never anything about the entries of the list.
function storageName(list: PagedList): string {
  return `finance-overview.${list}.pageSize`
}

function storedPageSize(list: PagedList): number {
  try {
    const stored = localStorage.getItem(storageName(list))
    const size = PAGE_SIZES.find((allowed) => String(allowed) === stored)
    return size ?? DEFAULT_PAGE_SIZE
  } catch {
    // Storage may be blocked; the list then starts with the default.
    return DEFAULT_PAGE_SIZE
  }
}

function storePageSize(list: PagedList, size: number) {
  try {
    localStorage.setItem(storageName(list), String(size))
  } catch {
    // Remembering is a convenience; the list still works without it.
  }
}

/** The page size of a list, remembered in this browser. */
export function usePageSize(
  list: PagedList,
): [number, (size: number) => void] {
  const [pageSize, setPageSize] = useState(() => storedPageSize(list))

  function choose(size: number) {
    storePageSize(list, size)
    setPageSize(size)
  }

  return [pageSize, choose]
}
