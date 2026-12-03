import { cx } from '@/utils/cx'

import styles from './Spinner.module.css'

type SpinnerProps = {
  size?: 'sm' | 'md'
  /** Announced to screen readers. Pass `null` when surrounding text already says it. */
  label?: string | null
}

export function Spinner({ size = 'md', label = 'Loading' }: SpinnerProps) {
  const circle = <span className={cx(styles.spinner, styles[size])} aria-hidden="true" />
  if (label === null) return circle
  return (
    <span role="status" className={styles.wrapper}>
      {circle}
      <span className="visually-hidden">{label}</span>
    </span>
  )
}
