import { Button } from '@/components/ui/Button'
import { SegmentedControl, type SegmentedOption } from '@/components/ui/SegmentedControl'
import { formatDateTime, formatMiles } from '@/utils/format'

import type { HeatmapMetric } from '../model/color-scales'
import { timeAtFrame, truckAt, type TruckTrack } from '../model/truck-track'
import { useForecastTimeline } from '../stores/forecast-timeline.store'
import { usePlayback } from '../hooks/use-playback'

import styles from './ForecastTimeline.module.css'
import { MetricLegend } from './MetricLegend'

const METRIC_OPTIONS: readonly SegmentedOption<HeatmapMetric>[] = [
  { value: 'risk', label: 'Risk' },
  { value: 'wind', label: 'Wind' },
  { value: 'rain', label: 'Rain' },
  { value: 'snow', label: 'Snow' },
]

export type OverlayStatus = 'loading' | 'ready' | 'unavailable'

type ForecastTimelineProps = {
  /** Epoch milliseconds of frame 0. */
  startTime: number
  lastFrame: number
  track: TruckTrack | null
  overlay: OverlayStatus
  onRetryOverlay: () => void
}

function describeTruck(track: TruckTrack, time: number): string {
  const truck = truckAt(track, time)
  if (truck.status === 'waiting') return 'Truck waiting to depart'
  if (truck.status === 'arrived') return 'Truck has arrived'
  return `Truck at ${formatMiles(truck.mile)} of ${formatMiles(track.totalMiles)}`
}

/** Scrubs and plays the forecast hours; the heatmap and truck follow without re-rendering. */
export function ForecastTimeline({
  startTime,
  lastFrame,
  track,
  overlay,
  onRetryOverlay,
}: ForecastTimelineProps) {
  const { frame, playing, metric, visible, setFrame, play, pause, setMetric, setVisible } =
    useForecastTimeline()
  usePlayback(lastFrame)

  const time = new Date(timeAtFrame(startTime, frame)).toISOString()
  const timeLabel = formatDateTime(time)

  function togglePlayback() {
    if (playing) {
      pause()
      return
    }
    if (frame >= lastFrame) setFrame(0)
    play()
  }

  return (
    <section className={styles.panel} aria-label="Forecast timeline">
      <div className={styles.row}>
        <Button variant="secondary" size="sm" onClick={togglePlayback} className={styles.play}>
          {playing ? 'Pause' : 'Play'}
        </Button>
        <p className={styles.time}>
          <strong>{timeLabel}</strong>
          <span className={styles.offset}>+{Math.floor(frame)} h</span>
        </p>
        <label className={styles.toggle}>
          <input
            type="checkbox"
            checked={visible}
            onChange={(event) => setVisible(event.target.checked)}
            disabled={overlay !== 'ready'}
          />
          Weather
        </label>
      </div>

      <input
        type="range"
        className={styles.slider}
        min={0}
        max={lastFrame}
        step={0.1}
        value={frame}
        aria-label="Forecast time"
        aria-valuetext={timeLabel}
        onChange={(event) => {
          pause()
          setFrame(Number(event.target.value))
        }}
      />

      {overlay === 'ready' && (
        <div className={styles.row}>
          <SegmentedControl
            label="Weather layer"
            options={METRIC_OPTIONS}
            value={metric}
            onChange={setMetric}
          />
          <div className={styles.legend}>
            <MetricLegend metric={metric} />
          </div>
        </div>
      )}

      <div className={styles.status}>
        {/* Announced when the overlay changes state; the truck line updates every frame
            during playback and stays out of the live region. */}
        <p role="status">
          {overlay === 'loading' && 'Loading the weather overlay…'}
          {overlay === 'unavailable' && (
            <>
              Weather overlay unavailable.{' '}
              <button type="button" className={styles.link} onClick={onRetryOverlay}>
                Retry
              </button>
            </>
          )}
        </p>
        {track && <p>{describeTruck(track, timeAtFrame(startTime, frame))}</p>}
      </div>
    </section>
  )
}
