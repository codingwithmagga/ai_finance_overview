import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { documentLink, receiptSuggestion, suggestions } from '../test/data'
import { fakeServer } from '../test/server'
import ReceiptSuggestions from './ReceiptSuggestions'

const LIST = 'GET /api/transactions/11/document-suggestions'
const LINK = 'POST /api/document-links'
const REJECT = 'POST /api/transactions/11/document-suggestions/7/rejection'

afterEach(() => {
  vi.unstubAllGlobals()
})

function show(onLinked = vi.fn()) {
  render(
    <ReceiptSuggestions transactionId={11} revision={0} onLinked={onLinked} />,
  )
  return onLinked
}

describe('receipt suggestions', () => {
  it('explains each suggestion with its criteria and passage', async () => {
    fakeServer({
      [LIST]: () => ({ body: suggestions([receiptSuggestion()]) }),
    })
    show()

    const item = await screen.findByRole('listitem', {
      name: 'Erfundene Rechnung',
    })
    expect(item).toHaveTextContent('Betrag, Name und Datum')
    expect(item).toHaveTextContent('08.03.2026, Erfundener Laden, Nr. 7')
    expect(item).toHaveTextContent('Passt: Betrag, Korrespondent, Datum')
    expect(
      within(item).getByLabelText('Textstelle im Dokument'),
    ).toHaveTextContent('Erfundener Laden Summe 49,99 EUR')
    const open = within(item).getByRole('link', {
      name: 'Erfundene Rechnung in Paperless öffnen',
    })
    expect(open).toHaveAttribute('target', '_blank')
    expect(open).toHaveAttribute('rel', 'noopener noreferrer')
  })

  it('shows document text as plain text, never as HTML', async () => {
    fakeServer({
      [LIST]: () => ({
        body: suggestions([
          receiptSuggestion({ passage: '<img src=x onerror=alert(1)> 49,99' }),
        ]),
      }),
    })
    const { container } = render(
      <ReceiptSuggestions transactionId={11} revision={0} onLinked={vi.fn()} />,
    )

    expect(
      await screen.findByText('<img src=x onerror=alert(1)> 49,99'),
    ).toBeInTheDocument()
    expect(container.querySelector('img')).toBeNull()
  })

  it('marks weaker matches and documents linked elsewhere', async () => {
    fakeServer({
      [LIST]: () => ({
        body: suggestions([
          receiptSuggestion({
            level: 'possible',
            criteria: ['name_in_text'],
            passage: null,
            linked_elsewhere: 2,
          }),
        ]),
      }),
    })
    show()

    const item = await screen.findByRole('listitem')
    expect(item).toHaveTextContent('Möglich')
    expect(item).toHaveTextContent('Passt: Name im Dokument, Datum')
    expect(item).toHaveTextContent(
      'Schon mit anderen Einträgen verknüpft: 2.',
    )
    expect(within(item).queryByLabelText('Textstelle im Dokument')).toBeNull()
  })

  it('links a confirmed suggestion as a receipt', async () => {
    const server = fakeServer({
      [LIST]: () => ({ body: suggestions([receiptSuggestion()]) }),
      [LINK]: () => ({ status: 201, body: documentLink() }),
    })
    const onLinked = show()

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Erfundene Rechnung als Beleg verknüpfen',
      }),
    )

    await vi.waitFor(() => expect(onLinked).toHaveBeenCalledOnce())
    expect(server.sent(LINK)).toEqual([
      { transaction_id: 11, document_id: 7, kind: 'receipt' },
    ])
  })

  it('rejects a suggestion and loads the list again', async () => {
    let rejected = false
    const server = fakeServer({
      [LIST]: () => ({
        body: suggestions(rejected ? [] : [receiptSuggestion()]),
      }),
      [REJECT]: () => {
        rejected = true
        return { status: 204 }
      },
    })
    show()

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Erfundene Rechnung passt nicht',
      }),
    )

    expect(
      await screen.findByText(
        'Paperless hat in 14 Tagen um das Datum kein passendes Dokument.',
      ),
    ).toBeInTheDocument()
    expect(server.sent(REJECT)).toHaveLength(1)
  })

  it('explains that there are no suggestions without Paperless', async () => {
    fakeServer({
      [LIST]: () => ({ body: suggestions([], 'paperless_disabled', null) }),
    })
    show()

    expect(
      await screen.findByText(/Ohne Verbindung zu Paperless gibt es keine/),
    ).toBeInTheDocument()
    expect(screen.queryByRole('listitem')).toBeNull()
  })

  it('names the problem when Paperless does not answer', async () => {
    fakeServer({
      [LIST]: () => ({ body: suggestions([], 'paperless_unreachable', null) }),
    })
    show()

    expect(
      await screen.findByText(/Paperless ist nicht erreichbar/),
    ).toHaveTextContent('Deshalb gibt es gerade keine Belegvorschläge.')
  })

  it('says why a transaction without a date has no suggestions', async () => {
    fakeServer({ [LIST]: () => ({ body: suggestions([], 'connected', null) }) })
    show()

    expect(
      await screen.findByText(/hat noch kein Datum/),
    ).toBeInTheDocument()
  })

  it('refuses a response of the wrong shape', async () => {
    fakeServer({
      [LIST]: () => ({
        body: suggestions([receiptSuggestion({ level: 'certain' })]),
      }),
    })
    show()

    expect(
      await screen.findByText(/Die Vorschläge konnten nicht geladen werden/),
    ).toBeInTheDocument()
  })
})
