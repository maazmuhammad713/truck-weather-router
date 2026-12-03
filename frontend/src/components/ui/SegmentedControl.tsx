import { useId } from 'react'

import styles from './SegmentedControl.module.css'

export type SegmentedOption<T extends string | number> = {
  value: T
  label: string
}

type SegmentedControlProps<T extends string | number> = {
  label: string
  options: readonly SegmentedOption<T>[]
  value: T
  onChange: (value: T) => void
  name?: string
}

/** A row of mutually exclusive choices, built on native radios for keyboard and screen readers. */
export function SegmentedControl<T extends string | number>({
  label,
  options,
  value,
  onChange,
  name,
}: SegmentedControlProps<T>) {
  const generatedName = useId()
  const groupName = name ?? generatedName

  return (
    <fieldset className={styles.group}>
      <legend className={styles.legend}>{label}</legend>
      <div className={styles.options}>
        {options.map((option) => (
          <label key={option.value} className={styles.option}>
            <input
              type="radio"
              className={styles.input}
              name={groupName}
              value={option.value}
              checked={option.value === value}
              onChange={() => onChange(option.value)}
            />
            <span className={styles.text}>{option.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}
