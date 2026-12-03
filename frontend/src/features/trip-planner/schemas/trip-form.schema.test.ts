import { ApiError } from '@/lib/api-error'
import { CHEYENNE, DENVER } from '@/testing/fixtures/trip-plan'

import {
  createTripFormSchema,
  defaultTripFormValues,
  formFieldForError,
  type TripFormInput,
  toTripPlanRequest,
} from './trip-form.schema'

const NOW = new Date(2026, 11, 3, 12, 20)
const schema = createTripFormSchema(() => NOW)

const valid: TripFormInput = {
  origin: DENVER,
  destination: CHEYENNE,
  departure: '2026-12-03T14:00',
  load: 45_000,
  interval: 25,
}

function errorsFor(input: TripFormInput) {
  const result = schema.safeParse(input)
  return result.success
    ? {}
    : Object.fromEntries(result.error.issues.map((i) => [i.path[0], i.message]))
}

it('defaults to the next whole hour and a typical load', () => {
  expect(defaultTripFormValues(NOW)).toMatchObject({
    departure: '2026-12-03T13:00',
    load: 40_000,
    interval: 25,
    origin: null,
  })
})

it('turns valid input into an API request', () => {
  const values = schema.parse(valid)

  expect(toTripPlanRequest(values)).toEqual({
    origin: DENVER.location,
    destination: CHEYENNE.location,
    departure_at: new Date(2026, 11, 3, 14, 0).toISOString(),
    load_lbs: 45_000,
    checkpoint_interval_miles: 25,
  })
})

it.each<[string, Partial<TripFormInput>, string, string]>([
  ['no origin', { origin: null }, 'origin', 'Choose a starting point from the suggestions.'],
  ['no destination', { destination: null }, 'destination', 'Choose a destination'],
  ['the same place twice', { destination: DENVER }, 'destination', 'must differ'],
  ['no departure', { departure: '' }, 'departure', 'Choose a departure time.'],
  ['a departure in the past', { departure: '2026-12-03T12:00' }, 'departure', 'in the past'],
  ['a departure past the forecast', { departure: '2026-12-25T12:00' }, 'departure', '16 days'],
  ['an empty load', { load: Number.NaN }, 'load', 'Enter the load weight'],
  ['too heavy a load', { load: 80_001 }, 'load', 'at most 80,000 lb'],
])('rejects %s', (_case, change, field, message) => {
  expect(errorsFor({ ...valid, ...change })[field]).toContain(message)
})

it('allows a departure a few minutes ago', () => {
  expect(errorsFor({ ...valid, departure: '2026-12-03T12:16' })).toEqual({})
})

it('maps API field errors to form fields', () => {
  const pastDeparture = new ApiError(422, 'invalid_input', 'In the past.', {
    field: 'departure_at',
  })

  expect(formFieldForError(pastDeparture)).toBe('departure')
  expect(formFieldForError(new ApiError(404, 'route_not_found', 'No route.'))).toBeUndefined()
  expect(formFieldForError(new Error('boom'))).toBeUndefined()
})
