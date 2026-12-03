import createClient from 'openapi-fetch'

import { env } from '@/config/env'
import type { paths } from '@/types/api.gen'

import { ApiError } from './api-error'

const DEFAULT_TIMEOUT_MS = 30_000

/** Typed client for every endpoint in the backend's OpenAPI schema. */
export const apiClient = createClient<paths>({ baseUrl: env.apiBaseUrl })

/** The shape openapi-fetch resolves to: data on success, the parsed error body otherwise. */
type ApiResult<T> =
  | { data: T; error?: never; response: Response }
  | { data?: never; error: NonNullable<unknown> | null; response: Response }

export type CallOptions = {
  /** Cancels the request, e.g. TanStack Query's signal when a query is superseded. */
  signal?: AbortSignal | undefined
  timeoutMs?: number
}

/**
 * Sends one request and returns its data, or throws an `ApiError`.
 *
 * Caller cancellation is rethrown untouched so TanStack Query can treat it as a cancel
 * rather than a failure.
 */
export async function callApi<T>(
  send: (signal: AbortSignal) => Promise<ApiResult<T>>,
  { signal, timeoutMs = DEFAULT_TIMEOUT_MS }: CallOptions = {},
): Promise<T> {
  const timeout = AbortSignal.timeout(timeoutMs)
  const combined = signal ? AbortSignal.any([signal, timeout]) : timeout

  let result: ApiResult<T>
  try {
    result = await send(combined)
  } catch (error) {
    if (signal?.aborted) throw error
    throw timeout.aborted ? ApiError.timeout() : ApiError.network()
  }

  if (result.error !== undefined) {
    throw ApiError.fromResponse(result.response, result.error)
  }
  return result.data
}
