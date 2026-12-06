/**
 * Notice deadlines as an iCalendar file (RFC 5545), so that reminders come
 * from the user's calendar while the app is closed. By default an event only
 * says that a deadline is due: no name, amount, or contract number.
 */

import type { Contract } from '../api/contracts'
import { t } from '../i18n'

export const CALENDAR_FILE_NAME = 'vertragsfristen.ics'
// The domain is reserved and never resolves: UIDs only need to be unique.
const UID_DOMAIN = 'finanzuebersicht.invalid'
const MAX_LINE_OCTETS = 75

export interface CalendarOptions {
  /** Puts the name of each contract into its event. */
  withNames: boolean
  /** A reminder this many days before; none for zero. */
  leadDays: number
  /** The time the file is created. */
  now: Date
}

function escapeText(value: string): string {
  return value
    .replace(/\\/g, '\\\\')
    .replace(/;/g, '\\;')
    .replace(/,/g, '\\,')
    .replace(/\r?\n/g, '\\n')
}

/** Splits a line after 75 octets of UTF-8, never inside a character. */
function fold(line: string): string {
  const encoder = new TextEncoder()
  const parts: string[] = []
  let current = ''
  let octets = 0
  for (const character of line) {
    const size = encoder.encode(character).length
    // Continuation lines start with a space, which counts too.
    const limit = parts.length === 0 ? MAX_LINE_OCTETS : MAX_LINE_OCTETS - 1
    if (octets + size > limit) {
      parts.push(current)
      current = ''
      octets = 0
    }
    current += character
    octets += size
  }
  parts.push(current)
  return parts.join('\r\n ')
}

function compactDate(isoDate: string): string {
  return isoDate.replace(/-/g, '')
}

/** The day after a bank date, by the calendar only. */
function nextDay(isoDate: string): string {
  const [year = 0, month = 1, day = 1] = isoDate.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, day + 1)).toISOString().slice(0, 10)
}

function stamp(now: Date): string {
  return now.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')
}

/** Contracts that get an event: active ones with a deadline still ahead. */
export function calendarContracts(contracts: Contract[]): Contract[] {
  return contracts.filter(
    (c) => c.status === 'active' && c.schedule.deadline !== null,
  )
}

export function buildCalendar(
  contracts: Contract[],
  { withNames, leadDays, now }: CalendarOptions,
): string {
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Finanzuebersicht//Vertragsfristen//DE',
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
  ]
  for (const contract of calendarContracts(contracts)) {
    const deadline = contract.schedule.deadline
    if (deadline === null) continue
    const summary = withNames
      ? t('contracts.calendar.named', { name: contract.name })
      : t('contracts.calendar.neutral')
    lines.push(
      'BEGIN:VEVENT',
      `UID:contract-${contract.id}-${compactDate(deadline)}@${UID_DOMAIN}`,
      `DTSTAMP:${stamp(now)}`,
      `DTSTART;VALUE=DATE:${compactDate(deadline)}`,
      `DTEND;VALUE=DATE:${compactDate(nextDay(deadline))}`,
      `SUMMARY:${escapeText(summary)}`,
      `DESCRIPTION:${escapeText(t('contracts.calendar.description'))}`,
      'TRANSP:TRANSPARENT',
    )
    if (leadDays > 0) {
      lines.push(
        'BEGIN:VALARM',
        'ACTION:DISPLAY',
        `DESCRIPTION:${escapeText(summary)}`,
        `TRIGGER:-P${leadDays}D`,
        'END:VALARM',
      )
    }
    lines.push('END:VEVENT')
  }
  lines.push('END:VCALENDAR')
  return lines.map(fold).join('\r\n') + '\r\n'
}
