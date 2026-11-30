import { describe, expect, it, vi } from 'vitest'

import { fetchHealth } from './health'

function stubResponse(body: string, status = 200) {
  const fetch = vi.fn().mockResolvedValue(new Response(body, { status }))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

describe('fetchHealth', () => {
  it('asks the own origin and accepts a healthy answer', async () => {
    const fetch = stubResponse('{"status":"ok"}')

    await expect(fetchHealth()).resolves.toEqual({ status: 'ok' })
    expect(fetch).toHaveBeenCalledWith('/api/health', { signal: undefined })
  })

  it.each(['null', '"ok"', '[]', '{}', '{"status":"broken"}', 'not json'])(
    'rejects the unexpected body %s',
    async (body) => {
      stubResponse(body)

      await expect(fetchHealth()).rejects.toThrow()
    },
  )

  it('rejects an error status', async () => {
    stubResponse('{"status":"ok"}', 500)

    await expect(fetchHealth()).rejects.toThrow('500')
  })
})
