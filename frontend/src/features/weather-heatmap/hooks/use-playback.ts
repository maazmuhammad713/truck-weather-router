import { useEffect } from 'react'

import { useForecastTimeline } from '../stores/forecast-timeline.store'

/** Forecast hours shown per second of playback. */
export const HOURS_PER_SECOND = 2

/** Advances the timeline while it is playing, pausing on the last frame. */
export function usePlayback(lastFrame: number): void {
  const playing = useForecastTimeline((state) => state.playing)

  useEffect(() => {
    if (!playing) return
    let previous: number | null = null
    let request = requestAnimationFrame(function step(now) {
      const { frame, setFrame, pause } = useForecastTimeline.getState()
      const elapsedSeconds = previous === null ? 0 : (now - previous) / 1000
      previous = now
      const next = Math.min(frame + elapsedSeconds * HOURS_PER_SECOND, lastFrame)
      setFrame(next)
      if (next >= lastFrame) pause()
      else request = requestAnimationFrame(step)
    })
    return () => cancelAnimationFrame(request)
  }, [playing, lastFrame])
}
