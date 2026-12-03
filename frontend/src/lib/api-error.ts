import { z } from 'zod'

const RETRYABLE_STATUSES = new Set([502, 503, 504])

/** Codes for failures that never reached the server or never got an answer. */
export const TRANSPORT_ERROR_CODES = {
  network: 'network_error',
  timeout: 'timeout',
} as const

const ErrorEnvelopeSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    details: z.record(z.string(), z.unknown()).default({}),
  }),
})

/** Any failed API call, normalised to the backend's `{error: {code, message, details}}` shape. */
export class ApiError extends Error {
  override readonly name = 'ApiError'
  readonly status: number
  readonly code: string
  readonly details: Readonly<Record<string, unknown>>

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }

  /** Worth retrying automatically: the server or the connection failed, not the request. */
  get isRetryable(): boolean {
    return this.code === TRANSPORT_ERROR_CODES.network || RETRYABLE_STATUSES.has(this.status)
  }

  /** The field a validation error points at, when the server names one. */
  get field(): string | undefined {
    const { field } = this.details
    return typeof field === 'string' ? field : undefined
  }

  static fromResponse(response: Response, body: unknown): ApiError {
    const envelope = ErrorEnvelopeSchema.safeParse(body)
    if (envelope.success) {
      const { code, message, details } = envelope.data.error
      return new ApiError(response.status, code, message, details)
    }
    return new ApiError(
      response.status,
      `http_${response.status}`,
      fallbackMessage(response.status),
    )
  }

  static timeout(): ApiError {
    return new ApiError(
      0,
      TRANSPORT_ERROR_CODES.timeout,
      'The server took too long to respond. Try again.',
    )
  }

  static network(): ApiError {
    return new ApiError(
      0,
      TRANSPORT_ERROR_CODES.network,
      "Can't reach the server. Check your connection and try again.",
    )
  }
}

function fallbackMessage(status: number): string {
  if (status === 429) return 'Too many requests. Wait a moment and try again.'
  if (status >= 500) return 'The server ran into a problem. Try again shortly.'
  return `The request failed (HTTP ${status}).`
}
