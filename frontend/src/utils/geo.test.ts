import { boundsOf, cumulativeMiles, haversineMiles, pointAtMile, sliceLine } from './geo'

// Due north along a meridian: one degree of latitude is about 69.09 miles.
const NORTHBOUND = [
  [-105, 39],
  [-105, 40],
  [-105, 41],
]

it('measures great-circle distance in miles', () => {
  expect(haversineMiles([-105, 39], [-105, 40])).toBeCloseTo(69.09, 1)
  expect(haversineMiles([-105, 39], [-105, 39])).toBe(0)
})

it('accumulates distance along a line', () => {
  const [start, middle, end] = cumulativeMiles(NORTHBOUND)

  expect(start).toBe(0)
  expect(middle).toBeCloseTo(69.09, 1)
  expect(end).toBeCloseTo(138.19, 1)
})

describe('sliceLine', () => {
  const cumulative = cumulativeMiles(NORTHBOUND)

  it('interpolates both ends and keeps the vertices between them', () => {
    const slice = sliceLine(NORTHBOUND, cumulative, 34.545, 103.635)

    expect(slice).toHaveLength(3)
    expect(slice[0]?.[1]).toBeCloseTo(39.5, 3)
    expect(slice[1]).toEqual([-105, 40])
    expect(slice[2]?.[1]).toBeCloseTo(40.5, 3)
  })

  it('handles a slice inside one segment', () => {
    const slice = sliceLine(NORTHBOUND, cumulative, 10, 20)

    expect(slice).toHaveLength(2)
    expect(haversineMiles(slice[0] ?? [], slice[1] ?? [])).toBeCloseTo(10, 3)
  })

  it('clamps to the ends of the line', () => {
    const slice = sliceLine(NORTHBOUND, cumulative, 0, 500)

    expect(slice[0]).toEqual([-105, 39])
    expect(slice.at(-1)).toEqual([-105, 41])
  })

  it.each([
    [20, 10],
    [10, 10],
  ])('is empty for the empty range %d–%d', (from, to) => {
    expect(sliceLine(NORTHBOUND, cumulative, from, to)).toEqual([])
  })
})

it('finds the bounds of several lines', () => {
  expect(
    boundsOf([
      NORTHBOUND,
      [
        [-106, 39.5],
        [-104, 40],
      ],
    ]),
  ).toEqual([
    [-106, 39],
    [-104, 41],
  ])
  expect(boundsOf([])).toBeNull()
})

describe('pointAtMile', () => {
  const line = [
    [0, 0],
    [0, 1],
    [0, 2],
  ]
  const cumulative = cumulativeMiles(line)

  it('interpolates along the line and clamps to its ends', () => {
    const [lng, lat] = pointAtMile(line, cumulative, (cumulative[2] ?? 0) * 0.75)

    expect(lng).toBe(0)
    expect(lat).toBeCloseTo(1.5)
    expect(pointAtMile(line, cumulative, -5)).toEqual([0, 0])
    expect(pointAtMile(line, cumulative, 1e6)).toEqual([0, 2])
  })

  it('handles lines too short to travel along', () => {
    expect(pointAtMile([[3, 4]], [0], 10)).toEqual([3, 4])
    expect(pointAtMile([], [], 10)).toEqual([0, 0])
  })
})
