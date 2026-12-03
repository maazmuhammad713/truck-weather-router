import { tripPlan, routeOption } from '@/testing/fixtures/trip-plan'

import { corridorRequest, FORECAST_HOURS } from './corridor-forecast'

it('asks for the whole forecast window around every route', () => {
  const plan = tripPlan()

  expect(corridorRequest(plan)).toEqual({
    paths: plan.routes.map((route) => route.geometry),
    start_at: plan.departure_at,
    hours: FORECAST_HOURS,
    load_lbs: plan.load_lbs,
  })
})

it('thins long routes but keeps both ends', () => {
  const geometry = Array.from({ length: 1001 }, (_, index) => [-105 + index / 1000, 40])
  const [path] = corridorRequest(tripPlan({ routes: [routeOption('A', { geometry })] })).paths

  expect(path).toHaveLength(400)
  expect(path?.[0]).toEqual([-105, 40])
  expect(path?.at(-1)).toEqual([-104, 40])
})
