import { request, type Coordinate } from './api'
import type { ForecastHour } from './forecastApi'

export type RiskCategory = 'low' | 'elevated' | 'high' | 'very_high' | 'unrated'
export type Quality = 'complete' | 'partial' | 'insufficient'
type Freshness = {
  status: 'fresh' | 'stale' | 'unavailable' | 'outside_coverage'
  retrieved_at: string | null
  age_minutes: number | null
}
type Warning = { event: string; severity: string; headline: string; starts_at: string; ends_at: string }
type Factor = { key: string; label: string; detail: string; points: number }
type Point = { name: string; coordinate: Coordinate }
export type Segment = {
  id: number
  start_km: number
  end_km: number
  expected_offset_minutes: number
  geometry: Coordinate[]
  representative: Coordinate
}
export type SegmentAssessment = {
  segment_id: number
  expected_at: string
  forecast: ForecastHour | null
  weather_source: 'open_meteo' | null
  forecast_retrieved_at: string | null
  fog_probability: number | null
  model_version: string | null
  warning_source: 'nws'
  warnings: Warning[]
  risk: {
    score: number | null
    category: RiskCategory
    data_quality: Quality
    factors: Factor[]
    missing_inputs: string[]
    weather_freshness: Freshness
    warning_freshness: Freshness
  }
}
export type Departure = {
  offset_hours: number
  departure_at: string
  arrival_at: string
  duration_minutes: number
  score: number | null
  category: RiskCategory
  data_quality: Quality
  highest_risk_segment: number | null
  explanation: string
  segments: SegmentAssessment[]
}
export type AnalyzedRoute = {
  id: string
  distance_km: number
  duration_minutes: number
  geometry: Coordinate[]
  timing: 'osrm_annotations' | 'distance_proportional'
  segments: Segment[]
  departures: Departure[]
}
export type RouteAnalysis = {
  source: 'osrm'
  routed_at: string
  evaluated_at: string
  origin: Point
  destination: Point
  routes: AnalyzedRoute[]
}
export type RouteAnalysisRequest = {
  origin: string
  destination: string
  departure_at?: string
  offsets_hours?: number[]
}
export const analyzeRoute = (input: RouteAnalysisRequest, signal: AbortSignal) =>
  request<RouteAnalysis>('/routes/analyze', signal, input)

export const riskLabels: Record<RiskCategory, string> = {
  low: 'Low', elevated: 'Elevated', high: 'High', very_high: 'Very high', unrated: 'Unrated',
}
export const riskColors: Record<RiskCategory, string> = {
  low: '#75e5d1', elevated: '#f6c674', high: '#fb9b6d', very_high: '#fb8294', unrated: '#8fa2bc',
}
export const qualityLabels: Record<Quality, string> = {
  complete: 'Complete inputs', partial: 'Partial · warning coverage', insufficient: 'Insufficient data',
}
const numbers = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 })
const times = new Intl.DateTimeFormat(undefined, {
  month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
})
export const routeDate = (time: string) => times.format(new Date(time))
export const number = (value: number) => numbers.format(value)
export const scoreText = (score: number | null, quality: Quality) =>
  score === null ? 'Unrated' : (quality === 'partial' ? '≥' : '') + score + '/100'
export function duration(minutes: number) {
  const rounded = Math.round(minutes)
  const hours = Math.floor(rounded / 60)
  const remainder = rounded % 60
  return hours ? hours + 'h ' + remainder + 'm' : remainder + 'm'
}
