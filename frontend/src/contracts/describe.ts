/** Contract terms and their derivation as text. */

import type { Contract, Duration, Step } from '../api/contracts'
import { formatDate } from '../format'
import { t } from '../i18n'

export function durationText(duration: Duration): string {
  return t('contracts.duration', {
    count: duration.count,
    unit: t(`contracts.unit.${duration.unit}`),
  })
}

export function stepText(step: Step): string {
  return t(`contracts.step.${step.kind}`, {
    day: formatDate(step.day),
    duration: step.duration ? durationText(step.duration) : '',
    times: step.times ?? '',
  })
}

export function missingText(contract: Contract): string {
  return contract.schedule.missing
    .map((field) => t(`contracts.missing.${field}`))
    .join(', ')
}
