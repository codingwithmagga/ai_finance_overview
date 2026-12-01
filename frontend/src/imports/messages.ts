import { ApiError, type FileLocation } from '../api/client'
import { t, type MessageKey } from '../i18n'
import { FileUnusable } from './upload'

export interface Explanation {
  message: string
  nextStep: string
}

const LOCATION_PARTS = ['file', 'entry', 'line', 'column', 'element'] as const

export function describeLocation(location: Partial<FileLocation>): string {
  return LOCATION_PARTS.flatMap((part) => {
    const value = location[part]
    if (value === null || value === undefined) return []
    return [t(`location.${part}`, { value })]
  }).join(', ')
}

function explanation(
  prefix: `error.${string}` | `problem.${string}`,
  values: Record<string, string | number> = {},
): Explanation {
  return {
    message: t(`${prefix}.message` as MessageKey, values),
    nextStep: t(`${prefix}.next` as MessageKey, values),
  }
}

/** What went wrong and what to do about it, without technical details. */
export function explain(error: unknown): Explanation {
  if (error instanceof FileUnusable) return explanation(`error.${error.kind}`)
  if (!(error instanceof ApiError)) {
    return explanation('error.invalid_response')
  }
  const { failure } = error
  switch (failure.kind) {
    case 'refused':
      return explanation(`error.${failure.code}`)
    case 'invalid_file': {
      const found = explanation(`problem.${failure.problem}`)
      const location = describeLocation(failure.location)
      if (!location) return found
      const where = t('location.label', { location })
      return { ...found, message: `${found.message} ${where}.` }
    }
    case 'server':
      return explanation('error.server', { status: failure.status })
    default:
      return explanation(`error.${failure.kind}`)
  }
}

export function refusalCode(error: unknown) {
  return error instanceof ApiError && error.failure.kind === 'refused'
    ? error.failure.code
    : null
}

/** Whether the same request might succeed later, without any change by the user. */
export function mayPass(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    ['unreachable', 'invalid_response', 'server'].includes(error.failure.kind)
  )
}
