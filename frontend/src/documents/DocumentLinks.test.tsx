import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { documentLink, documentLinks } from '../test/data'
import { fakeServer } from '../test/server'
import DocumentLinks from './DocumentLinks'

const LIST = 'GET /api/document-links?transaction_id=11'
const LINK = 'POST /api/document-links'

afterEach(() => {
  vi.unstubAllGlobals()
})

function show(onChanged = vi.fn()) {
  render(
    <DocumentLinks
      target={{ transaction_id: 11 }}
      defaultKind="receipt"
      onChanged={onChanged}
    />,
  )
  return onChanged
}

describe('document links', () => {
  it('shows linked documents with a link that opens them in Paperless', async () => {
    fakeServer({ [LIST]: () => ({ body: documentLinks([documentLink()]) }) })
    show()

    const item = await screen.findByRole('listitem')
    expect(item).toHaveTextContent('Erfundener Beleg')
    expect(item).toHaveTextContent('Beleg, 02.03.2026, Nr. 7')
    const open = within(item).getByRole('link', {
      name: 'Erfundener Beleg in Paperless öffnen',
    })
    expect(open).toHaveAttribute(
      'href',
      'http://127.0.0.1:8010/documents/7/details',
    )
    expect(open).toHaveAttribute('target', '_blank')
    expect(open).toHaveAttribute('rel', 'noopener noreferrer')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('marks a document that Paperless no longer has', async () => {
    fakeServer({
      [LIST]: () => ({ body: documentLinks([documentLink({ missing: true })]) }),
    })
    show()

    expect(await screen.findByText('Fehlt in Paperless')).toBeInTheDocument()
  })

  it('shows the snapshot and a neutral notice while Paperless is off', async () => {
    fakeServer({
      [LIST]: () => ({
        body: documentLinks(
          [documentLink({ missing: null })],
          'paperless_disabled',
        ),
      }),
    })
    show()

    expect(await screen.findByText('Erfundener Beleg')).toBeInTheDocument()
    expect(
      screen.getByText(/Die Verbindung zu Paperless ist ausgeschaltet/),
    ).toBeInTheDocument()
    expect(screen.queryByText('Fehlt in Paperless')).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Verknüpfen' }),
    ).not.toBeInTheDocument()
  })

  it('explains an unreachable Paperless and still offers linking', async () => {
    fakeServer({
      [LIST]: () => ({
        body: documentLinks([documentLink()], 'paperless_unreachable'),
      }),
    })
    show()

    expect(
      await screen.findByText(/Paperless ist nicht erreichbar/),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Dokument-Nummer')).toBeInTheDocument()
  })

  it('links a document by its number and kind', async () => {
    let links: unknown[] = []
    const server = fakeServer({
      [LIST]: () => ({ body: documentLinks(links) }),
      [LINK]: () => {
        links = [documentLink({ kind: 'other' })]
        return { status: 201, body: links[0] }
      },
    })
    const onChanged = show()
    await screen.findByText('Keine Dokumente verknüpft.')

    const link = screen.getByRole('button', { name: 'Verknüpfen' })
    fireEvent.change(screen.getByLabelText('Dokument-Nummer'), {
      target: { value: '0' },
    })
    expect(link).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Dokument-Nummer'), {
      target: { value: '7' },
    })
    fireEvent.mouseDown(screen.getByRole('combobox', { name: 'Art' }))
    fireEvent.click(await screen.findByRole('option', { name: 'Sonstiges' }))
    fireEvent.click(link)

    expect(await screen.findByText('Erfundener Beleg')).toBeInTheDocument()
    expect(server.sent(LINK)).toEqual([
      { transaction_id: 11, document_id: 7, kind: 'other' },
    ])
    expect(onChanged).toHaveBeenCalled()
  })

  it('reports a document that Paperless does not know', async () => {
    fakeServer({
      [LIST]: () => ({ body: documentLinks() }),
      [LINK]: () => ({ status: 404, body: { detail: 'document_not_found' } }),
    })
    const onChanged = show()
    await screen.findByText('Keine Dokumente verknüpft.')

    fireEvent.change(screen.getByLabelText('Dokument-Nummer'), {
      target: { value: '99' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Verknüpfen' }))

    expect(
      await screen.findByText(/Paperless kennt kein Dokument/),
    ).toBeInTheDocument()
    expect(onChanged).not.toHaveBeenCalled()
  })

  it('removes a link', async () => {
    let links: unknown[] = [documentLink()]
    const server = fakeServer({
      [LIST]: () => ({ body: documentLinks(links) }),
      'DELETE /api/document-links/1': () => {
        links = []
        return { status: 204 }
      },
    })
    show()

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Verknüpfung mit Erfundener Beleg entfernen',
      }),
    )

    expect(
      await screen.findByText('Keine Dokumente verknüpft.'),
    ).toBeInTheDocument()
    expect(server.sent('DELETE /api/document-links/1')).toHaveLength(1)
  })

  it('refuses a link that is no http address', async () => {
    fakeServer({
      [LIST]: () => ({
        body: documentLinks([documentLink({ url: 'javascript:alert(1)' })]),
      }),
    })
    show()

    expect(
      await screen.findByText('Die Dokumente konnten nicht geladen werden'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })
})
