import type { components } from './api.gen'

type Schemas = components['schemas']

export type LatLng = Schemas['LatLng']
export type Place = Schemas['Place']

export type TripPlanRequest = Schemas['TripPlanInputRequest']
export type CheckpointInterval = Schemas['CheckpointIntervalMilesEnum']
export type TripPlan = Schemas['TripPlan']
export type RouteOption = Schemas['RouteOption']
export type RouteSummary = Schemas['RouteSummary']
export type Recommendation = Schemas['Recommendation']
export type Checkpoint = Schemas['Checkpoint']
export type Weather = Schemas['Weather']
export type Risk = Schemas['Risk']
export type HazardReading = Schemas['Hazard']
export type HazardKind = Schemas['HazardEnum']
export type RiskLevel = Schemas['RiskLevelEnum']

export type CorridorForecastRequest = Schemas['CorridorForecastInputRequest']
export type CorridorForecast = Schemas['CorridorForecast']
