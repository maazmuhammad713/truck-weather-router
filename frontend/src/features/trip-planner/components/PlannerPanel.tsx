import { RiskLegend } from '@/components/risk/RiskLegend'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Spinner } from '@/components/ui/Spinner'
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

export function PlannerPanel({ onPlan, onRetry, isPlanning, error, plan }: PlannerPanelProps) {
  // Errors about a single input are shown beside that input by the form.
  const panelError =
    error && !formFieldForError(error)
      ? { message: error instanceof Error ? error.message : UNEXPECTED_ERROR }
      : null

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
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Try again
          </Button>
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
