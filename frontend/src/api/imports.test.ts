import { describe, expect, it, vi } from 'vitest'

import { coverage, details, entry, imported, preview } from '../test/data'
import { listAccounts, listCoverage } from './accounts'
import { ApiError } from './client'
import {
  confirmImport,
  listImports,
  previewImport,
  previewUndo,
  undoImport,
} from './imports'

/** Path and options of the first request. */
function firstRequest(fetch: ReturnType<typeof stubResponse>) {
  const [path, init] = fetch.mock.calls[0] ?? []
  return { path, init, body: JSON.parse(init.body) as unknown }
}

function stubResponse(body: unknown, status = 200) {
  const text = typeof body === 'string' ? body : JSON.stringify(body)
  const fetch = vi
    .fn()
    .mockResolvedValue(new Response(status === 204 ? null : text, { status }))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

async function failure(call: Promise<unknown>) {
  const error = await call.then(
    () => undefined,
    (reason: unknown) => reason,
  )
  expect(error).toBeInstanceOf(ApiError)
  return (error as ApiError).failure
}

const upload = { fileName: 'erfunden.xml', content: 'PHg+' }

describe('imports API', () => {
  it('previews without an account, so that the file decides', async () => {
    const fetch = stubResponse(preview())

    await expect(previewImport(upload, null, null)).resolves.toEqual(preview())
    const { path, init, body } = firstRequest(fetch)
    expect(path).toBe('/api/imports/preview')
    expect(init.method).toBe('POST')
    expect(body).toEqual({
      file_name: 'erfunden.xml',
      content: 'PHg+',
      account_id: null,
    })
  })

  it('confirms with the token and the decisions', async () => {
    const fetch = stubResponse(imported(), 201)
    const decisions = [{ position: 0, same_as: null }]

    await confirmImport(upload, 1, 'token-1', decisions, null)

    expect(firstRequest(fetch).body).toEqual({
      file_name: 'erfunden.xml',
      content: 'PHg+',
      account_id: 1,
      token: 'token-1',
      decisions,
    })
  })

  it('reads the list, the plan of an undo, and accounts', async () => {
    stubResponse([imported()])
    await expect(listImports()).resolves.toEqual([imported()])

    const plan = {
      removed: 1,
      kept: 2,
      manual_changes: 0,
      unlinked_contracts: [{ id: 4, name: 'Hausrat (Test)' }],
      series_losing_documents: [
        { id: 5, name: null, document_count: 2 },
      ],
    }
    stubResponse(plan)
    await expect(previewUndo(7)).resolves.toEqual(plan)

    stubResponse([coverage({ periods: [{ start: '2026-01-01', end: '2026-01-02' }] })])
    await expect(listCoverage()).resolves.toHaveLength(1)
  })

  it.each([
    [false, '/api/imports/7'],
    [true, '/api/imports/7?discard_manual_changes=true'],
  ])('undoes an import, discarding changes: %s', async (discard, path) => {
    const fetch = stubResponse('', 204)

    await undoImport(7, discard)

    expect(fetch).toHaveBeenCalledWith(path, { method: 'DELETE' })
  })

  it.each([
    'not json',
    null,
    [],
    {},
    preview({ account_id: '1' }),
    preview({ has_changes: 1 }),
    preview({ entries: [{ position: 0 }] }),
    preview({ counts: { new: 1.5, present: 0, uncertain: 0, pending: 0 } }),
  ])('rejects the unexpected preview %#', async (body) => {
    stubResponse(body)

    await expect(failure(previewImport(upload, 1, null))).resolves.toEqual({
      kind: 'invalid_response',
    })
  })

  it.each([
    { amount_minor: 1.5 },
    { amount_minor: 2 ** 53 },
    { amount_minor: '1' },
    { currency: 'Euro' },
    { currency_exponent: -1 },
    { currency_exponent: 9 },
    { booking_date: '04.01.2026' },
    { counterparty_name: 4 },
  ])('rejects the unexpected transaction %o', async (changes) => {
    const transaction = details(changes)
    stubResponse(preview({ entries: [entry(0, 'new', { transaction })] }))

    await expect(failure(previewImport(upload, 1, null))).resolves.toEqual({
      kind: 'invalid_response',
    })
  })

  it('rejects an unexpected account list and import time', async () => {
    stubResponse([{ id: 1, name: 'x', type: 'invented' }])
    await expect(failure(listAccounts())).resolves.toEqual({
      kind: 'invalid_response',
    })

    stubResponse([imported({ imported_at: 'yesterday' })])
    await expect(failure(listImports())).resolves.toEqual({
      kind: 'invalid_response',
    })
  })

  it.each([
    [409, 'account_required'],
    [409, 'preview_outdated'],
    [404, 'import_not_found'],
    [413, 'request_too_large'],
    [422, 'several_accounts'],
  ])('reports the refusal %i %s', async (status, code) => {
    stubResponse({ detail: code }, status)

    await expect(failure(previewImport(upload, 1, null))).resolves.toEqual({
      kind: 'refused',
      code,
    })
  })

  it('reports an unreadable file with problem and location', async () => {
    const location = {
      file: null,
      line: 3,
      column: null,
      entry: 1,
      element: 'Ntry/Amt',
    }
    stubResponse(
      { detail: { code: 'invalid_file', problem: 'invalid_value', location } },
      422,
    )

    await expect(failure(previewImport(upload, 1, null))).resolves.toEqual({
      kind: 'invalid_file',
      problem: 'invalid_value',
      location,
    })
  })

  it.each([
    [500, 'Internal Server Error'],
    [409, { detail: 'invented_code' }],
    [422, { detail: [{ msg: 'invented' }] }],
    [422, { detail: { code: 'invalid_file', problem: 'invented' } }],
  ])('reports any other error status %i as a server error', async (status, body) => {
    stubResponse(body, status)

    await expect(failure(previewImport(upload, 1, null))).resolves.toEqual({
      kind: 'server',
      status,
    })
  })

  it('reports an unreachable server', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))

    await expect(failure(listImports())).resolves.toEqual({
      kind: 'unreachable',
    })
  })
})
