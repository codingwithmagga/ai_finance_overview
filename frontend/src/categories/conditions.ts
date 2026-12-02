import type { Category, Condition } from '../api/categories'
import type { Account } from '../api/accounts'
import { t } from '../i18n'

/** The kinds of condition a rule row can have. */
export const KINDS = [
  'counterparty',
  'purpose',
  'iban',
  'creditor_id',
  'amount',
  'direction',
  'account',
] as const
export type Kind = (typeof KINDS)[number]

/** A condition as the user typed it. */
export interface ConditionForm {
  kind: Kind
  operator: 'contains' | 'equals' | 'starts_with'
  value: string
  currency: string
  min: string
  max: string
  direction: 'income' | 'expense'
  accountId: string
}

export function emptyCondition(kind: Kind = 'counterparty'): ConditionForm {
  return {
    kind,
    operator: 'contains',
    value: '',
    currency: 'EUR',
    min: '',
    max: '',
    direction: 'expense',
    accountId: '',
  }
}

const AMOUNT = /^\d+([.,]\d+)?$/
const CURRENCY = /^[A-Z]{3}$/

function decimal(input: string): string | null {
  const trimmed = input.trim()
  if (trimmed === '') return null
  return trimmed.replace(',', '.')
}

/** Null while the row is incomplete or invalid. The backend checks again. */
export function toCondition(form: ConditionForm): Condition | null {
  switch (form.kind) {
    case 'amount': {
      const currency = form.currency.trim().toUpperCase()
      const bounds = [form.min, form.max].map((bound) => bound.trim())
      if (!CURRENCY.test(currency)) return null
      if (bounds.every((bound) => bound === '')) return null
      if (bounds.some((bound) => bound !== '' && !AMOUNT.test(bound))) {
        return null
      }
      return {
        field: 'amount',
        currency,
        min_amount: decimal(form.min),
        max_amount: decimal(form.max),
      }
    }
    case 'direction':
      return { field: 'direction', direction: form.direction }
    case 'account':
      return form.accountId === ''
        ? null
        : { field: 'account', account_id: Number(form.accountId) }
    default: {
      const value = form.value.trim()
      if (value === '') return null
      return { field: form.kind, operator: form.operator, value }
    }
  }
}

export function toForm(condition: Condition): ConditionForm {
  const base = emptyCondition(condition.field)
  switch (condition.field) {
    case 'amount':
      return {
        ...base,
        currency: condition.currency,
        min: condition.min_amount ?? '',
        max: condition.max_amount ?? '',
      }
    case 'direction':
      return { ...base, direction: condition.direction }
    case 'account':
      return { ...base, accountId: String(condition.account_id) }
    default:
      return { ...base, operator: condition.operator, value: condition.value }
  }
}

/** Sentence-like text for one condition. */
export function describeCondition(
  condition: Condition,
  accounts: Account[],
): string {
  switch (condition.field) {
    case 'amount':
      return t('rule.describe.amount', {
        currency: condition.currency,
        bounds: [
          condition.min_amount !== null
            ? t('rule.describe.min', { value: condition.min_amount })
            : '',
          condition.max_amount !== null
            ? t('rule.describe.max', { value: condition.max_amount })
            : '',
        ]
          .filter(Boolean)
          .join(', '),
      })
    case 'direction':
      return t(`rule.describe.direction.${condition.direction}`)
    case 'account':
      return t('rule.describe.account', {
        name:
          accounts.find((a) => a.id === condition.account_id)?.name ??
          t('accounts.unknown'),
      })
    default:
      return t(`rule.describe.${condition.field}.${condition.operator}`, {
        value: condition.value,
      })
  }
}

export function describeRule(
  conditions: Condition[],
  accounts: Account[],
): string {
  return conditions
    .map((c) => describeCondition(c, accounts))
    .join(t('rule.describe.and'))
}

/** "Wohnen › Miete" for a subcategory, the plain name for a top-level one. */
export function categoryPath(categories: Category[], id: number): string {
  const category = categories.find((c) => c.id === id)
  if (!category) return t('category.unknown')
  const parent = categories.find((c) => c.id === category.parent_id)
  return parent ? `${parent.name} › ${category.name}` : category.name
}
