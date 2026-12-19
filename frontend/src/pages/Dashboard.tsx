import { ArrowRight, CloudFog, Clock3, MapPin, Route, TriangleAlert } from 'lucide-react'
import { lazy, Suspense, useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, defaultRoute, mountainTime, sampleDate, type ConditionAlert, type Hours, useApi } from '../api'
import { AlertList, ErrorState, Loading, PageHeader, Panel, SampleBadge, WeatherCards, WindowPicker } from '../components/UI'
const RouteMap = lazy(() => import('../components/RouteMap'))
const VisibilityChart = lazy(() => import('../components/VisibilityChart'))

const loadRoute = (signal: AbortSignal) => api.route(defaultRoute, signal)

export function Dashboard() {
  const overview = useApi(api.overview)
  const route = useApi(loadRoute)
  const [focus, setFocus] = useState<ConditionAlert>()
  const [hours, setHours] = useState<Hours>(12)
  const loadTrends = useCallback((signal: AbortSignal) => api.analytics(hours, signal), [hours])
  const trends = useApi(loadTrends)
  const sample = overview.state.status === 'ready' ? overview.state.data : undefined

  return <>
    <PageHeader title="Conditions dashboard" description="Explore winter conditions along Colorado’s I-70 corridor."
      action={<Link to="/route-planner" className="button primary"><Route size={17} /> Plan a route <ArrowRight size={16} /></Link>} />
    <div className="context-strip dashboard-weather-link"><Link className="text-link" to="/weather"><CloudFog size={16} /> Live forecasts and fog predictions <ArrowRight size={15} /></Link><Link className="text-link" to="/route-risk"><Route size={16} /> Analyze a live route <ArrowRight size={15} /></Link></div>
    <div className="context-strip">
      <span className="corridor"><MapPin size={17} /> I-70 · Colorado Rockies</span>
      <div><SampleBadge />{sample && <span className="sample-clock"><Clock3 size={15} /> {sampleDate(sample.observed_at)} · {mountainTime(sample.observed_at)} MT</span>}</div>
    </div>
    {sample && <WeatherCards weather={sample.weather} />}
    {overview.state.status === 'loading' && <Loading label="Loading weather observations…" />}
    {overview.state.status === 'error' && <ErrorState message={overview.state.message} retry={overview.retry} />}
    <div className="dashboard-grid">
      <Panel title="Corridor map" description="Denver to Vail" action={<span className="map-tag"><i /> Sample route</span>} className="map-panel">
        {route.state.status === 'ready' && <Suspense fallback={<Loading label="Loading corridor map…" />}><RouteMap route={route.state.data} focus={focus} /></Suspense>}
        {route.state.status === 'loading' && <Loading label="Loading corridor map…" />}
        {route.state.status === 'error' && <ErrorState message={route.state.message} retry={route.retry} />}
      </Panel>
      <Panel title="Road alerts" description="Sample observations along the corridor" icon={<TriangleAlert size={17} />} className="dashboard-alerts">
        {sample && <AlertList alerts={sample.alerts} onSelect={route.state.status === 'ready' ? alert => setFocus({ ...alert }) : undefined} />}
        {overview.state.status === 'loading' && <Loading label="Loading alerts…" />}
        {overview.state.status === 'error' && <ErrorState message={overview.state.message} retry={overview.retry} />}
        <div className="panel-footer"><Link to="/risk-analysis" className="text-link">View risk analysis <ArrowRight size={15} /></Link></div>
      </Panel>
    </div>
    <Panel title="Visibility trend" description="Hourly sample observations · Mountain Time" action={<WindowPicker value={hours} onChange={setHours} />}>
      {trends.state.status === 'ready' && <Suspense fallback={<Loading label="Loading visibility chart…" />}><VisibilityChart analytics={trends.state.data} /></Suspense>}
      {trends.state.status === 'loading' && <Loading label="Loading visibility history…" />}
      {trends.state.status === 'error' && <ErrorState message={trends.state.message} retry={trends.retry} />}
    </Panel>
  </>
}
