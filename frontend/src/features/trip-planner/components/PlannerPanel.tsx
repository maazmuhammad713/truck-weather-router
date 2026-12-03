import { RiskLegend } from '@/components/risk/RiskLegend'
import { Card } from '@/components/ui/Card'

import styles from './PlannerPanel.module.css'

export function PlannerPanel() {
  return (
    <div className={styles.panel}>
      <Card>
        <h2 className={styles.heading}>Plan a trip</h2>
        <p className={styles.text}>
          Compare up to three truck routes by the weather each one meets on the way, checked at the
          time the truck reaches every checkpoint.
        </p>
      </Card>
      <RiskLegend />
    </div>
  )
}
