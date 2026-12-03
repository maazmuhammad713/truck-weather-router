import { act, render, screen } from '@testing-library/react'

import { FakeMap } from '@/testing/mocks/maplibre'

import { useMap } from './map-context'
import { MapView } from './MapView'

vi.mock('maplibre-gl', () => import('@/testing/mocks/maplibre'))

function MapProbe() {
  const map = useMap()
  return <p>{Object.is(map, FakeMap.latest()) ? 'has map' : 'wrong map'}</p>
}

it('creates the map with the configured style and mounts children after load', () => {
  render(
    <MapView>
      <MapProbe />
    </MapView>,
  )
  const map = FakeMap.latest()

  expect(map.options.style).toBe('http://maps.test/style.json')
  expect(screen.getByRole('status')).toHaveTextContent('Loading map')
  expect(screen.queryByText('has map')).not.toBeInTheDocument()

  act(() => map.emit('load'))

  expect(screen.getByText('has map')).toBeInTheDocument()
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
})

it('explains when the map style fails to load', () => {
  render(<MapView />)

  act(() => FakeMap.latest().emit('error', { error: new Error('style 404') }))

  expect(screen.getByRole('alert')).toHaveTextContent("The map couldn't load")
})

it('keeps the map after a tile error once loaded', () => {
  const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
  render(<MapView />)
  const map = FakeMap.latest()

  act(() => {
    map.emit('load')
    map.emit('error', { error: new Error('tile 500') })
  })

  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(warn).toHaveBeenCalledOnce()
})

it('removes the map after its children have cleaned up', async () => {
  const { unmount } = render(<MapView />)
  const map = FakeMap.latest()

  unmount()
  expect(map.removed).toBe(false)
  await Promise.resolve()

  expect(map.removed).toBe(true)
})

it('rejects useMap outside a map', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})

  expect(() => render(<MapProbe />)).toThrow('useMap must be used inside <MapView>.')
})
