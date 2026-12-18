import type { Period } from '../api/accounts'
import { formatDate } from '../format'

export function range({ start, end }: Period): string {
  return `${formatDate(start)} – ${formatDate(end)}`
}
