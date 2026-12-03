import type { CSSProperties } from 'react'

import { RISK_LEVELS, RISK_STYLES } from '@/utils/risk'

import styles from './RiskLegend.module.css'

export function RiskLegend() {
  return (
    <ul className={styles.legend} aria-label="Risk levels">
      {RISK_LEVELS.map((level) => (
        <li
          key={level}
          className={styles.item}
          style={{ '--risk-color': RISK_STYLES[level].hex } as CSSProperties}
        >
          <span className={styles.swatch} aria-hidden="true" />
          {RISK_STYLES[level].label}
        </li>
      ))}
    </ul>
  )
}
