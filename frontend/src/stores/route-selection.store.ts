import { create } from 'zustand'

type RouteSelectionState = {
  /** The route the user picked; `null` means "the recommended one". */
  selectedRouteId: string | null
  /** The route under the pointer, on the map or in the list. */
  hoveredRouteId: string | null
  selectRoute: (routeId: string) => void
  hoverRoute: (routeId: string | null) => void
  reset: () => void
}

/**
 * Shared by the route list and the map, which highlight each other. Kept outside React state
 * so hovering re-renders only the components that read it, never the map tree.
 */
export const useRouteSelection = create<RouteSelectionState>()((set) => ({
  selectedRouteId: null,
  hoveredRouteId: null,
  selectRoute: (routeId) => set({ selectedRouteId: routeId }),
  hoverRoute: (routeId) => set({ hoveredRouteId: routeId }),
  reset: () => set({ selectedRouteId: null, hoveredRouteId: null }),
}))

export function useSelectedRouteId(recommendedRouteId: string): string {
  return useRouteSelection((state) => state.selectedRouteId ?? recommendedRouteId)
}
