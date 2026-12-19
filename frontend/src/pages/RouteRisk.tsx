import { ArrowRight, Clock3, CloudFog, Compass, GitBranch, MapPin, Route, ShieldAlert, Timer } from 'lucide-react'
import { lazy, Suspense, useCallback, useState, type CSSProperties, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useApi } from '../api'
import { ErrorState, Loading, PageHeader, Panel } from '../components/UI'
import {
  analyzeRoute, duration, number, qualityLabels, riskColors, riskLabels, routeDate, scoreText,
  type AnalyzedRoute, type Departure, type RiskCategory, type RouteAnalysis, type RouteAnalysisRequest, type SegmentAssessment,
} from '../routeRiskApi'
import './route-risk.css'

const RouteRiskMap = lazy(() => import('../components/RouteRiskMap'))
const places = ['Denver', 'Vail', 'Idaho Springs', 'Georgetown', 'Silverthorne', 'Boulder', 'Golden', 'Fort Collins', 'Colorado Springs', 'Breckenridge']
const riskStyle = (category: RiskCategory) => ({ '--route-risk': riskColors[category] } as CSSProperties)

function RiskLabel({ row }: { row: { category: RiskCategory; data_quality: Departure['data_quality'] } }) {
  return <span className="route-band" style={riskStyle(row.category)}>
    <i />{riskLabels[row.category]}{row.data_quality === 'partial' ? ' · provisional' : ''}
  </span>
}

function RouteForm({ onAnalyze }: { onAnalyze: (input: RouteAnalysisRequest) => void }) {
  const [origin, setOrigin] = useState('Denver')
  const [destination, setDestination] = useState('Vail')
  const [departure, setDeparture] = useState('')
  const [windows, setWindows] = useState('0,3,6')
  const [error, setError] = useState('')
  function submit(event: FormEvent) {
    event.preventDefault()
    if (origin.trim().toLowerCase() === destination.trim().toLowerCase()) {
      setError('Choose two different endpoints.')
      return
    }
    const time = departure ? new Date(departure) : undefined
    if (time && (!Number.isFinite(time.getTime()) || time.getTime() <= Date.now())) {
      setError('Choose a future departure time or clear it to leave now.')
      return
    }
    setError('')
    onAnalyze({
      origin: origin.trim(), destination: destination.trim(), departure_at: time?.toISOString(),
      offsets_hours: windows.split(',').map(Number),
    })
  }
  return <Panel title="Plan a live route" icon={<Route size={17} />}>
    <form className="route-risk-form" onSubmit={submit}>
      <label>Origin<input required minLength={2} maxLength={100} list="route-places" value={origin} onChange={event => setOrigin(event.target.value)} /></label>
      <label>Destination<input required minLength={2} maxLength={100} list="route-places" value={destination} onChange={event => setDestination(event.target.value)} /></label>
      <datalist id="route-places">{places.map(place => <option key={place} value={place} />)}</datalist>
      <label>First departure<input type="datetime-local" value={departure} onChange={event => setDeparture(event.target.value)} /></label>
      <label>Compare departures<select value={windows} onChange={event => setWindows(event.target.value)}>
        <option value="0,3,6">Start, +3h, +6h</option>
        <option value="0,1,2,3">Start, +1h, +2h, +3h</option>
        <option value="0,6,12,24">Start, +6h, +12h, +24h</option>
      </select></label>
      <button className="button primary" type="submit">Analyze route <ArrowRight size={17} /></button>
      {error && <p className="field-error" role="alert">{error}</p>}
      <p>Choose a listed Colorado stop or enter latitude, longitude. Leave the first departure blank to start now.</p>
    </form>
  </Panel>
}

const forecastValue = (value: number | null | undefined, unit: string) =>
  value == null ? 'Unavailable' : number(value) + ' ' + unit
function SegmentDetail({ row, total }: { row: SegmentAssessment; total: number }) {
  const { risk, forecast } = row
  const visibility = forecast?.visibility_m == null ? null : forecast.visibility_m / 1000
  const fog = row.fog_probability == null ? 'Unavailable' : row.fog_probability > 0 && row.fog_probability < 0.0001
    ? '<0.01%' : (row.fog_probability * 100).toLocaleString('en-US', { maximumFractionDigits: 2 }) + '%'
  return <Panel title={'Segment ' + row.segment_id + ' of ' + total} description={'Expected passage · ' + routeDate(row.expected_at)}
    icon={<MapPin size={17} />} className="route-segment-detail">
    <div className="route-detail-body">
      <div className="route-detail-score"><strong>{scoreText(risk.score, risk.data_quality)}</strong><RiskLabel row={risk} /></div>
      <div className="route-weather-values">
        <div><span>Visibility</span><strong>{forecastValue(visibility, 'km')}</strong></div>
        <div><span>Fog probability</span><strong>{fog}</strong></div>
        <div><span>Precipitation</span><strong>{forecastValue(forecast?.precipitation_mm, 'mm')}</strong></div>
        <div><span>Sustained wind</span><strong>{forecastValue(forecast?.wind_speed_kmh, 'km/h')}</strong></div>
      </div>
      {risk.missing_inputs.length > 0 && <p className="route-warning">{risk.missing_inputs.join(' · ')}</p>}
      <dl className="route-metadata">
        <div><dt>Forecast valid</dt><dd>{forecast ? routeDate(forecast.valid_at) : 'Unavailable'}</dd></div>
        <div><dt>Weather source</dt><dd>{row.weather_source ? 'Open-Meteo forecast' : 'Unavailable'}</dd></div>
        <div><dt>Weather freshness</dt><dd>{risk.weather_freshness.status}{row.forecast_retrieved_at ? ' · ' + routeDate(row.forecast_retrieved_at) : ''}</dd></div>
        <div><dt>NWS warning feed</dt><dd>{risk.warning_freshness.status.replaceAll('_', ' ')}{risk.warning_freshness.retrieved_at ? ' · ' + routeDate(risk.warning_freshness.retrieved_at) : ''}</dd></div>
      </dl>
      {risk.factors.some(factor => factor.points > 0) && <ul className="route-factors" aria-label="Contributing factors">
        {risk.factors.filter(factor => factor.points > 0).map(factor => <li key={factor.key}>
          <span>{factor.label}<small>{factor.detail}</small></span><strong>+{factor.points}</strong>
        </li>)}
      </ul>}
      {row.warnings.length > 0 && <ul className="route-official">{row.warnings.map((warning, index) =>
        <li key={warning.event + index}>{warning.event} · {warning.headline}</li>
      )}</ul>}
    </div>
  </Panel>
}

function DepartureChart({ route, departure, select }: {
  route: AnalyzedRoute; departure: Departure; select: (offset: number) => void
}) {
  return <Panel title="Compare departures" icon={<Clock3 size={17} />} description="Peak segment score, with the estimated arrival for each window.">
    <ul className="departure-chart" aria-label="Departure risk comparison">{route.departures.map(window => {
      const peak = window.segments.find(segment => segment.segment_id === window.highest_risk_segment)
      return <li key={window.offset_hours}>
        <button type="button" aria-pressed={window.offset_hours === departure.offset_hours} onClick={() => select(window.offset_hours)} style={riskStyle(window.category)}>
          <span className="departure-label"><strong>{routeDate(window.departure_at)}</strong>
            <small>Arrive {routeDate(window.arrival_at)} · {duration(window.duration_minutes)}</small></span>
          <span className="departure-bar" aria-hidden="true">
            {window.score !== null && <i style={{ width: window.score + '%' }} />}
          </span>
          <strong className="departure-score">{scoreText(window.score, window.data_quality)}</strong>
        </button>
        <p>{peak ? 'Peak segment ' + peak.segment_id + ' · wind ' + forecastValue(peak.forecast?.wind_speed_kmh, 'km/h') + ' · precipitation ' + forecastValue(peak.forecast?.precipitation_mm, 'mm') : qualityLabels[window.data_quality]}</p>
      </li>
    })}</ul>
    <p className="route-explanation">{departure.explanation}</p>
  </Panel>
}

function AlternativeTable({ routes, selected, offset, onSelect }: {
  routes: AnalyzedRoute[]; selected: string; offset: number; onSelect: (id: string) => void
}) {
  return <Panel title="Compare routes" icon={<GitBranch size={17} />}
    description={routes.length === 1 ? 'OSRM returned one route for these endpoints.' : 'OSRM alternatives shown in provider order at the selected departure.'}>
    <div className="route-table-wrap" role="region" tabIndex={0} aria-label="Route distance, time and risk comparison">
      <table className="data-table route-alternatives">
        <thead><tr><th scope="col">Route</th><th scope="col">Distance</th><th scope="col">Drive time</th><th scope="col">Peak risk</th></tr></thead>
        <tbody>{routes.map((candidate, index) => {
          const comparison = candidate.departures.find(item => item.offset_hours === offset) ?? candidate.departures[0]
          return <tr key={candidate.id}>
            <th scope="row"><button type="button" aria-pressed={candidate.id === selected}
              onClick={() => onSelect(candidate.id)}>{index === 0 ? 'Primary' : 'Alternative ' + index}</button></th>
            <td>{number(candidate.distance_km)} km</td><td>{duration(candidate.duration_minutes)}</td>
            <td>{scoreText(comparison.score, comparison.data_quality)} <RiskLabel row={comparison} /></td>
          </tr>
        })}</tbody>
      </table>
    </div>
  </Panel>
}

function AnalysisResult({ result }: { result: RouteAnalysis }) {
  const [routeId, setRouteId] = useState(result.routes[0].id)
  const [offset, setOffset] = useState(result.routes[0].departures[0].offset_hours)
  const [segment, setSegment] = useState<number | null>(null)
  const route = result.routes.find(candidate => candidate.id === routeId) ?? result.routes[0]
  const departure = route.departures.find(item => item.offset_hours === offset) ?? route.departures[0]
  const selected = departure.segments.find(row => row.segment_id === (segment ?? departure.highest_risk_segment)) ?? departure.segments[0]
  return <div className="route-result">
    <section className="route-overview panel" aria-label="Route risk summary">
      <div className="route-overview-lead">
        <span className="eyebrow"><MapPin size={15} /> OSRM · OpenStreetMap</span>
        <h2>{result.origin.name} <ArrowRight size={18} /> {result.destination.name}</h2>
        <small>Analyzed {routeDate(result.evaluated_at)}</small>
      </div>
      <div><span>Peak route risk</span><strong>{scoreText(departure.score, departure.data_quality)}</strong><RiskLabel row={departure} /></div>
      <div><span>Estimated drive</span><strong>{duration(route.duration_minutes)}</strong><small>{number(route.distance_km)} km</small></div>
      <div><span>Data quality</span><strong className="route-quality">{qualityLabels[departure.data_quality]}</strong>
        <small>{departure.highest_risk_segment ? 'Highest scored · Segment ' + departure.highest_risk_segment : 'Peak unavailable'}</small></div>
    </section>
    <div className="route-map-grid">
      <Panel title="Segment risk map" icon={<Compass size={17} />} description="Select a line segment, weather marker, or numbered control.">
        <Suspense fallback={<Loading label="Loading route map…" />}>
          <RouteRiskMap routes={result.routes} route={route} departure={departure} selected={selected.segment_id} onSelect={setSegment} />
        </Suspense>
        <div className="route-map-legend" aria-label="Map risk colours">
          {(Object.keys(riskLabels) as RiskCategory[]).map(category =>
            <span key={category} style={riskStyle(category)}><i />{riskLabels[category]}</span>
          )}
        </div>
        <div className="segment-picker" role="group" aria-label="Select route segment">
          {departure.segments.map(row => <button key={row.segment_id} type="button" style={riskStyle(row.risk.category)}
            aria-pressed={selected.segment_id === row.segment_id} aria-label={'Segment ' + row.segment_id + ', ' + riskLabels[row.risk.category]}
            onClick={() => setSegment(row.segment_id)}>{row.segment_id}</button>)}
        </div>
      </Panel>
      <SegmentDetail row={selected} total={route.segments.length} />
    </div>
    <div className="route-compare-grid">
      <DepartureChart route={route} departure={departure} select={value => { setOffset(value); setSegment(null) }} />
      <AlternativeTable routes={result.routes} selected={route.id} offset={offset}
        onSelect={id => { setRouteId(id); setSegment(null) }} />
    </div>
    <Link to={'/assistant?' + new URLSearchParams({ origin: result.origin.name, destination: result.destination.name })}
      className="text-link w-fit">Set up monitoring for the primary route <ArrowRight size={15} /></Link>
    <p className="route-scope">Scores describe forecast hazards at sampled points. The fog model was evaluated on airport observations and has low held-out recall. Travel times are OSRM estimates without live traffic or closure checks.</p>
  </div>
}

function AnalysisLoader({ input }: { input: RouteAnalysisRequest }) {
  const load = useCallback((signal: AbortSignal) => analyzeRoute(input, signal), [input])
  const { state, retry } = useApi(load, 45000)
  if (state.status === 'loading') return <Panel title="Analyzing the route"><Loading label="Fetching route geometry, hourly forecasts, and official warnings…" /></Panel>
  if (state.status === 'error') return <Panel title="Route analysis unavailable"><ErrorState message={state.message} retry={retry} /></Panel>
  return <AnalysisResult result={state.data} />
}

export function RouteRiskPage() {
  const [submission, setSubmission] = useState<{ input: RouteAnalysisRequest; attempt: number }>()
  return <>
    <PageHeader title="Route risk intelligence" description="Compare road routes and departure windows using forecasts along the way."
      action={<span className="map-tag"><i /> Live route and forecast sources</span>} />
    <RouteForm onAnalyze={input => setSubmission(previous => ({ input, attempt: (previous?.attempt ?? 0) + 1 }))} />
    {submission ? <AnalysisLoader key={submission.attempt} input={submission.input} /> : <section className="route-empty">
      <div><CloudFog size={25} /><h2>Conditions change along the drive</h2>
        <p>Analyze a route to see how expected passage times line up with visibility, fog, wind, precipitation, and active warnings.</p>
        <span><Timer size={15} /> Departure forecasts <ShieldAlert size={15} /> Segment risk</span>
      </div>
    </section>}
  </>
}
