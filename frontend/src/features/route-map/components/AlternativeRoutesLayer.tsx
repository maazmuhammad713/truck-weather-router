import { useEffect, useMemo } from 'react'

import { useMap } from '@/components/map/map-context'
import { MAP_SLOTS } from '@/components/map/map-slots'
import { useGeoJsonLayers } from '@/components/map/use-geojson-layers'
import { useRouteSelection } from '@/stores/route-selection.store'
import type { RouteOption } from '@/types/api'

import { ALTERNATIVE_ROUTE_COLOUR, isHovered } from '../utils/map-styles'
import { routeLines } from '../utils/route-features'

const SOURCE_ID = 'routes'
const LAYER_ID = 'routes-alternative'

type AlternativeRoutesLayerProps = {
  routes: readonly RouteOption[]
  selectedRouteId: string
}

/** Every route except the selected one, in grey; hover highlights, click selects. */
export function AlternativeRoutesLayer({ routes, selectedRouteId }: AlternativeRoutesLayerProps) {
  const map = useMap()
  const data = useMemo(() => routeLines(routes), [routes])
  const hoveredRouteId = useRouteSelection((state) => state.hoveredRouteId)

  useGeoJsonLayers({
    sourceId: SOURCE_ID,
    data,
    promoteId: 'routeId',
    beforeId: MAP_SLOTS.routes,
    layers: [
      {
        id: LAYER_ID,
        type: 'line',
        source: SOURCE_ID,
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': ALTERNATIVE_ROUTE_COLOUR,
          'line-width': ['case', isHovered, 7, 5],
          'line-opacity': ['case', isHovered, 0.95, 0.55],
        },
      },
    ],
  })

  useEffect(() => {
    map.setFilter(LAYER_ID, ['!=', ['get', 'routeId'], selectedRouteId])
  }, [map, selectedRouteId])

  useEffect(() => {
    map.removeFeatureState({ source: SOURCE_ID })
    if (hoveredRouteId)
      map.setFeatureState({ source: SOURCE_ID, id: hoveredRouteId }, { hover: true })
  }, [map, hoveredRouteId])

  useEffect(() => {
    const { selectRoute, hoverRoute } = useRouteSelection.getState()
    const routeIdOf = (event: { features?: { properties: Record<string, unknown> }[] }) => {
      const routeId = event.features?.[0]?.properties.routeId
      return typeof routeId === 'string' ? routeId : null
    }
    const subscriptions = [
      map.on('click', LAYER_ID, (event) => {
        const routeId = routeIdOf(event)
        if (routeId) selectRoute(routeId)
      }),
      map.on('mousemove', LAYER_ID, (event) => {
        map.getCanvas().style.cursor = 'pointer'
        hoverRoute(routeIdOf(event))
      }),
      map.on('mouseleave', LAYER_ID, () => {
        map.getCanvas().style.cursor = ''
        hoverRoute(null)
      }),
    ]
    return () => {
      for (const subscription of subscriptions) subscription.unsubscribe()
    }
  }, [map])

  return null
}
