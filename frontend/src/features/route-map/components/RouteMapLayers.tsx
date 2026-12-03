import { useEffect } from 'react'

import { useMap } from '@/components/map/map-context'
import { useSelectedRouteId } from '@/stores/route-selection.store'
import type { TripPlan } from '@/types/api'
import { boundsOf } from '@/utils/geo'

import { AlternativeRoutesLayer } from './AlternativeRoutesLayer'
import { CheckpointsLayer } from './CheckpointsLayer'
import { SelectedRouteLayer } from './SelectedRouteLayer'

const FIT_PADDING_PX = 64
// Leaves room for the forecast timeline panel along the bottom of the map.
const FIT_PADDING = {
  top: FIT_PADDING_PX,
  right: FIT_PADDING_PX,
  left: FIT_PADDING_PX,
  bottom: FIT_PADDING_PX + 160,
}

/** Draws one trip plan. Mount it with a new `key` per plan so it refits the view. */
export function RouteMapLayers({ plan }: { plan: TripPlan }) {
  const map = useMap()
  const selectedRouteId = useSelectedRouteId(plan.recommendation.route_id)
  const selectedRoute = plan.routes.find((route) => route.id === selectedRouteId)

  useEffect(() => {
    const bounds = boundsOf(plan.routes.map((route) => route.geometry))
    if (!bounds) return
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    map.fitBounds(bounds, {
      padding: FIT_PADDING,
      maxZoom: 11,
      duration: reduceMotion ? 0 : 800,
    })
  }, [map, plan])

  return (
    <>
      <AlternativeRoutesLayer routes={plan.routes} selectedRouteId={selectedRouteId} />
      {selectedRoute && (
        <>
          <SelectedRouteLayer route={selectedRoute} />
          <CheckpointsLayer key={selectedRoute.id} route={selectedRoute} />
        </>
      )}
    </>
  )
}
