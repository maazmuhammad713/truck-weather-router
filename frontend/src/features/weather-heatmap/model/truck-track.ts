import type { RouteOption } from '@/types/api'
import { cumulativeMiles, pointAtMile, type Position } from '@/utils/geo'

/** Where the truck is expected to be, on one route, at every moment of the trip. */
export type TruckTrack = {
  line: readonly Position[]
  cumulative: number[]
  /** Drawn-line miles per provider mile. */
  scale: number
  totalMiles: number
  /** Checkpoint miles and their ETAs (epoch ms), in order. */
  marks: { mile: number; time: number }[]
}

export type TruckState = {
  status: 'waiting' | 'driving' | 'arrived'
  mile: number
  position: [number, number]
}

export function createTruckTrack(route: RouteOption): TruckTrack {
  const cumulative = cumulativeMiles(route.geometry)
  const lineMiles = cumulative.at(-1) ?? 0
  const totalMiles = route.summary.distance_miles
  return {
    line: route.geometry,
    cumulative,
    scale: totalMiles > 0 ? lineMiles / totalMiles : 0,
    totalMiles,
    marks: route.checkpoints.map((checkpoint) => ({
      mile: checkpoint.mile,
      time: Date.parse(checkpoint.eta),
    })),
  }
}

function mileAt(marks: TruckTrack['marks'], time: number): number {
  for (let index = 1; index < marks.length; index += 1) {
    const before = marks[index - 1]
    const after = marks[index]
    if (before && after && time <= after.time) {
      const span = after.time - before.time
      const t = span > 0 ? (time - before.time) / span : 1
      return before.mile + (after.mile - before.mile) * t
    }
  }
  return marks.at(-1)?.mile ?? 0
}

/** The truck's position at `time`, moving at constant speed between checkpoint ETAs. */
export function truckAt(track: TruckTrack, time: number): TruckState {
  const first = track.marks[0]
  const last = track.marks.at(-1)
  const status =
    !first || time < first.time ? 'waiting' : last && time >= last.time ? 'arrived' : 'driving'
  const mile =
    status === 'waiting' ? 0 : status === 'arrived' ? track.totalMiles : mileAt(track.marks, time)
  return {
    status,
    mile,
    position: pointAtMile(track.line, track.cumulative, mile * track.scale),
  }
}

export const HOUR_MS = 3_600_000

/** Timeline frames are one hour apart, starting at `startTime` (epoch ms). */
export const timeAtFrame = (startTime: number, frame: number) => startTime + frame * HOUR_MS
