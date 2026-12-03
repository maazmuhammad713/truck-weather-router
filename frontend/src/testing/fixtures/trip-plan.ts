import type { Checkpoint, RiskLevel, RouteOption, TripPlan } from '@/types/api'
import { RISK_STYLES } from '@/utils/risk'

export const DENVER = { name: 'Denver, CO, USA', location: { lat: 39.7392, lng: -104.9903 } }
export const CHEYENNE = { name: 'Cheyenne, WY, USA', location: { lat: 41.14, lng: -104.8202 } }

const DEPARTURE = '2026-12-03T13:00:00Z'

export function checkpoint(
  mile: number,
  level: RiskLevel | null,
  overrides: Partial<Checkpoint> = {},
): Checkpoint {
  const wind = level === 'severe' ? 40 : 8
  return {
    mile,
    location: { lat: 39.74 + mile / 69, lng: -104.99 },
    eta: new Date(Date.parse(DEPARTURE) + mile * 60_000).toISOString(),
    covered_miles: 12.5,
    weather:
      level === null
        ? null
        : { wind_mph: wind, gust_mph: wind * 1.5, rain_in_per_hr: 0, snow_in_per_hr: 0 },
    risk:
      level === null
        ? null
        : {
            level,
            score: RISK_STYLES[level].score,
            drivers:
              level === 'low'
                ? []
                : [{ hazard: 'wind', value: wind, level, raised_by_load: level === 'severe' }],
            hazards: [],
          },
    ...overrides,
  }
}

export function routeOption(id: string, overrides: Partial<RouteOption> = {}): RouteOption {
  return {
    id,
    geometry: [
      [-104.99, 39.74],
      [-104.99, 40.46],
      [-104.99, 41.18],
    ],
    summary: {
      distance_miles: 100,
      duration_seconds: 6000,
      average_risk: 0.5,
      worst_level: 'moderate',
      miles_by_level: { low: 75, moderate: 25, high: 0, severe: 0, no_travel: 0 },
      unrated_miles: 0,
    },
    checkpoints: [
      checkpoint(0, 'low'),
      checkpoint(25, 'low'),
      checkpoint(50, 'moderate'),
      checkpoint(75, 'low'),
      checkpoint(100, 'low'),
    ],
    ...overrides,
  }
}

export function tripPlan(overrides: Partial<TripPlan> = {}): TripPlan {
  return {
    departure_at: DEPARTURE,
    load_lbs: 45_000,
    checkpoint_interval_miles: 25,
    recommendation: {
      route_id: 'A',
      reason: 'Fewest miles in Severe conditions: 0.0 mi vs 12 mi.',
      advisories: [],
    },
    routes: [
      routeOption('A'),
      routeOption('B', {
        geometry: [
          [-104.99, 39.74],
          [-104.5, 40.4],
          [-104.99, 41.18],
        ],
        summary: {
          distance_miles: 120,
          duration_seconds: 7400,
          average_risk: 1.4,
          worst_level: 'severe',
          miles_by_level: { low: 60, moderate: 20, high: 28, severe: 12, no_travel: 0 },
          unrated_miles: 0,
        },
      }),
    ],
    ...overrides,
  }
}
