import { vi } from 'vitest'

import {
  accounts,
  automaticBackup,
  categories,
  categorySuggestions,
  contractSuggestions,
  dashboard,
  documentLinks,
  found,
  imported,
  netWorth,
  preview,
  priceSettings,
  suggestionSettings,
  suggestions,
} from './data'

export interface Call {
  method: string
  path: string
  body: Record<string, unknown>
}

/**
 * An answer: a JSON body, or a status with a body, or a file with its headers,
 * or a failed connection.
 */
export type Reply =
  | { status?: number; body?: unknown }
  | { status?: number; file: string; headers: Record<string, string> }
  | 'offline'

type Handler = (call: Call) => Reply | Promise<Reply>

/** Suggestions for the transactions and contracts that the invented data uses. */
function documentSuggestionRoutes(): Record<string, Handler> {
  const routes: Record<string, Handler> = {}
  for (let id = 1; id <= 50; id++) {
    routes[`GET /api/transactions/${id}/document-suggestions`] = () => ({
      body: suggestions(),
    })
    routes[`GET /api/contracts/${id}/document-suggestions`] = () => ({
      body: contractSuggestions(),
    })
  }
  return routes
}

/** Stands in for the API. Tests replace the routes that they care about. */
export function fakeServer(routes: Record<string, Handler> = {}) {
  const calls: Call[] = []
  const all: Record<string, Handler> = {
    'GET /api/health': () => ({ body: { status: 'ok' } }),
    'GET /api/accounts': () => ({ body: accounts }),
    'GET /api/accounts/coverage': () => ({ body: [] }),
    'GET /api/backup/automatic': () => ({ body: automaticBackup() }),
    'GET /api/categories': () => ({ body: categories }),
    'GET /api/rules': () => ({ body: [] }),
    'GET /api/category-suggestions': () => ({
      body: categorySuggestions({ enabled: false }),
    }),
    'GET /api/local-model': () => ({
      body: { enabled: false, model: 'qwen3.5:4b' },
    }),
    'POST /api/dashboard': () => ({ body: dashboard() }),
    'GET /api/net-worth': () => ({ body: netWorth() }),
    'GET /api/contracts': () => ({ body: { items: [], lead_days: 30 } }),
    'POST /api/transactions/search': () => ({ body: found() }),
    'GET /api/imports': () => ({ body: [] }),
    'GET /api/csv/profiles': () => ({ body: [] }),
    'POST /api/imports/preview': () => ({ body: preview() }),
    'POST /api/imports': () => ({ status: 201, body: imported() }),
    'GET /api/document-links': () => ({ body: documentLinks() }),
    'GET /api/securities/prices': () => ({ body: priceSettings() }),
    'GET /api/paperless/suggestion-settings': () => ({
      body: suggestionSettings(),
    }),
    'GET /api/paperless/choices': () => ({
      body: { tags: [], document_types: [] },
    }),
    'GET /api/paperless/contract-document-settings': () => ({
      body: { tags: [], document_types: [] },
    }),
    ...documentSuggestionRoutes(),
    ...routes,
  }
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      const method = init.method ?? 'GET'
      const body = typeof init.body === 'string' ? JSON.parse(init.body) : {}
      const call = { method, path, body }
      calls.push(call)
      // A route without a query also answers requests with one.
      const handler =
        all[`${method} ${path}`] ?? all[`${method} ${path.split('?')[0]}`]
      if (!handler) throw new Error(`No route for ${method} ${path}`)
      const reply = await handler(call)
      if (reply === 'offline') throw new TypeError('offline')
      const status = reply.status ?? 200
      if ('file' in reply) {
        return new Response(reply.file, { status, headers: reply.headers })
      }
      const text = status === 204 ? null : JSON.stringify(reply.body)
      return new Response(text, { status })
    }),
  )
  return {
    calls,
    /** The bodies sent to one route, oldest first. */
    sent: (route: string) =>
      calls.filter((c) => `${c.method} ${c.path}` === route).map((c) => c.body),
  }
}
