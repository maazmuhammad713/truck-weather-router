import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { useRouteSelection } from '@/stores/route-selection.store'
import { tripPlan } from '@/testing/fixtures/trip-plan'

import { RouteResults } from './RouteResults'

const card = (name: RegExp) => screen.getByRole('button', { name })

it('summarises each route and marks the recommended one', () => {
  render(<RouteResults plan={tripPlan()} />)

  expect(screen.getByText(/Take route A\./)).toBeVisible()
  const routeA = card(/Route A/)
  expect(within(routeA).getByText('Recommended')).toBeVisible()
  expect(routeA).toHaveTextContent('1 h 40 min')
  expect(routeA).toHaveTextContent('100 mi')
  expect(routeA).toHaveTextContent('Avg risk 0.5 (Moderate)')
  expect(routeA).toHaveAttribute('aria-pressed', 'true')

  const routeB = card(/Route B/)
  expect(within(routeB).getByText('Severe')).toBeVisible()
  expect(within(routeB).getByRole('img')).toHaveAccessibleName(
    'Miles by risk: Low 60 mi, Moderate 20 mi, High 28 mi, Severe 12 mi',
  )
})

it('selects a route on click and shares hover with the map', async () => {
  const user = userEvent.setup()
  render(<RouteResults plan={tripPlan()} />)

  await user.hover(card(/Route B/))
  expect(useRouteSelection.getState().hoveredRouteId).toBe('B')

  await user.click(card(/Route B/))
  expect(card(/Route B/)).toHaveAttribute('aria-pressed', 'true')
  expect(card(/Route A/)).toHaveAttribute('aria-pressed', 'false')

  await user.unhover(card(/Route B/))
  expect(useRouteSelection.getState().hoveredRouteId).toBeNull()
})

it('lists advisories and routes without forecasts', () => {
  const plan = tripPlan({
    recommendation: {
      route_id: 'A',
      reason: 'Only route.',
      advisories: ['The recommended route still includes Severe conditions.'],
    },
  })
  const [first] = plan.routes
  if (first) {
    first.summary = { ...first.summary, worst_level: null, unrated_miles: 30 }
  }

  render(<RouteResults plan={plan} />)

  expect(
    within(screen.getByRole('list', { name: 'Warnings' })).getByRole('listitem'),
  ).toHaveTextContent('still includes Severe')
  expect(card(/Route A/)).toHaveTextContent('No forecast for 30 mi of this route')
})
