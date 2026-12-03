import { AppShell } from '@/components/layout/AppShell'
import { MapView } from '@/components/map/MapView'
import { PlannerPanel } from '@/features/trip-planner/components/PlannerPanel'

export function App() {
  return <AppShell sidebar={<PlannerPanel />} main={<MapView />} />
}
