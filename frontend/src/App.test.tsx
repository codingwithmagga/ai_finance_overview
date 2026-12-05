import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import App from './App'
import { fakeServer } from './test/server'

describe('App', () => {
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

  it('shows the dashboard first and the transactions on their tab', async () => {
    fakeServer()

    render(<App />)

    expect(
      await screen.findByRole('heading', { name: 'Übersicht' }),
    ).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', { name: 'Umsätze' }))
    expect(
      await screen.findByRole('heading', { name: 'Umsätze' }),
    ).toBeInTheDocument()
  })

  it('offers the backup on its own tab', async () => {
    fakeServer()

    render(<App />)

    fireEvent.click(screen.getByRole('tab', { name: 'Datensicherung' }))
    expect(
      await screen.findByRole('heading', { name: 'Datensicherung' }),
    ).toBeInTheDocument()
  })

  it('offers the import on its own tab', async () => {
    fakeServer()

    render(<App />)
    fireEvent.click(await screen.findByRole('tab', { name: 'Import' }))

    expect(
      await screen.findByRole('button', { name: 'Dateien auswählen' }),
    ).toBeInTheDocument()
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
