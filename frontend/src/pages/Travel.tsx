import { ArrowDownUp, ArrowRight, MapPin, Route, ShieldAlert } from 'lucide-react'
import { lazy, Suspense, useCallback, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, defaultRoute, places, type Place, type RouteRequest, useApi } from '../api'
import { AlertList, ErrorState, Loading, PageHeader, Panel, SampleBadge, SeverityBadge } from '../components/UI'

const RouteMap = lazy(() => import('../components/RouteMap'))

function getPlace(candidate: string | null, fallback: Place): Place {
  return places.find(place => place === candidate) ?? fallback
}

function routeQuery({ origin, destination }: RouteRequest) {
  return '?' + new URLSearchParams({ origin, destination }).toString()
}

function RouteForm({ initial, risk, onSubmit }: { initial: RouteRequest; risk: boolean; onSubmit: (route: RouteRequest) => void }) {
  const [origin, setOrigin] = useState(initial.origin)
  const [destination, setDestination] = useState(initial.destination)
  const [error, setError] = useState('')
  function submit(event: FormEvent) {
    event.preventDefault()
    if (origin === destination) {
      setError('Choose a destination different from your origin.')
      return
    }
    setError('')
    onSubmit({ origin, destination })
  }
  return <form className="route-form" onSubmit={submit}>
    <label><span id="sample-route-origin-label">Origin</span><select aria-labelledby="sample-route-origin-label" value={origin} onChange={event => { setOrigin(event.target.value as Place); setError('') }}>{places.map(place => <option key={place}>{place}</option>)}</select></label>
    <button type="button" className="icon-button swap" aria-label="Swap origin and destination" onClick={() => { setOrigin(destination); setDestination(origin); setError('') }}><ArrowDownUp size={18} /></button>
    <label><span id="sample-route-destination-label">Destination</span><select aria-labelledby="sample-route-destination-label" value={destination} onChange={event => { setDestination(event.target.value as Place); setError('') }}>{places.map(place => <option key={place}>{place}</option>)}</select></label>
    {error && <p className="field-error" role="alert">{error}</p>}
    <button className="button primary w-full" type="submit">{risk ? 'Analyze sample risk' : 'Show sample route'} <ArrowRight size={17} /></button>
  </form>
}

export function Travel({ risk = false }: { risk?: boolean }) {
  const [params, setParams] = useSearchParams()
  const origin = getPlace(params.get('origin'), defaultRoute.origin)
  const destination = getPlace(params.get('destination'), defaultRoute.destination)
  const [attempt, setAttempt] = useState(0)

  return <>
    <PageHeader title={risk ? 'Risk analysis' : 'Route planner'}
      description={risk ? 'Review the recorded hazards along a segment of the development scenario.' : 'Choose two stops to explore a sample drive through the Colorado Rockies.'}
      action={<div className="flex flex-wrap items-center gap-2">
        <SampleBadge /><Link to="/route-risk" className="button secondary compact">Analyze a live route <ArrowRight size={15} /></Link>
      </div>} />
    <div className="travel-grid">
      <Panel title={risk ? 'Trip segment' : 'Build your route'} description="I-70 · Colorado Rockies" icon={risk ? <ShieldAlert size={18} /> : <Route size={18} />}>
        <RouteForm key={origin + destination} initial={{ origin, destination }} risk={risk} onSubmit={(route) => {
          setParams(route)
          setAttempt(value => value + 1)
        }} />
      </Panel>
      <div key={origin + destination + attempt} className="travel-result">
        {risk ? <RiskResult origin={origin} destination={destination} /> : <RouteResult origin={origin} destination={destination} />}
      </div>
    </div>
  </>
}

function RouteResult({ origin, destination }: RouteRequest) {
  const load = useCallback((signal: AbortSignal) => api.route({ origin, destination }, signal), [origin, destination])
  const { state, retry } = useApi(load)
  return <Panel title={origin + ' → ' + destination} description="Illustrative route geometry" className="map-panel"
    action={state.status === 'ready' && <span className="map-tag"><MapPin size={14} />{state.data.distance_mi} mi</span>}>
    {state.status === 'ready' && <>
      <Suspense fallback={<Loading label="Loading corridor map…" />}><RouteMap route={state.data} /></Suspense>
      <div className="panel-body"><AlertList alerts={state.data.alerts} /></div>
      <div className="panel-footer"><Link className="text-link" to={'/risk-analysis' + routeQuery({ origin, destination })}>Review sample hazards <ArrowRight size={16} /></Link></div>
    </>}
    {state.status === 'loading' && <Loading label="Loading sample route…" />}
    {state.status === 'error' && <ErrorState message={state.message} retry={retry} />}
  </Panel>
}

function RiskResult({ origin, destination }: RouteRequest) {
  const load = useCallback((signal: AbortSignal) => api.risk({ origin, destination }, signal), [origin, destination])
  const { state, retry } = useApi(load)
  return <Panel title={origin + ' → ' + destination} description="Sample route observations">
    {state.status === 'ready' && <>
      <div className="risk-summary"><ShieldAlert size={21} /><span>Highest sample severity</span>
        {state.data.highest_sample_severity ? <SeverityBadge severity={state.data.highest_sample_severity} /> : <strong>No sample alerts</strong>}
      </div>
      <div className="risk-cards">{state.data.observations.map(alert =>
        <article key={alert.id}><div><h3>{alert.title}</h3><SeverityBadge severity={alert.severity} /></div><small>{alert.location}</small><p>{alert.detail}</p></article>
      )}</div>
      <div className="panel-footer"><Link className="text-link" to={'/route-planner' + routeQuery({ origin, destination })}>See route map <ArrowRight size={16} /></Link></div>
    </>}
    {state.status === 'loading' && <Loading label="Loading sample hazards…" />}
    {state.status === 'error' && <ErrorState message={state.message} retry={retry} />}
  </Panel>
}
