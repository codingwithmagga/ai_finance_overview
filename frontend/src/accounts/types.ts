import type { AccountType } from '../api/accounts'

// The same rule as in the backend: their transactions mean the same, while
// credit cards and securities accounts store fields of their own.
const INTERCHANGEABLE: readonly AccountType[] = [
  'checking',
  'savings',
  'settlement',
  'building_savings',
]

/** Whether an account of this type may change to the other one. */
export function canChangeType(
  from: AccountType,
  to: AccountType,
  hasTransactions: boolean,
): boolean {
  return (
    from === to ||
    !hasTransactions ||
    (INTERCHANGEABLE.includes(from) && INTERCHANGEABLE.includes(to))
  )
}
