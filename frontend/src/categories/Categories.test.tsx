import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { category, found, item, rule, detail } from '../test/data'
import { fakeServer } from '../test/server'
import TransactionsPage from '../transactions/TransactionsPage'
import CategoriesPage from './CategoriesPage'

const SEARCH = 'POST /api/transactions/search'
const RULES = 'GET /api/rules'
// The rule dialog with its preview takes several seconds in jsdom.
const SLOW = { timeout: 20_000 }

const previewBody = {
  matching_count: 2,
  manual_count: 1,
  changed_count: 1,
  items: [
    {
      transaction: item({ category: null }),
      new_category_id: 4,
    },
  ],
}

describe('categories', () => {
  it('lists categories with their subcategories and counts', async () => {
    fakeServer()
    render(<CategoriesPage />)

    const list = await screen.findByRole('list', {
      name: 'Kategorien und Unterkategorien',
    })
    expect(list).toHaveTextContent(/Wohnen.*Miete.*Mobilität.*Tanken/)
  })

  it('adds a category below a parent', async () => {
    const server = fakeServer({
      'POST /api/categories': () => ({
        status: 201,
        body: category(9, 'Garten', 1),
      }),
    })
    render(<CategoriesPage />)
    await screen.findByRole('list', { name: 'Kategorien und Unterkategorien' })

    fireEvent.change(screen.getByLabelText('Name'), {
      target: { value: 'Garten' },
    })
    fireEvent.change(screen.getByLabelText('Gehört zu'), {
      target: { value: '1' },
    })
    fireEvent.click(
      screen.getByRole('button', { name: 'Kategorie hinzufügen' }),
    )

    await waitFor(() =>
      expect(server.sent('POST /api/categories')).toEqual([
        { name: 'Garten', parent_id: 1, needs_proof: false },
      ]),
    )
  })

  it('marks a new category as needing proof', async () => {
    const server = fakeServer({
      'POST /api/categories': () => ({
        status: 201,
        body: { ...category(9, 'Spenden'), needs_proof: true },
      }),
    })
    render(<CategoriesPage />)
    await screen.findByRole('list', { name: 'Kategorien und Unterkategorien' })

    fireEvent.change(screen.getByLabelText('Name'), {
      target: { value: 'Spenden' },
    })
    fireEvent.click(screen.getByRole('checkbox', { name: 'Braucht Beleg' }))
    fireEvent.click(
      screen.getByRole('button', { name: 'Kategorie hinzufügen' }),
    )

    await waitFor(() =>
      expect(server.sent('POST /api/categories')).toEqual([
        { name: 'Spenden', parent_id: null, needs_proof: true },
      ]),
    )
  })

  it('shows and changes whether a category needs proof', async () => {
    const server = fakeServer({
      'GET /api/categories': () => ({
        body: [{ ...category(1, 'Versicherungen'), needs_proof: true }],
      }),
      'PATCH /api/categories/1': () => ({ body: category(1, 'Versicherungen') }),
    })
    render(<CategoriesPage />)
    const list = await screen.findByRole('list', {
      name: 'Kategorien und Unterkategorien',
    })
    expect(list).toHaveTextContent('braucht Beleg')

    fireEvent.click(
      screen.getByRole('button', { name: 'Kategorie Versicherungen bearbeiten' }),
    )
    const dialog = await screen.findByRole('dialog')
    const box = within(dialog).getByRole('checkbox', { name: 'Braucht Beleg' })
    expect(box).toBeChecked()
    fireEvent.click(box)
    fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }))

    await waitFor(() =>
      expect(server.sent('PATCH /api/categories/1')).toEqual([
        { name: 'Versicherungen', parent_id: null, needs_proof: false },
      ]),
    )
  })

  it('needs a replacement before it deletes a category', async () => {
    const server = fakeServer({
      'DELETE /api/categories/2?replacement_id=4': () => ({
        body: { moved_transactions: 3, moved_rules: 1 },
      }),
    })
    render(<CategoriesPage />)
    fireEvent.click(
      await screen.findByRole('button', { name: 'Kategorie Miete löschen' }),
    )

    const confirm = screen.getByRole('button', { name: 'Endgültig löschen' })
    expect(confirm).toBeDisabled()
    const replacement = screen.getByLabelText('Ersatzkategorie')
    expect(replacement).not.toHaveTextContent(/^Wohnen › Miete$/)
    fireEvent.change(replacement, { target: { value: '4' } })
    fireEvent.click(confirm)

    expect(
      await screen.findByText('Gelöscht. Verschobene Umsätze: 3, Regeln: 1.'),
    ).toBeInTheDocument()
    expect(server.calls.some((c) => c.method === 'DELETE')).toBe(true)
  })

  it('names a refused rename', async () => {
    fakeServer({
      'PATCH /api/categories/2': () => ({
        status: 409,
        body: { detail: 'category_name_taken' },
      }),
    })
    render(<CategoriesPage />)
    fireEvent.click(
      await screen.findByRole('button', { name: 'Kategorie Miete bearbeiten' }),
    )
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))

    expect(
      await screen.findByText(/schon eine Kategorie mit diesem Namen/),
    ).toBeInTheDocument()
  })

  it('rejects a category list of the wrong shape', async () => {
    fakeServer({ 'GET /api/categories': () => ({ body: [{ id: 'x' }] }) })
    render(<CategoriesPage />)

    expect(
      await screen.findByText('Kategorien konnten nicht geladen werden'),
    ).toBeInTheDocument()
  })
})

describe('rules', () => {
  const rules = [
    rule({ id: 5 }),
    rule({
      id: 6,
      category_id: 2,
      enabled: false,
      conditions: [
        { field: 'direction', direction: 'expense' },
        {
          field: 'amount',
          currency: 'EUR',
          min_amount: '10.00',
          max_amount: null,
        },
      ],
    }),
  ]

  it('describes rules in order, with their category and state', async () => {
    fakeServer({ [RULES]: () => ({ body: rules }) })
    render(<CategoriesPage />)

    const table = await screen.findByRole('table', {
      name: 'Regeln in der Reihenfolge ihrer Anwendung',
    })
    const rows = table.querySelectorAll('tbody tr')
    expect(rows[0]).toHaveTextContent('Gegenpartei enthält „Tankstelle“')
    expect(rows[0]).toHaveTextContent('Mobilität › Tanken')
    expect(rows[1]).toHaveTextContent('Ausgabe und Betrag in EUR: ab 10.00')
    expect(
      screen.getByRole('switch', { name: 'Regel 2 ist aktiv' }),
    ).not.toBeChecked()
  })

  it('collapses the rules, with their number in the heading', async () => {
    fakeServer({ [RULES]: () => ({ body: rules }) })
    render(<CategoriesPage />)

    const toggle = await screen.findByRole('button', { name: 'Regeln (2)' })
    // A native button, so Enter and Space work and it is reachable by Tab.
    expect(toggle.tagName).toBe('BUTTON')
    expect(
      screen.getByRole('heading', { name: 'Regeln (2)' }),
    ).toContainElement(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(
      document.getElementById(toggle.getAttribute('aria-controls') ?? ''),
    ).toContainElement(
      screen.getByRole('table', {
        name: 'Regeln in der Reihenfolge ihrer Anwendung',
      }),
    )

    fireEvent.click(toggle)

    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    await waitFor(() =>
      expect(
        screen.queryByRole('table', {
          name: 'Regeln in der Reihenfolge ihrer Anwendung',
        }),
      ).not.toBeInTheDocument(),
    )
    // The categories below stay as they are.
    expect(
      screen.getByRole('list', { name: 'Kategorien und Unterkategorien' }),
    ).toBeVisible()

    fireEvent.click(toggle)
    expect(
      await screen.findByRole('button', { name: 'Regel hinzufügen' }),
    ).toBeVisible()
  })

  it('remembers collapsed rules in this browser, without rule data', async () => {
    fakeServer({ [RULES]: () => ({ body: rules }) })
    const first = render(<CategoriesPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Regeln (2)' }))
    first.unmount()

    render(<CategoriesPage />)

    expect(
      await screen.findByRole('button', { name: 'Regeln (2)' }),
    ).toHaveAttribute('aria-expanded', 'false')
    const stored = Object.keys(localStorage)
      .map((key) => `${key}=${localStorage.getItem(key) ?? ''}`)
      .join(' ')
    expect(stored).not.toMatch(/Tankstelle|Mobilität|Tanken|10\.00/)
  })

  it('sends the new order and disables moving beyond the ends', async () => {
    const server = fakeServer({
      [RULES]: () => ({ body: rules }),
      'PUT /api/rules/order': () => ({ body: [rules[1], rules[0]] }),
    })
    render(<CategoriesPage />)
    expect(
      await screen.findByRole('button', { name: 'Regel 1 nach oben' }),
    ).toBeDisabled()
    expect(
      screen.getByRole('button', { name: 'Regel 2 nach unten' }),
    ).toBeDisabled()

    fireEvent.click(screen.getByRole('button', { name: 'Regel 2 nach oben' }))

    await waitFor(() =>
      expect(server.sent('PUT /api/rules/order')).toEqual([
        { rule_ids: [6, 5] },
      ]),
    )
  })

  it('switches a rule off', async () => {
    const server = fakeServer({
      [RULES]: () => ({ body: rules }),
      'PATCH /api/rules/5': () => ({ body: { ...rules[0], enabled: false } }),
    })
    render(<CategoriesPage />)

    fireEvent.click(
      await screen.findByRole('switch', { name: 'Regel 1 ist aktiv' }),
    )

    await waitFor(() =>
      expect(server.sent('PATCH /api/rules/5')).toEqual([{ enabled: false }]),
    )
  })

  it('asks before deleting a rule', async () => {
    const server = fakeServer({
      [RULES]: () => ({ body: rules }),
      'DELETE /api/rules/5': () => ({ status: 204 }),
    })
    render(<CategoriesPage />)
    fireEvent.click(
      await screen.findByRole('button', { name: 'Regel 1 löschen' }),
    )
    expect(server.calls.some((c) => c.method === 'DELETE')).toBe(false)

    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }))

    await waitFor(() =>
      expect(server.calls.some((c) => c.method === 'DELETE')).toBe(true),
    )
  })

  it('previews a new rule before it is saved', async () => {
    const server = fakeServer({
      'POST /api/rules/preview': () => ({ body: previewBody }),
      'POST /api/rules': () => ({ status: 201, body: rule() }),
    })
    render(<CategoriesPage />)
    fireEvent.click(
      await screen.findByRole('button', { name: 'Regel hinzufügen' }),
    )

    expect(
      await screen.findByText(/Fülle alle Bedingungen aus/),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Regel speichern' }),
    ).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Kategorie'), {
      target: { value: '4' },
    })
    fireEvent.change(screen.getByLabelText('Bedingung 1: Text'), {
      target: { value: ' Tankstelle ' },
    })

    expect(
      await screen.findByText(
        /Passende Umsätze: 2, davon von dir zugeordnet.*: 1/,
      ),
    ).toBeInTheDocument()
    const table = screen.getByRole('table', {
      name: 'Umsätze, deren Kategorie sich ändert',
    })
    expect(table).toHaveTextContent('Buchladen Eselsohr')
    expect(table).toHaveTextContent('Ohne Kategorie')
    expect(table).toHaveTextContent('Mobilität › Tanken')
    expect(server.sent('POST /api/rules')).toEqual([])

    fireEvent.click(screen.getByRole('button', { name: 'Regel speichern' }))

    await waitFor(() =>
      expect(server.sent('POST /api/rules')).toEqual([
        {
          category_id: 4,
          enabled: true,
          conditions: [
            {
              field: 'counterparty',
              operator: 'contains',
              value: 'Tankstelle',
            },
          ],
        },
      ]),
    )
  })

  it('does not preview incomplete or invalid conditions', async () => {
    const server = fakeServer({
      'POST /api/rules/preview': () => ({ body: previewBody }),
    })
    render(<CategoriesPage />)
    fireEvent.click(
      await screen.findByRole('button', { name: 'Regel hinzufügen' }),
    )
    fireEvent.change(await screen.findByLabelText('Kategorie'), {
      target: { value: '4' },
    })
    fireEvent.change(screen.getByLabelText('Bedingung 1: Feld'), {
      target: { value: 'amount' },
    })
    fireEvent.change(screen.getByLabelText('Bedingung 1: Betrag ab'), {
      target: { value: 'abc' },
    })

    expect(screen.getByText(/Fülle alle Bedingungen aus/)).toBeInTheDocument()
    expect(server.sent('POST /api/rules/preview')).toEqual([])
  })
})

describe('categories in the transaction list', () => {
  it('shows the category or says there is none', async () => {
    fakeServer({
      [SEARCH]: () => ({
        body: found({
          items: [
            item({
              id: 1,
              counterparty_name: 'Tankstelle Nord',
              category: { category_id: 4, source: 'rule', rule_id: 5 },
            }),
            item({ id: 2, counterparty_name: 'Buchladen Eselsohr' }),
            item({
              id: 3,
              counterparty_name: 'Mietverwaltung',
              category: { category_id: 2, source: 'manual', rule_id: null },
            }),
          ],
        }),
      }),
    })
    render(<TransactionsPage />)

    expect(
      await screen.findByRole('combobox', {
        name: 'Kategorie für Tankstelle Nord',
      }),
    ).toHaveDisplayValue('Automatisch: Mobilität › Tanken')
    expect(
      screen.getByRole('combobox', {
        name: 'Kategorie für Buchladen Eselsohr',
      }),
    ).toHaveDisplayValue('Automatisch (ohne Kategorie)')
    expect(
      screen.getByRole('combobox', { name: 'Kategorie für Mietverwaltung' }),
    ).toHaveDisplayValue('Wohnen › Miete')
  })

  it('offers only subcategories of a parent in the row, all in the filter', async () => {
    fakeServer()
    render(<TransactionsPage />)

    const row = await screen.findByRole('combobox', {
      name: 'Kategorie für Buchladen Eselsohr',
    })
    const offered = within(row)
      .getAllByRole('option')
      .map((option) => option.textContent)
    expect(offered).toContain('Wohnen › Miete')
    expect(offered).not.toContain('Wohnen')
    const filter = within(screen.getByLabelText('Kategorie'))
      .getAllByRole('option')
      .map((option) => option.textContent)
    expect(filter).toContain('Wohnen')
  })

  it('categorizes a row directly and loads the list again', async () => {
    const server = fakeServer({
      'PUT /api/transactions/11/category': () => ({
        body: detail({
          category: { category_id: 2, source: 'manual', rule_id: null },
        }),
      }),
    })
    render(<TransactionsPage />)
    const choice = await screen.findByRole('combobox', {
      name: 'Kategorie für Buchladen Eselsohr',
    })

    fireEvent.change(choice, { target: { value: '2' } })
    await waitFor(() => expect(server.sent(SEARCH)).toHaveLength(2))
    fireEvent.change(choice, { target: { value: '' } })

    await waitFor(() =>
      expect(server.sent('PUT /api/transactions/11/category')).toEqual([
        { category_id: 2 },
        { category_id: null },
      ]),
    )
  })

  it('offers a rule after a decision by hand and saves it', SLOW, async () => {
    const server = fakeServer({
      'PUT /api/transactions/11/category': () => ({
        body: detail({
          category: { category_id: 4, source: 'manual', rule_id: null },
        }),
      }),
      'POST /api/rules/preview': () => ({ body: previewBody }),
      'POST /api/rules': () => ({ status: 201, body: rule() }),
    })
    render(<TransactionsPage />)

    fireEvent.change(
      await screen.findByRole('combobox', {
        name: 'Kategorie für Buchladen Eselsohr',
      }),
      { target: { value: '4' } },
    )
    expect(
      await screen.findByText(
        /alle Umsätze von „Buchladen Eselsohr“ künftig automatisch Mobilität › Tanken/,
      ),
    ).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Regel erstellen' }))

    expect(await screen.findByLabelText('Bedingung 1: Text')).toHaveValue(
      'Buchladen Eselsohr',
    )
    await screen.findByText(/Passende Umsätze/)
    fireEvent.click(screen.getByRole('button', { name: 'Regel speichern' }))

    await waitFor(() =>
      expect(server.sent('POST /api/rules')).toEqual([
        {
          category_id: 4,
          enabled: true,
          conditions: [
            {
              field: 'counterparty',
              operator: 'equals',
              value: 'Buchladen Eselsohr',
            },
          ],
        },
      ]),
    )
    await waitFor(() =>
      expect(screen.queryByText(/künftig automatisch/)).not.toBeInTheDocument(),
    )
  })

  it('offers no rule when the row goes back to automatic', async () => {
    const server = fakeServer({
      'PUT /api/transactions/11/category': () => ({ body: detail() }),
    })
    render(<TransactionsPage />)

    fireEvent.change(
      await screen.findByRole('combobox', {
        name: 'Kategorie für Buchladen Eselsohr',
      }),
      { target: { value: '' } },
    )

    await waitFor(() =>
      expect(server.sent('PUT /api/transactions/11/category')).toHaveLength(1),
    )
    await waitFor(() => expect(server.sent(SEARCH)).toHaveLength(2))
    expect(screen.queryByText(/künftig automatisch/)).not.toBeInTheDocument()
  })

  it('says when a row could not be categorized', async () => {
    fakeServer({
      'PUT /api/transactions/11/category': () => ({
        status: 404,
        body: { detail: 'category_not_found' },
      }),
    })
    render(<TransactionsPage />)

    fireEvent.change(
      await screen.findByRole('combobox', {
        name: 'Kategorie für Buchladen Eselsohr',
      }),
      { target: { value: '2' } },
    )

    expect(
      await screen.findByText('Kategorie konnte nicht gespeichert werden'),
    ).toBeInTheDocument()
  })

  it('filters by category and by none', async () => {
    const server = fakeServer()
    render(<TransactionsPage />)
    const filter = await screen.findByLabelText('Kategorie')

    fireEvent.change(filter, { target: { value: '3' } })
    fireEvent.click(screen.getByRole('button', { name: 'Anwenden' }))
    await waitFor(() =>
      expect(server.sent(SEARCH).at(-1)).toMatchObject({ category_id: 3 }),
    )
    fireEvent.change(filter, { target: { value: 'none' } })
    fireEvent.click(screen.getByRole('button', { name: 'Anwenden' }))

    await waitFor(() =>
      expect(server.sent(SEARCH).at(-1)).toMatchObject({ uncategorized: true }),
    )
  })

  it('shows the inbox of uncategorized transactions', async () => {
    const server = fakeServer({
      [SEARCH]: () => ({
        body: found({ items: [], matching_count: 0, totals: [] }),
      }),
    })
    render(<TransactionsPage inbox />)

    expect(
      await screen.findByText('Alles ist kategorisiert.'),
    ).toBeInTheDocument()
    expect(server.sent(SEARCH)[0]).toMatchObject({ uncategorized: true })
    expect(
      screen.getByRole('heading', { name: 'Posteingang' }),
    ).toBeInTheDocument()
  })

  it('assigns the selected transactions in bulk', async () => {
    const server = fakeServer({
      [SEARCH]: () => ({
        body: found({
          items: [
            item({ id: 1 }),
            item({ id: 2, counterparty_name: 'Zweiter' }),
          ],
          matching_count: 2,
        }),
      }),
      'PUT /api/transactions/category': () => ({ body: { changed: 2 } }),
    })
    render(<TransactionsPage />)

    fireEvent.click(
      await screen.findByRole('checkbox', {
        name: 'Alle Umsätze dieser Seite auswählen',
      }),
    )
    expect(
      screen.getByText('2 ausgewählt', { selector: 'p' }),
    ).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Kategorie für die Auswahl'), {
      target: { value: '2' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Zuordnen' }))

    expect(await screen.findByText('Zugeordnet: 2')).toBeInTheDocument()
    expect(server.sent('PUT /api/transactions/category')).toEqual([
      { transaction_ids: [1, 2], category_id: 2 },
    ])
  })

  it('hands selected transactions back to the rules', async () => {
    const server = fakeServer({
      'PUT /api/transactions/category': () => ({ body: { changed: 1 } }),
    })
    render(<TransactionsPage />)
    fireEvent.click(
      await screen.findByRole('checkbox', {
        name: 'Umsatz Buchladen Eselsohr auswählen',
      }),
    )

    fireEvent.click(screen.getByRole('button', { name: 'Wieder automatisch' }))

    await waitFor(() =>
      expect(server.sent('PUT /api/transactions/category')).toEqual([
        { transaction_ids: [11], category_id: null },
      ]),
    )
  })
})

describe('category in the details', () => {
  async function open() {
    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Details zu Buchladen Eselsohr',
      }),
    )
    await screen.findByRole('dialog', { name: 'Umsatz' })
  }

  it('explains an automatic category by its rule', async () => {
    fakeServer({
      [RULES]: () => ({ body: [rule()] }),
      'GET /api/transactions/11': () => ({
        body: detail({
          category: { category_id: 4, source: 'rule', rule_id: 5 },
        }),
      }),
    })
    render(<TransactionsPage />)
    await open()

    expect(
      await screen.findByText(
        'Automatisch durch Regel: Gegenpartei enthält „Tankstelle“',
      ),
    ).toBeInTheDocument()
  })

  it('explains a category from a contract by its name', async () => {
    fakeServer({
      'GET /api/transactions/11': () => ({
        body: detail({
          category: { category_id: 4, source: 'contract', rule_id: null },
          contract: { id: 3, name: 'Erfundene Hausratversicherung' },
        }),
      }),
    })
    render(<TransactionsPage />)
    await open()

    expect(
      await screen.findByText(
        'Automatisch durch den Vertrag: Erfundene Hausratversicherung',
      ),
    ).toBeInTheDocument()
  })

  it('says why there is no category', async () => {
    fakeServer({ 'GET /api/transactions/11': () => ({ body: detail() }) })
    render(<TransactionsPage />)
    await open()

    expect(
      await screen.findByText(/Keine aktive Regel passt/),
    ).toBeInTheDocument()
  })

  it('decides by hand and then shows that', async () => {
    const server = fakeServer({
      'GET /api/transactions/11': () => ({ body: detail() }),
      'PUT /api/transactions/11/category': () => ({
        body: detail({
          category: { category_id: 2, source: 'manual', rule_id: null },
        }),
      }),
    })
    render(<TransactionsPage />)
    await open()

    fireEvent.change(await screen.findByLabelText('Kategorie festlegen'), {
      target: { value: '2' },
    })

    expect(await screen.findByText('Von dir zugeordnet.')).toBeInTheDocument()
    expect(server.sent('PUT /api/transactions/11/category')).toEqual([
      { category_id: 2 },
    ])
  })

  it('starts a rule from the transaction', async () => {
    fakeServer({
      'GET /api/transactions/11': () => ({ body: detail() }),
      'POST /api/rules/preview': () => ({ body: previewBody }),
    })
    render(<TransactionsPage />)
    await open()

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Regel aus diesem Umsatz erstellen',
      }),
    )

    expect(await screen.findByLabelText('Bedingung 1: Text')).toHaveValue(
      'Buchladen Eselsohr',
    )
    expect(screen.getByLabelText('Bedingung 1: Vergleich')).toHaveValue(
      'equals',
    )
  })

  it('adds the merchant of a purchase through a payment service', async () => {
    fakeServer({
      'GET /api/transactions/11': () => ({
        body: detail({
          counterparty_name: 'Invented Pay',
          purpose: 'PP.1234.PP . Ihr Einkauf bei Beispiel Streaming',
          purpose_lines: ['PP.1234.PP . Ihr Einkauf bei Beispiel Streaming'],
          merchant: 'Beispiel Streaming',
        }),
      }),
      'POST /api/rules/preview': () => ({ body: previewBody }),
    })
    render(<TransactionsPage />)
    await open()

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Regel aus diesem Umsatz erstellen',
      }),
    )

    expect(await screen.findByLabelText('Bedingung 1: Text')).toHaveValue(
      'Invented Pay',
    )
    expect(screen.getByLabelText('Bedingung 2: Text')).toHaveValue(
      'Beispiel Streaming',
    )
    expect(screen.getByLabelText('Bedingung 2: Vergleich')).toHaveValue(
      'contains',
    )
  })
})
