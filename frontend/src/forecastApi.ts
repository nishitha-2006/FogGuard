import { request } from './api'

export const stations = {
  DEN: 'Denver International',
  BJC: 'Rocky Mountain Metropolitan',
  APA: 'Centennial',
  EGE: 'Eagle County Regional',
  ASE: 'Aspen–Pitkin County',
} as const

export type StationCode = keyof typeof stations
export type Station = { code: StationCode; name: string; latitude: number; longitude: number }

export type ForecastHour = {
  valid_at: string
  temperature_c: number | null
  relative_humidity_pct: number | null
  dew_point_c: number | null
  wind_speed_kmh: number | null
  precipitation_mm: number | null
  visibility_m: number | null
}
export type Forecast = {
  source: 'open_meteo'
  data_kind: 'forecast'
  station: Station
  retrieved_at: string
  hours: ForecastHour[]
}
type Metrics = {
  precision: number
  recall: number
  f1: number
  roc_auc: number
  average_precision: number
  brier_score: number
  confusion_matrix: [[number, number], [number, number]]
  rows: number
  fog_events: number
}
type Importance = { feature: string; label: string; tree_importance: number; mean_abs_shap: number }
type ScoreSpace = 'tree probability' | 'raw log-odds'
export type ModelInfo = {
  version: string
  algorithm: string
  trained_at: string
  source: string
  stations: StationCode[]
  target: string
  threshold: number
  feature_importance: Importance[]
  score_space: ScoreSpace
  candidates: Record<string, { name: string; threshold: number; validation: Metrics; test: Metrics }>
  splits: Record<string, { start: string; end_exclusive: string; rows: number; fog_events: number }>
  dataset_sha256: string
}
export type Contribution = { feature: string; label: string; value: number; unit: string; shap_value: number }
export type Prediction = {
  source: 'open_meteo'
  data_kind: 'forecast_prediction'
  station: Station
  forecast_retrieved_at: string
  forecast: ForecastHour
  model_version: string
  fog_probability: number
  visibility_category: 'fog_limited_le_1km' | 'fog_limited_not_indicated'
  risk_category: 'low' | 'elevated' | 'high'
  explanation: { score_space: ScoreSpace; base_score: number; raw_score: number; contributions: Contribution[] }
}

export const forecastApi = {
  weather: (station: StationCode, signal: AbortSignal) =>
    request<Forecast>('/weather/forecast?station=' + station, signal),
  modelInfo: (signal: AbortSignal) => request<ModelInfo>('/predict/model-info', signal),
  predict: (station: StationCode, validAt: string, signal: AbortSignal) =>
    request<Prediction>('/predict/fog', signal, { station, valid_at: validAt }),
}

const forecastTime = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/Denver',
  month: 'short',
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
  timeZoneName: 'short',
})
export const formatForecastTime = (value: string) => forecastTime.format(new Date(value))
