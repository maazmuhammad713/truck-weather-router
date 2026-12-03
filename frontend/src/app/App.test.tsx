import { QueryClient } from '@tanstack/react-query'
import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { json, mockApi } from '@/testing/api-mock'
import { corridorForecast } from '@/testing/fixtures/corridor-forecast'
import { CHEYENNE, DENVER, tripPlan } from '@/testing/fixtures/trip-plan'
import { FakeMap } from '@/testing/mocks/maplibre'

import { App } from './App'
import { AppProviders } from './providers'

vi.mock('maplibre-gl', () => import('@/testing/mocks/maplibre'))

function renderApp() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  render(
    <AppProviders queryClient={queryClient}>
      <App />
    </AppProviders>,
  )
  act(() => FakeMap.latest().emit('load'))
  return userEvent.setup()
}

async function planDenverToCheyenne(user: ReturnType<typeof userEvent.setup>) {
  mockApi('POST', '/api/v1/weather/corridor/', () => json(corridorForecast()))
  mockApi('GET', '/api/v1/places/', (request) =>
    json(new URL(request.url).searchParams.get('q')?.startsWith('Den') ? [DENVER] : [CHEYENNE]),
  )
  await user.type(screen.getByRole('combobox', { name: 'From' }), 'Denver')
  await user.click(await screen.findByRole('option', { name: DENVER.name }))
  await user.type(screen.getByRole('combobox', { name: 'To' }), 'Cheyenne')
  await user.click(await screen.findByRole('option', { name: CHEYENNE.name }))
  await user.click(screen.getByRole('button', { name: 'Find routes' }))
}

it('explains the app before the first plan', () => {
  renderApp()

  expect(screen.getByRole('heading', { name: 'Truck Weather Router' })).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'How it works' })).toBeVisible()
})

it('plans a trip and shows the routes in the list and on the map', async () => {
  const user = renderApp()
  mockApi('POST', '/api/v1/trips/plan/', () => json(tripPlan()))

  await planDenverToCheyenne(user)

  expect(await screen.findByRole('button', { name: /Route A/ })).toHaveAttribute(
    'aria-pressed',
    'true',
  )
  expect(screen.getByRole('button', { name: /Route B/ })).toBeVisible()
  expect(FakeMap.latest().layerIds()).toContain('route-risk')
  expect(await screen.findByRole('group', { name: 'Weather layer' })).toBeVisible()
  expect(FakeMap.latest().layerIds()).toContain('weather-heatmap')
  expect(screen.queryByRole('heading', { name: 'How it works' })).not.toBeInTheDocument()
})

it('explains a trip that cannot be routed and what to change', async () => {
  const user = renderApp()
  mockApi('POST', '/api/v1/trips/plan/', () =>
    json(
      {
        error: {
          code: 'route_not_found',
          message: 'No truck route connects these places.',
          details: {},
        },
      },
      404,
    ),
  )

  await planDenverToCheyenne(user)

  const alert = await screen.findByRole('alert')
  expect(alert).toHaveTextContent('No truck route connects these places.')
  expect(alert).toHaveTextContent('Try a nearby town or a different destination.')
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument()
})

it('offers a retry when the server fails', async () => {
  const user = renderApp()
  mockApi('POST', '/api/v1/trips/plan/', () =>
    json(
      {
        error: {
          code: 'provider_error',
          message: 'An upstream service returned an unexpected response.',
          details: {},
        },
      },
      500,
    ),
  )

  await planDenverToCheyenne(user)

  expect(await screen.findByRole('alert')).toHaveTextContent('unexpected response')

  mockApi('POST', '/api/v1/trips/plan/', () => json(tripPlan()))
  await user.click(screen.getByRole('button', { name: 'Try again' }))

  expect(await screen.findByRole('button', { name: /Route A/ })).toBeVisible()
})

it('recovers from a render error', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  let broken = true
  function Fragile() {
    if (broken) throw new Error('boom')
    return <p>Recovered</p>
  }

  render(
    <AppProviders queryClient={new QueryClient()}>
      <Fragile />
    </AppProviders>,
  )
  expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong')

  broken = false
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

  expect(screen.getByText('Recovered')).toBeInTheDocument()
})
