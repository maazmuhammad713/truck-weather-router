import type { ComponentPropsWithRef } from 'react'

import { cx } from '@/utils/cx'

import styles from './Input.module.css'

type InputProps = ComponentPropsWithRef<'input'> & {
  invalid?: boolean
}

export function Input({ invalid = false, className, ...props }: InputProps) {
  return (
    <input className={cx(styles.input, className)} aria-invalid={invalid || undefined} {...props} />
  )
}
