import type { Rgb } from '@/utils/risk'
import { RISK_LEVELS, RISK_STYLES } from '@/utils/risk'

export type HeatmapMetric = 'risk' | 'wind' | 'rain' | 'snow'

type Stop = { value: number; rgb: Rgb; alpha: number }

export type ColorScale = {
  label: string
  min: number
  max: number
  stops: readonly Stop[]
  /** 256 RGBA entries spanning `min`–`max`, for per-pixel lookups without allocation. */
  lut: Uint8ClampedArray
  formatValue: (value: number) => string
}

const LUT_SIZE = 256

function interpolateStops(stops: readonly Stop[], value: number): [number, number, number, number] {
  const first = stops[0]
  const last = stops.at(-1)
  if (!first || !last) return [0, 0, 0, 0]
  if (value <= first.value) return [...first.rgb, first.alpha]
  for (let index = 1; index < stops.length; index += 1) {
    const upper = stops[index]
    const lower = stops[index - 1]
    if (upper && lower && value <= upper.value) {
      const t = (value - lower.value) / (upper.value - lower.value)
      const mix = (a: number, b: number) => a + (b - a) * t
      return [
        mix(lower.rgb[0], upper.rgb[0]),
        mix(lower.rgb[1], upper.rgb[1]),
        mix(lower.rgb[2], upper.rgb[2]),
        mix(lower.alpha, upper.alpha),
      ]
    }
  }
  return [...last.rgb, last.alpha]
}

function scale(label: string, stops: Stop[], formatValue: (value: number) => string): ColorScale {
  const min = stops[0]?.value ?? 0
  const max = stops.at(-1)?.value ?? 1
  const lut = new Uint8ClampedArray(LUT_SIZE * 4)
  for (let index = 0; index < LUT_SIZE; index += 1) {
    const [r, g, b, a] = interpolateStops(stops, min + ((max - min) * index) / (LUT_SIZE - 1))
    lut.set([r, g, b, a * 255], index * 4)
  }
  return { label, min, max, stops, lut, formatValue }
}

// Low risk stays faint so the basemap reads through; danger is nearly opaque.
const RISK_ALPHA = [0.12, 0.4, 0.5, 0.62, 0.72]

export const COLOR_SCALES: Record<HeatmapMetric, ColorScale> = {
  risk: scale(
    'Risk',
    RISK_LEVELS.map((level, index) => ({
      value: RISK_STYLES[level].score,
      rgb: RISK_STYLES[level].rgb,
      alpha: RISK_ALPHA[index] ?? 0.7,
    })),
    (value) => RISK_STYLES[RISK_LEVELS[Math.round(value)] ?? 'low'].label,
  ),
  wind: scale(
    'Wind',
    [
      { value: 0, rgb: [237, 248, 251], alpha: 0 },
      { value: 15, rgb: [179, 205, 227], alpha: 0.25 },
      { value: 25, rgb: [140, 150, 198], alpha: 0.45 },
      { value: 35, rgb: [136, 86, 167], alpha: 0.6 },
      { value: 45, rgb: [129, 15, 124], alpha: 0.7 },
      { value: 60, rgb: [77, 0, 75], alpha: 0.8 },
    ],
    (value) => `${Math.round(value)} mph`,
  ),
  rain: scale(
    'Rain',
    [
      { value: 0, rgb: [240, 249, 255], alpha: 0 },
      { value: 0.05, rgb: [158, 202, 225], alpha: 0.3 },
      { value: 0.1, rgb: [107, 174, 214], alpha: 0.45 },
      { value: 0.25, rgb: [49, 130, 189], alpha: 0.6 },
      { value: 0.5, rgb: [8, 81, 156], alpha: 0.7 },
      { value: 1, rgb: [8, 48, 107], alpha: 0.8 },
    ],
    (value) => `${value.toFixed(2)} in/hr`,
  ),
  snow: scale(
    'Snow',
    [
      { value: 0, rgb: [255, 255, 255], alpha: 0 },
      { value: 0.2, rgb: [207, 224, 255], alpha: 0.35 },
      { value: 0.5, rgb: [150, 180, 255], alpha: 0.5 },
      { value: 1, rgb: [110, 120, 230], alpha: 0.6 },
      { value: 2, rgb: [110, 60, 190], alpha: 0.7 },
      { value: 3, rgb: [90, 20, 140], alpha: 0.8 },
    ],
    (value) => `${value.toFixed(1)} in/hr`,
  ),
}

/** Byte offset of `value`'s colour in a scale's LUT. */
export function lutOffset(colorScale: ColorScale, value: number): number {
  const t = (value - colorScale.min) / (colorScale.max - colorScale.min)
  const index = Math.round(Math.min(Math.max(t, 0), 1) * (LUT_SIZE - 1))
  return index * 4
}

/** A CSS gradient matching the scale, for its legend. */
export function cssGradient({ stops, min, max }: ColorScale): string {
  const parts = stops.map(({ value, rgb, alpha }) => {
    const position = ((value - min) / (max - min)) * 100
    // Legends sit on a white panel; show at least some colour for transparent ends.
    return `rgb(${rgb.join(' ')} / ${Math.max(alpha, 0.15)}) ${position.toFixed(1)}%`
  })
  return `linear-gradient(to right, ${parts.join(', ')})`
}
