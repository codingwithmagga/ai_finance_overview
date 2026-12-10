import { json, request, requestNoContent } from './client'
import { INTERVALS } from './recurring'
import {
  boolean,
  integer,
  list,
  matching,
  nullable,
  object,
  oneOf,
  text,
  type Decoded,
} from './schema'

export const UNITS = ['days', 'weeks', 'months', 'years'] as const
export const RENEWALS = ['none', 'fixed', 'indefinite'] as const
export const STATUSES = ['active', 'cancelled', 'ended'] as const
export const PAYMENT_INTERVALS = [
  'weekly',
  'monthly',
  'quarterly',
  'half_yearly',
  'yearly',
] as const
export const MISSING = [
  'start',
  'minimum_term',
  'renewal',
  'renewal_period',
  'notice_period',
  'cancelled_on',
] as const
export const STEP_KINDS = [
  'start',
  'minimum_term',
  'manual_end',
  'renewals',
  'notice_period',
  'manual_deadline',
  'any_time',
  'cancelled_on',
] as const
export const COMPARISON_STATUSES = [
  'compared',
  'no_price',
  'no_payments',
  'different_currency',
] as const
// The same bounds as in the backend.
export const MAX_TEXT_LENGTH = 100
export const MAX_LEAD_DAYS = 365

const day = matching(/^\d{4}-\d{2}-\d{2}$/)
const duration = object({ count: integer, unit: oneOf(UNITS) })

const contract = object({
  id: integer,
  name: text,
  provider: nullable(text),
  contract_number: nullable(text),
  category_id: nullable(integer),
  start_date: nullable(day),
  minimum_term: nullable(duration),
  renewal: nullable(oneOf(RENEWALS)),
  renewal_period: nullable(duration),
  notice_period: nullable(duration),
  price_minor: nullable(integer),
  currency: nullable(text),
  currency_exponent: nullable(integer),
  payment_interval: nullable(oneOf(PAYMENT_INTERVALS)),
  manual_end_date: nullable(day),
  manual_notice_deadline: nullable(day),
  status: oneOf(STATUSES),
  cancelled_on: nullable(day),
  schedule: object({
    /** What is needed for dates; empty if the contract is complete. */
    missing: list(oneOf(MISSING)),
    end: nullable(day),
    deadline: nullable(day),
    missed: nullable(object({ deadline: day, end: day })),
    term_over: boolean,
    /** How the dates were derived, in order. */
    steps: list(
      object({
        kind: oneOf(STEP_KINDS),
        day,
        duration: nullable(duration),
        times: nullable(integer),
      }),
    ),
  }),
  /** The deadline lies within the lead time. */
  due_soon: boolean,
  series: list(
    object({
      id: integer,
      name: nullable(text),
      interval: oneOf(INTERVALS),
      currency: text,
      currency_exponent: integer,
      yearly_minor: integer,
      ended: boolean,
    }),
  ),
  comparison: object({
    status: oneOf(COMPARISON_STATUSES),
    currency: nullable(text),
    currency_exponent: nullable(integer),
    agreed_yearly_minor: nullable(integer),
    paid_yearly_minor: nullable(integer),
    /** Paid minus agreed: positive means more is paid than agreed. */
    difference_yearly_minor: nullable(integer),
  }),
  /** Linked Paperless documents; deleting the contract removes the links. */
  document_count: integer,
})

const contracts = object({ items: list(contract), lead_days: integer })
const leadTime = object({ lead_days: integer })

export type Contract = Decoded<typeof contract>
export type ContractList = Decoded<typeof contracts>
export type Unit = (typeof UNITS)[number]
export type Renewal = (typeof RENEWALS)[number]
export type ContractStatus = (typeof STATUSES)[number]
export type PaymentInterval = (typeof PAYMENT_INTERVALS)[number]
export type Step = Contract['schedule']['steps'][number]
export type Duration = Decoded<typeof duration>

/** What the backend accepts; absent terms are null. */
export interface ContractData {
  name: string
  provider: string | null
  contract_number: string | null
  category_id: number | null
  start_date: string | null
  minimum_term: Duration | null
  renewal: Renewal | null
  renewal_period: Duration | null
  notice_period: Duration | null
  /** A decimal string such as "12.50". */
  price: { amount: string; currency: string } | null
  payment_interval: PaymentInterval | null
  manual_end_date: string | null
  manual_notice_deadline: string | null
  status: ContractStatus
  cancelled_on: string | null
  series_ids: number[]
}

export function listContracts(signal?: AbortSignal): Promise<ContractList> {
  return request('/api/contracts', contracts, { signal })
}

export function createContract(data: ContractData): Promise<Contract> {
  return request('/api/contracts', contract, json(data))
}

export function changeContract(id: number, data: ContractData): Promise<Contract> {
  return request(`/api/contracts/${id}`, contract, {
    ...json(data),
    method: 'PUT',
  })
}

/** Forgets the contract; its payments stay as they are. */
export function deleteContract(id: number): Promise<void> {
  return requestNoContent(`/api/contracts/${id}`, { method: 'DELETE' })
}

export async function setLeadDays(leadDays: number): Promise<number> {
  const answer = await request('/api/contracts/settings', leadTime, {
    ...json({ lead_days: leadDays }),
    method: 'PUT',
  })
  return answer.lead_days
}
