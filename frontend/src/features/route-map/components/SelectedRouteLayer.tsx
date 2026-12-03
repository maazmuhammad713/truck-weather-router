import { useMemo } from 'react'

import { useMap } from '@/components/map/map-context'
import { firstSymbolLayerId, useGeoJsonLayers } from '@/components/map/use-geojson-layers'
import type { RouteOption } from '@/types/api'

import { riskColourExpression } from '../utils/map-styles'
import { riskSegments } from '../utils/route-features'

const SOURCE_ID = 'route-risk'

/** The selected route, coloured stretch by stretch with the risk its checkpoints found. */
export function SelectedRouteLayer({ route }: { route: RouteOption }) {
  const map = useMap()
  const data = useMemo(() => riskSegments(route), [route])

  useGeoJsonLayers({
    sourceId: SOURCE_ID,
    data,
    beforeId: firstSymbolLayerId(map),
    layers: [
      {
        id: 'route-risk-casing',
        type: 'line',
        source: SOURCE_ID,
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#ffffff', 'line-width': 11 },
      },
      {
        id: 'route-risk',
        type: 'line',
        source: SOURCE_ID,
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': riskColourExpression, 'line-width': 6 },
      },
    ],
  })

  return null
}
