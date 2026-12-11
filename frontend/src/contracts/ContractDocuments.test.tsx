import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  contract,
  contractList,
  contractSuggestion,
  contractSuggestions,
  documentFields,
  documentLink,
  documentLinks,
  recurringOverview,
} from '../test/data'
import { fakeServer } from '../test/server'
import ContractsPage from './ContractsPage'

const SUGGESTIONS = 'GET /api/contracts/7/document-suggestions'
const FIELDS = 'GET /api/contracts/7/documents/11/fields'
const LINK = 'POST /api/document-links'
const SAVE = 'PUT /api/contracts/7'

const POLICY = documentFields({
  contract_number: {
    status: 'found',
    value: 'HV-2026-00417',
    passages: ['Versicherungsnummer: HV-2026-00417'],
  },
  notice_period: {
    status: 'found',
    value: { count: 3, unit: 'months' },
    passages: ['Kündigungsfrist: 3 Monate'],
  },
  price: {
    status: 'found',
    value: { amount_minor: 749, currency: 'EUR', currency_exponent: 2 },
    passages: ['Monatsbeitrag: 7,49 EUR'],
  },
  payment_interval: {
    status: 'found',
    value: 'monthly',
    passages: ['Monatsbeitrag: 7,49 EUR'],
  },
  start_date: {
    status: 'ambiguous',
    value: null,
    passages: ['Vertragsbeginn: 01.04.2026', 'Vertragsbeginn: 15.04.2026'],
  },
})

function routes(more = {}) {
  return {
    'GET /api/contracts': () => ({ body: contractList([contract()]) }),
    'POST /api/recurring/detect': () => ({ body: recurringOverview() }),
    'GET /api/document-links?contract_id=7': () => ({
      body: documentLinks([]),
    }),
    [SUGGESTIONS]: () => ({
      body: contractSuggestions([contractSuggestion()]),
    }),
    [FIELDS]: () => ({ body: POLICY }),
    [LINK]: () => ({
      status: 201,
      body: documentLink({ id: 3, document_id: 11, kind: 'contract' }),
    }),
    [SAVE]: () => ({ body: contract() }),
    ...more,
  }
}

async function openDocuments() {
  render(<ContractsPage />)
  fireEvent.click(
    await screen.findByRole('button', { name: 'Dokumente von Hausrat Beispiel' }),
  )
}

async function linkSuggestion() {
  await openDocuments()
  fireEvent.click(
    await screen.findByRole('button', {
      name: 'Erfundener Versicherungsschein als Vertragsdokument verknüpfen',
    }),
  )
  return screen.findByRole('dialog')
}

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('contract documents', () => {
  it('suggests documents with their criteria and passage as plain text', async () => {
    fakeServer(
      routes({
        [SUGGESTIONS]: () => ({
          body: contractSuggestions([
            contractSuggestion({ passage: '<b>Muster</b> Versicherung' }),
            contractSuggestion({
              document_id: 12,
              title: 'Erfundenes Schreiben',
              document_date: null,
              correspondent: null,
              criteria: ['name_in_text', 'contract_document'],
              passage: null,
              linked_elsewhere: 2,
            }),
          ]),
        }),
      }),
    )
    await openDocuments()

    const section = await screen.findByRole('region', {
      name: 'Mögliche Vertragsdokumente',
    })
    const policy = await within(section).findByRole('listitem', {
      name: 'Erfundener Versicherungsschein',
    })
    expect(policy).toHaveTextContent('Passt: Korrespondent, Name im Titel')
    expect(policy).toHaveTextContent('10.02.2026, Muster Versicherung, Nr. 11')
    expect(
      within(policy).getByLabelText('Textstelle im Dokument'),
    ).toHaveTextContent('<b>Muster</b> Versicherung')
    expect(policy.querySelector('b')).toBeNull()
    const letter = within(section).getByRole('listitem', {
      name: 'Erfundenes Schreiben',
    })
    expect(letter).toHaveTextContent(
      'Passt: Name im Dokument, Tag oder Dokumenttyp für Verträge',
    )
    expect(letter).toHaveTextContent('Nr. 12')
    expect(letter).toHaveTextContent(/2/)
  })

  it('links a suggestion as contract document and offers its values', async () => {
    const server = fakeServer(routes())

    const dialog = await linkSuggestion()

    expect(server.sent(LINK)).toEqual([
      { contract_id: 7, document_id: 11, kind: 'contract' },
    ])
    expect(
      await screen.findByRole('dialog', {
        name: 'Werte aus Erfundener Versicherungsschein',
      }),
    ).toBe(dialog)
    // Empty fields are chosen; the entered contract number is not.
    expect(
      await within(dialog).findByRole('checkbox', { name: /^Preis: 7,49/ }),
    ).toBeChecked()
    expect(
      within(dialog).getByRole('checkbox', { name: 'Zahlweise: monatlich' }),
    ).toBeChecked()
    expect(
      within(dialog).getByRole('checkbox', {
        name: 'Vertragsnummer: HV-2026-00417',
      }),
    ).not.toBeChecked()
    expect(dialog).toHaveTextContent(
      'Ersetzt den eingetragenen Wert VN-0000-1.',
    )
    expect(dialog).toHaveTextContent('Versicherungsnummer: HV-2026-00417')
    expect(dialog).toHaveTextContent('Schon so eingetragen: Kündigungsfrist.')
    const unclear = within(dialog).getByRole('list', {
      name: 'Nicht eindeutig gefundene Werte',
    })
    expect(unclear).toHaveTextContent(
      'Vertragsbeginn: mehrdeutig, das Dokument nennt verschiedene Werte',
    )
    expect(unclear).toHaveTextContent('Vertragsbeginn: 01.04.2026')
    expect(unclear).toHaveTextContent('Vertragsbeginn: 15.04.2026')
    expect(unclear).toHaveTextContent('Eigenes Vertragsende: nicht gefunden')
    expect(server.sent(SAVE)).toEqual([])
  })

  it('saves only the chosen values and keeps entered ones', async () => {
    const server = fakeServer(routes())
    const dialog = await linkSuggestion()
    await within(dialog).findByRole('checkbox', { name: /^Preis/ })

    fireEvent.click(
      within(dialog).getByRole('button', { name: 'Ausgewählte übernehmen' }),
    )

    await vi.waitFor(() => expect(server.sent(SAVE)).toHaveLength(1))
    const [sent] = server.sent(SAVE)
    expect(sent).toMatchObject({
      contract_number: 'VN-0000-1',
      price: { amount: '7.49', currency: 'EUR' },
      payment_interval: 'monthly',
      start_date: '2025-01-01',
      notice_period: { count: 3, unit: 'months' },
    })
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('overwrites an entered value only when it is chosen', async () => {
    const server = fakeServer(routes())
    const dialog = await linkSuggestion()

    fireEvent.click(
      await within(dialog).findByRole('checkbox', {
        name: 'Vertragsnummer: HV-2026-00417',
      }),
    )
    fireEvent.click(
      within(dialog).getByRole('button', { name: 'Ausgewählte übernehmen' }),
    )

    await vi.waitFor(() => expect(server.sent(SAVE)).toHaveLength(1))
    expect(server.sent(SAVE)[0]).toMatchObject({
      contract_number: 'HV-2026-00417',
    })
  })

  it('saves nothing when cancelled', async () => {
    const server = fakeServer(routes())
    const dialog = await linkSuggestion()
    await within(dialog).findByRole('checkbox', { name: /^Preis/ })

    fireEvent.click(within(dialog).getByRole('button', { name: 'Abbrechen' }))

    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(server.sent(SAVE)).toEqual([])
  })

  it('offers the values of a document that is already linked', async () => {
    fakeServer(
      routes({
        'GET /api/document-links?contract_id=7': () => ({
          body: documentLinks([
            documentLink({
              document_id: 11,
              kind: 'contract',
              title: 'Erfundener Versicherungsschein',
            }),
          ]),
        }),
      }),
    )
    await openDocuments()

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Werte aus Erfundener Versicherungsschein übernehmen',
      }),
    )

    const dialog = await screen.findByRole('dialog')
    expect(
      await within(dialog).findByRole('checkbox', { name: /^Preis/ }),
    ).toBeInTheDocument()
  })

  it('says when a document states nothing new', async () => {
    fakeServer(routes({ [FIELDS]: () => ({ body: documentFields() }) }))
    const dialog = await linkSuggestion()

    expect(
      await within(dialog).findByText(
        'Das Dokument nennt keinen Wert, der nicht schon im Vertrag steht.',
      ),
    ).toBeInTheDocument()
    expect(
      within(dialog).getByRole('button', { name: 'Ausgewählte übernehmen' }),
    ).toBeDisabled()
  })

  it('refuses field values of the wrong shape', async () => {
    fakeServer(
      routes({
        [FIELDS]: () => ({
          body: documentFields({
            price: { status: 'found', value: 7.49, passages: [] },
          }),
        }),
      }),
    )
    const dialog = await linkSuggestion()

    expect(
      await within(dialog).findByText(/Das Dokument konnte nicht gelesen werden/),
    ).toBeInTheDocument()
    expect(dialog).toHaveAccessibleName('Werte aus Dokument 11')
  })

  it('works without Paperless and explains why there are no suggestions', async () => {
    fakeServer(
      routes({
        'GET /api/document-links?contract_id=7': () => ({
          body: documentLinks(
            [documentLink({ document_id: 11, kind: 'contract' })],
            'paperless_disabled',
          ),
        }),
        [SUGGESTIONS]: () => ({
          body: contractSuggestions([], 'paperless_disabled'),
        }),
      }),
    )
    await openDocuments()

    expect(
      await screen.findByText(/Der Vertrag lässt sich trotzdem vollständig/),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: /^Werte aus/ }),
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Hausrat Beispiel bearbeiten' }),
    ).toBeEnabled()
  })
})
