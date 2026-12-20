import { useCallback, useState } from 'react'

import { listAccounts } from '../api/accounts'
import { DEFAULT_MONTHS, loadDashboard } from '../api/dashboard'
import { useRequest } from '../useRequest'

/** The monthly figures for the chosen account and period, with the accounts. */
export function useFigures() {
  const [accountId, setAccountId] = useState('')
  const [months, setMonths] = useState(DEFAULT_MONTHS)
  const accounts = useRequest(
    useCallback((signal: AbortSignal) => listAccounts(signal), []),
  )
  const figures = useRequest(
    useCallback(
      (signal: AbortSignal) =>
        loadDashboard(accountId ? [Number(accountId)] : [], months, signal),
      [accountId, months],
    ),
  )
  return {
    accountId,
    setAccountId,
    months,
    setMonths,
    accounts: accounts.value ?? [],
    figures,
  }
}
