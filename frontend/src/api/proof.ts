/** What has no proof yet, and transactions that need none. */

import { json, request, requestNoContent } from './client'
import { INTERVALS } from './recurring'
import {
  between,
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
import { item, type SortOrder } from './transactions'

export const PROOF_SORT_FIELDS = ['amount', 'booking_date'] as const
export const MAX_PROOF_REASON_LENGTH = 200
/** Whole units and at most two decimal places, as the backend accepts. */
export const MIN_AMOUNT_PATTERN = /^[0-9]{1,12}(\.[0-9]{1,2})?$/

const minAmount = matching(MIN_AMOUNT_PATTERN)

const result = object({
  items: list(item),
  matching_count: integer,
  /** The minimum that was applied, in the currency of each transaction. */
  min_amount: minAmount,
})

const obligations = object({
  contracts: list(
    object({
      id: integer,
      name: text,
      provider: nullable(text),
      series_ids: list(integer),
    }),
  ),
  series: list(
    object({
      id: integer,
      name: nullable(text),
      interval: oneOf(INTERVALS),
      currency: matching(/^[A-Z]{3}$/),
      currency_exponent: between(0, 4),
      latest_amount_minor: nullable(integer),
    }),
  ),
})

const exemption = object({ reason: text, exempted_at: timestamp })
const settings = object({ min_amount: minAmount })

export type ProofSortField = (typeof PROOF_SORT_FIELDS)[number]
export type ProofResult = Decoded<typeof result>
export type Obligations = Decoded<typeof obligations>
export type ProofExemption = Decoded<typeof exemption>

/** Left out means the default: the categories that need proof, no limits. */
export interface ProofRequest {
  account_ids?: number[]
  booked_from?: string
  booked_to?: string
  category_id?: number
  /** Left out: the configured minimum. */
  min_amount?: string
  include_income?: boolean
  sort: ProofSortField
  order: SortOrder
  page: number
  page_size: number
}

/** A POST, so that the criteria never appear in a URL. */
export function searchMissingProof(
  criteria: ProofRequest,
  signal?: AbortSignal,
): Promise<ProofResult> {
  return request('/api/missing-proof/search', result, json(criteria, signal))
}

export function listObligations(signal?: AbortSignal): Promise<Obligations> {
  return request('/api/missing-proof/obligations', obligations, { signal })
}

export function readProofSettings(signal?: AbortSignal) {
  return request('/api/missing-proof/settings', settings, { signal })
}

export function saveProofSettings(min_amount: string) {
  return request('/api/missing-proof/settings', settings, {
    ...json({ min_amount }),
    method: 'PUT',
  })
}

export function exemptFromProof(
  transactionId: number,
  reason: string,
): Promise<ProofExemption> {
  return request(`/api/missing-proof/exemptions/${transactionId}`, exemption, {
    ...json({ reason }),
    method: 'PUT',
  })
}

export function removeExemption(transactionId: number): Promise<void> {
  return requestNoContent(`/api/missing-proof/exemptions/${transactionId}`, {
    method: 'DELETE',
  })
}
