import type { CSSProperties } from 'react'

import { RiskLegend } from '@/components/risk/RiskLegend'

import { COLOR_SCALES, cssGradient, type HeatmapMetric } from '../model/color-scales'

import styles from './ForecastTimeline.module.css'

export function MetricLegend({ metric }: { metric: HeatmapMetric }) {
  if (metric === 'risk') return <RiskLegend />
  const scale = COLOR_SCALES[metric]
  return (
    <div className={styles.scale} aria-label={`${scale.label} scale`} role="img">
      <span>{scale.formatValue(scale.min)}</span>
      <span
        className={styles.ramp}
        style={{ '--ramp': cssGradient(scale) } as CSSProperties}
        aria-hidden="true"
      />
      <span>{scale.formatValue(scale.max)}+</span>
    </div>
  )
}
