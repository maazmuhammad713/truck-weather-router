import type { ReactNode } from 'react'

import styles from './Field.module.css'

type FieldProps = {
  label: string
  htmlFor: string
  error?: string | undefined
  hint?: string
  children: ReactNode
}

export function Field({ label, htmlFor, error, hint, children }: FieldProps) {
  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor={htmlFor}>
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${htmlFor}-error`} className={styles.error}>
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${htmlFor}-hint`} className={styles.hint}>
            {hint}
          </p>
        )
      )}
    </div>
  )
}
