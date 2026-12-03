import { QueryClient } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'

import { App } from './App'
import { AppProviders } from './providers'

vi.mock('maplibre-gl', () => import('@/testing/mocks/maplibre'))

const renderWithProviders = (ui: ReactNode) =>
  render(<AppProviders queryClient={new QueryClient()}>{ui}</AppProviders>)

it('lays out the planner beside the map', () => {
  renderWithProviders(<App />)

  expect(screen.getByRole('heading', { name: 'Truck Weather Router' })).toBeInTheDocument()
  expect(screen.getByRole('complementary', { name: 'Trip planner' })).toBeInTheDocument()
  expect(screen.getByRole('main')).toHaveTextContent('Loading map')
})

it('recovers from a render error', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  let broken = true
  function Fragile() {
    if (broken) throw new Error('boom')
    return <p>Recovered</p>
  }

  renderWithProviders(<Fragile />)
  expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong')

  broken = false
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

  expect(screen.getByText('Recovered')).toBeInTheDocument()
})
