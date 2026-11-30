import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import App from './App'

describe('App', () => {
  it('shows the German app shell', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))

    render(<App />)

    expect(screen.getByRole('banner')).toHaveTextContent('Finanzübersicht')
    expect(screen.getByRole('main')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(
      'Verbindung wird geprüft …',
    )
  })

  it('reports a reachable backend', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('{"status":"ok"}')),
    )

    render(<App />)

    expect(
      await screen.findByText('Die Anwendung ist bereit.'),
    ).toBeInTheDocument()
  })

  it('reports an unreachable backend', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))

    render(<App />)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Der lokale Server ist nicht erreichbar.',
    )
  })
})
