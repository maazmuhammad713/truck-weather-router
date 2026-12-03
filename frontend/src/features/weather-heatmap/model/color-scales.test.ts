import { RISK_STYLES } from '@/utils/risk'

import { COLOR_SCALES, cssGradient, lutOffset } from './color-scales'

it('maps values across the scale and clamps outside it', () => {
  const wind = COLOR_SCALES.wind

  expect(lutOffset(wind, 0)).toBe(0)
  expect(lutOffset(wind, 60)).toBe(255 * 4)
  expect(lutOffset(wind, -5)).toBe(0)
  expect(lutOffset(wind, 500)).toBe(255 * 4)
  expect(lutOffset(wind, 30)).toBe(128 * 4)
})

it('colours risk with the same palette as the routes', () => {
  const risk = COLOR_SCALES.risk
  const severe = lutOffset(risk, RISK_STYLES.severe.score)

  expect([...risk.lut.subarray(severe, severe + 3)]).toEqual([...RISK_STYLES.severe.rgb])
  expect(risk.lut[severe + 3]).toBe(Math.round(0.62 * 255))
  expect(risk.formatValue(3)).toBe('Severe')
  expect(risk.formatValue(9)).toBe('Low')
})

it('formats values for legends', () => {
  expect(COLOR_SCALES.wind.formatValue(42.4)).toBe('42 mph')
  expect(COLOR_SCALES.rain.formatValue(0.5)).toBe('0.50 in/hr')
  expect(COLOR_SCALES.snow.formatValue(3)).toBe('3.0 in/hr')
})

it('builds a CSS gradient that keeps transparent ends visible', () => {
  expect(cssGradient(COLOR_SCALES.rain)).toBe(
    'linear-gradient(to right, rgb(240 249 255 / 0.15) 0.0%, rgb(158 202 225 / 0.3) 5.0%, ' +
      'rgb(107 174 214 / 0.45) 10.0%, rgb(49 130 189 / 0.6) 25.0%, rgb(8 81 156 / 0.7) 50.0%, ' +
      'rgb(8 48 107 / 0.8) 100.0%)',
  )
})
