import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'

import { Button } from './Button'
import { SegmentedControl } from './SegmentedControl'
import { Spinner } from './Spinner'

describe('Button', () => {
  it('is a plain button by default so it never submits a form by accident', () => {
    render(<Button>Plan</Button>)

    expect(screen.getByRole('button', { name: 'Plan' })).toHaveAttribute('type', 'button')
  })

  it('blocks clicks while loading', async () => {
    const onClick = vi.fn<() => void>()
    render(
      <Button loading onClick={onClick}>
        Plan
      </Button>,
    )

    const button = screen.getByRole('button', { name: 'Plan' })
    await userEvent.click(button)

    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
    expect(onClick).not.toHaveBeenCalled()
  })
})

describe('Spinner', () => {
  it('announces its label', () => {
    render(<Spinner label="Planning routes" />)

    expect(screen.getByRole('status')).toHaveTextContent('Planning routes')
  })

  it('can be purely decorative', () => {
    render(<Spinner label={null} />)

    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })
})

function Interval() {
  const [value, setValue] = useState(25)
  return (
    <SegmentedControl
      label="Checkpoint every"
      value={value}
      onChange={setValue}
      options={[
        { value: 10, label: '10 mi' },
        { value: 25, label: '25 mi' },
        { value: 50, label: '50 mi' },
      ]}
    />
  )
}

describe('SegmentedControl', () => {
  it('is a labelled radio group', () => {
    render(<Interval />)

    expect(screen.getByRole('group', { name: 'Checkpoint every' })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: '25 mi' })).toBeChecked()
  })

  it('changes value by click and by keyboard', async () => {
    const user = userEvent.setup()
    render(<Interval />)

    await user.click(screen.getByRole('radio', { name: '50 mi' }))
    expect(screen.getByRole('radio', { name: '50 mi' })).toBeChecked()

    await user.keyboard('{ArrowLeft}')
    expect(screen.getByRole('radio', { name: '25 mi' })).toBeChecked()
  })
})
