import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import App from './App'
import { fakeServer } from './test/server'

/**
 * Lets MUI's media queries see a wide or narrow screen, which jsdom cannot
 * lay out, and lets a test resize it later.
 */
function stubScreen(wide: boolean) {
  let matches = wide
  const listeners = new Set<() => void>()
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({
      get matches() {
        return matches
      },
      media: query,
      onchange: null,
      addEventListener: (_: string, listener: () => void) =>
        listeners.add(listener),
      removeEventListener: (_: string, listener: () => void) =>
        listeners.delete(listener),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  )
  return {
    resize(nextWide: boolean) {
      act(() => {
        matches = nextWide
        listeners.forEach((listener) => listener())
      })
    },
  }
}

/**
 * Chooses an area on a narrow screen, where the navigation is a menu, and
 * waits until the menu has closed and the page is accessible again.
 */
async function openArea(name: string) {
  fireEvent.click(screen.getByRole('button', { name: 'Navigation öffnen' }))
  const navigation = await screen.findByRole('navigation', { name: 'Bereiche' })
  fireEvent.click(within(navigation).getByRole('button', { name }))
  await waitFor(() =>
    expect(
      screen.queryByRole('navigation', { name: 'Bereiche' }),
    ).not.toBeInTheDocument(),
  )
}

// Rendering whole pages takes seconds in jsdom, more when all files run at once.
const SLOW = { timeout: 20_000 }

describe('App', SLOW, () => {
  it('shows the German app shell', () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise(() => {})),
    )

    render(<App />)

    expect(screen.getByRole('banner')).toHaveTextContent('Finanzübersicht')
    expect(screen.getByRole('main')).toBeInTheDocument()
    expect(screen.getByText('Verbindung wird geprüft …')).toBeInTheDocument()
  })

  it('shows the dashboard first and the transactions on request', async () => {
    fakeServer()

    render(<App />)

    expect(
      await screen.findByRole('heading', { name: 'Übersicht' }),
    ).toBeInTheDocument()
    await openArea('Umsätze')
    expect(
      await screen.findByRole('heading', { name: 'Umsätze' }),
    ).toBeInTheDocument()
  })

  it('offers the backup as its own area', async () => {
    fakeServer()

    render(<App />)

    await openArea('Datensicherung')
    expect(
      await screen.findByRole('heading', { name: 'Datensicherung' }),
    ).toBeInTheDocument()
  })

  it('offers the settings as their own area', async () => {
    fakeServer({
      'GET /api/paperless': () => ({
        body: {
          enabled: false,
          base_url: null,
          remote: false,
          token_stored: false,
        },
      }),
    })

    render(<App />)

    await openArea('Einstellungen')
    expect(
      await screen.findByRole('heading', { name: 'Einstellungen' }),
    ).toBeInTheDocument()
    expect(
      await screen.findByText(/Verbindung zu Paperless ist ausgeschaltet/),
    ).toBeInTheDocument()
  })

  it('offers the import as its own area', async () => {
    fakeServer()

    render(<App />)
    await openArea('Import')

    expect(
      await screen.findByRole('button', { name: 'Dateien auswählen' }),
    ).toBeInTheDocument()
  })

  it('closes the narrow navigation after choosing an area', async () => {
    fakeServer()

    render(<App />)
    await openArea('Verträge')

    expect(
      await screen.findByRole('heading', { name: 'Verträge und Kündigungsfristen' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Navigation öffnen' }),
    ).toBeInTheDocument()
  })

  it('keeps the menu closed after the screen was wide in between', async () => {
    const display = stubScreen(false)
    fakeServer()

    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Navigation öffnen' }))
    await screen.findByRole('navigation', { name: 'Bereiche' })

    display.resize(true)
    expect(
      screen.queryByRole('button', { name: 'Navigation öffnen' }),
    ).not.toBeInTheDocument()
    display.resize(false)

    expect(
      screen.getByRole('button', { name: 'Navigation öffnen' }),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('navigation', { name: 'Bereiche' }),
    ).not.toBeInTheDocument()
  })

  it('shows every area grouped beside the page on a wide screen', () => {
    stubScreen(true)
    fakeServer()

    render(<App />)

    const navigation = screen.getByRole('navigation', { name: 'Bereiche' })
    expect(
      screen.queryByRole('button', { name: 'Navigation öffnen' }),
    ).not.toBeInTheDocument()
    for (const [group, entries] of [
      [
        'Geldbewegungen',
        ['Umsätze', 'Nach Kategorie', 'Posteingang', 'Umbuchungen'],
      ],
      ['Verpflichtungen', ['Abos und Daueraufträge', 'Verträge', 'Ohne Beleg']],
      ['Vermögen', ['Wertpapiere', 'Bausparverträge']],
      [
        'Verwaltung',
        ['Konten', 'Kategorien', 'Import', 'Datensicherung', 'Einstellungen'],
      ],
    ] as const) {
      const list = within(navigation).getByRole('list', { name: group })
      expect(
        within(list)
          .getAllByRole('button')
          .map((entry) => entry.textContent),
      ).toEqual(entries)
    }
    expect(
      within(navigation)
        .getAllByRole('button')
        .map((entry) => entry.textContent),
    ).toEqual([
      'Übersicht',
      'Umsätze',
      'Nach Kategorie',
      'Posteingang',
      'Umbuchungen',
      'Abos und Daueraufträge',
      'Verträge',
      'Ohne Beleg',
      'Wertpapiere',
      'Bausparverträge',
      'Konten',
      'Kategorien',
      'Import',
      'Datensicherung',
      'Einstellungen',
    ])
  })

  it('opens the building savings page from the assets group', async () => {
    stubScreen(true)
    fakeServer({ 'GET /api/building-savings': () => ({ body: [] }) })

    render(<App />)
    const navigation = screen.getByRole('navigation', { name: 'Bereiche' })
    fireEvent.click(
      within(navigation).getByRole('button', { name: 'Bausparverträge' }),
    )

    expect(
      await screen.findByRole('heading', { name: 'Bausparverträge', level: 1 }),
    ).toBeInTheDocument()
  })

  it('opens the accounts page from the admin group', async () => {
    stubScreen(true)
    fakeServer({ 'GET /api/accounts/summary': () => ({ body: [] }) })

    render(<App />)
    const navigation = screen.getByRole('navigation', { name: 'Bereiche' })
    fireEvent.click(within(navigation).getByRole('button', { name: 'Konten' }))

    expect(
      await screen.findByRole('heading', { name: 'Konten', level: 1 }),
    ).toBeInTheDocument()
  })

  it('marks the active area', async () => {
    stubScreen(true)
    fakeServer()

    render(<App />)

    const navigation = screen.getByRole('navigation', { name: 'Bereiche' })
    const dashboard = within(navigation).getByRole('button', {
      name: 'Übersicht',
    })
    const backup = within(navigation).getByRole('button', {
      name: 'Datensicherung',
    })
    expect(dashboard).toHaveAttribute('aria-current', 'page')
    expect(backup).not.toHaveAttribute('aria-current')

    fireEvent.click(backup)

    expect(
      await screen.findByRole('heading', { name: 'Datensicherung' }),
    ).toBeInTheDocument()
    expect(backup).toHaveAttribute('aria-current', 'page')
    expect(dashboard).not.toHaveAttribute('aria-current')
  })

  it('reports a reachable backend', async () => {
    fakeServer()

    render(<App />)

    expect(
      await screen.findByText('Die Anwendung ist bereit.'),
    ).toBeInTheDocument()
  })

  it('reports an unreachable backend', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))

    render(<App />)

    const [health] = await screen.findAllByRole('alert')
    expect(health).toHaveTextContent('Der lokale Server ist nicht erreichbar.')
  })
})
