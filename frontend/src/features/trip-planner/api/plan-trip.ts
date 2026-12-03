import { useMutation } from '@tanstack/react-query'

import { apiClient, callApi } from '@/lib/api-client'
import { shouldRetry } from '@/lib/query-client'
import type { TripPlanRequest } from '@/types/api'

// Planning fetches several routes and their weather, so it gets longer than the default.
const PLAN_TIMEOUT_MS = 60_000

export function planTrip(request: TripPlanRequest) {
  return callApi((signal) => apiClient.POST('/api/v1/trips/plan/', { body: request, signal }), {
    timeoutMs: PLAN_TIMEOUT_MS,
  })
}

/**
 * Planning is a mutation, not a query: every press of "Find routes" should fetch the
 * latest forecast, even for the same inputs. It is idempotent, so transient failures
 * are retried like a query's.
 */
export function useTripPlan() {
  return useMutation({
    mutationKey: ['trip-plan'],
    mutationFn: planTrip,
    retry: shouldRetry,
  })
}
