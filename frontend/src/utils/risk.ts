import type { RiskLevel } from '@/types/api'

export type Rgb = readonly [number, number, number]

type RiskStyle = {
  label: string
  /** 0 (Low) to 4 (No Travel); matches the backend's risk score. */
  score: number
  hex: string
  rgb: Rgb
}

function hexToRgb(hex: string): Rgb {
  const value = Number.parseInt(hex.slice(1), 16)
  return [(value >> 16) & 0xff, (value >> 8) & 0xff, value & 0xff]
}

function style(label: string, score: number, hex: string): RiskStyle {
  return { label, score, hex, rgb: hexToRgb(hex) }
}

/**
 * The single source of risk colours. Hues run teal → yellow → orange → red → plum, so
 * neighbouring levels differ in hue and lightness and stay apart under common colour
 * vision deficiencies. The UI always pairs colour with a text label as well.
 */
export const RISK_STYLES = {
  low: style('Low', 0, '#1b9e77'),
  moderate: style('Moderate', 1, '#e6b422'),
  high: style('High', 2, '#ef7d22'),
  severe: style('Severe', 3, '#d1302a'),
  no_travel: style('No Travel', 4, '#5c1a5e'),
} as const satisfies Record<RiskLevel, RiskStyle>

/** Levels from least to most dangerous. */
export const RISK_LEVELS = (Object.keys(RISK_STYLES) as RiskLevel[]).toSorted(
  (a, b) => RISK_STYLES[a].score - RISK_STYLES[b].score,
)

export function riskLevelForScore(score: number): RiskLevel {
  const index = Math.min(Math.max(Math.round(score), 0), RISK_LEVELS.length - 1)
  return RISK_LEVELS[index] ?? 'low'
}
