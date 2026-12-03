import { act, render, screen } from '@testing-library/react'
import type { FeatureCollection } from 'geojson'
import type { ReactNode } from 'react'

import { MapView } from '@/components/map/MapView'
import { useRouteSelection } from '@/stores/route-selection.store'
import { tripPlan } from '@/testing/fixtures/trip-plan'
import { FakeMap } from '@/testing/mocks/maplibre'

import { RouteMapLayers } from './RouteMapLayers'

vi.mock('maplibre-gl', () => import('@/testing/mocks/maplibre'))

function renderOnMap(ui: ReactNode) {
  const view = render(<MapView>{ui}</MapView>)
  const map = FakeMap.latest()
  act(() => map.emit('load'))
  return { ...view, map }
}

function featuresOf(map: FakeMap, sourceId: string) {
  const source = map.getSource(sourceId)
  if (!source) throw new Error(`No source "${sourceId}"`)
  return (source.data as FeatureCollection).features
}

it('draws alternatives, the selected route by risk, and its checkpoints', () => {
  const plan = tripPlan()
  const { map } = renderOnMap(<RouteMapLayers plan={plan} />)

  expect(map.layerIds()).toEqual([
    'slot-weather',
    'routes-alternative',
    'route-risk-casing',
    'route-risk',
    'slot-routes',
    'checkpoints',
  ])
  // The recommended route A is drawn by risk; only B is drawn as an alternative.
  expect(map.getLayer('routes-alternative')?.filter).toEqual(['!=', ['get', 'routeId'], 'A'])
  expect(featuresOf(map, 'route-risk').map((f) => f.properties?.level)).toEqual([
    'low',
    'moderate',
    'low',
  ])
  expect(featuresOf(map, 'checkpoints')).toHaveLength(5)
  expect(map.fittedBounds).toEqual([
    [-104.99, 39.74],
    [-104.5, 41.18],
  ])
})

it('draws route lines under the basemap labels and checkpoints above them', () => {
  render(
    <MapView>
      <RouteMapLayers plan={tripPlan()} />
    </MapView>,
  )
  const map = FakeMap.latest()
  map.addLayer({ id: 'place-labels', type: 'symbol' })
  act(() => map.emit('load'))

  expect(map.layerIds()).toEqual([
    'slot-weather',
    'routes-alternative',
    'route-risk-casing',
    'route-risk',
    'slot-routes',
    'place-labels',
    'checkpoints',
  ])
})

it('selects a route clicked on the map and highlights hovered routes', () => {
  const { map } = renderOnMap(<RouteMapLayers plan={tripPlan()} />)

  act(() =>
    map.emitOnLayer('mousemove', 'routes-alternative', {
      features: [{ properties: { routeId: 'B' } }],
    }),
  )
  expect(useRouteSelection.getState().hoveredRouteId).toBe('B')
  expect(map.featureStates.get('routes:B')).toEqual({ hover: true })
  expect(map.canvas.style.cursor).toBe('pointer')

  act(() =>
    map.emitOnLayer('click', 'routes-alternative', {
      features: [{ properties: { routeId: 'B' } }],
    }),
  )
  expect(map.getLayer('routes-alternative')?.filter).toEqual(['!=', ['get', 'routeId'], 'B'])
  expect(featuresOf(map, 'route-risk').map((f) => f.properties?.level)).toContain('moderate')

  act(() => map.emitOnLayer('mouseleave', 'routes-alternative'))
  expect(useRouteSelection.getState().hoveredRouteId).toBeNull()
  expect(map.featureStates.size).toBe(0)
})

it('opens checkpoint details on click', () => {
  const { map } = renderOnMap(<RouteMapLayers plan={tripPlan()} />)

  act(() => map.emitOnLayer('click', 'checkpoints', { features: [{ properties: { index: 2 } }] }))

  expect(screen.getByText('Route A · mile 50')).toBeInTheDocument()
  expect(screen.getByText(/^Arrives /)).toBeInTheDocument()
  expect(screen.getByText('Moderate')).toBeInTheDocument()
  expect(screen.getByText('Wind 8 mph')).toBeInTheDocument()
})

it('removes its layers, sources and listeners when unmounted', () => {
  const { map, rerender } = renderOnMap(<RouteMapLayers plan={tripPlan()} />)

  rerender(<MapView />)

  expect(map.layerIds()).toEqual(['slot-weather', 'slot-routes'])
  expect(map.sources.size).toBe(0)
  expect(map.listenerCount('click', 'routes-alternative')).toBe(0)
  expect(map.listenerCount('click', 'checkpoints')).toBe(0)
})
