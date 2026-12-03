import { z } from 'zod'

import { ApiError } from '@/lib/api-error'
import type { CheckpointInterval, Place, TripPlanRequest } from '@/types/api'
import { nextWholeHour, toDateTimeLocalValue } from '@/utils/datetime'

export const MAX_LOAD_LBS = 80_000
export const DEFAULT_LOAD_LBS = 40_000
export const FORECAST_DAYS = 16
export const CHECKPOINT_INTERVALS = [10, 25, 50] as const satisfies readonly CheckpointInterval[]

const DAY_MS = 24 * 60 * 60 * 1000
// Lets a form filled in a minute ago still submit "now".
const PAST_GRACE_MS = 5 * 60 * 1000

const PlaceSchema = z.object({
  name: z.string(),
  location: z.object({ lat: z.number(), lng: z.number() }),
})

function requiredPlace(message: string) {
  return PlaceSchema.nullable().transform((place, ctx) => {
    if (!place) {
      ctx.addIssue({ code: 'custom', message })
      return z.NEVER
    }
    return place
  })
}

function departureTime(now: () => Date) {
  return z
    .string()
    .min(1, 'Choose a departure time.')
    .transform((value, ctx) => {
      const departure = new Date(value)
      const current = now().getTime()
      if (Number.isNaN(departure.getTime())) {
        ctx.addIssue({ code: 'custom', message: 'Enter a valid date and time.' })
      } else if (departure.getTime() < current - PAST_GRACE_MS) {
        ctx.addIssue({ code: 'custom', message: 'Departure time is in the past.' })
      } else if (departure.getTime() > current + FORECAST_DAYS * DAY_MS) {
        ctx.addIssue({
          code: 'custom',
          message: `Forecasts reach only ${FORECAST_DAYS} days ahead.`,
        })
      } else {
        return departure
      }
      return z.NEVER
    })
}

const samePlace = (a: Place, b: Place) =>
  a.location.lat === b.location.lat && a.location.lng === b.location.lng

export function createTripFormSchema(now: () => Date = () => new Date()) {
  return z
    .object({
      origin: requiredPlace('Choose a starting point from the suggestions.'),
      destination: requiredPlace('Choose a destination from the suggestions.'),
      departure: departureTime(now),
      load: z
        .number({ error: 'Enter the load weight in pounds.' })
        .min(1, 'The load must be at least 1 lb.')
        .max(MAX_LOAD_LBS, `The load can be at most ${MAX_LOAD_LBS.toLocaleString('en-US')} lb.`),
      interval: z.literal(CHECKPOINT_INTERVALS),
    })
    .refine((values) => !samePlace(values.origin, values.destination), {
      message: 'The destination must differ from the starting point.',
      path: ['destination'],
    })
}

type TripFormSchema = ReturnType<typeof createTripFormSchema>
export type TripFormInput = z.input<TripFormSchema>
export type TripFormValues = z.output<TripFormSchema>

export function defaultTripFormValues(now: Date): TripFormInput {
  return {
    origin: null,
    destination: null,
    departure: toDateTimeLocalValue(nextWholeHour(now)),
    load: DEFAULT_LOAD_LBS,
    interval: 25,
  }
}

export function toTripPlanRequest(values: TripFormValues): TripPlanRequest {
  return {
    origin: values.origin.location,
    destination: values.destination.location,
    departure_at: values.departure.toISOString(),
    load_lbs: values.load,
    checkpoint_interval_miles: values.interval,
  }
}

const FORM_FIELD_FOR_API_FIELD: Partial<Record<string, keyof TripFormInput>> = {
  origin: 'origin',
  destination: 'destination',
  departure_at: 'departure',
  load_lbs: 'load',
  checkpoint_interval_miles: 'interval',
}

/** The form field an API error is about, if it names one; such errors show beside it. */
export function formFieldForError(error: unknown): keyof TripFormInput | undefined {
  return error instanceof ApiError && error.field
    ? FORM_FIELD_FOR_API_FIELD[error.field]
    : undefined
}
