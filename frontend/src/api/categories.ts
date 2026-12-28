import { json, request, requestNoContent } from './client'
import {
  integer,
  list,
  nullable,
  object,
  oneOf,
  text,
  boolean,
  UnexpectedShape,
  type Decoded,
  type Decoder,
} from './schema'
import { item } from './transactions'

export const TEXT_FIELDS = [
  'counterparty',
  'purpose',
  'iban',
  'creditor_id',
] as const
export const TEXT_OPERATORS = ['contains', 'equals', 'starts_with'] as const
export const CONDITION_DIRECTIONS = ['income', 'expense'] as const
export const MAX_CATEGORY_NAME_LENGTH = 100
export const MAX_CONDITION_TEXT_LENGTH = 200
export const MAX_CONDITIONS = 10

const category = object({
  id: integer,
  name: text,
  parent_id: nullable(integer),
  /** Marked by the user; its subcategories need proof as well. */
  needs_proof: boolean,
  transaction_count: integer,
  rule_count: integer,
})

export type Category = Decoded<typeof category>

export type Condition =
  | {
      field: (typeof TEXT_FIELDS)[number]
      operator: (typeof TEXT_OPERATORS)[number]
      value: string
    }
  | {
      field: 'amount'
      currency: string
      min_amount: string | null
      max_amount: string | null
    }
  | { field: 'direction'; direction: (typeof CONDITION_DIRECTIONS)[number] }
  | { field: 'account'; account_id: number }

const textCondition = object({
  field: oneOf(TEXT_FIELDS),
  operator: oneOf(TEXT_OPERATORS),
  value: text,
})
const amountCondition = object({
  field: oneOf(['amount']),
  currency: text,
  min_amount: nullable(text),
  max_amount: nullable(text),
})
const directionCondition = object({
  field: oneOf(['direction']),
  direction: oneOf(CONDITION_DIRECTIONS),
})
const accountCondition = object({
  field: oneOf(['account']),
  account_id: integer,
})

const condition: Decoder<Condition> = (value) => {
  if (typeof value !== 'object' || value === null) throw new UnexpectedShape()
  switch ((value as { field?: unknown }).field) {
    case 'amount':
      return amountCondition(value)
    case 'direction':
      return directionCondition(value)
    case 'account':
      return accountCondition(value)
    default:
      return textCondition(value)
  }
}

const rule = object({
  id: integer,
  enabled: boolean,
  category_id: integer,
  conditions: list(condition),
})

export type Rule = Decoded<typeof rule>

/** A rule as the user edits it. */
export interface RuleDraft {
  category_id: number
  conditions: Condition[]
  enabled: boolean
}

const preview = object({
  matching_count: integer,
  manual_count: integer,
  changed_count: integer,
  items: list(
    object({ transaction: item, new_category_id: nullable(integer) }),
  ),
})

export type RulePreview = Decoded<typeof preview>

const replaced = object({ moved_transactions: integer, moved_rules: integer })

const mergePlan = object({
  transactions: integer,
  manual_transactions: integer,
  rules: integer,
  contracts: integer,
  /** Names of subcategories that move under the target as they are. */
  moved_subcategories: list(text),
  /** Names of subcategories that join a same-named one of the target. */
  joined_subcategories: list(text),
  loses_proof: boolean,
  /** Sent back to merge; refused if anything changed since. */
  token: text,
})

export type MergePlan = Decoded<typeof mergePlan>

export function listCategories(signal?: AbortSignal): Promise<Category[]> {
  return request('/api/categories', list(category), { signal })
}

export function createCategory(
  name: string,
  parentId: number | null,
  needsProof = false,
): Promise<Category> {
  return request(
    '/api/categories',
    category,
    json({ name, parent_id: parentId, needs_proof: needsProof }),
  )
}

/** Only the fields that are given change. */
export function changeCategory(
  id: number,
  changes: { name?: string; parent_id?: number | null; needs_proof?: boolean },
): Promise<Category> {
  return request(`/api/categories/${id}`, category, {
    ...json(changes),
    method: 'PATCH',
  })
}

/** Without a parent, it moves to the top level. Its subcategories come along. */
export function moveCategory(
  id: number,
  parentId: number | null,
): Promise<Category> {
  return request(
    `/api/categories/${id}/move`,
    category,
    json({ parent_id: parentId }),
  )
}

export function deleteCategory(id: number, replacementId: number) {
  return request(
    `/api/categories/${id}?replacement_id=${replacementId}`,
    replaced,
    { method: 'DELETE' },
  )
}

export function planMerge(
  id: number,
  targetId: number,
  signal?: AbortSignal,
): Promise<MergePlan> {
  const query = new URLSearchParams({ target_id: String(targetId) })
  return request(`/api/categories/${id}/merge?${query}`, mergePlan, { signal })
}

export function mergeCategory(id: number, targetId: number, token: string) {
  return request(
    `/api/categories/${id}/merge`,
    replaced,
    json({ target_id: targetId, token }),
  )
}

export function listRules(signal?: AbortSignal): Promise<Rule[]> {
  return request('/api/rules', list(rule), { signal })
}

export function createRule(draft: RuleDraft): Promise<Rule> {
  return request('/api/rules', rule, json(draft))
}

export function changeRule(
  id: number,
  changes: Partial<RuleDraft>,
): Promise<Rule> {
  return request(`/api/rules/${id}`, rule, {
    ...json(changes),
    method: 'PATCH',
  })
}

export function deleteRule(id: number): Promise<void> {
  return requestNoContent(`/api/rules/${id}`, { method: 'DELETE' })
}

export function orderRules(ruleIds: number[]): Promise<Rule[]> {
  return request('/api/rules/order', list(rule), {
    ...json({ rule_ids: ruleIds }),
    method: 'PUT',
  })
}

export function previewRule(
  draft: RuleDraft,
  ruleId: number | null,
  signal?: AbortSignal,
): Promise<RulePreview> {
  const body = ruleId === null ? draft : { ...draft, rule_id: ruleId }
  return request('/api/rules/preview', preview, json(body, signal))
}
