import type { CSSProperties } from 'react'

import type { RiskLevel } from '@/types/api'
import { RISK_STYLES } from '@/utils/risk'

import styles from './RiskBadge.module.css'

type RiskBadgeProps = {
  level: RiskLevel
}

export function RiskBadge({ level }: RiskBadgeProps) {
  const { label, hex } = RISK_STYLES[level]
  return (
    <span className={styles.badge} style={{ '--risk-color': hex } as CSSProperties}>
      <span className={styles.swatch} aria-hidden="true" />
      {label}
    </span>
  )
}
