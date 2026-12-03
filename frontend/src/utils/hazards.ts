import type { HazardKind, HazardReading } from '@/types/api'

export const HAZARD_LABELS: Record<HazardKind, string> = {
  wind: 'Wind',
  rain: 'Rain',
  snow: 'Snow',
}

export function formatHazardValue(hazard: HazardKind, value: number): string {
  return hazard === 'wind' ? `${Math.round(value)} mph` : `${value.toFixed(2)} in/hr`
}

/** e.g. "Wind 40 mph, raised by the load". */
export function describeDriver({ hazard, value, raised_by_load }: HazardReading): string {
  const reading = `${HAZARD_LABELS[hazard]} ${formatHazardValue(hazard, value)}`
  return raised_by_load ? `${reading}, raised by the load` : reading
}
