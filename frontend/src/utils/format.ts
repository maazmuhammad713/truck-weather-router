/** Whole miles from 10 up; one decimal below that, where the difference matters. */
export function formatMiles(miles: number): string {
  const rounded = miles < 10 ? miles.toFixed(1) : Math.round(miles).toLocaleString('en-US')
  return `${rounded} mi`
}

export function formatDuration(seconds: number): string {
  const totalMinutes = Math.round(seconds / 60)
  const hours = Math.floor(totalMinutes / 60)
  const minutes = totalMinutes % 60
  return hours === 0 ? `${minutes} min` : `${hours} h ${minutes} min`
}

export function formatWeight(pounds: number): string {
  return `${Math.round(pounds).toLocaleString('en-US')} lb`
}

const dateTimeFormats = new Map<string, Intl.DateTimeFormat>()

/** e.g. "Thu 3 Dec, 14:30". `timeZone` defaults to the browser's. */
export function formatDateTime(iso: string, timeZone?: string): string {
  const key = timeZone ?? ''
  let format = dateTimeFormats.get(key)
  if (!format) {
    format = new Intl.DateTimeFormat('en-GB', {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
      hourCycle: 'h23',
      ...(timeZone ? { timeZone } : {}),
    })
    dateTimeFormats.set(key, format)
  }
  return format.format(new Date(iso))
}
