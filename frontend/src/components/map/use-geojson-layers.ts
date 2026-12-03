import type { FeatureCollection } from 'geojson'
import type { GeoJSONSource, LayerSpecification, Map as MapLibreMap } from 'maplibre-gl'
import { useEffect, useState } from 'react'

import { useMap } from './map-context'

const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] }

type GeoJsonLayersOptions = {
  sourceId: string
  data: FeatureCollection
  /** Layers drawing this source, bottom to top. Read once, on mount. */
  layers: LayerSpecification[]
  /** Property used as the feature id, so feature state (e.g. hover) can target it. */
  promoteId?: string
  /** Insert below this layer, e.g. below the basemap's labels. Read once, on mount. */
  beforeId?: string | undefined
}

/**
 * Adds a GeoJSON source and its layers for as long as the component is mounted. Later data
 * changes call `setData` on the existing source instead of rebuilding layers.
 */
export function useGeoJsonLayers({
  sourceId,
  data,
  layers,
  promoteId,
  beforeId,
}: GeoJsonLayersOptions): MapLibreMap {
  const map = useMap()
  const [initial] = useState(() => ({ layers, promoteId, beforeId }))

  useEffect(() => {
    map.addSource(sourceId, {
      type: 'geojson',
      data: EMPTY,
      ...(initial.promoteId ? { promoteId: initial.promoteId } : {}),
    })
    for (const layer of initial.layers) map.addLayer(layer, initial.beforeId)

    return () => {
      for (const layer of initial.layers.toReversed()) {
        if (map.getLayer(layer.id)) map.removeLayer(layer.id)
      }
      if (map.getSource(sourceId)) map.removeSource(sourceId)
    }
  }, [map, sourceId, initial])

  useEffect(() => {
    map.getSource<GeoJSONSource>(sourceId)?.setData(data)
  }, [map, sourceId, data])

  return map
}

/** The first label layer of the basemap, so route lines can sit underneath place names. */
export function firstSymbolLayerId(map: MapLibreMap): string | undefined {
  return map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id
}
