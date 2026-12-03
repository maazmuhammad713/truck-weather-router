import type { ExpressionSpecification } from 'maplibre-gl'

import { RISK_LEVELS, RISK_STYLES } from '@/utils/risk'

export const UNRATED_COLOUR = '#9aa3af'
export const ALTERNATIVE_ROUTE_COLOUR = '#5d6b80'

/**
 * `['match', ['get', 'level'], 'low', '#…', …, fallback]` built from the one risk palette.
 * MapLibre's types can't describe a spread list of match pairs, hence the cast.
 */
export const riskColourExpression = [
  'match',
  ['get', 'level'],
  ...RISK_LEVELS.flatMap((level) => [level, RISK_STYLES[level].hex]),
  UNRATED_COLOUR,
] as unknown as ExpressionSpecification

export const isHovered: ExpressionSpecification = ['boolean', ['feature-state', 'hover'], false]
