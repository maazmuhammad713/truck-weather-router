/**
 * Answers the app's API requests in tests. The API client keeps a reference to `fetch` from
 * when it is created, so the setup file installs `dispatch` as the global fetch once and
 * tests swap the routes it answers with.
 */
type Responder = (request: Request) => Response | Promise<Response>

const routes = new Map<string, Responder>()
export const apiRequests: Request[] = []

const keyOf = (method: string, path: string) => `${method.toUpperCase()} ${path}`

export function mockApi(method: string, path: string, respond: Responder): void {
  routes.set(keyOf(method, path), respond)
}

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export function resetApiMock(): void {
  routes.clear()
  apiRequests.length = 0
}

export async function dispatch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const request = input instanceof Request ? input : new Request(input, init)
  apiRequests.push(request)
  const respond = routes.get(keyOf(request.method, new URL(request.url).pathname))
  if (!respond) {
    throw new Error(`Unexpected API request: ${request.method} ${request.url}`)
  }
  return respond(request)
}
