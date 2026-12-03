import type { CorridorForecast } from '@/types/api'

import { type ColorScale, type HeatmapMetric, lutOffset } from './color-scales'

type Corner = [number, number]

/**
 * The corridor forecast laid out for drawing: cells on a regular lattice, values in flat
 * typed arrays. Built once per forecast so that drawing a frame allocates nothing.
 */
export type HeatmapGrid = {
  columns: number
  rows: number
  /** Canvas rows. Spaced evenly in Web Mercator so the image lines up with the map. */
  pixelRows: number
  /** Grid row (from the top) drawn in each canvas row. */
  rowOfPixel: Int32Array
  /** Index into the forecast's cells for each grid position, or -1 for none. */
  cellAt: Int32Array
  cellCount: number
  /** Top-left, top-right, bottom-right, bottom-left, as `[lng, lat]`. */
  corners: [Corner, Corner, Corner, Corner]
  /** Epoch milliseconds of each frame. */
  times: number[]
  /** Per metric: value of cell `c` at frame `t` is at `t * cellCount + c`; NaN if unknown. */
  values: Record<HeatmapMetric, Float32Array>
}

const SERIES = {
  risk: 'level',
  wind: 'wind_mph',
  rain: 'rain_in_per_hr',
  snow: 'snow_in_per_hr',
} as const satisfies Record<HeatmapMetric, keyof CorridorForecast['frames']>

// Each grid row spans at least this many canvas rows, so the Mercator mapping stays smooth.
const PIXELS_PER_ROW = 3

const mercatorY = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))
const latitudeOf = (y: number) => (Math.atan(Math.exp(y)) * 360) / Math.PI - 90

function flatten(frames: (number | null)[][], cellCount: number): Float32Array {
  const values = new Float32Array(frames.length * cellCount).fill(Number.NaN)
  frames.forEach((frame, t) => {
    frame.forEach((value, c) => {
      if (value !== null) values[t * cellCount + c] = value
    })
  })
  return values
}

export function buildHeatmapGrid(forecast: CorridorForecast): HeatmapGrid | null {
  const step = forecast.cell_size_degrees
  const cells = forecast.cells
  if (cells.length === 0 || forecast.times.length === 0 || step <= 0) return null

  const lngs = cells.map((cell) => cell[0] ?? 0)
  const lats = cells.map((cell) => cell[1] ?? 0)
  const west = Math.min(...lngs)
  const east = Math.max(...lngs)
  const south = Math.min(...lats)
  const north = Math.max(...lats)
  const columns = Math.round((east - west) / step) + 1
  const rows = Math.round((north - south) / step) + 1

  const cellAt = new Int32Array(columns * rows).fill(-1)
  cells.forEach((_, index) => {
    const column = Math.round(((lngs[index] ?? 0) - west) / step)
    const row = Math.round((north - (lats[index] ?? 0)) / step)
    cellAt[row * columns + column] = index
  })

  const top = north + step / 2
  const bottom = south - step / 2
  const left = west - step / 2
  const right = east + step / 2
  const pixelRows = rows * PIXELS_PER_ROW
  const yTop = mercatorY(top)
  const yBottom = mercatorY(bottom)
  const rowOfPixel = new Int32Array(pixelRows)
  for (let pixel = 0; pixel < pixelRows; pixel += 1) {
    const lat = latitudeOf(yTop - ((pixel + 0.5) / pixelRows) * (yTop - yBottom))
    rowOfPixel[pixel] = Math.min(Math.max(Math.floor((top - lat) / step), 0), rows - 1)
  }

  const cellCount = cells.length
  return {
    columns,
    rows,
    pixelRows,
    rowOfPixel,
    cellAt,
    cellCount,
    corners: [
      [left, top],
      [right, top],
      [right, bottom],
      [left, bottom],
    ],
    times: forecast.times.map((time) => Date.parse(time)),
    values: {
      risk: flatten(forecast.frames[SERIES.risk], cellCount),
      wind: flatten(forecast.frames[SERIES.wind], cellCount),
      rain: flatten(forecast.frames[SERIES.rain], cellCount),
      snow: flatten(forecast.frames[SERIES.snow], cellCount),
    },
  }
}

/** A cell's value at a fractional frame index, blending the two nearest hours. */
export function valueAt(
  grid: HeatmapGrid,
  metric: HeatmapMetric,
  frame: number,
  cell: number,
): number {
  const last = grid.times.length - 1
  const clamped = Math.min(Math.max(frame, 0), last)
  const before = Math.floor(clamped)
  const after = Math.min(before + 1, last)
  const t = clamped - before
  const series = grid.values[metric]
  const a = series[before * grid.cellCount + cell] ?? Number.NaN
  const b = series[after * grid.cellCount + cell] ?? Number.NaN
  if (Number.isNaN(a)) return t >= 0.5 ? b : Number.NaN
  if (Number.isNaN(b)) return t < 0.5 ? a : Number.NaN
  return a + (b - a) * t
}

/** Scratch buffers reused across frames. */
export type HeatmapBuffers = { cells: Uint8ClampedArray; pixels: Uint8ClampedArray }

export function createBuffers(grid: HeatmapGrid): HeatmapBuffers {
  return {
    cells: new Uint8ClampedArray(grid.columns * grid.rows * 4),
    pixels: new Uint8ClampedArray(grid.columns * grid.pixelRows * 4),
  }
}

/**
 * Writes one frame as RGBA into `buffers.pixels` (columns × pixelRows). Transparent cells
 * take a neighbour's colour at zero alpha so linear filtering on the GPU fades edges out
 * instead of darkening them.
 */
export function renderFrame(
  grid: HeatmapGrid,
  metric: HeatmapMetric,
  colorScale: ColorScale,
  frame: number,
  buffers: HeatmapBuffers,
): void {
  const { columns, rows, cellAt } = grid
  const { cells, pixels } = buffers

  for (let index = 0; index < columns * rows; index += 1) {
    const cell = cellAt[index] ?? -1
    const value = cell < 0 ? Number.NaN : valueAt(grid, metric, frame, cell)
    const out = index * 4
    if (Number.isNaN(value)) {
      cells[out + 3] = 0
    } else {
      const offset = lutOffset(colorScale, value)
      cells[out] = colorScale.lut[offset] ?? 0
      cells[out + 1] = colorScale.lut[offset + 1] ?? 0
      cells[out + 2] = colorScale.lut[offset + 2] ?? 0
      cells[out + 3] = colorScale.lut[offset + 3] ?? 0
    }
  }

  bleedIntoTransparent(cells, columns, rows)

  for (let pixel = 0; pixel < grid.pixelRows; pixel += 1) {
    const row = grid.rowOfPixel[pixel] ?? 0
    pixels.set(cells.subarray(row * columns * 4, (row + 1) * columns * 4), pixel * columns * 4)
  }
}

function bleedIntoTransparent(cells: Uint8ClampedArray, columns: number, rows: number): void {
  const stride = columns * 4
  const opaque = (offset: number) => (cells[offset + 3] ?? 0) > 0

  for (let row = 0; row < rows; row += 1) {
    for (let column = 0; column < columns; column += 1) {
      const out = row * stride + column * 4
      if (opaque(out)) continue
      let source = -1
      if (column > 0 && opaque(out - 4)) source = out - 4
      else if (column < columns - 1 && opaque(out + 4)) source = out + 4
      else if (row > 0 && opaque(out - stride)) source = out - stride
      else if (row < rows - 1 && opaque(out + stride)) source = out + stride
      if (source >= 0) {
        cells[out] = cells[source] ?? 0
        cells[out + 1] = cells[source + 1] ?? 0
        cells[out + 2] = cells[source + 2] ?? 0
      }
    }
  }
}
