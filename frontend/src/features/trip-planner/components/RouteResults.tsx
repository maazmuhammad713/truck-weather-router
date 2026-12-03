import { Card } from '@/components/ui/Card'
import { useSelectedRouteId } from '@/stores/route-selection.store'
import type { TripPlan } from '@/types/api'
import { formatDateTime, formatWeight } from '@/utils/format'

import { RouteCard } from './RouteCard'
import styles from './RouteResults.module.css'

export function RouteResults({ plan }: { plan: TripPlan }) {
  const { recommendation, routes } = plan
  const selectedRouteId = useSelectedRouteId(recommendation.route_id)

  return (
    <section className={styles.results} aria-labelledby="results-heading">
      <h2 id="results-heading" className={styles.heading}>
        {routes.length === 1 ? '1 route' : `${routes.length} routes`}
        <span className={styles.context}>
          {' '}
          · departs {formatDateTime(plan.departure_at)} · {formatWeight(plan.load_lbs)}
        </span>
      </h2>

      <Card className={styles.recommendation}>
        <p>
          <strong>Take route {recommendation.route_id}.</strong> {recommendation.reason}
        </p>
        {recommendation.advisories.length > 0 && (
          <ul className={styles.advisories} aria-label="Warnings">
            {recommendation.advisories.map((advisory) => (
              <li key={advisory}>{advisory}</li>
            ))}
          </ul>
        )}
      </Card>

      <ul className={styles.routes} aria-label="Route options">
        {routes.map((route) => (
          <li key={route.id}>
            <RouteCard
              route={route}
              recommended={route.id === recommendation.route_id}
              selected={route.id === selectedRouteId}
            />
          </li>
        ))}
      </ul>
    </section>
  )
}
