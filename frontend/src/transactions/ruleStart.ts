import type { Condition } from '../api/categories'

/**
 * The conditions of a rule that would match a transaction: its counterparty,
 * or else the first line of its purpose. None if it has neither.
 */
export function ruleFrom(
  counterpartyName: string | null,
  purposeLine: string | undefined,
): Condition[] {
  if (counterpartyName) {
    return [
      { field: 'counterparty', operator: 'equals', value: counterpartyName },
    ]
  }
  return purposeLine
    ? [{ field: 'purpose', operator: 'contains', value: purposeLine }]
    : []
}
