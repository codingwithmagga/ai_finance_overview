import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import {
  contract,
  documentLink,
  documentLinks,
  recurringOverview,
  series,
} from '../test/data'
import { fakeServer } from '../test/server'
import RecurringPage from './RecurringPage'

const DETECT = 'POST /api/recurring/detect'

const suggestion = series({ id: 0, status: null, name: 'Sportverein Muster' })

function routes(overview: unknown, more = {}) {
  return { [DETECT]: () => ({ body: overview }), ...more }
}

describe('recurring payments page', () => {
  it('searches on opening and shows why a payment is suggested', async () => {
    const server = fakeServer(
      routes(recurringOverview({ suggestions: [suggestion] })),
    )
    render(<RecurringPage />)

    const card = await screen.findByRole('article', {
      name: 'Sportverein Muster',
    })
    expect(server.sent(DETECT)).toHaveLength(1)
    expect(card).toHaveTextContent(
      'Erkannt am Zahlungsempfänger: 3 Zahlungen, monatlich, vom 12.01.2026 bis 12.03.2026.',
    )
    expect(card).toHaveTextContent('-12,99 €')
    expect(card).toHaveTextContent('-155,88 €')
    fireEvent.click(
      within(card).getByRole('button', { name: 'Zahlungen anzeigen' }),
    )
    const table = within(card).getByRole('table', {
      name: 'Zahlungen von Sportverein Muster',
    })
    expect(within(table).getAllByRole('row')).toHaveLength(4)
  })

  it('names the mandate as the basis', async () => {
    fakeServer(
      routes(
        recurringOverview({
          suggestions: [{ ...suggestion, basis: 'mandate' }],
        }),
      ),
    )
    render(<RecurringPage />)

    expect(
      await screen.findByText(/Erkannt an Gläubiger-ID und Mandatsreferenz/),
    ).toBeInTheDocument()
  })

  it('names the merchant as the basis of a purchase through a payment service', async () => {
    fakeServer(
      routes(
        recurringOverview({
          suggestions: [{ ...suggestion, basis: 'merchant' }],
        }),
      ),
    )
    render(<RecurringPage />)

    expect(
      await screen.findByText(/Erkannt am Händler im Verwendungszweck/),
    ).toBeInTheDocument()
  })

  it('confirms and rejects only on request, with the payments shown', async () => {
    const server = fakeServer(
      routes(recurringOverview({ suggestions: [suggestion] }), {
        'POST /api/recurring/series': () => ({ status: 201, body: series() }),
        'POST /api/recurring/rejections': () => ({ status: 204 }),
      }),
    )
    render(<RecurringPage />)

    await screen.findByRole('article')
    expect(server.sent('POST /api/recurring/series')).toEqual([])
    fireEvent.click(
      screen.getByRole('button', {
        name: 'Vorschlag Sportverein Muster bestätigen',
      }),
    )
    await screen.findByRole('article')
    expect(server.sent('POST /api/recurring/series')).toEqual([
      { transaction_ids: [53, 52, 51] },
    ])

    fireEvent.click(
      screen.getByRole('button', {
        name: 'Vorschlag Sportverein Muster ablehnen',
      }),
    )
    await screen.findByRole('article')
    expect(server.sent('POST /api/recurring/rejections')).toEqual([
      { transaction_ids: [53, 52, 51] },
    ])
  })

  it('shows costs per currency, the next payment, and price changes', async () => {
    fakeServer(
      routes(
        recurringOverview({
          series: [
            series({
              price_changes: [
                { day: '2026-03-12', from_minor: -999, to_minor: -1299 },
              ],
            }),
          ],
          totals: [
            {
              currency: 'EUR',
              currency_exponent: 2,
              monthly_minor: -1299,
              yearly_minor: -15588,
              count: 1,
            },
            {
              currency: 'USD',
              currency_exponent: 2,
              monthly_minor: -500,
              yearly_minor: -6000,
              count: 1,
            },
          ],
        }),
      ),
    )
    render(<RecurringPage />)

    expect(
      await screen.findByText(/EUR: -12,99 € pro Monat, -155,88 € pro Jahr/),
    ).toBeInTheDocument()
    expect(screen.getByText(/USD: -5,00 \$ pro Monat/)).toBeInTheDocument()
    const card = screen.getByRole('article', { name: 'Streamfabrik' })
    expect(card).toHaveTextContent('12.04.2026')
    expect(card).toHaveTextContent(
      'Preisänderung am 12.03.2026: von -9,99 € auf -12,99 €',
    )
  })

  it('lists cancellation candidates with their reasons', async () => {
    fakeServer(
      routes(
        recurringOverview({
          series: [
            series({
              missed: 2,
              reasons: ['price_increase', 'missed'],
            }),
            series({ id: 6, name: 'Ruhig', reasons: [] }),
            series({
              id: 7,
              name: 'Beendet',
              ended: true,
              reasons: ['missed'],
            }),
          ],
        }),
      ),
    )
    render(<RecurringPage />)

    const list = await screen.findByRole('list', {
      name: 'Kündigungskandidaten',
    })
    const entries = within(list).getAllByRole('listitem')
    expect(entries).toHaveLength(1)
    expect(entries[0]).toHaveTextContent('Streamfabrik')
    expect(entries[0]).toHaveTextContent('Der Preis ist zuletzt gestiegen.')
    expect(entries[0]).toHaveTextContent(
      'Erwartete Zahlungen sind ausgeblieben.',
    )
    expect(
      screen.getByText('2 erwartete Zahlungen sind ausgeblieben.'),
    ).toBeInTheDocument()
  })

  it('says so when nothing stands out', async () => {
    fakeServer(routes(recurringOverview({ series: [series()] })))
    render(<RecurringPage />)

    expect(await screen.findByText('Zur Zeit fällt nichts auf.')).toBeVisible()
  })

  it('ends and resumes a series, and takes a decision back', async () => {
    const server = fakeServer(
      routes(
        recurringOverview({
          series: [series()],
          rejected: [series({ id: 9, status: 'rejected', name: 'Abgelehnt' })],
        }),
        {
          'PATCH /api/recurring/series/5': () => ({
            body: series({ ended: true }),
          }),
          'DELETE /api/recurring/series/9': () => ({ status: 204 }),
        },
      ),
    )
    render(<RecurringPage />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Streamfabrik beenden' }),
    )
    await screen.findByRole('article', { name: 'Streamfabrik' })
    fireEvent.click(
      screen.getByRole('button', {
        name: 'Entscheidung über Abgelehnt zurücknehmen',
      }),
    )
    await screen.findByRole('article', { name: 'Streamfabrik' })

    expect(server.sent('PATCH /api/recurring/series/5')).toEqual([
      { ended: true },
    ])
    expect(
      server.calls.filter((c) => c.method === 'DELETE').map((c) => c.path),
    ).toEqual(['/api/recurring/series/9'])
  })

  it('names the contract of a series and asks before forgetting it', async () => {
    const server = fakeServer(
      routes(
        recurringOverview({
          series: [series({ contract: { id: 4, name: 'Musik-Abo (Test)' } })],
        }),
        { 'DELETE /api/recurring/series/5': () => ({ status: 204 }) },
      ),
    )
    render(<RecurringPage />)

    const card = await screen.findByRole('article', { name: 'Streamfabrik' })
    expect(card).toHaveTextContent('Bezahlt den Vertrag Musik-Abo (Test)')
    const forget = within(card).getByRole('button', {
      name: 'Entscheidung über Streamfabrik zurücknehmen',
    })
    fireEvent.click(forget)
    let dialog = within(await screen.findByRole('dialog'))
    expect(dialog.getByText(/Musik-Abo \(Test\)/)).toBeInTheDocument()
    fireEvent.click(dialog.getByRole('button', { name: 'Abbrechen' }))
    expect(server.sent('DELETE /api/recurring/series/5')).toEqual([])

    fireEvent.click(forget)
    dialog = within(await screen.findByRole('dialog'))
    fireEvent.click(
      dialog.getByRole('button', { name: 'Zurücknehmen und Verknüpfung lösen' }),
    )
    await screen.findByRole('article', { name: 'Streamfabrik' })
    expect(
      server.calls.filter((c) => c.method === 'DELETE').map((c) => c.path),
    ).toEqual(['/api/recurring/series/5'])
  })

  it('asks before forgetting a series with linked documents', async () => {
    const server = fakeServer(
      routes(recurringOverview({ series: [series({ document_count: 2 })] }), {
        'DELETE /api/recurring/series/5': () => ({ status: 204 }),
      }),
    )
    render(<RecurringPage />)

    const card = await screen.findByRole('article', { name: 'Streamfabrik' })
    fireEvent.click(
      within(card).getByRole('button', {
        name: 'Entscheidung über Streamfabrik zurücknehmen',
      }),
    )
    const dialog = within(await screen.findByRole('dialog'))
    expect(dialog.getByText(/Dokumente aus Paperless: 2\./)).toBeInTheDocument()
    fireEvent.click(
      dialog.getByRole('button', {
        name: 'Zurücknehmen und Verknüpfungen entfernen',
      }),
    )
    await vi.waitFor(() =>
      expect(server.sent('DELETE /api/recurring/series/5')).toHaveLength(1),
    )
  })

  it('shows the documents of a confirmed series on request', async () => {
    fakeServer(
      routes(recurringOverview({ series: [series({ document_count: 1 })] }), {
        'GET /api/document-links?series_id=5': () => ({
          body: documentLinks([documentLink({ kind: 'other' })]),
        }),
      }),
    )
    render(<RecurringPage />)

    const card = await screen.findByRole('article', { name: 'Streamfabrik' })
    const toggle = within(card).getByRole('button', {
      name: 'Dokumente von Streamfabrik',
    })
    expect(toggle).toHaveTextContent('Dokumente (1)')
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    fireEvent.click(toggle)

    expect(await within(card).findByText('Erfundener Beleg')).toBeInTheDocument()
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
  })

  it('offers a contract only for a confirmed series without one', async () => {
    fakeServer(
      routes(
        recurringOverview({
          suggestions: [suggestion],
          series: [
            series(),
            series({
              id: 6,
              name: 'Musik-Abo',
              contract: { id: 4, name: 'Musik-Abo (Test)' },
            }),
          ],
          rejected: [series({ id: 8, status: 'rejected', name: 'Abgelehnt' })],
        }),
      ),
    )
    render(<RecurringPage />)

    const card = await screen.findByRole('article', { name: 'Streamfabrik' })
    expect(
      within(card).getByRole('button', {
        name: 'Vertrag aus Streamfabrik anlegen',
      }),
    ).toHaveTextContent('Als Vertrag anlegen')
    for (const name of ['Musik-Abo', 'Sportverein Muster']) {
      const other = screen.getByRole('article', { name })
      expect(
        within(other).queryByRole('button', { name: /Vertrag aus/ }),
      ).not.toBeInTheDocument()
    }
    const rejected = screen.getByRole('article', { name: 'Abgelehnt' })
    expect(
      within(rejected).queryByRole('button', { name: /Vertrag aus/ }),
    ).not.toBeInTheDocument()
  })

  it(
    'creates a contract from a series with the bank data and no guessed terms',
    { timeout: 20_000 },
    async () => {
      let linked = false
      const server = fakeServer({
        [DETECT]: () => ({
          body: recurringOverview({
            series: [
              series({
                contract: linked ? { id: 7, name: 'Streaming (Test)' } : null,
              }),
            ],
          }),
        }),
        'POST /api/contracts': () => {
          linked = true
          return { status: 201, body: contract() }
        },
      })
      render(<RecurringPage />)

      fireEvent.click(
        await screen.findByRole('button', {
          name: 'Vertrag aus Streamfabrik anlegen',
        }),
      )
      const dialog = await screen.findByRole('dialog')
      const form = within(dialog)
      expect(form.getByLabelText(/Bezeichnung/)).toHaveValue('Streamfabrik')
      expect(form.getByLabelText('Anbieter')).toHaveValue('Streamfabrik')
      expect(form.getByLabelText('Preis')).toHaveValue('12,99')
      expect(form.getByLabelText('Währung')).toHaveValue('EUR')
      expect(form.getByLabelText('Vertragsbeginn')).toHaveValue('')
      expect(
        await form.findByRole('checkbox', { name: /Streamfabrik/ }),
      ).toBeChecked()
      fireEvent.change(form.getByLabelText(/Bezeichnung/), {
        target: { value: 'Streaming (Test)' },
      })
      fireEvent.click(form.getByRole('button', { name: 'Speichern' }))

      expect(
        await screen.findByText('Bezahlt den Vertrag Streaming (Test)'),
      ).toBeInTheDocument()
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      expect(server.sent('POST /api/contracts')).toEqual([
        expect.objectContaining({
          name: 'Streaming (Test)',
          provider: 'Streamfabrik',
          price: { amount: '12.99', currency: 'EUR' },
          payment_interval: 'monthly',
          start_date: null,
          minimum_term: null,
          renewal: null,
          notice_period: null,
          series_ids: [5],
        }),
      ])
      expect(
        screen.queryByRole('button', { name: /Vertrag aus/ }),
      ).not.toBeInTheDocument()
    },
  )

  it('merges two series of one currency only', async () => {
    const server = fakeServer(
      routes(
        recurringOverview({
          series: [
            series(),
            series({ id: 6, name: 'Zweiter Vertrag' }),
            series({ id: 7, name: 'Dollar', currency: 'USD' }),
          ],
        }),
        {
          'POST /api/recurring/series/5/merge': () => ({ body: series() }),
        },
      ),
    )
    render(<RecurringPage />)

    const card = await screen.findByRole('article', { name: 'Streamfabrik' })
    fireEvent.mouseDown(
      within(card).getByRole('combobox', {
        name: /Streamfabrik zusammenführen mit/,
      }),
    )
    const options = screen.getAllByRole('option')
    expect(options).toHaveLength(1)
    fireEvent.click(screen.getByRole('option', { name: /Zweiter Vertrag/ }))
    fireEvent.click(
      screen.getByRole('button', {
        name: 'Streamfabrik mit der gewählten Reihe zusammenführen',
      }),
    )

    await screen.findByRole('article', { name: 'Streamfabrik' })
    expect(server.sent('POST /api/recurring/series/5/merge')).toEqual([
      { series_id: 6 },
    ])
  })

  it('reports a refused action', async () => {
    fakeServer(
      routes(recurringOverview({ suggestions: [suggestion] }), {
        'POST /api/recurring/series': () => ({
          status: 409,
          body: { detail: 'already_in_series' },
        }),
      }),
    )
    render(<RecurringPage />)

    fireEvent.click(await screen.findByRole('button', { name: /bestätigen$/ }))

    expect(await screen.findByText('Aktion fehlgeschlagen')).toBeInTheDocument()
    expect(screen.getByText(/gehört schon zu einer Entscheidung/)).toBeVisible()
  })

  it('fails visibly if the answer has the wrong shape', async () => {
    fakeServer({ [DETECT]: () => ({ body: { series: 'many' } }) })
    render(<RecurringPage />)

    expect(
      await screen.findByText(
        'Wiederkehrende Zahlungen konnten nicht geladen werden',
      ),
    ).toBeInTheDocument()
  })

  it('collapses confirmed and rejected series, with their number in the heading', async () => {
    fakeServer(
      routes(
        recurringOverview({
          suggestions: [suggestion],
          series: [series(), series({ id: 6, name: 'Lesezirkel Beispiel' })],
          rejected: [series({ id: 9, status: 'rejected', name: 'Abgelehnt' })],
        }),
      ),
    )
    render(<RecurringPage />)

    const confirmed = await screen.findByRole('button', {
      name: 'Bestätigte Reihen (2)',
    })
    const rejected = screen.getByRole('button', { name: 'Abgelehnt (1)' })
    // A native button, so Enter and Space work and it is reachable by Tab.
    expect(confirmed.tagName).toBe('BUTTON')
    expect(
      screen.getByRole('heading', { name: 'Bestätigte Reihen (2)' }),
    ).toContainElement(confirmed)
    expect(confirmed).toHaveAttribute('aria-expanded', 'true')
    expect(rejected).toHaveAttribute('aria-expanded', 'true')
    expect(
      document.getElementById(confirmed.getAttribute('aria-controls') ?? ''),
    ).toContainElement(screen.getByRole('article', { name: 'Lesezirkel Beispiel' }))

    fireEvent.click(confirmed)
    fireEvent.click(rejected)

    expect(confirmed).toHaveAttribute('aria-expanded', 'false')
    expect(rejected).toHaveAttribute('aria-expanded', 'false')
    expect(confirmed).not.toHaveAttribute('aria-controls')
    await waitFor(() => {
      expect(
        screen.queryByRole('article', { name: 'Lesezirkel Beispiel' }),
      ).not.toBeInTheDocument()
      expect(
        screen.queryByRole('article', { name: 'Abgelehnt' }),
      ).not.toBeInTheDocument()
    })
    // Suggestions that still need a decision stay open.
    expect(
      screen.getByRole('article', { name: 'Sportverein Muster' }),
    ).toBeVisible()

    fireEvent.click(confirmed)
    expect(confirmed).toHaveAttribute('aria-expanded', 'true')
    expect(
      await screen.findByRole('article', { name: 'Lesezirkel Beispiel' }),
    ).toBeVisible()
  })

  it('remembers collapsed sections in this browser, without payment data', async () => {
    fakeServer(
      routes(
        recurringOverview({
          series: [series()],
          rejected: [series({ id: 9, status: 'rejected', name: 'Abgelehnt' })],
        }),
      ),
    )
    const first = render(<RecurringPage />)
    fireEvent.click(
      await screen.findByRole('button', { name: 'Abgelehnt (1)' }),
    )
    first.unmount()

    render(<RecurringPage />)

    expect(
      await screen.findByRole('button', { name: 'Abgelehnt (1)' }),
    ).toHaveAttribute('aria-expanded', 'false')
    expect(
      screen.getByRole('button', { name: 'Bestätigte Reihen (1)' }),
    ).toHaveAttribute('aria-expanded', 'true')
    const stored = Object.keys(localStorage)
      .map((key) => `${key}=${localStorage.getItem(key) ?? ''}`)
      .join(' ')
    expect(stored).not.toMatch(/Streamfabrik|Abgelehnt|12,99|-1299/)
  })

  it('explains an empty database', async () => {
    fakeServer(routes(recurringOverview()))
    render(<RecurringPage />)

    expect(
      await screen.findByText(
        'Keine Vorschläge, über die du entscheiden musst.',
      ),
    ).toBeVisible()
    expect(screen.getByText('Noch keine Reihe bestätigt.')).toBeVisible()
    expect(screen.getByText('Nichts abgelehnt.')).toBeVisible()
  })
})
