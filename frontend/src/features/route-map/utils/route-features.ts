import type { FeatureCollection, LineString, Point } from 'geojson'

import type { RiskLevel, RouteOption } from '@/types/api'
import { cumulativeMiles, sliceLine } from '@/utils/geo'

export type SegmentLevel = RiskLevel | 'unrated'

export type RouteProperties = { routeId: string }
export type RiskSegmentProperties = { level: SegmentLevel }
export type CheckpointProperties = { index: number; level: SegmentLevel }

export function routeLines(
  routes: readonly RouteOption[],
): FeatureCollection<LineString, RouteProperties> {
  return {
    type: 'FeatureCollection',
    features: routes.map((route) => ({
      type: 'Feature',
      properties: { routeId: route.id },
      geometry: { type: 'LineString', coordinates: route.geometry },
    })),
  }
}

/**
 * The route split into stretches coloured by the checkpoint that covers them. Each
 * checkpoint covers half the distance to each neighbour, the same way the backend counts
 * miles per risk level; neighbouring stretches at the same level are merged.
 */
export function riskSegments(
  route: RouteOption,
): FeatureCollection<LineString, RiskSegmentProperties> {
  const { geometry, checkpoints, summary } = route
  const cumulative = cumulativeMiles(geometry)
  const lineMiles = cumulative.at(-1) ?? 0
  // Checkpoint miles follow the provider's distance; the drawn line may measure slightly
  // differently, so scale between the two.
  const scale = summary.distance_miles > 0 ? lineMiles / summary.distance_miles : 0

  const stretches: { level: SegmentLevel; from: number; to: number }[] = []
  checkpoints.forEach((checkpoint, index) => {
    const previous = checkpoints[index - 1]
    const next = checkpoints[index + 1]
    const from = previous ? (previous.mile + checkpoint.mile) / 2 : 0
    const to = next ? (checkpoint.mile + next.mile) / 2 : summary.distance_miles
    const level = checkpoint.risk?.level ?? 'unrated'
    const last = stretches.at(-1)
    if (last && last.level === level) last.to = to
    else if (to > from) stretches.push({ level, from, to })
  })

  return {
    type: 'FeatureCollection',
    features: stretches.map(({ level, from, to }) => ({
      type: 'Feature',
      properties: { level },
      geometry: {
        type: 'LineString',
        coordinates: sliceLine(geometry, cumulative, from * scale, to * scale),
      },
    })),
  }
}

export function checkpointPoints(
  route: RouteOption,
): FeatureCollection<Point, CheckpointProperties> {
  return {
    type: 'FeatureCollection',
    features: route.checkpoints.map((checkpoint, index) => ({
      type: 'Feature',
      properties: { index, level: checkpoint.risk?.level ?? 'unrated' },
      geometry: {
        type: 'Point',
        coordinates: [checkpoint.location.lng, checkpoint.location.lat],
      },
    })),
  }
}
