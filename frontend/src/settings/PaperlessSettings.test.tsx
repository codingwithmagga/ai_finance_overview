import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { fakeServer, type Reply } from '../test/server'
import SettingsPage from './SettingsPage'

const GET = 'GET /api/paperless'
const PUT = 'PUT /api/paperless'
const TEST = 'POST /api/paperless/test'
const DELETE_TOKEN = 'DELETE /api/paperless/token'
const TOKEN = 'invented0123456789abcdef'

function settings(changes: Record<string, unknown> = {}) {
  return {
    enabled: false,
    base_url: null,
    remote: false,
    token_stored: false,
    ...changes,
  }
}

const SAVED = settings({
  enabled: true,
  base_url: 'http://localhost:8010',
  token_stored: true,
})

function refused(code: string, status = 409): Reply {
  return { status, body: { detail: code } }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

async function showPage(routes: Parameters<typeof fakeServer>[0] = {}) {
  const server = fakeServer({ [GET]: () => ({ body: settings() }), ...routes })
  render(<SettingsPage />)
  await screen.findByRole('form', { name: 'Paperless-Verbindung' })
  return server
}

function type(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

function click(name: string) {
  fireEvent.click(screen.getByRole('button', { name }))
}

describe('Paperless settings', () => {
  it('is off by default and says that the app works without it', async () => {
    await showPage()

    expect(
      screen.getByText(/Alles andere funktioniert ohne sie/),
    ).toBeInTheDocument()
    expect(screen.getByRole('switch', { name: 'Verbindung einschalten' }))
      .not.toBeChecked()
    expect(screen.getByRole('button', { name: 'Verbindung testen' }))
      .toBeDisabled()
  })

  it('saves the address and the token, and never shows the token', async () => {
    const server = await showPage({ [PUT]: () => ({ body: SAVED }) })

    fireEvent.click(screen.getByRole('switch', { name: 'Verbindung einschalten' }))
    type('Adresse', ' http://localhost:8010 ')
    type('API-Token', TOKEN)
    click('Speichern')

    expect(
      await screen.findByText('Die Einstellungen wurden gespeichert.'),
    ).toBeInTheDocument()
    expect(server.sent(PUT)).toEqual([
      {
        enabled: true,
        base_url: 'http://localhost:8010',
        confirm_remote: false,
        token: TOKEN,
      },
    ])
    expect(screen.getByLabelText('API-Token')).toHaveValue('')
    expect(screen.getByText(/Ein Token ist im Schlüsselbund gespeichert/))
      .toBeInTheDocument()
  })

  it('keeps the stored token when the field stays empty', async () => {
    const server = await showPage({
      [GET]: () => ({ body: SAVED }),
      [PUT]: () => ({ body: { ...SAVED, enabled: false } }),
    })

    fireEvent.click(screen.getByRole('switch', { name: 'Verbindung einschalten' }))
    click('Speichern')

    await screen.findByText('Die Einstellungen wurden gespeichert.')
    expect(server.sent(PUT)[0]).not.toHaveProperty('token')
  })

  it('warns that a new address forgets the stored token', async () => {
    await showPage({ [GET]: () => ({ body: SAVED }) })

    type('Adresse', 'http://localhost:8011')

    expect(screen.getByText(/gespeicherte Token entfernt/)).toBeInTheDocument()
  })

  it('asks for a confirmation before using another computer', async () => {
    let answers = 0
    const server = await showPage({
      [PUT]: () =>
        answers++ === 0
          ? refused('remote_not_confirmed')
          : {
              body: settings({
                enabled: true,
                base_url: 'https://paperless.invalid',
                remote: true,
              }),
            },
    })

    fireEvent.click(screen.getByRole('switch', { name: 'Verbindung einschalten' }))
    type('Adresse', 'https://paperless.invalid')
    click('Speichern')

    const confirmation = await screen.findByRole('checkbox', {
      name: /anderen Rechner/,
    })
    expect(screen.getByText(/nicht auf diesem Rechner/)).toBeInTheDocument()
    fireEvent.click(confirmation)
    click('Speichern')

    await screen.findByText('Die Einstellungen wurden gespeichert.')
    expect(server.sent(PUT).map((body) => body.confirm_remote)).toEqual([
      false,
      true,
    ])
  })

  it('asks again when a confirmed remote address changes', async () => {
    const server = await showPage({
      [GET]: () => ({
        body: settings({
          enabled: true,
          base_url: 'https://paperless.invalid',
          remote: true,
        }),
      }),
      [PUT]: () => refused('remote_not_confirmed'),
    })
    const confirmation = screen.getByRole('checkbox', { name: /anderen Rechner/ })
    expect(confirmation).toBeChecked()

    type('Adresse', 'https://other.invalid')
    expect(confirmation).not.toBeChecked()
    click('Speichern')

    await screen.findByText(/nicht auf diesem Rechner/)
    expect(server.sent(PUT)[0]).toMatchObject({ confirm_remote: false })
  })

  it('explains why plain HTTP to another computer is refused', async () => {
    await showPage({ [PUT]: () => refused('insecure_paperless_url', 422) })

    type('Adresse', 'http://192.0.2.10')
    click('Speichern')

    expect(await screen.findByText(/braucht HTTPS/)).toBeInTheDocument()
  })

  it('shows the version and the number of documents', async () => {
    await showPage({
      [GET]: () => ({ body: SAVED }),
      [TEST]: () => ({ body: { version: '2.99.0', document_count: 42 } }),
    })

    click('Verbindung testen')

    expect(
      await screen.findByText(/Paperless-ngx 2\.99\.0\. Sichtbare Dokumente: 42/),
    ).toBeInTheDocument()
  })

  it('tests only saved settings', async () => {
    await showPage({ [GET]: () => ({ body: SAVED }) })

    type('Adresse', 'http://localhost:8011')

    expect(screen.getByRole('button', { name: 'Verbindung testen' }))
      .toBeDisabled()
    expect(screen.getByText(/Speichere die Änderungen/)).toBeInTheDocument()
  })

  it.each([
    ['paperless_unreachable', /nicht erreichbar/],
    ['paperless_timeout', /nicht rechtzeitig/],
    ['paperless_token_rejected', /lehnt das Token ab/],
    ['paperless_unsupported_version', /Version wird nicht unterstützt/],
    ['paperless_response_too_large', /zu groß/],
    ['paperless_invalid_response', /unerwartete Antwort/],
  ])('reports %s as a notice', async (code, message) => {
    await showPage({
      [GET]: () => ({ body: SAVED }),
      [TEST]: () => refused(code, 502),
    })

    click('Verbindung testen')

    expect(await screen.findByText(message)).toBeInTheDocument()
    expect(
      screen.getByText('Die Verbindung zu Paperless klappt nicht'),
    ).toBeInTheDocument()
  })

  it('refuses a test answer of the wrong shape', async () => {
    await showPage({
      [GET]: () => ({ body: SAVED }),
      [TEST]: () => ({ body: { version: '2.99.0', document_count: -1 } }),
    })

    click('Verbindung testen')

    expect(
      await screen.findByText(/Der Server hat eine unerwartete Antwort/),
    ).toBeInTheDocument()
  })

  it('removes the stored token', async () => {
    const server = await showPage({
      [GET]: () => ({ body: SAVED }),
      [DELETE_TOKEN]: () => ({ status: 204 }),
    })

    click('Token entfernen')

    expect(
      await screen.findByText(/aus dem Schlüsselbund entfernt/),
    ).toBeInTheDocument()
    expect(server.calls.some((c) => c.path === '/api/paperless/token')).toBe(
      true,
    )
    await waitFor(() =>
      expect(
        screen.queryByRole('button', { name: 'Token entfernen' }),
      ).not.toBeInTheDocument(),
    )
  })

  it('refuses settings of the wrong shape', async () => {
    fakeServer({ [GET]: () => ({ body: { enabled: 'yes' } }) })
    render(<SettingsPage />)

    expect(
      await screen.findByText('Die Einstellungen konnten nicht geladen werden'),
    ).toBeInTheDocument()
  })
})

describe('receipt suggestion settings', () => {
  const SUGGESTIONS = 'GET /api/paperless/suggestion-settings'
  const SAVE = 'PUT /api/paperless/suggestion-settings'
  const CHOICES = 'GET /api/paperless/choices'
  const STORED = {
    excluded_tags: [4],
    excluded_document_types: [],
    window_days: 14,
    yearly_window_days: 45,
  }

  async function showSuggestions(routes: Parameters<typeof fakeServer>[0]) {
    const server = await showPage(routes)
    await screen.findByRole('form', { name: 'Belegvorschläge' })
    return server
  }

  it('excludes tags and document types chosen from Paperless', async () => {
    const server = await showSuggestions({
      [SUGGESTIONS]: () => ({ body: STORED }),
      [CHOICES]: () => ({
        body: {
          tags: [
            { id: 1, name: 'Bank' },
            { id: 4, name: 'Kontoauszug' },
          ],
          document_types: [{ id: 2, name: 'Auszug' }],
        },
      }),
      [SAVE]: (call) => ({ body: call.body }),
    })

    const form = screen.getByRole('form', { name: 'Belegvorschläge' })
    const statements = await within(form).findByRole('checkbox', {
      name: 'Kontoauszug',
    })
    expect(statements).toBeChecked()
    expect(within(form).getByRole('checkbox', { name: 'Bank' })).not.toBeChecked()
    fireEvent.click(within(form).getByRole('checkbox', { name: 'Auszug' }))
    type('Tage bei jährlichen Zahlungen', '60')
    click('Vorschläge speichern')

    expect(
      await screen.findByText(
        'Die Einstellungen für Belegvorschläge wurden gespeichert.',
      ),
    ).toBeInTheDocument()
    expect(server.sent(SAVE)).toEqual([
      {
        excluded_tags: [4],
        excluded_document_types: [2],
        window_days: 14,
        yearly_window_days: 60,
      },
    ])
  })

  it('keeps stored exclusions by number while Paperless is off', async () => {
    await showSuggestions({
      [SUGGESTIONS]: () => ({ body: STORED }),
      [CHOICES]: () => refused('paperless_disabled'),
    })

    const form = screen.getByRole('form', { name: 'Belegvorschläge' })
    expect(
      await within(form).findByText(/nur mit Verbindung zu Paperless auswählen/),
    ).toBeInTheDocument()
    expect(
      within(form).getByRole('checkbox', {
        name: 'Nr. 4 (in Paperless nicht gefunden)',
      }),
    ).toBeChecked()
  })

  it('refuses windows outside 1 to 366 days before sending', async () => {
    const server = await showSuggestions({
      [SUGGESTIONS]: () => ({ body: STORED }),
    })

    for (const value of ['0', '367', 'zehn', '']) {
      type('Tage um das Datum', value)
      expect(
        screen.getByRole('button', { name: 'Vorschläge speichern' }),
      ).toBeDisabled()
    }
    expect(server.sent(SAVE)).toEqual([])
  })

  it('reports a failed save', async () => {
    await showSuggestions({
      [SUGGESTIONS]: () => ({ body: STORED }),
      [SAVE]: () => ({ status: 500, body: {} }),
    })

    click('Vorschläge speichern')

    expect(
      await screen.findByText(
        /Die Einstellungen für Belegvorschläge konnten nicht gespeichert werden/,
      ),
    ).toBeInTheDocument()
  })
})

describe('contract document settings', () => {
  const READ = 'GET /api/paperless/contract-document-settings'
  const SAVE = 'PUT /api/paperless/contract-document-settings'
  const CHOICES = 'GET /api/paperless/choices'

  async function showForm(routes: Parameters<typeof fakeServer>[0]) {
    const server = await showPage(routes)
    const form = await screen.findByRole('form', { name: 'Vertragsdokumente' })
    return { server, form }
  }

  it('chooses the tags and document types of contract documents', async () => {
    const { server, form } = await showForm({
      [READ]: () => ({ body: { tags: [6], document_types: [] } }),
      [CHOICES]: () => ({
        body: {
          tags: [
            { id: 1, name: 'Bank' },
            { id: 6, name: 'Vertrag' },
          ],
          document_types: [{ id: 8, name: 'Police' }],
        },
      }),
      [SAVE]: (call) => ({ body: call.body }),
    })

    expect(
      await within(form).findByRole('checkbox', { name: 'Vertrag' }),
    ).toBeChecked()
    expect(within(form).getByRole('checkbox', { name: 'Bank' })).not.toBeChecked()
    fireEvent.click(within(form).getByRole('checkbox', { name: 'Police' }))
    fireEvent.click(
      within(form).getByRole('button', { name: 'Auswahl speichern' }),
    )

    expect(
      await within(form).findByText(
        'Die Auswahl für Vertragsdokumente wurde gespeichert.',
      ),
    ).toBeInTheDocument()
    expect(server.sent(SAVE)).toEqual([{ tags: [6], document_types: [8] }])
    // The receipt settings are a form of their own and stay untouched.
    expect(server.sent('PUT /api/paperless/suggestion-settings')).toEqual([])
  })

  it('keeps stored choices by number while Paperless is off', async () => {
    const { form } = await showForm({
      [READ]: () => ({ body: { tags: [], document_types: [8] } }),
      [CHOICES]: () => refused('paperless_disabled'),
    })

    expect(
      await within(form).findByRole('checkbox', {
        name: 'Nr. 8 (in Paperless nicht gefunden)',
      }),
    ).toBeChecked()
  })

  it('reports a failed save and a response of the wrong shape', async () => {
    const { form } = await showForm({
      [SAVE]: () => ({ status: 500, body: {} }),
    })

    fireEvent.click(
      await within(form).findByRole('button', { name: 'Auswahl speichern' }),
    )

    expect(
      await within(form).findByText(
        /Die Auswahl für Vertragsdokumente konnte nicht gespeichert werden/,
      ),
    ).toBeInTheDocument()
  })

  it('refuses stored settings of the wrong shape', async () => {
    await showPage({ [READ]: () => ({ body: { tags: ['6'] } }) })

    expect(
      await screen.findByText(
        /Die Einstellungen für Vertragsdokumente konnten nicht geladen werden/,
      ),
    ).toBeInTheDocument()
  })
})
