import type { Map as MapLibreMap } from 'maplibre-gl'

/**
 * Invisible layers that fix the drawing order between features, bottom to top, all under
 * the basemap's labels. A feature inserts its layers with `beforeId` set to its slot, so
 * features never need to know each other's layer ids.
 */
export const MAP_SLOTS = {
  weather: 'slot-weather',
  routes: 'slot-routes',
} as const

export function addSlotLayers(map: MapLibreMap): void {
  const firstLabel = map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id
  for (const id of Object.values(MAP_SLOTS)) {
    map.addLayer({ id, type: 'background', layout: { visibility: 'none' } }, firstLabel)
  }
}
