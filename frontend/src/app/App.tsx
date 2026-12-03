import { AppShell } from '@/components/layout/AppShell'
import { MapView } from '@/components/map/MapView'
import { RiskLegend } from '@/components/risk/RiskLegend'
import { RouteMapLayers } from '@/features/route-map/components/RouteMapLayers'
import { useTripPlan } from '@/features/trip-planner/api/plan-trip'
import { PlannerPanel } from '@/features/trip-planner/components/PlannerPanel'
import { useRouteSelection } from '@/stores/route-selection.store'
import type { TripPlanRequest } from '@/types/api'

import styles from './App.module.css'

export function App() {
  const tripPlan = useTripPlan()
  const resetSelection = useRouteSelection((state) => state.reset)
  const plan = tripPlan.data

  function planTrip(request: TripPlanRequest) {
    resetSelection()
    return tripPlan.mutateAsync(request)
  }

  function retry() {
    if (tripPlan.variables) tripPlan.mutate(tripPlan.variables)
  }

  return (
    <AppShell
      sidebar={
        <PlannerPanel
          onPlan={planTrip}
          onRetry={retry}
          isPlanning={tripPlan.isPending}
          error={tripPlan.error}
          plan={plan}
        />
      }
      main={
        <MapView>
          {plan && (
            <>
              <RouteMapLayers key={tripPlan.submittedAt} plan={plan} />
              <div className={styles.legend}>
                <RiskLegend />
              </div>
            </>
          )}
        </MapView>
      }
    />
  )
}
