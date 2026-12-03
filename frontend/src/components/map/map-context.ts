import type { Map as MapLibreMap } from 'maplibre-gl'
import { createContext, use } from 'react'

export const MapContext = createContext<MapLibreMap | null>(null)

/** The loaded map instance. Only usable by children of `<MapView>`, which mount after load. */
export function useMap(): MapLibreMap {
  const map = use(MapContext)
  if (!map) {
    throw new Error('useMap must be used inside <MapView>.')
  }
  return map
}
