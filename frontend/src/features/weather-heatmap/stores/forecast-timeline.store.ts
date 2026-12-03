import { create } from 'zustand'

import type { HeatmapMetric } from '../model/color-scales'

type ForecastTimelineState = {
  /** Position on the timeline in frames (hours) since the forecast's first frame. */
  frame: number
  playing: boolean
  metric: HeatmapMetric
  visible: boolean
  setFrame: (frame: number) => void
  play: () => void
  pause: () => void
  setMetric: (metric: HeatmapMetric) => void
  setVisible: (visible: boolean) => void
  reset: () => void
}

const INITIAL = { frame: 0, playing: false, metric: 'risk', visible: true } as const

/**
 * The heatmap and the truck marker draw straight from this store via `subscribe`, so moving
 * the slider or playing never re-renders the map tree; only the controls read it as React state.
 */
export const useForecastTimeline = create<ForecastTimelineState>()((set) => ({
  ...INITIAL,
  setFrame: (frame) => set({ frame }),
  play: () => set({ playing: true }),
  pause: () => set({ playing: false }),
  setMetric: (metric) => set({ metric }),
  setVisible: (visible) => set({ visible }),
  reset: () => set(INITIAL),
}))
