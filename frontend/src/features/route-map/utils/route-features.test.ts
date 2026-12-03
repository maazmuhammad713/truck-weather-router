import { checkpoint, routeOption } from '@/testing/fixtures/trip-plan'
import { cumulativeMiles } from '@/utils/geo'

import { checkpointPoints, riskSegments, routeLines } from './route-features'

function lengthOf(coordinates: number[][]) {
  return cumulativeMiles(coordinates).at(-1) ?? 0
}

describe('riskSegments', () => {
  it('splits the route halfway between checkpoints and merges equal neighbours', () => {
    const route = routeOption('A', {
      checkpoints: [
        checkpoint(0, 'low'),
        checkpoint(25, 'low'),
        checkpoint(50, 'severe'),
        checkpoint(75, null),
        checkpoint(100, 'low'),
      ],
    })

    const { features } = riskSegments(route)

    expect(features.map((feature) => feature.properties.level)).toEqual([
      'low',
      'severe',
      'unrated',
      'low',
    ])
    // The drawn line is ~99.5 mi while the provider reports 100 mi; stretches are scaled.
    const lineMiles = lengthOf(route.geometry)
    const lengths = features.map((feature) => lengthOf(feature.geometry.coordinates))
    expect(lengths[0]).toBeCloseTo((37.5 / 100) * lineMiles, 1)
    expect(lengths[1]).toBeCloseTo((25 / 100) * lineMiles, 1)
    expect(lengths.reduce((sum, miles) => sum + miles, 0)).toBeCloseTo(lineMiles, 1)
  })

  it('draws a single stretch when every checkpoint agrees', () => {
    const route = routeOption('A', {
      checkpoints: [checkpoint(0, 'high'), checkpoint(100, 'high')],
    })

    expect(riskSegments(route).features).toHaveLength(1)
  })
})

it('makes one line per route, keyed by route id', () => {
  const lines = routeLines([routeOption('A'), routeOption('B')])

  expect(lines.features.map((feature) => feature.properties.routeId)).toEqual(['A', 'B'])
})

it('places checkpoints with their index and level', () => {
  const route = routeOption('A', { checkpoints: [checkpoint(0, 'low'), checkpoint(25, null)] })

  expect(checkpointPoints(route).features.map((feature) => feature.properties)).toEqual([
    { index: 0, level: 'low' },
    { index: 1, level: 'unrated' },
  ])
})
