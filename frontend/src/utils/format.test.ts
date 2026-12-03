import { formatDateTime, formatDuration, formatMiles, formatWeight } from './format'

it.each([
  [0, '0.0 mi'],
  [9.94, '9.9 mi'],
  [12.4, '12 mi'],
  [1234.6, '1,235 mi'],
])('formatMiles(%d) is %s', (miles, expected) => {
  expect(formatMiles(miles)).toBe(expected)
})

it.each([
  [240, '4 min'],
  [3600, '1 h 0 min'],
  [5430, '1 h 31 min'],
  [29, '0 min'],
])('formatDuration(%d) is %s', (seconds, expected) => {
  expect(formatDuration(seconds)).toBe(expected)
})

it('formats weights', () => {
  expect(formatWeight(45000.4)).toBe('45,000 lb')
})

it('formats date-times in the given zone', () => {
  const iso = '2026-12-03T21:30:00Z'

  expect(formatDateTime(iso, 'America/Denver')).toBe('Thu 3 Dec, 14:30')
  expect(formatDateTime(iso, 'UTC')).toBe('Thu 3 Dec, 21:30')
})
