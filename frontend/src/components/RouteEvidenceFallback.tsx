import { Route } from 'lucide-react'
import { useCallback, useState, type FormEvent } from 'react'
import { useApi } from '../api'
import { analyzeRoute, qualityLabels, routeDate, scoreText, type RouteAnalysisRequest } from '../routeRiskApi'
import { ErrorState, Loading, Panel } from './UI'

function RouteEvidence({ input }: { input: RouteAnalysisRequest }) {
  const load = useCallback((signal: AbortSignal) => analyzeRoute(input, signal), [input])
  const { state, retry } = useApi(load, 45000)
  if (state.status === 'loading') return <Loading label="Retrieving route and forecast evidence…" />
  if (state.status === 'error') return <ErrorState message={state.message} retry={retry} />

  const result = state.data
  const route = result.routes[0]
  return <article className="agent-evidence" aria-label="Route evidence results" aria-live="polite">
    <h3>{result.origin.name} to {result.destination.name}</h3>
    <p>Primary OSRM route · Analysis at {routeDate(result.evaluated_at)}</p>
    <ul className="agent-evidence-rows">
      {route.departures.map(window => <li key={window.offset_hours}>
        <div>
          <b>{routeDate(window.departure_at)}</b> · {qualityLabels[window.data_quality]}
          <p>{window.explanation}</p>
          {window.highest_risk_segment !== null && <small>Highest scored segment {window.highest_risk_segment}</small>}
        </div>
        <strong>{scoreText(window.score, window.data_quality)}</strong>
      </li>)}
    </ul>
    <p>Scores come from the FogGuard risk engine using available forecasts and warnings. Forecast risk can change before departure.</p>
  </article>
}

export function RouteEvidenceFallback({ origin, destination }: { origin: string; destination: string }) {
  const [submission, setSubmission] = useState<{ input: RouteAnalysisRequest; number: number }>()
  function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const input = { origin: String(fields.get('origin')).trim(), destination: String(fields.get('destination')).trim(), offsets_hours: [0, 3, 6] }
    setSubmission(previous => ({ input, number: (previous?.number ?? 0) + 1 }))
  }
  return <Panel title="Route evidence" description="Forecast comparison without Bedrock" icon={<Route size={17} />}>
    <form className="agent-monitor-form" onSubmit={compare}>
      <label>Evidence origin<input name="origin" defaultValue={origin} minLength={2} maxLength={100} required /></label>
      <label>Evidence destination<input name="destination" defaultValue={destination} minLength={2} maxLength={100} required /></label>
      <button className="button primary agent-span" type="submit">Compare departures</button>
    </form>
    {submission && <div className="agent-monitor-history"><RouteEvidence key={submission.number} input={submission.input} /></div>}
  </Panel>
}

