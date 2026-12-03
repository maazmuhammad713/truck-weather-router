import { useEffect, useMemo } from 'react'

import { useSelectedRouteId } from '@/stores/route-selection.store'
import type { TripPlan } from '@/types/api'

import { FORECAST_HOURS, useCorridorForecast } from '../api/corridor-forecast'
import { buildHeatmapGrid } from '../model/heatmap-grid'
import { createTruckTrack, HOUR_MS } from '../model/truck-track'
import { useForecastTimeline } from '../stores/forecast-timeline.store'

import { ForecastTimeline, type OverlayStatus } from './ForecastTimeline'
import { HeatmapLayer } from './HeatmapLayer'
import { TruckMarker } from './TruckMarker'

/**
 * The weather heatmap, the truck and the timeline that drives both, for one trip plan.
 * Mount it with a new `key` per plan so the timeline starts over. If the forecast can't be
 * loaded the timeline still plays the truck along its route.
 */
export function WeatherTimeline({ plan }: { plan: TripPlan }) {
  const forecast = useCorridorForecast(plan)
  const grid = useMemo(
    () => (forecast.data ? buildHeatmapGrid(forecast.data) : null),
    [forecast.data],
  )

  const selectedRouteId = useSelectedRouteId(plan.recommendation.route_id)
  const route = plan.routes.find((candidate) => candidate.id === selectedRouteId)
  const track = useMemo(() => (route ? createTruckTrack(route) : null), [route])

  const departure = Date.parse(plan.departure_at)
  const startTime = grid?.times[0] ?? Math.floor(departure / HOUR_MS) * HOUR_MS
  const lastFrame = Math.max((grid?.times.length ?? FORECAST_HOURS + 1) - 1, 0)

  const resetTimeline = useForecastTimeline((state) => state.reset)
  useEffect(() => resetTimeline, [resetTimeline])

  const overlay: OverlayStatus = forecast.isPending ? 'loading' : grid ? 'ready' : 'unavailable'

  return (
    <>
      {grid && <HeatmapLayer grid={grid} />}
      {track && <TruckMarker track={track} startTime={startTime} />}
      <ForecastTimeline
        startTime={startTime}
        lastFrame={lastFrame}
        track={track}
        overlay={overlay}
        onRetryOverlay={() => void forecast.refetch()}
      />
    </>
  )
}
