import { json, request, requestNoContent } from './client'
import {
  boolean,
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
  'savings',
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

const summary = object({
  id: integer,
  name: text,
  type: oneOf(ACCOUNT_TYPES),
  import_count: integer,
  transaction_count: integer,
})

const deletionPlan = object({
  imports: integer,
  transactions: integer,
  manual_changes: integer,
  transfers: integer,
  series: integer,
  /** Contracts that lose a series because none of its payments would be left. */
  unlinked_contracts: list(object({ id: integer, name: text })),
  /** Documents linked to its transactions. */
  document_links: integer,
  series_losing_documents: list(
    object({ id: integer, name: nullable(text), document_count: integer }),
  ),
  has_terms: boolean,
  /** Deleting is refused if anything changed since the plan was shown. */
  token: matching(/^[0-9a-f]{64}$/),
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
export type AccountSummary = Decoded<typeof summary>
export type DeletionPlan = Decoded<typeof deletionPlan>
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

export function listSummaries(
  signal?: AbortSignal,
): Promise<AccountSummary[]> {
  return request('/api/accounts/summary', list(summary), { signal })
}

export function updateAccount(
  id: number,
  changes: { name: string; type: AccountType },
): Promise<Account> {
  return request(`/api/accounts/${id}`, account, {
    ...json(changes),
    method: 'PATCH',
  })
}

export function planDeletion(
  id: number,
  signal?: AbortSignal,
): Promise<DeletionPlan> {
  return request(`/api/accounts/${id}/deletion`, deletionPlan, { signal })
}

export function deleteAccount(id: number, token: string): Promise<void> {
  const query = new URLSearchParams({ token })
  return requestNoContent(`/api/accounts/${id}?${query}`, { method: 'DELETE' })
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

/** States that nothing was booked after the last covered day until this one. */
export function stateCurrentUntil(
  accountId: number,
  until: string,
): Promise<EmptyPeriod> {
  return request(
    `/api/accounts/${accountId}/current-until`,
    emptyPeriod,
    json({ until }),
  )
}

export function withdrawEmptyPeriod(id: number): Promise<void> {
  return requestNoContent(`/api/accounts/empty-periods/${id}`, {
    method: 'DELETE',
  })
}
