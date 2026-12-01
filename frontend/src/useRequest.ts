import { useEffect, useState } from 'react'

export interface Requested<T> {
  /** True until the latest `load` has answered. */
  loading: boolean
  /** The latest answer, kept while a newer one is loading. */
  value: T | undefined
  /** Why the latest `load` failed. */
  error: unknown
}

interface Answer<T> {
  load: unknown
  value?: T
  error?: unknown
}

/**
 * Runs `load` whenever it changes and drops the answers of earlier ones, so
 * `load` has to be memoized. Nothing runs while it is null.
 */
export function useRequest<T>(
  load: ((signal: AbortSignal) => Promise<T>) | null,
): Requested<T> {
  const [answer, setAnswer] = useState<Answer<T>>()

  useEffect(() => {
    if (!load) return
    const controller = new AbortController()
    load(controller.signal).then(
      (value) => {
        if (!controller.signal.aborted) setAnswer({ load, value })
      },
      (error: unknown) => {
        if (controller.signal.aborted) return
        setAnswer((previous) => ({ load, value: previous?.value, error }))
      },
    )
    return () => controller.abort()
  }, [load])

  const loading = !load || answer?.load !== load
  return {
    loading,
    value: answer?.value,
    error: loading ? undefined : answer?.error,
  }
}
