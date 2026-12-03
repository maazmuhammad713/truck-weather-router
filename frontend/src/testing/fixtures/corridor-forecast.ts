import type { CorridorForecast } from '@/types/api'

/**
 * Three cells on a 0.5° lattice (the north-east corner has no cell) over three hours from
 * the trip fixture's departure.
 */
export function corridorForecast(overrides: Partial<CorridorForecast> = {}): CorridorForecast {
  return {
    cell_size_degrees: 0.5,
    cells: [
      [-105, 40],
      [-104.5, 40],
      [-105, 40.5],
    ],
    times: ['2026-12-03T13:00:00Z', '2026-12-03T14:00:00Z', '2026-12-03T15:00:00Z'],
    frames: {
      level: [
        [0, 1, null],
        [2, 3, null],
        [4, 4, 4],
      ],
      wind_mph: [
        [0, 30, 60],
        [10, 40, 60],
        [20, 50, 60],
      ],
      rain_in_per_hr: [
        [0, 0, 0],
        [0, 0.5, 0],
        [0, 1, 0],
      ],
      snow_in_per_hr: [
        [0, 0, 0],
        [0, 0, 0],
        [0, 0, 3],
      ],
    },
    ...overrides,
  }
}
