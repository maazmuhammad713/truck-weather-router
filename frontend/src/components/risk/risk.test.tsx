import { render, screen, within } from '@testing-library/react'

import { RiskBadge } from './RiskBadge'
import { RiskLegend } from './RiskLegend'

it('labels a risk level in words, not only colour', () => {
  render(<RiskBadge level="no_travel" />)

  expect(screen.getByText('No Travel')).toBeInTheDocument()
})

it('lists every level in order in the legend', () => {
  render(<RiskLegend />)

  const items = within(screen.getByRole('list', { name: 'Risk levels' })).getAllByRole('listitem')
  expect(items.map((item) => item.textContent)).toEqual([
    'Low',
    'Moderate',
    'High',
    'Severe',
    'No Travel',
  ])
})
