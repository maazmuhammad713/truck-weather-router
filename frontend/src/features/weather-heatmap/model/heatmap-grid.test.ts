import { corridorForecast } from '@/testing/fixtures/corridor-forecast'

import { COLOR_SCALES, lutOffset } from './color-scales'
import {
  buildHeatmapGrid,
  createBuffers,
  type HeatmapGrid,
  renderFrame,
  valueAt,
} from './heatmap-grid'

function grid(): HeatmapGrid {
  const built = buildHeatmapGrid(corridorForecast())
  if (!built) throw new Error('Expected a grid')
  return built
}

function lutColour(metric: 'risk' | 'wind', value: number): number[] {
  const offset = lutOffset(COLOR_SCALES[metric], value)
  return [...COLOR_SCALES[metric].lut.subarray(offset, offset + 4)]
}

describe('buildHeatmapGrid', () => {
  it('lays cells out on a lattice, north at the top', () => {
    const built = grid()

    expect(built.columns).toBe(2)
    expect(built.rows).toBe(2)
    // Row 0 is the northern row: only the north-west cell exists there.
    expect([...built.cellAt]).toEqual([2, -1, 0, 1])
    expect(built.corners).toEqual([
      [-105.25, 40.75],
      [-104.25, 40.75],
      [-104.25, 39.75],
      [-105.25, 39.75],
    ])
    expect(built.times).toEqual([
      Date.parse('2026-12-03T13:00:00Z'),
      Date.parse('2026-12-03T14:00:00Z'),
      Date.parse('2026-12-03T15:00:00Z'),
    ])
  })

  it('spaces canvas rows in Mercator, from the top row to the bottom', () => {
    const built = grid()

    expect(built.pixelRows).toBe(6)
    expect([...built.rowOfPixel]).toEqual([0, 0, 0, 1, 1, 1])
  })

  it('stores missing values as NaN', () => {
    const built = grid()

    expect(built.values.risk[2]).toBeNaN()
    expect(built.values.wind[2]).toBe(60)
  })

  it('returns null when there is nothing to draw', () => {
    expect(buildHeatmapGrid(corridorForecast({ cells: [] }))).toBeNull()
    expect(buildHeatmapGrid(corridorForecast({ times: [] }))).toBeNull()
    expect(buildHeatmapGrid(corridorForecast({ cell_size_degrees: 0 }))).toBeNull()
  })
})

describe('valueAt', () => {
  it('blends between hours and clamps to the timeline', () => {
    const built = grid()

    expect(valueAt(built, 'wind', 0, 0)).toBe(0)
    expect(valueAt(built, 'wind', 0.5, 0)).toBe(5)
    expect(valueAt(built, 'wind', 1.25, 1)).toBeCloseTo(42.5)
    expect(valueAt(built, 'wind', -3, 0)).toBe(0)
    expect(valueAt(built, 'wind', 9, 0)).toBe(20)
  })

  it('switches between known and unknown values half way', () => {
    const built = grid()

    expect(valueAt(built, 'risk', 1.4, 2)).toBeNaN()
    expect(valueAt(built, 'risk', 1.6, 2)).toBe(4)
    const unknownLater = buildHeatmapGrid(
      corridorForecast({
        frames: {
          ...corridorForecast().frames,
          level: [
            [1, 1, 1],
            [null, 1, 1],
            [1, 1, 1],
          ],
        },
      }),
    )
    if (!unknownLater) throw new Error('Expected a grid')
    expect(valueAt(unknownLater, 'risk', 0.4, 0)).toBe(1)
    expect(valueAt(unknownLater, 'risk', 0.6, 0)).toBeNaN()
  })
})

describe('renderFrame', () => {
  it('colours each cell and repeats grid rows down the canvas', () => {
    const built = grid()
    const buffers = createBuffers(built)

    renderFrame(built, 'wind', COLOR_SCALES.wind, 0, buffers)

    const pixel = (row: number, column: number) => {
      const offset = (row * built.columns + column) * 4
      return [...buffers.pixels.subarray(offset, offset + 4)]
    }
    expect(pixel(0, 0)).toEqual(lutColour('wind', 60))
    expect(pixel(2, 0)).toEqual(lutColour('wind', 60))
    // Calm air is fully transparent, tinted like its neighbour for filtering.
    expect(pixel(3, 0)).toEqual([...lutColour('wind', 30).slice(0, 3), 0])
    expect(pixel(5, 1)).toEqual(lutColour('wind', 30))
  })

  it('gives empty cells a neighbour colour at zero alpha so edges fade cleanly', () => {
    const built = grid()
    const buffers = createBuffers(built)

    renderFrame(built, 'risk', COLOR_SCALES.risk, 0, buffers)

    // The north-east cell has no data; the north-west cell (risk unknown at frame 0) neither,
    // so it borrows from the cell below it.
    const northEast = [...buffers.pixels.subarray(4, 8)]
    expect(northEast[3]).toBe(0)
    const northWest = [...buffers.pixels.subarray(0, 4)]
    expect(northWest).toEqual([...lutColour('risk', 0).slice(0, 3), 0])
    expect(northEast).toEqual([...lutColour('risk', 1).slice(0, 3), 0])
  })

  it('leaves cells with no coloured neighbour fully clear', () => {
    const built = buildHeatmapGrid(
      corridorForecast({
        cells: [[-105, 40]],
        frames: {
          level: [[null]],
          wind_mph: [[null]],
          rain_in_per_hr: [[null]],
          snow_in_per_hr: [[null]],
        },
        times: ['2026-12-03T13:00:00Z'],
      }),
    )
    if (!built) throw new Error('Expected a grid')
    const buffers = createBuffers(built)

    renderFrame(built, 'risk', COLOR_SCALES.risk, 0, buffers)

    expect([...buffers.pixels]).toEqual(Array.from({ length: 12 }, () => 0))
  })
})
