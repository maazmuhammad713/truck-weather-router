import { routeOption } from '@/testing/fixtures/trip-plan'

import { createTruckTrack, timeAtFrame, truckAt } from './truck-track'

const DEPARTURE = Date.parse('2026-12-03T13:00:00Z')
const MINUTE = 60_000

it('waits at the origin before departure', () => {
  const truck = truckAt(createTruckTrack(routeOption('A')), DEPARTURE - MINUTE)

  expect(truck).toEqual({ status: 'waiting', mile: 0, position: [-104.99, 39.74] })
})

it('moves between checkpoints at their pace', () => {
  // The fixture reaches mile N at N minutes after departure.
  const truck = truckAt(createTruckTrack(routeOption('A')), DEPARTURE + 60 * MINUTE)

  expect(truck.status).toBe('driving')
  expect(truck.mile).toBeCloseTo(60)
  expect(truck.position[0]).toBeCloseTo(-104.99)
  expect(truck.position[1]).toBeGreaterThan(40.46)
  expect(truck.position[1]).toBeLessThan(41.18)
})

it('arrives at the destination after the last checkpoint', () => {
  const truck = truckAt(createTruckTrack(routeOption('A')), DEPARTURE + 3 * 60 * MINUTE)

  expect(truck.status).toBe('arrived')
  expect(truck.mile).toBe(100)
  expect(truck.position[1]).toBeCloseTo(41.18)
})

it('copes with routes that have no checkpoints or no distance', () => {
  const empty = createTruckTrack(
    routeOption('A', {
      checkpoints: [],
      summary: { ...routeOption('A').summary, distance_miles: 0 },
    }),
  )

  expect(empty.scale).toBe(0)
  expect(truckAt(empty, DEPARTURE).status).toBe('waiting')
})

it('stays put between checkpoints with the same ETA', () => {
  const eta = new Date(DEPARTURE).toISOString()
  const route = routeOption('A')
  const track = createTruckTrack({
    ...route,
    checkpoints: route.checkpoints.map((checkpoint) => ({ ...checkpoint, eta })),
  })

  expect(truckAt(track, DEPARTURE).status).toBe('arrived')
})

it('turns timeline frames into hours after the start', () => {
  expect(timeAtFrame(DEPARTURE, 1.5)).toBe(DEPARTURE + 90 * MINUTE)
})
