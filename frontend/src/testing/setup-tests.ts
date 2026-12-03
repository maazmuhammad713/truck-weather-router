import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/react'

import { useForecastTimeline } from '@/features/weather-heatmap/stores/forecast-timeline.store'
import { useRouteSelection } from '@/stores/route-selection.store'

import { dispatch, resetApiMock } from './api-mock'
import { installFakeCanvas } from './mocks/canvas'
import { FakeMap, FakeMarker } from './mocks/maplibre'

// Installed before any module creates the API client, which captures fetch.
globalThis.fetch = dispatch

// jsdom has no media queries; behave like a browser with default preferences.
window.matchMedia = (query: string) =>
  ({
    matches: false,
    media: query,
    onchange: null,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
  }) satisfies MediaQueryList

installFakeCanvas()

afterEach(() => {
  cleanup()
  resetApiMock()
  FakeMap.instances.length = 0
  FakeMarker.added.length = 0
  useRouteSelection.getState().reset()
  useForecastTimeline.getState().reset()
  vi.restoreAllMocks()
})
