import type { RouteSummary } from '@/types/api'
import { formatMiles } from '@/utils/format'
import { RISK_LEVELS, RISK_STYLES } from '@/utils/risk'

import styles from './RiskBar.module.css'

const UNRATED_COLOUR = '#c3c9d2'

type Segment = { key: string; label: string; miles: number; colour: string }

function segmentsOf(summary: RouteSummary): Segment[] {
  const rated = RISK_LEVELS.map((level) => ({
    key: level,
    label: RISK_STYLES[level].label,
    miles: summary.miles_by_level[level],
    colour: RISK_STYLES[level].hex,
  }))
  const unrated = {
    key: 'unrated',
    label: 'No data',
    miles: summary.unrated_miles,
    colour: UNRATED_COLOUR,
  }
  return [...rated, unrated].filter((segment) => segment.miles > 0)
}

/** Share of the route's miles at each risk level, left (Low) to right (No Travel). */
export function RiskBar({ summary }: { summary: RouteSummary }) {
  const segments = segmentsOf(summary)
  const total = segments.reduce((sum, segment) => sum + segment.miles, 0)
  const description = segments
    .map((segment) => `${segment.label} ${formatMiles(segment.miles)}`)
    .join(', ')

  return (
    <div className={styles.bar} role="img" aria-label={`Miles by risk: ${description}`}>
      {segments.map((segment) => (
        <span
          key={segment.key}
          className={styles.segment}
          style={{ flexGrow: segment.miles / total, background: segment.colour }}
          title={`${segment.label}: ${formatMiles(segment.miles)}`}
        />
      ))}
    </div>
  )
}
