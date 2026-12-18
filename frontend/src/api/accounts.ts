import { json, request, requestNoContent } from './client'
import {
  integer,
  list,
  matching,
  nullable,
  object,
  oneOf,
  text,
  timestamp,
  type Decoded,
} from './schema'

export const ACCOUNT_TYPES = [
  'checking',
  'credit_card',
  'settlement',
  'securities',
  'building_savings',
] as const

export const isoDate = matching(/^\d{4}-\d{2}-\d{2}$/)

const account = object({
  id: integer,
  name: text,
  type: oneOf(ACCOUNT_TYPES),
})

const period = object({ start: isoDate, end: isoDate })

const emptyPeriod = object({ id: integer, start: isoDate, end: isoDate })

const coverage = object({
  account_id: integer,
  last_imported_at: nullable(timestamp),
  // Includes the periods confirmed as empty.
  periods: list(period),
  gaps: list(period),
  confirmed_empty: list(emptyPeriod),
})

export type AccountType = (typeof ACCOUNT_TYPES)[number]
export type Account = Decoded<typeof account>
export type Period = Decoded<typeof period>
export type EmptyPeriod = Decoded<typeof emptyPeriod>
export type Coverage = Decoded<typeof coverage>

export function listAccounts(signal?: AbortSignal): Promise<Account[]> {
  return request('/api/accounts', list(account), { signal })
}

export function createAccount(
  name: string,
  type: AccountType,
): Promise<Account> {
  return request('/api/accounts', account, json({ name, type }))
}

export function listCoverage(signal?: AbortSignal): Promise<Coverage[]> {
  return request('/api/accounts/coverage', list(coverage), { signal })
}

/** Confirms that nothing was booked on days that lie in one gap. */
export function confirmEmptyPeriod(
  accountId: number,
  { start, end }: Period,
): Promise<EmptyPeriod> {
  return request(
    `/api/accounts/${accountId}/empty-periods`,
    emptyPeriod,
    json({ start, end }),
  )
}

export function withdrawEmptyPeriod(id: number): Promise<void> {
  return requestNoContent(`/api/accounts/empty-periods/${id}`, {
    method: 'DELETE',
  })
}
