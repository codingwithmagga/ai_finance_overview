import type { Condition } from '../api/categories'

/** What a rule started from a transaction looks at. */
export interface RuleSource {
  counterpartyName: string | null
  purposeLine: string | undefined
  /** A purchase through a payment service: the merchant its purpose names. */
  merchant: string | null
}

/**
 * The conditions of a rule that would match a transaction: its counterparty,
 * or else the first line of its purpose. None if it has neither. A payment
 * service is the counterparty of every purchase, so the merchant in the
 * purpose is added; otherwise the rule would match all of them.
 */
export function ruleFrom({
  counterpartyName,
  purposeLine,
  merchant,
}: RuleSource): Condition[] {
  const byMerchant: Condition[] = merchant
    ? [{ field: 'purpose', operator: 'contains', value: merchant }]
    : []
  if (counterpartyName) {
    return [
      { field: 'counterparty', operator: 'equals', value: counterpartyName },
      ...byMerchant,
    ]
  }
  if (byMerchant.length > 0) return byMerchant
  return purposeLine
    ? [{ field: 'purpose', operator: 'contains', value: purposeLine }]
    : []
}
