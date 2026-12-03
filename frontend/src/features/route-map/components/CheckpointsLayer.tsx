import { useEffect, useMemo, useState } from 'react'

import { MapPopup } from '@/components/map/MapPopup'
import { useGeoJsonLayers } from '@/components/map/use-geojson-layers'
import type { RouteOption } from '@/types/api'

import { riskColourExpression } from '../utils/map-styles'
import { checkpointPoints } from '../utils/route-features'
import { CheckpointDetails } from './CheckpointDetails'

const SOURCE_ID = 'checkpoints'
const LAYER_ID = 'checkpoints'

/** The selected route's checkpoints; click one for its arrival time, weather and risk. */
export function CheckpointsLayer({ route }: { route: RouteOption }) {
  const data = useMemo(() => checkpointPoints(route), [route])
  const [openIndex, setOpenIndex] = useState<number | null>(null)

  const map = useGeoJsonLayers({
    sourceId: SOURCE_ID,
    data,
    layers: [
      {
        id: LAYER_ID,
        type: 'circle',
        source: SOURCE_ID,
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 4, 10, 7],
          'circle-color': riskColourExpression,
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 2,
        },
      },
    ],
  })

  useEffect(() => {
    const subscriptions = [
      map.on('click', LAYER_ID, (event) => {
        const index = event.features?.[0]?.properties.index
        if (typeof index === 'number') setOpenIndex(index)
      }),
      map.on('mouseenter', LAYER_ID, () => {
        map.getCanvas().style.cursor = 'pointer'
      }),
      map.on('mouseleave', LAYER_ID, () => {
        map.getCanvas().style.cursor = ''
      }),
    ]
    return () => {
      for (const subscription of subscriptions) subscription.unsubscribe()
    }
  }, [map])

  const checkpoint = openIndex === null ? undefined : route.checkpoints[openIndex]
  if (!checkpoint) return null

  return (
    <MapPopup
      lng={checkpoint.location.lng}
      lat={checkpoint.location.lat}
      onClose={() => setOpenIndex(null)}
    >
      <CheckpointDetails routeId={route.id} checkpoint={checkpoint} />
    </MapPopup>
  )
}
