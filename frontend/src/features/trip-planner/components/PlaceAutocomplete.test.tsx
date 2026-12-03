import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'

import { apiRequests, json, mockApi } from '@/testing/api-mock'
import { CHEYENNE, DENVER } from '@/testing/fixtures/trip-plan'
import { renderWithQuery } from '@/testing/render'
import type { Place } from '@/types/api'

import { PlaceAutocomplete } from './PlaceAutocomplete'

const onChange = vi.fn<(place: Place | null) => void>()

function Harness() {
  const [value, setValue] = useState<Place | null>(null)
  return (
    <>
      <label htmlFor="origin">From</label>
      <PlaceAutocomplete
        id="origin"
        value={value}
        onChange={(place) => {
          onChange(place)
          setValue(place)
        }}
      />
    </>
  )
}

function setup() {
  renderWithQuery(<Harness />)
  return { user: userEvent.setup(), input: screen.getByRole('combobox', { name: 'From' }) }
}

it('suggests places as you type and picks one by keyboard', async () => {
  mockApi('GET', '/api/v1/places/', () => json([DENVER, CHEYENNE]))
  const { user, input } = setup()

  await user.type(input, 'De')
  expect(await screen.findByRole('option', { name: DENVER.name })).toBeVisible()
  expect(input).toHaveAttribute('aria-expanded', 'true')

  await user.keyboard('{ArrowDown}{ArrowDown}')
  expect(input).toHaveAttribute('aria-activedescendant', 'origin-option-1')
  await user.keyboard('{Enter}')

  expect(onChange).toHaveBeenLastCalledWith(CHEYENNE)
  expect(input).toHaveValue(CHEYENNE.name)
  expect(input).toHaveAttribute('aria-expanded', 'false')
})

it('waits for two characters and debounces the search', async () => {
  mockApi('GET', '/api/v1/places/', () => json([DENVER]))
  const { user, input } = setup()

  await user.type(input, 'D')
  await new Promise((resolve) => setTimeout(resolve, 300))
  expect(apiRequests).toHaveLength(0)

  await user.type(input, 'env')
  await screen.findByRole('option', { name: DENVER.name })
  expect(apiRequests).toHaveLength(1)
  expect(new URL(apiRequests[0]?.url ?? '').searchParams.get('q')).toBe('Denv')
})

it('says when nothing matches', async () => {
  mockApi('GET', '/api/v1/places/', () => json([]))
  const { user, input } = setup()

  await user.type(input, 'Zzz')

  expect(await screen.findByText('No matching places.')).toHaveAttribute('role', 'status')
})

it('says when search is unavailable', async () => {
  mockApi('GET', '/api/v1/places/', () =>
    json({ error: { code: 'provider_error', message: 'Down.', details: {} } }, 502),
  )
  const { user, input } = setup()

  await user.type(input, 'Den')

  expect(await screen.findByText('Place search is unavailable right now.')).toHaveAttribute(
    'role',
    'status',
  )
})

it('clears the chosen place when the text is edited, and closes on Escape', async () => {
  mockApi('GET', '/api/v1/places/', () => json([DENVER]))
  const { user, input } = setup()

  await user.type(input, 'Den')
  await user.click(await screen.findByRole('option', { name: DENVER.name }))
  await user.type(input, 'x')
  expect(onChange).toHaveBeenLastCalledWith(null)

  await user.keyboard('{Escape}')
  expect(input).toHaveAttribute('aria-expanded', 'false')
})
