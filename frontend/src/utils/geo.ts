/** A `[lng, lat]` position, as GeoJSON and the API use. */
export type Position = readonly number[]

const EARTH_RADIUS_MILES = 3958.7613

const toRadians = (degrees: number) => (degrees * Math.PI) / 180

function lngLat(position: Position): [number, number] {
  return [position[0] ?? 0, position[1] ?? 0]
}

export function haversineMiles(a: Position, b: Position): number {
  const [lng1, lat1] = lngLat(a)
  const [lng2, lat2] = lngLat(b)
  const dLat = toRadians(lat2 - lat1)
  const dLng = toRadians(lng2 - lng1)
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRadians(lat1)) * Math.cos(toRadians(lat2)) * Math.sin(dLng / 2) ** 2
  return 2 * EARTH_RADIUS_MILES * Math.asin(Math.min(1, Math.sqrt(h)))
}

/** Distance from the first position to each position. */
export function cumulativeMiles(line: readonly Position[]): number[] {
  const totals: number[] = []
  let total = 0
  line.forEach((position, index) => {
    const previous = line[index - 1]
    if (previous) total += haversineMiles(previous, position)
    totals.push(total)
  })
  return totals
}

function pointAt(line: readonly Position[], cumulative: readonly number[], mile: number) {
  let index = 1
  while (index < line.length - 1 && (cumulative[index] ?? 0) < mile) index += 1
  const [startLng, startLat] = lngLat(line[index - 1] ?? [0, 0])
  const [endLng, endLat] = lngLat(line[index] ?? [0, 0])
  const startMile = cumulative[index - 1] ?? 0
  const span = (cumulative[index] ?? 0) - startMile
  const fraction = span > 0 ? Math.min(Math.max((mile - startMile) / span, 0), 1) : 0
  return {
    index,
    position: [
      startLng + (endLng - startLng) * fraction,
      startLat + (endLat - startLat) * fraction,
    ] as [number, number],
  }
}

/** The position `mile` miles along `line`, clamped to its ends. */
export function pointAtMile(
  line: readonly Position[],
  cumulative: readonly number[],
  mile: number,
): [number, number] {
  if (line.length < 2) return lngLat(line[0] ?? [0, 0])
  return pointAt(line, cumulative, mile).position
}

/** The part of `line` between two distances along it, with interpolated ends. */
export function sliceLine(
  line: readonly Position[],
  cumulative: readonly number[],
  fromMile: number,
  toMile: number,
): [number, number][] {
  if (line.length < 2 || toMile <= fromMile) return []
  const start = pointAt(line, cumulative, fromMile)
  const end = pointAt(line, cumulative, toMile)
  const inner = line
    .slice(start.index, end.index)
    .filter((_, offset) => (cumulative[start.index + offset] ?? 0) > fromMile)
    .map(lngLat)
  return [start.position, ...inner, end.position]
}

export type Bounds = [[number, number], [number, number]]

/** South-west and north-east corners around every position in every line. */
export function boundsOf(lines: readonly (readonly Position[])[]): Bounds | null {
  let west = Infinity
  let south = Infinity
  let east = -Infinity
  let north = -Infinity
  for (const line of lines) {
    for (const position of line) {
      const [lng, lat] = lngLat(position)
      west = Math.min(west, lng)
      east = Math.max(east, lng)
      south = Math.min(south, lat)
      north = Math.max(north, lat)
    }
  }
  return Number.isFinite(west)
    ? [
        [west, south],
        [east, north],
      ]
    : null
}
