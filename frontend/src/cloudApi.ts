import { request } from './api'
import { authHeaders, type CloudSession } from './cloudAuth'
import type { Quality, RiskCategory } from './routeRiskApi'

export type AgentAvailability = {
  agent_configured: boolean; monitoring_configured: boolean; sns_configured: boolean
}
export type Evidence = {
  id: string; tool: string; title: string; source: string; as_of: string | null
  status: 'ok' | 'partial' | 'unavailable'; message: string
  details: {
    draft?: { origin: string; destination: string }
    peak_factors?: { label: string; detail: string; points: number }[]
    departure_windows?: { departure_at: string; arrival_at: string; score: number | null; data_quality: Quality }[]
    forecast?: { valid_at: string; temperature_c: number | null; relative_humidity_pct: number | null; dew_point_c: number | null; visibility_m: number | null; wind_speed_kmh: number | null; precipitation_mm: number | null }
    alerts?: { event: string; severity: string; headline: string; ends_at: string }[]
    model_version?: string
  }
}
export type AgentReply = {
  status: 'answered' | 'partial' | 'unavailable' | 'clarify'; message: string
  model_id: string; evidence: Evidence[]
}
export type JourneyRequest = {
  origin: string; destination: string; interval_minutes: number; threshold: number
  escalation_delta: number; email_notifications: boolean
}
export type Journey = JourneyRequest & {
  id: string; active: boolean; next_check_at: string | null
  latest: {
    checked_at: string; score: number | null; category: RiskCategory; quality: Quality
    highest_segment: number | null; explanation: string
  } | null
}
export type Notification = {
  id: string; journey_id: string; route: string; created_at: string
  status: 'pending' | 'published' | 'in_app' | 'cancelled' | 'failed'
  reason: string; score: number; previous_score: number | null; quality: Quality; highest_segment: number | null
}

export const cloudApi = {
  status: (signal: AbortSignal) => request<AgentAvailability>('/assistant/status', signal),
  ask: (session: CloudSession, message: string, history: string[], signal: AbortSignal) =>
    request<AgentReply>('/assistant/chat', signal, { message, history }, authHeaders(session)),
  journeys: (session: CloudSession, signal: AbortSignal) =>
    request<Journey[]>('/monitoring/journeys', signal, undefined, authHeaders(session)),
  alerts: (session: CloudSession, signal: AbortSignal) =>
    request<Notification[]>('/monitoring/alerts', signal, undefined, authHeaders(session)),
  subscribe: (session: CloudSession, input: JourneyRequest, signal: AbortSignal) =>
    request<Journey>('/monitoring/journeys', signal, input, authHeaders(session, input.email_notifications)),
  pause: (session: CloudSession, id: string, signal: AbortSignal) =>
    request<Journey>('/monitoring/journeys/' + encodeURIComponent(id) + '/pause', signal, {}, authHeaders(session)),
}
