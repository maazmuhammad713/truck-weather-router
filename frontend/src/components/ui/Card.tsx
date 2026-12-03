import type { ComponentPropsWithRef } from 'react'

import { cx } from '@/utils/cx'

import styles from './Card.module.css'

type CardProps = ComponentPropsWithRef<'section'> & {
  /** Raised cards are interactive or selected; flat ones are static content. */
  tone?: 'flat' | 'raised'
}

export function Card({ tone = 'flat', className, ...props }: CardProps) {
  return <section className={cx(styles.card, styles[tone], className)} {...props} />
}
