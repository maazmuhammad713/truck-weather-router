import { RiskBadge } from '@/components/risk/RiskBadge'
import { useRouteSelection } from '@/stores/route-selection.store'
import type { RouteOption } from '@/types/api'
import { cx } from '@/utils/cx'
import { formatDuration, formatMiles } from '@/utils/format'
import { RISK_STYLES, riskLevelForScore } from '@/utils/risk'

import { RiskBar } from './RiskBar'
import styles from './RouteCard.module.css'

type RouteCardProps = {
  route: RouteOption
  recommended: boolean
  selected: boolean
}

export function RouteCard({ route, recommended, selected }: RouteCardProps) {
  const hovered = useRouteSelection((state) => state.hoveredRouteId === route.id)
  const selectRoute = useRouteSelection((state) => state.selectRoute)
  const hoverRoute = useRouteSelection((state) => state.hoverRoute)
  const { summary } = route
  const averageLevel = RISK_STYLES[riskLevelForScore(summary.average_risk)].label

  return (
    <button
      type="button"
      className={cx(styles.card, selected && styles.selected, hovered && styles.hovered)}
      aria-pressed={selected}
      onClick={() => selectRoute(route.id)}
      onMouseEnter={() => hoverRoute(route.id)}
      onMouseLeave={() => hoverRoute(null)}
      onFocus={() => hoverRoute(route.id)}
      onBlur={() => hoverRoute(null)}
    >
      <span className={styles.header}>
        <span className={styles.name}>Route {route.id}</span>
        {recommended && <span className={styles.recommended}>Recommended</span>}
        <span className={styles.worst}>
          {summary.worst_level ? (
            <>
              <span className="visually-hidden">Worst conditions: </span>
              <RiskBadge level={summary.worst_level} />
            </>
          ) : (
            <span className={styles.muted}>No forecast</span>
          )}
        </span>
      </span>
      <span className={styles.stats}>
        <span>{formatDuration(summary.duration_seconds)}</span>
        <span>{formatMiles(summary.distance_miles)}</span>
        <span>
          Avg risk {summary.average_risk.toFixed(1)} ({averageLevel})
        </span>
      </span>
      <RiskBar summary={summary} />
      {summary.unrated_miles > 0 && (
        <span className={styles.muted}>
          No forecast for {formatMiles(summary.unrated_miles)} of this route
        </span>
      )}
    </button>
  )
}
