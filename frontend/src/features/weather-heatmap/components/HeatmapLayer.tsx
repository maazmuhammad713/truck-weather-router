import type { CanvasSource } from 'maplibre-gl'
import { useEffect } from 'react'

import { useMap } from '@/components/map/map-context'
import { MAP_SLOTS } from '@/components/map/map-slots'

import { COLOR_SCALES } from '../model/color-scales'
import { createBuffers, type HeatmapGrid, renderFrame } from '../model/heatmap-grid'
import { useForecastTimeline } from '../stores/forecast-timeline.store'

const SOURCE_ID = 'weather-heatmap'
const LAYER_ID = 'weather-heatmap'
// A canvas source re-uploads its texture only while playing; stop once drawing settles.
const IDLE_AFTER_MS = 250

/**
 * The forecast as a raster under the routes. Each frame is painted into a small canvas, one
 * texel per grid cell, and the GPU's linear filtering turns the cells into a smooth field.
 */
export function HeatmapLayer({ grid }: { grid: HeatmapGrid }) {
  const map = useMap()

  useEffect(() => {
    const canvas = document.createElement('canvas')
    canvas.width = grid.columns
    canvas.height = grid.pixelRows
    const context = canvas.getContext('2d')
    if (!context) return

    const buffers = createBuffers(grid)
    const image = context.createImageData(grid.columns, grid.pixelRows)
    const { visible } = useForecastTimeline.getState()

    map.addSource(SOURCE_ID, {
      type: 'canvas',
      canvas,
      coordinates: grid.corners,
      animate: false,
    })
    map.addLayer(
      {
        id: LAYER_ID,
        type: 'raster',
        source: SOURCE_ID,
        layout: { visibility: visible ? 'visible' : 'none' },
        paint: {
          'raster-opacity': 0.85,
          'raster-resampling': 'linear',
          'raster-fade-duration': 0,
        },
      },
      MAP_SLOTS.weather,
    )
    const source = map.getSource<CanvasSource>(SOURCE_ID)

    let idleTimer: ReturnType<typeof setTimeout> | undefined
    function draw({ frame, metric }: { frame: number; metric: keyof typeof COLOR_SCALES }) {
      renderFrame(grid, metric, COLOR_SCALES[metric], frame, buffers)
      image.data.set(buffers.pixels)
      context?.putImageData(image, 0, 0)
      source?.play()
      clearTimeout(idleTimer)
      idleTimer = setTimeout(() => source?.pause(), IDLE_AFTER_MS)
    }

    draw(useForecastTimeline.getState())
    const unsubscribe = useForecastTimeline.subscribe((state, previous) => {
      if (state.visible !== previous.visible) {
        map.setLayoutProperty(LAYER_ID, 'visibility', state.visible ? 'visible' : 'none')
      }
      if (state.frame !== previous.frame || state.metric !== previous.metric) draw(state)
    })

    return () => {
      unsubscribe()
      clearTimeout(idleTimer)
      if (map.getLayer(LAYER_ID)) map.removeLayer(LAYER_ID)
      if (map.getSource(SOURCE_ID)) map.removeSource(SOURCE_ID)
    }
  }, [map, grid])

  return null
}
