import { keepPreviousData, skipToken, useQuery } from '@tanstack/react-query'

import { apiClient, callApi } from '@/lib/api-client'

export const MIN_PLACE_QUERY_LENGTH = 2
const SUGGESTION_LIMIT = 6

export function searchPlaces(query: string, signal?: AbortSignal) {
  return callApi(
    (combined) =>
      apiClient.GET('/api/v1/places/', {
        params: { query: { q: query, limit: SUGGESTION_LIMIT } },
        signal: combined,
      }),
    { signal, timeoutMs: 10_000 },
  )
}

export function usePlaceSuggestions(query: string, enabled: boolean) {
  const trimmed = query.trim()
  const searchable = enabled && trimmed.length >= MIN_PLACE_QUERY_LENGTH

  return useQuery({
    queryKey: ['places', trimmed.toLowerCase()],
    queryFn: searchable ? ({ signal }) => searchPlaces(trimmed, signal) : skipToken,
    // Place names don't change; keep earlier results while the next ones load.
    staleTime: Number.POSITIVE_INFINITY,
    placeholderData: keepPreviousData,
  })
}
