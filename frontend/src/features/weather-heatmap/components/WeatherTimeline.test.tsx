import { act, fireEvent, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { type ReactNode } from 'react'

import { MapView } from '@/components/map/MapView'
import { json, mockApi } from '@/testing/api-mock'
import { contextOf } from '@/testing/mocks/canvas'
import { corridorForecast } from '@/testing/fixtures/corridor-forecast'
import { tripPlan } from '@/testing/fixtures/trip-plan'
import { FakeMap, FakeMarker } from '@/testing/mocks/maplibre'
import { renderWithQuery } from '@/testing/render'
import { useRouteSelection } from '@/stores/route-selection.store'

import { useForecastTimeline } from '../stores/forecast-timeline.store'

import { WeatherTimeline } from './WeatherTimeline'

vi.mock('maplibre-gl', () => import('@/testing/mocks/maplibre'))

function renderOnMap(ui: ReactNode) {
  const view = renderWithQuery(<MapView>{ui}</MapView>)
  const map = FakeMap.latest()
  act(() => map.emit('load'))
  return { ...view, map, user: userEvent.setup() }
}

function heatmapFrames(map: FakeMap) {
  const context = contextOf(map.getSource('weather-heatmap')?.options.canvas)
  if (!context) throw new Error('No heatmap canvas')
  return context.frames
}

/** Drives `requestAnimationFrame` by hand, one callback at a time. */
function controlAnimationFrames() {
  const queue: FrameRequestCallback[] = []
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
    queue.push(callback)
    return queue.length
  })
  vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {})
  return (now: number) => act(() => queue.shift()?.(now))
}

function truck() {
  const [marker] = FakeMarker.added
  if (!marker) throw new Error('No truck marker')
  return marker
}

it('draws the forecast under the routes and the truck at the origin', async () => {
  mockApi('POST', '/api/v1/weather/corridor/', () => json(corridorForecast()))
  const { map } = renderOnMap(<WeatherTimeline plan={tripPlan()} />)

  expect(await screen.findByRole('group', { name: 'Weather layer' })).toBeVisible()
  expect(map.layerIds()).toEqual(['weather-heatmap', 'slot-weather', 'slot-routes'])
  const source = map.getSource('weather-heatmap')
  expect(source?.options).toMatchObject({
    type: 'canvas',
    coordinates: [
      [-105.25, 40.75],
      [-104.25, 40.75],
      [-104.25, 39.75],
      [-105.25, 39.75],
    ],
  })
  expect(heatmapFrames(map)).toHaveLength(1)
  // The texture is re-read only while the source plays, so it plays briefly after each draw.
  expect(source?.plays).toBe(1)
  await vi.waitFor(() => expect(source?.playing).toBe(false))
  expect(truck().lngLat).toEqual([-104.99, 39.74])
  expect(screen.getByRole('status')).toHaveTextContent('Truck at 0.0 mi of 100 mi')
})

it('scrubs the heatmap and the truck together without re-rendering the map', async () => {
  mockApi('POST', '/api/v1/weather/corridor/', () => json(corridorForecast()))
  const { map } = renderOnMap(<WeatherTimeline plan={tripPlan()} />)
  await screen.findByRole('group', { name: 'Weather layer' })
  const slider = screen.getByRole('slider', { name: 'Forecast time' })
  const before = heatmapFrames(map).length

  act(() => useForecastTimeline.getState().setFrame(1))

  expect(heatmapFrames(map)).toHaveLength(before + 1)
  expect(slider).toHaveValue('1')
  expect(screen.getByText('+1 h')).toBeVisible()
  expect(screen.getByRole('status')).toHaveTextContent('Truck at 60 mi of 100 mi')
  expect((truck().lngLat as number[])[1]).toBeGreaterThan(40.46)
})

it('switches the weather layer and hides it', async () => {
  mockApi('POST', '/api/v1/weather/corridor/', () => json(corridorForecast()))
  const { map, user } = renderOnMap(<WeatherTimeline plan={tripPlan()} />)
  await screen.findByRole('group', { name: 'Weather layer' })
  const before = heatmapFrames(map).length

  await user.click(screen.getByRole('radio', { name: 'Wind' }))
  expect(heatmapFrames(map)).toHaveLength(before + 1)
  expect(screen.getByRole('img', { name: 'Wind scale' })).toHaveTextContent('0 mph')

  await user.click(screen.getByRole('checkbox', { name: 'Weather' }))
  expect(map.getLayer('weather-heatmap')?.layout).toEqual({ visibility: 'none' })
  expect(heatmapFrames(map)).toHaveLength(before + 1)
})

it('plays through the forecast and stops at the end', async () => {
  mockApi('POST', '/api/v1/weather/corridor/', () => json(corridorForecast()))
  const nextFrame = controlAnimationFrames()
  const { user } = renderOnMap(<WeatherTimeline plan={tripPlan()} />)
  await screen.findByRole('group', { name: 'Weather layer' })

  await user.click(screen.getByRole('button', { name: 'Play' }))
  nextFrame(1000)
  nextFrame(1500)
  expect(useForecastTimeline.getState().frame).toBe(1)
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible()

  nextFrame(3000)
  expect(useForecastTimeline.getState()).toMatchObject({ frame: 2, playing: false })

  // Playing again from the end starts over.
  await user.click(screen.getByRole('button', { name: 'Play' }))
  expect(useForecastTimeline.getState()).toMatchObject({ frame: 0, playing: true })
  await user.click(screen.getByRole('button', { name: 'Pause' }))
  expect(useForecastTimeline.getState().playing).toBe(false)
})

it('pauses playback when the slider is moved by hand', async () => {
  mockApi('POST', '/api/v1/weather/corridor/', () => json(corridorForecast()))
  controlAnimationFrames()
  const { user } = renderOnMap(<WeatherTimeline plan={tripPlan()} />)
  const slider = await screen.findByRole('slider', { name: 'Forecast time' })
  await user.click(screen.getByRole('button', { name: 'Play' }))

  fireEvent.change(slider, { target: { value: '0.5' } })

  expect(useForecastTimeline.getState()).toMatchObject({ playing: false, frame: 0.5 })
})

it('keeps the truck timeline when the overlay fails, and retries it', async () => {
  mockApi('POST', '/api/v1/weather/corridor/', () =>
    json({ error: { code: 'weather_unavailable', message: 'Down', details: {} } }, 503),
  )
  const { map, user } = renderOnMap(<WeatherTimeline plan={tripPlan()} />)

  expect(await screen.findByText(/Weather overlay unavailable/)).toBeVisible()
  expect(screen.getByRole('checkbox', { name: 'Weather' })).toBeDisabled()
  expect(screen.getByRole('slider', { name: 'Forecast time' })).toHaveAttribute('max', '48')
  expect(map.getLayer('weather-heatmap')).toBeUndefined()
  expect(FakeMarker.added).toHaveLength(1)

  mockApi('POST', '/api/v1/weather/corridor/', () => json(corridorForecast()))
  await user.click(screen.getByRole('button', { name: 'Retry' }))

  expect(await screen.findByRole('group', { name: 'Weather layer' })).toBeVisible()
  expect(map.getLayer('weather-heatmap')).toBeDefined()
})

it('shows that the overlay is loading', () => {
  mockApi('POST', '/api/v1/weather/corridor/', () => new Promise<Response>(() => {}))
  renderOnMap(<WeatherTimeline plan={tripPlan()} />)

  expect(screen.getByRole('status')).toHaveTextContent('Loading the weather overlay')
})

it('follows the selected route and cleans up when removed', async () => {
  mockApi('POST', '/api/v1/weather/corridor/', () => json(corridorForecast()))
  const { map, rerender } = renderOnMap(<WeatherTimeline plan={tripPlan()} />)
  await screen.findByRole('group', { name: 'Weather layer' })
  act(() => useForecastTimeline.getState().setFrame(2))
  expect(screen.getByRole('status')).toHaveTextContent('Truck has arrived')

  act(() => useRouteSelection.getState().selectRoute('B'))
  expect(screen.getByRole('status')).toHaveTextContent('Truck has arrived')
  expect(truck().lngLat).toEqual([-104.99, 41.18])

  act(() => useForecastTimeline.getState().setFrame(1))
  rerender(<MapView />)

  expect(map.layerIds()).toEqual(['slot-weather', 'slot-routes'])
  expect(map.sources.size).toBe(0)
  expect(FakeMarker.added).toHaveLength(0)
  expect(useForecastTimeline.getState().frame).toBe(0)
})
