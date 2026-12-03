import { RISK_LEVELS, RISK_STYLES, riskLevelForScore } from './risk'

it('orders levels from least to most dangerous', () => {
  expect(RISK_LEVELS).toEqual(['low', 'moderate', 'high', 'severe', 'no_travel'])
})

it('derives RGB from the hex colour', () => {
  expect(RISK_STYLES.low.rgb).toEqual([0x1b, 0x9e, 0x77])
})

it('gives every level its own colour', () => {
  const colours = new Set(RISK_LEVELS.map((level) => RISK_STYLES[level].hex))

  expect(colours.size).toBe(RISK_LEVELS.length)
})

it.each([
  [0, 'low'],
  [2.4, 'high'],
  [4, 'no_travel'],
  [-1, 'low'],
  [9, 'no_travel'],
])('maps score %d to %s', (score, level) => {
  expect(riskLevelForScore(score)).toBe(level)
})
