import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { ApiError } from '@/lib/api-error'
import { json, mockApi } from '@/testing/api-mock'
import { CHEYENNE, DENVER } from '@/testing/fixtures/trip-plan'
import { renderWithQuery } from '@/testing/render'
import type { TripPlanRequest } from '@/types/api'

import { TripForm } from './TripForm'

const NOW = new Date(2026, 11, 3, 12, 20)

function mockPlaces() {
  mockApi('GET', '/api/v1/places/', (request) => {
    const query = new URL(request.url).searchParams.get('q')?.toLowerCase() ?? ''
    return json([DENVER, CHEYENNE].filter((place) => place.name.toLowerCase().startsWith(query)))
  })
}

function renderForm(onPlan = vi.fn<(request: TripPlanRequest) => Promise<unknown>>()) {
  onPlan.mockResolvedValue(undefined)
  renderWithQuery(<TripForm onPlan={onPlan} isPlanning={false} now={() => NOW} />)
  return { onPlan, user: userEvent.setup() }
}

async function choosePlace(user: ReturnType<typeof userEvent.setup>, label: string, text: string) {
  await user.type(screen.getByRole('combobox', { name: label }), text)
  await user.click(await screen.findByRole('option', { name: new RegExp(text) }))
}

it('submits the chosen places, time, load and interval', async () => {
  mockPlaces()
  const { onPlan, user } = renderForm()

  await choosePlace(user, 'From', 'Denver')
  await choosePlace(user, 'To', 'Cheyenne')
  await user.clear(screen.getByLabelText('Load (lb)'))
  await user.type(screen.getByLabelText('Load (lb)'), '52000')
  await user.click(screen.getByRole('radio', { name: '10 mi' }))
  await user.click(screen.getByRole('button', { name: 'Find routes' }))

  await waitFor(() => expect(onPlan).toHaveBeenCalledOnce())
  expect(onPlan.mock.calls[0]?.[0]).toEqual({
    origin: DENVER.location,
    destination: CHEYENNE.location,
    departure_at: new Date(2026, 11, 3, 13, 0).toISOString(),
    load_lbs: 52_000,
    checkpoint_interval_miles: 10,
  })
})

it('shows what to fix and does not submit invalid input', async () => {
  const { onPlan, user } = renderForm()

  await user.clear(screen.getByLabelText('Load (lb)'))
  await user.click(screen.getByRole('button', { name: 'Find routes' }))

  expect(await screen.findByText('Choose a starting point from the suggestions.')).toBeVisible()
  expect(screen.getByText('Choose a destination from the suggestions.')).toBeVisible()
  expect(screen.getByText('Enter the load weight in pounds.')).toBeVisible()
  expect(screen.getByRole('combobox', { name: 'From' })).toHaveAttribute('aria-invalid', 'true')
  expect(onPlan).not.toHaveBeenCalled()
})

it('requires picking a suggestion rather than free text', async () => {
  mockPlaces()
  const { onPlan, user } = renderForm()

  await choosePlace(user, 'From', 'Denver')
  await user.type(screen.getByRole('combobox', { name: 'From' }), ' extra')
  await user.click(screen.getByRole('button', { name: 'Find routes' }))

  expect(await screen.findByText('Choose a starting point from the suggestions.')).toBeVisible()
  expect(onPlan).not.toHaveBeenCalled()
})

it('swaps origin and destination', async () => {
  mockPlaces()
  const { user } = renderForm()

  await choosePlace(user, 'From', 'Denver')
  await choosePlace(user, 'To', 'Cheyenne')
  await user.click(screen.getByRole('button', { name: 'Swap origin and destination' }))

  expect(screen.getByRole('combobox', { name: 'From' })).toHaveValue(CHEYENNE.name)
  expect(screen.getByRole('combobox', { name: 'To' })).toHaveValue(DENVER.name)
})

it('shows a server error about one field beside that field', async () => {
  mockPlaces()
  const onPlan = vi.fn<(request: TripPlanRequest) => Promise<unknown>>()
  const { user } = renderForm(onPlan)
  onPlan.mockRejectedValue(
    new ApiError(422, 'invalid_input', 'The trip ends beyond the forecast range.', {
      field: 'departure_at',
    }),
  )

  await choosePlace(user, 'From', 'Denver')
  await choosePlace(user, 'To', 'Cheyenne')
  await user.click(screen.getByRole('button', { name: 'Find routes' }))

  expect(await screen.findByText('The trip ends beyond the forecast range.')).toBeVisible()
  expect(screen.getByLabelText('Departure')).toHaveAttribute('aria-invalid', 'true')
})
