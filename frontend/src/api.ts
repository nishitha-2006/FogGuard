import { useCallback, useEffect, useState } from 'react'

export const places = ['Denver', 'Idaho Springs', 'Georgetown', 'Silverthorne', 'Vail'] as const
export type Place = (typeof places)[number]
export type Hours = 6 | 12 | 24
export type Severity = 'low' | 'moderate' | 'high'
export type Coordinate = { lat: number; lng: number }
export type ConditionAlert = {
  id: string
  title: string
  location: string
  detail: string
  severity: Severity
  position: Coordinate
}

type Sample = { source: 'development_sample'; observed_at: string }
export type Weather = {
  visibility_mi: number
  temperature_f: number
  wind_mph: number
  wind_direction: string
  condition: string
  road_surface: string
}
export type Overview = Sample & { corridor: string; weather: Weather; alerts: ConditionAlert[] }
export type RouteRequest = { origin: Place; destination: Place }
export type PlannedRoute = Sample & RouteRequest & {
  corridor: string
  distance_mi: number
  waypoints: Coordinate[]
  alerts: ConditionAlert[]
}
export type Risk = Sample & RouteRequest & {
  highest_sample_severity: Severity | null
  observations: ConditionAlert[]
}
export type Analytics = Sample & {
  hours: Hours
  visibility: { observed_at: string; visibility_mi: number }[]
}
type Health = { status: 'ok'; service: 'fogguard'; version: string }

export const defaultRoute: RouteRequest = { origin: 'Denver', destination: 'Vail' }

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

const apiRoot = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '') + '/api'

export async function request<T>(endpoint: string, signal: AbortSignal, data?: object, headers?: Record<string, string>): Promise<T> {
  let response: Response
  try {
    response = await fetch(apiRoot + endpoint, {
      signal,
      headers: { ...(data && { 'Content-Type': 'application/json' }), ...headers },
      ...(data && {
        method: 'POST',
        body: JSON.stringify(data),
      }),
    })
  } catch (error) {
    if (signal.aborted) throw error
    throw new ApiError('Cannot reach the FogGuard API. Check that FastAPI is running and try again.', 0)
  }

  const json = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = json?.detail
    const validation = Array.isArray(detail)
      ? detail.map(issue => String(issue.msg).replace(/^Value error, /, '')).join(' ')
      : null
    let message = typeof detail === 'string' ? detail : validation || 'The API could not complete this request.'
    if (typeof detail?.message === 'string') {
      const missing = Array.isArray(detail.missing_fields) ? detail.missing_fields.map(String) : []
      message = missing.length ? detail.message + ' Missing: ' + missing.join(', ') + '.' : detail.message
    }
    throw new ApiError(
      message,
      response.status,
    )
  }
  if (!json) throw new ApiError('The API returned an unreadable response.', response.status)
  return json as T
}

export const api = {
  health: (signal: AbortSignal) => request<Health>('/health', signal),
  overview: (signal: AbortSignal) => request<Overview>('/overview', signal),
  route: (input: RouteRequest, signal: AbortSignal) => request<PlannedRoute>('/routes/plan', signal, input),
  risk: (input: RouteRequest, signal: AbortSignal) => request<Risk>('/risk/analyze', signal, input),
  analytics: (hours: Hours, signal: AbortSignal) => request<Analytics>('/analytics?hours=' + hours, signal),
}

type RequestState<T> =
  | { status: 'loading' }
  | { status: 'ready'; data: T }
  | { status: 'error'; message: string }

export function useApi<T>(load: (signal: AbortSignal) => Promise<T>, timeoutMs = 12000) {
  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState<RequestState<T>>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    const deadline = setTimeout(() => {
      setState({ status: 'error', message: 'The request timed out. Please try again.' })
      controller.abort()
    }, timeoutMs)
    setState({ status: 'loading' })
    load(controller.signal).then(
      data => {
        if (!controller.signal.aborted) setState({ status: 'ready', data })
      },
      (error: Error) => {
        if (!controller.signal.aborted) setState({ status: 'error', message: error.message })
      },
    ).finally(() => clearTimeout(deadline))
    return () => {
      clearTimeout(deadline)
      controller.abort()
    }
  }, [load, attempt, timeoutMs])

  const retry = useCallback(() => setAttempt(value => value + 1), [])
  return { state, retry }
}

const sampleTime = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/Denver', hour: 'numeric', minute: '2-digit',
})
export const mountainTime = (value: string) => sampleTime.format(new Date(value))
export const sampleDate = (value: string) => new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/Denver', month: 'short', day: 'numeric', year: 'numeric',
}).format(new Date(value))
