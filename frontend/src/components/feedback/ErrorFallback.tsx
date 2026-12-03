import type { FallbackProps } from 'react-error-boundary'

import { Button } from '@/components/ui/Button'

import styles from './ErrorFallback.module.css'

export function ErrorFallback({ resetErrorBoundary }: FallbackProps) {
  return (
    <div className={styles.fallback} role="alert">
      <h2 className={styles.title}>Something went wrong</h2>
      <p className={styles.text}>
        An unexpected error stopped the page. Your inputs were not sent.
      </p>
      <Button onClick={resetErrorBoundary}>Try again</Button>
    </div>
  )
}
