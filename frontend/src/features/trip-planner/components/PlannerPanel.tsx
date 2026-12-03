import { RiskLegend } from '@/components/risk/RiskLegend'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Spinner } from '@/components/ui/Spinner'
import { ApiError } from '@/lib/api-error'
import type { TripPlan, TripPlanRequest } from '@/types/api'

import { formFieldForError } from '../schemas/trip-form.schema'
import styles from './PlannerPanel.module.css'
import { RouteResults } from './RouteResults'
import { TripForm } from './TripForm'

type PlannerPanelProps = {
  onPlan: (request: TripPlanRequest) => Promise<unknown>
  onRetry: () => void
  isPlanning: boolean
  error: unknown
  plan: TripPlan | undefined
}

const UNEXPECTED_ERROR = 'Something went wrong while planning. Try again.'

// What to change when sending the same request again would fail the same way.
const NEXT_STEPS: Record<string, string> = {
  route_not_found: 'Try a nearby town or a different destination.',
  trip_too_long: 'Plan the trip in shorter legs.',
}

function describeError(error: unknown) {
  if (!(error instanceof ApiError)) return { message: UNEXPECTED_ERROR, retryable: true }
  // A 4xx means the request itself was refused; sending it again won't help (except 429).
  const refused = error.status >= 400 && error.status < 500 && error.status !== 429
  return { message: error.message, hint: NEXT_STEPS[error.code], retryable: !refused }
}

export function PlannerPanel({ onPlan, onRetry, isPlanning, error, plan }: PlannerPanelProps) {
  // Errors about a single input are shown beside that input by the form.
  const panelError = error && !formFieldForError(error) ? describeError(error) : null

  return (
    <div className={styles.panel}>
      <TripForm onPlan={onPlan} isPlanning={isPlanning} />

      {isPlanning && (
        <Card className={styles.status}>
          <Spinner label={null} />
          <p role="status">Finding routes and checking the forecast at every checkpoint…</p>
        </Card>
      )}

      {panelError && !isPlanning && (
        <Card className={styles.error} role="alert">
          <p>{panelError.message}</p>
          {panelError.hint && <p>{panelError.hint}</p>}
          {panelError.retryable && (
            <Button variant="secondary" size="sm" onClick={onRetry}>
              Try again
            </Button>
          )}
        </Card>
      )}

      {plan && !isPlanning && <RouteResults plan={plan} />}

      {!plan && !isPlanning && !panelError && (
        <Card className={styles.intro}>
          <h2 className={styles.heading}>How it works</h2>
          <p className={styles.text}>
            We compare up to three truck routes using the forecast for the hour the truck reaches
            each checkpoint, adjusted for your load. The route with the least severe weather wins;
            travel time breaks ties.
          </p>
          <RiskLegend />
        </Card>
      )}
    </div>
  )
}
