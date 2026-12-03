const pad = (value: number) => String(value).padStart(2, '0')

/** The `YYYY-MM-DDTHH:mm` local-time string a `datetime-local` input expects. */
export function toDateTimeLocalValue(date: Date): string {
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  )
}

/** The first whole hour strictly after `date`. */
export function nextWholeHour(date: Date): Date {
  const next = new Date(date)
  next.setMinutes(0, 0, 0)
  next.setHours(next.getHours() + 1)
  return next
}
