import { describe, expect, it } from 'vitest'

import type { Contract } from '../api/contracts'
import { contract } from '../test/data'
import { buildCalendar } from './calendar'

const NOW = new Date('2026-07-05T08:09:10.123Z')
const insurance = contract() as Contract

function lines(calendar: string): string[] {
  return calendar.split('\r\n')
}

describe('calendar export', () => {
  it('writes a valid calendar with one all-day event per deadline', () => {
    const calendar = buildCalendar([insurance], {
      withNames: false,
      leadDays: 14,
      now: NOW,
    })

    expect(calendar.endsWith('\r\n')).toBe(true)
    expect(lines(calendar)).toEqual([
      'BEGIN:VCALENDAR',
      'VERSION:2.0',
      'PRODID:-//Finanzuebersicht//Vertragsfristen//DE',
      'CALSCALE:GREGORIAN',
      'METHOD:PUBLISH',
      'BEGIN:VEVENT',
      'UID:contract-7-20260930@finanzuebersicht.invalid',
      'DTSTAMP:20260705T080910Z',
      'DTSTART;VALUE=DATE:20260930',
      'DTEND;VALUE=DATE:20261001',
      'SUMMARY:Kündigungsfrist',
      expect.stringMatching(/^DESCRIPTION:Letzter Tag/),
      expect.stringMatching(/^ /),
      'TRANSP:TRANSPARENT',
      'BEGIN:VALARM',
      'ACTION:DISPLAY',
      'DESCRIPTION:Kündigungsfrist',
      'TRIGGER:-P14D',
      'END:VALARM',
      'END:VEVENT',
      'END:VCALENDAR',
      '',
    ])
  })

  it('contains no private values by default', () => {
    const calendar = buildCalendar(
      [
        contract({
          price_minor: 1999,
          currency: 'EUR',
          currency_exponent: 2,
          payment_interval: 'monthly',
        }) as Contract,
      ],
      { withNames: false, leadDays: 0, now: NOW },
    )

    for (const secret of ['Hausrat', 'Muster', 'VN-0000-1', '19,99', '1999']) {
      expect(calendar).not.toContain(secret)
    }
    expect(calendar).not.toContain('VALARM')
  })

  it('names contracts only on request and escapes the text', () => {
    const calendar = buildCalendar(
      [contract({ name: 'Strom; Gas, Wasser\\Rest' }) as Contract],
      { withNames: true, leadDays: 0, now: NOW },
    )

    expect(calendar).toContain(
      'SUMMARY:Kündigungsfrist: Strom\\; Gas\\, Wasser\\\\Rest',
    )
  })

  it('folds long lines after 75 octets without splitting a character', () => {
    const calendar = buildCalendar(
      [contract({ name: 'Ä'.repeat(60) }) as Contract],
      { withNames: true, leadDays: 0, now: NOW },
    )

    const encoder = new TextEncoder()
    for (const line of lines(calendar)) {
      expect(encoder.encode(line).length).toBeLessThanOrEqual(75)
    }
    const unfolded = calendar.replace(/\r\n /g, '')
    expect(unfolded).toContain(`SUMMARY:Kündigungsfrist: ${'Ä'.repeat(60)}`)
  })

  it('leaves out contracts without a deadline, cancelled, and ended ones', () => {
    const calendar = buildCalendar(
      [
        contract({
          id: 1,
          schedule: { ...insurance.schedule, deadline: null },
        }) as Contract,
        contract({ id: 2, status: 'cancelled' }) as Contract,
        contract({ id: 3, status: 'ended' }) as Contract,
      ],
      { withNames: false, leadDays: 0, now: NOW },
    )

    expect(calendar).not.toContain('BEGIN:VEVENT')
  })

  it('ends an event on the next day across a year end and in leap years', () => {
    const calendar = buildCalendar(
      [
        contract({
          id: 1,
          schedule: { ...insurance.schedule, deadline: '2026-12-31' },
        }) as Contract,
        contract({
          id: 2,
          schedule: { ...insurance.schedule, deadline: '2028-02-28' },
        }) as Contract,
      ],
      { withNames: false, leadDays: 0, now: NOW },
    )

    expect(calendar).toContain('DTEND;VALUE=DATE:20270101')
    expect(calendar).toContain('DTEND;VALUE=DATE:20280229')
  })
})
