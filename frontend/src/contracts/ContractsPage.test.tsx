import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import App from '../App'
import {
  contract,
  contractList,
  documentLink,
  documentLinks,
  recurringOverview,
  series,
} from '../test/data'
import { fakeServer } from '../test/server'
import ContractsPage from './ContractsPage'

const LIST = 'GET /api/contracts'
const CREATE = 'POST /api/contracts'
const DETECT = 'POST /api/recurring/detect'

function routes(items: unknown[], more = {}) {
  return {
    [LIST]: () => ({ body: contractList(items) }),
    [DETECT]: () => ({ body: recurringOverview() }),
    ...more,
  }
}

let saved: { name: string; content: Blob }[]

beforeEach(() => {
  saved = []
  // Keep URL a class: loading an area's code on first use constructs URLs.
  vi.stubGlobal(
    'URL',
    class extends URL {
      static createObjectURL = vi.fn((content: Blob) => {
        saved.push({ name: '', content })
        return 'blob:invented'
      })
      static revokeObjectURL = vi.fn()
    },
  )
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(
    function (this: HTMLAnchorElement) {
      const last = saved.at(-1)
      if (last) last.name = this.download
    },
  )
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

/** jsdom's Blob has no text(); its FileReader reads it. */
function read(content: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(new Error('unreadable'))
    reader.readAsText(content)
  })
}

function field(dialog: HTMLElement, label: string, value: string) {
  fireEvent.change(within(dialog).getByLabelText(label), { target: { value } })
}

// Filling in the large dialog takes several seconds in jsdom.
const SLOW = { timeout: 20_000 }

describe('contracts page', SLOW, () => {
  it('shows the next end, the deadline, and how both were derived', async () => {
    fakeServer(routes([contract()]))
    render(<ContractsPage />)

    const card = await screen.findByRole('article', { name: 'Hausrat Beispiel' })
    expect(card).toHaveTextContent('Nächstes mögliches Vertragsende: 31.12.2026')
    expect(card).toHaveTextContent(
      'Kündigung muss eingegangen sein bis: 30.09.2026',
    )
    const steps = within(card).getByRole('list', {
      name: 'Berechnung für Hausrat Beispiel',
    })
    expect(within(steps).getAllByRole('listitem').map((i) => i.textContent))
      .toEqual([
        'Vertragsbeginn am 01.01.2025',
        'plus Mindestlaufzeit von 24 Monate: Ende am 31.12.2026',
        'minus Kündigungsfrist von 3 Monate: Eingang spätestens am 30.09.2026',
      ])
  })

  it('marks incomplete contracts and shows no deadline for them', async () => {
    fakeServer(
      routes([
        contract({
          schedule: {
            missing: ['start', 'notice_period'],
            end: null,
            deadline: null,
            missed: null,
            term_over: false,
            steps: [],
          },
        }),
      ]),
    )
    render(<ContractsPage />)

    const card = await screen.findByRole('article')
    expect(card).toHaveTextContent('Unvollständig')
    expect(card).toHaveTextContent(
      'Ohne diese Angaben zeigt die App keine Frist: Vertragsbeginn, Kündigungsfrist.',
    )
    expect(card).not.toHaveTextContent('Kündigung muss eingegangen sein bis')
  })

  it('keeps a missed deadline visible next to the next one', async () => {
    fakeServer(
      routes([
        contract({
          schedule: {
            ...contract().schedule,
            end: '2027-12-31',
            deadline: '2027-09-30',
            missed: { deadline: '2026-09-30', end: '2026-12-31' },
          },
        }),
      ]),
    )
    render(<ContractsPage />)

    const card = await screen.findByRole('article')
    expect(card).toHaveTextContent(
      'Die Kündigungsfrist für ein Ende zum 31.12.2026 ist am 30.09.2026 abgelaufen; der Vertrag hat sich verlängert.',
    )
    expect(card).toHaveTextContent('30.09.2027')
    expect(card).not.toHaveTextContent('verpasst')
  })

  it('compares the agreed and the paid amount with signs', async () => {
    fakeServer(
      routes([
        contract({
          comparison: {
            status: 'compared',
            currency: 'EUR',
            currency_exponent: 2,
            agreed_yearly_minor: 12000,
            paid_yearly_minor: 13200,
            difference_yearly_minor: 1200,
          },
        }),
      ]),
    )
    render(<ContractsPage />)

    expect(await screen.findByRole('article')).toHaveTextContent(
      'Pro Jahr vereinbart 120,00 €, laut Zahlungen 132,00 €. Unterschied: +12,00 €.',
    )
  })

  it('creates a contract with its terms and linked payments', async () => {
    const server = fakeServer(
      routes([], {
        [DETECT]: () => ({ body: recurringOverview({ series: [series()] }) }),
        [CREATE]: () => ({ status: 201, body: contract() }),
      }),
    )
    render(<ContractsPage />)

    fireEvent.click(await screen.findByRole('button', { name: 'Vertrag anlegen' }))
    const dialog = screen.getByRole('dialog')
    field(dialog, 'Bezeichnung *', 'Fitness Beispiel')
    field(dialog, 'Vertragsbeginn', '2026-02-01')
    field(dialog, 'Mindestlaufzeit: Anzahl', '12')
    field(dialog, 'Nach der Mindestlaufzeit', 'fixed')
    field(dialog, 'Verlängerung um: Anzahl', '1')
    field(dialog, 'Verlängerung um: Einheit', 'years')
    field(dialog, 'Kündigungsfrist: Anzahl', '4')
    field(dialog, 'Kündigungsfrist: Einheit', 'weeks')
    field(dialog, 'Preis', '29,90')
    field(dialog, 'Zahlweise', 'monthly')
    fireEvent.click(
      await within(dialog).findByRole('checkbox', {
        name: 'Streamfabrik (monatlich, EUR)',
      }),
    )
    fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }))

    await screen.findByText('Noch kein Vertrag angelegt.')
    await vi.waitFor(() => expect(server.sent(CREATE)).toHaveLength(1))
    expect(server.sent(CREATE)[0]).toEqual({
      name: 'Fitness Beispiel',
      provider: null,
      contract_number: null,
      category_id: null,
      start_date: '2026-02-01',
      minimum_term: { count: 12, unit: 'months' },
      renewal: 'fixed',
      renewal_period: { count: 1, unit: 'years' },
      notice_period: { count: 4, unit: 'weeks' },
      price: { amount: '29.90', currency: 'EUR' },
      payment_interval: 'monthly',
      manual_end_date: null,
      manual_notice_deadline: null,
      status: 'active',
      cancelled_on: null,
      series_ids: [5],
    })
    await vi.waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
  })

  it('sends nothing while the form has problems', async () => {
    const server = fakeServer(routes([]))
    render(<ContractsPage />)

    fireEvent.click(await screen.findByRole('button', { name: 'Vertrag anlegen' }))
    const dialog = screen.getByRole('dialog')
    field(dialog, 'Preis', '12,345,6')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }))

    expect(within(dialog).getByText('Gib eine Bezeichnung ein.')).toBeVisible()
    expect(within(dialog).getByText('Gib einen Betrag wie 12,50 ein.')).toBeVisible()
    expect(server.sent(CREATE)).toEqual([])
  })

  it('shows a refusal of the server in the dialog', async () => {
    fakeServer(
      routes([], {
        [CREATE]: () => ({ status: 409, body: { detail: 'series_linked' } }),
      }),
    )
    render(<ContractsPage />)

    fireEvent.click(await screen.findByRole('button', { name: 'Vertrag anlegen' }))
    const dialog = screen.getByRole('dialog')
    field(dialog, 'Bezeichnung *', 'Fitness Beispiel')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }))

    expect(
      await within(dialog).findByText(/gehört schon zu einem anderen Vertrag/),
    ).toBeInTheDocument()
  })

  it('does not offer series that pay for another contract', async () => {
    fakeServer(
      routes(
        [
          contract({
            series: [
              {
                id: 5,
                name: 'Streamfabrik',
                interval: 'monthly',
                currency: 'EUR',
                currency_exponent: 2,
                yearly_minor: -15588,
                ended: false,
              },
            ],
          }),
        ],
        {
          [DETECT]: () => ({ body: recurringOverview({ series: [series()] }) }),
        },
      ),
    )
    render(<ContractsPage />)

    fireEvent.click(await screen.findByRole('button', { name: 'Vertrag anlegen' }))
    const dialog = screen.getByRole('dialog')

    expect(
      await within(dialog).findByText(/Keine bestätigte Zahlungsreihe frei/),
    ).toBeInTheDocument()
  })

  it('edits a contract with its stored values', async () => {
    const server = fakeServer(
      routes([contract()], {
        'PUT /api/contracts/7': () => ({ body: contract() }),
      }),
    )
    render(<ContractsPage />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Hausrat Beispiel bearbeiten' }),
    )
    const dialog = screen.getByRole('dialog', { name: 'Vertrag bearbeiten' })
    expect(within(dialog).getByLabelText('Vertragsbeginn')).toHaveValue(
      '2025-01-01',
    )
    field(dialog, 'Stand', 'cancelled')
    field(dialog, 'Gekündigt am', '2026-07-01')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }))

    await vi.waitFor(() =>
      expect(server.sent('PUT /api/contracts/7')).toHaveLength(1),
    )
    expect(server.sent('PUT /api/contracts/7')[0]).toMatchObject({
      name: 'Hausrat Beispiel',
      status: 'cancelled',
      cancelled_on: '2026-07-01',
      minimum_term: { count: 24, unit: 'months' },
    })
  })

  it('deletes only after an explicit confirmation', async () => {
    const server = fakeServer(
      routes([contract()], {
        'DELETE /api/contracts/7': () => ({ status: 204 }),
      }),
    )
    render(<ContractsPage />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Hausrat Beispiel löschen' }),
    )
    const dialog = screen.getByRole('dialog', { name: 'Vertrag löschen?' })
    expect(dialog).toHaveTextContent('lässt sich nicht rückgängig machen')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Abbrechen' }))
    expect(server.sent('DELETE /api/contracts/7')).toEqual([])

    fireEvent.click(screen.getByRole('button', { name: 'Hausrat Beispiel löschen' }))
    fireEvent.click(screen.getByRole('button', { name: 'Endgültig löschen' }))

    await vi.waitFor(() =>
      expect(server.sent('DELETE /api/contracts/7')).toHaveLength(1),
    )
  })

  it('names the linked documents before deleting', async () => {
    fakeServer(routes([contract({ document_count: 3 })]))
    render(<ContractsPage />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Hausrat Beispiel löschen' }),
    )

    expect(
      screen.getByRole('dialog', { name: 'Vertrag löschen?' }),
    ).toHaveTextContent('Verknüpfte Dokumente aus Paperless: 3.')
  })

  it('shows the documents of a contract on request', async () => {
    fakeServer(
      routes([contract()], {
        'GET /api/document-links?contract_id=7': () => ({
          body: documentLinks([documentLink({ kind: 'contract' })]),
        }),
      }),
    )
    render(<ContractsPage />)

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Dokumente von Hausrat Beispiel',
      }),
    )

    expect(
      await screen.findByText('Vertrag, 02.03.2026, Nr. 7'),
    ).toBeInTheDocument()
  })

  it('saves the lead time and checks it first', async () => {
    const server = fakeServer(
      routes([], {
        'PUT /api/contracts/settings': () => ({ body: { lead_days: 60 } }),
      }),
    )
    render(<ContractsPage />)

    const days = await screen.findByLabelText('Tage vorher')
    expect(days).toHaveValue('30')
    fireEvent.change(days, { target: { value: '400' } })
    fireEvent.click(screen.getByRole('button', { name: 'Übernehmen' }))
    expect(screen.getByText('Gib eine ganze Zahl von 0 bis 365 ein.')).toBeVisible()
    expect(server.sent('PUT /api/contracts/settings')).toEqual([])

    fireEvent.change(days, { target: { value: '60' } })
    fireEvent.click(screen.getByRole('button', { name: 'Übernehmen' }))

    await screen.findByText('Vorlaufzeit gespeichert.')
    expect(server.sent('PUT /api/contracts/settings')).toEqual([
      { lead_days: 60 },
    ])
  })

  it('exports deadlines without names unless asked to', async () => {
    fakeServer(routes([contract()]))
    render(<ContractsPage />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Kalenderdatei herunterladen' }),
    )
    fireEvent.click(
      screen.getByRole('checkbox', {
        name: 'Namen der Verträge in die Termine schreiben',
      }),
    )
    fireEvent.click(
      screen.getByRole('button', { name: 'Kalenderdatei herunterladen' }),
    )

    expect(saved.map((file) => file.name)).toEqual([
      'vertragsfristen.ics',
      'vertragsfristen.ics',
    ])
    const [neutral, named] = await Promise.all(
      saved.map((file) => read(file.content)),
    )
    expect(neutral).toContain('SUMMARY:Kündigungsfrist\r\n')
    expect(neutral).not.toContain('Hausrat')
    expect(neutral).not.toContain('VN-0000-1')
    expect(named).toContain('SUMMARY:Kündigungsfrist: Hausrat Beispiel')
    expect(screen.getByText('1 Fristen wurden in vertragsfristen.ics gespeichert.'))
      .toBeInTheDocument()
  })

  it('reports an invalid response instead of showing it', async () => {
    fakeServer(routes([], { [LIST]: () => ({ body: { items: 'broken' } }) }))
    render(<ContractsPage />)

    expect(
      await screen.findByText('Verträge konnten nicht geladen werden'),
    ).toBeInTheDocument()
  })

  it('is reached through the navigation', async () => {
    fakeServer(routes([contract()]))
    render(<App />)

    fireEvent.click(screen.getByRole('button', { name: 'Navigation öffnen' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Verträge' }))

    expect(
      await screen.findByRole('heading', { name: 'Verträge und Kündigungsfristen' }),
    ).toBeInTheDocument()
  })
})

describe('deadlines on the dashboard', () => {
  it('shows deadlines within the lead time but not passed ones', async () => {
    fakeServer(
      routes([
        contract({ id: 1, due_soon: true }),
        contract({
          id: 2,
          name: 'Strom Beispiel',
          schedule: {
            ...contract().schedule,
            end: '2027-12-31',
            deadline: '2027-09-30',
            missed: { deadline: '2026-06-30', end: '2026-12-31' },
          },
        }),
        contract({ id: 3, name: 'Ruhig Beispiel' }),
      ]),
    )
    render(<App />)

    const section = await screen.findByRole('region', {
      name: 'Anstehende Kündigungsfristen',
    })
    expect(section).toHaveTextContent(
      'Hausrat Beispiel: Kündigung bis 30.09.2026, sonst Verlängerung über den 31.12.2026 hinaus.',
    )
    expect(section).not.toHaveTextContent('Strom Beispiel')
    expect(section).not.toHaveTextContent('Ruhig Beispiel')
  })

  it('shows nothing without upcoming deadlines', async () => {
    fakeServer(routes([contract()]))
    render(<App />)

    await screen.findByRole('img', {
      name: 'Säulendiagramm der Einnahmen und Ausgaben pro Monat',
    })
    expect(
      screen.queryByRole('region', { name: 'Anstehende Kündigungsfristen' }),
    ).not.toBeInTheDocument()
  })
})
