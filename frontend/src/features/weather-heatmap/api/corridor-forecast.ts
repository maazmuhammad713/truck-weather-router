import { useQuery } from '@tanstack/react-query'
import { useMemo } from 'react'

import { apiClient, callApi } from '@/lib/api-client'
import type { CorridorForecastRequest, TripPlan } from '@/types/api'

export const FORECAST_HOURS = 48
// The server builds its grid from a resampled path, so a few hundred points per route are
// plenty and keep the request small.
const MAX_POINTS_PER_PATH = 400

function thin(line: readonly number[][], maxPoints: number): number[][] {
  if (line.length <= maxPoints) return [...line]
  const step = (line.length - 1) / (maxPoints - 1)
  return Array.from({ length: maxPoints }, (_, index) => line[Math.round(index * step)]).filter(
    (position): position is number[] => position !== undefined,
  )
}

export function corridorRequest(plan: TripPlan): CorridorForecastRequest {
  return {
    paths: plan.routes.map((route) => thin(route.geometry, MAX_POINTS_PER_PATH)),
    start_at: plan.departure_at,
    hours: FORECAST_HOURS,
    load_lbs: plan.load_lbs,
  }
}

/** Every hourly frame for the area around the plan's routes, fetched once per plan. */
export function useCorridorForecast(plan: TripPlan) {
  const request = useMemo(() => corridorRequest(plan), [plan])

  return useQuery({
    queryKey: ['corridor-forecast', request],
    queryFn: ({ signal }) =>
      callApi(
        (combined) =>
          apiClient.POST('/api/v1/weather/corridor/', { body: request, signal: combined }),
        { signal, timeoutMs: 60_000 },
      ),
  })
}
