import createClient from 'openapi-fetch'

import type { paths } from '@/types/api.gen'

import { callApi } from './api-client'
import { ApiError } from './api-error'

function clientReturning(respond: (request: Request) => Promise<Response>) {
  return createClient<paths>({ baseUrl: 'http://api.test', fetch: respond })
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

describe('callApi', () => {
  it('returns the response data', async () => {
    const client = clientReturning(async () => json({ status: 'ok' }))

    const data = await callApi((signal) => client.GET('/api/v1/health/', { signal }))

    expect(data).toEqual({ status: 'ok' })
  })

  it('sends typed query parameters', async () => {
    let requested = ''
    const client = clientReturning(async (request) => {
      requested = request.url
      return json([])
    })

    await callApi((signal) =>
      client.GET('/api/v1/places/', { params: { query: { q: 'Denver', limit: 3 } }, signal }),
    )

    expect(requested).toBe('http://api.test/api/v1/places/?q=Denver&limit=3')
  })

  it('throws the server error as an ApiError', async () => {
    const client = clientReturning(async () =>
      json({ error: { code: 'route_not_found', message: 'No route.', details: {} } }, 404),
    )

    const call = callApi((signal) => client.GET('/api/v1/health/', { signal }))

    await expect(call).rejects.toEqual(new ApiError(404, 'route_not_found', 'No route.'))
  })

  it('turns a failed connection into a network error', async () => {
    const client = clientReturning(async () => {
      throw new TypeError('Failed to fetch')
    })

    const call = callApi((signal) => client.GET('/api/v1/health/', { signal }))

    await expect(call).rejects.toMatchObject({ code: 'network_error' })
  })

  it('times out slow requests', async () => {
    const client = clientReturning(
      (request) =>
        new Promise((_, reject) => {
          request.signal.addEventListener('abort', () => reject(request.signal.reason))
        }),
    )

    const call = callApi((signal) => client.GET('/api/v1/health/', { signal }), {
      timeoutMs: 10,
    })

    await expect(call).rejects.toMatchObject({ code: 'timeout' })
  })

  it('rethrows cancellation by the caller untouched', async () => {
    const controller = new AbortController()
    const client = clientReturning(
      (request) =>
        new Promise((_, reject) => {
          request.signal.addEventListener('abort', () => reject(request.signal.reason))
        }),
    )

    const call = callApi((signal) => client.GET('/api/v1/health/', { signal }), {
      signal: controller.signal,
    })
    controller.abort()

    await expect(call).rejects.toMatchObject({ name: 'AbortError' })
  })
})
