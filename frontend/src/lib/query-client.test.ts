import { ApiError } from './api-error'
import { createQueryClient, shouldRetry } from './query-client'

describe('shouldRetry', () => {
  const unavailable = new ApiError(503, 'provider_unavailable', 'Down.')

  it('retries server and connection failures a limited number of times', () => {
    expect(shouldRetry(0, unavailable)).toBe(true)
    expect(shouldRetry(1, unavailable)).toBe(true)
    expect(shouldRetry(2, unavailable)).toBe(false)
  })

  it.each([
    new ApiError(422, 'invalid_input', 'Bad input.'),
    new ApiError(429, 'http_429', 'Slow down.'),
    new Error('bug'),
  ])('does not retry %s', (error) => {
    expect(shouldRetry(0, error)).toBe(false)
  })
})

it('creates a client that never retries mutations', () => {
  expect(createQueryClient().getDefaultOptions().mutations?.retry).toBe(false)
})
