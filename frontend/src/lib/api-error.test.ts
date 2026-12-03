import { ApiError } from './api-error'

const response = (status: number) => new Response(null, { status })

describe('ApiError.fromResponse', () => {
  it('reads the error envelope', () => {
    const error = ApiError.fromResponse(response(422), {
      error: {
        code: 'invalid_input',
        message: 'Departure time is in the past.',
        details: { field: 'departure_at' },
      },
    })

    expect(error).toMatchObject({
      status: 422,
      code: 'invalid_input',
      message: 'Departure time is in the past.',
      field: 'departure_at',
      isRetryable: false,
    })
  })

  it('defaults missing details', () => {
    const error = ApiError.fromResponse(response(404), {
      error: { code: 'route_not_found', message: 'No route.' },
    })

    expect(error.details).toEqual({})
    expect(error.field).toBeUndefined()
  })

  it.each([
    [429, 'Too many requests. Wait a moment and try again.', false],
    [502, 'The server ran into a problem. Try again shortly.', true],
    [418, 'The request failed (HTTP 418).', false],
  ])('falls back to a generic message for a %i without an envelope', (status, message, retry) => {
    const error = ApiError.fromResponse(response(status), '<html>Bad gateway</html>')

    expect(error).toMatchObject({ status, code: `http_${status}`, message, isRetryable: retry })
  })
})

describe('transport failures', () => {
  it('does not retry timeouts, which would only repeat a slow request', () => {
    expect(ApiError.timeout()).toMatchObject({ status: 0, code: 'timeout', isRetryable: false })
  })

  it('retries network failures', () => {
    expect(ApiError.network()).toMatchObject({
      status: 0,
      code: 'network_error',
      isRetryable: true,
    })
  })
})
