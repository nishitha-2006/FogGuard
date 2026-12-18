import { lazy, Suspense, useCallback, useState } from 'react'
import { api, mountainTime, type Hours, useApi } from '../api'
import { ErrorState, Loading, PageHeader, Panel, SampleBadge, WindowPicker } from '../components/UI'
const VisibilityChart = lazy(() => import('../components/VisibilityChart'))

export function AnalyticsPage() {
  const [hours, setHours] = useState<Hours>(12)
  const load = useCallback((signal: AbortSignal) => api.analytics(hours, signal), [hours])
  const { state, retry } = useApi(load)
  const data = state.status === 'ready' ? state.data : undefined
  const values = data?.visibility.map(sample => sample.visibility_mi) ?? []
  return <>
    <PageHeader title="Analytics" description="Explore hourly visibility recorded in the winter corridor scenario." action={<SampleBadge />} />
    {data && <div className="analytics-metrics">
      <article className="panel"><span>Lowest visibility</span><strong>{Math.min(...values).toFixed(1)} mi</strong></article>
      <article className="panel"><span>Average visibility</span><strong>{(values.reduce((sum, value) => sum + value, 0) / values.length).toFixed(1)} mi</strong></article>
      <article className="panel"><span>Hourly observations</span><strong>{values.length}</strong></article>
    </div>}
    <Panel title="Visibility history" description="I-70 sample corridor · Mountain Time" action={<WindowPicker value={hours} onChange={setHours} />} className="analytics-chart">
      {data && <Suspense fallback={<Loading label="Loading visibility chart…" />}><VisibilityChart analytics={data} /></Suspense>}
      {state.status === 'loading' && <Loading label="Loading visibility history…" />}
      {state.status === 'error' && <ErrorState message={state.message} retry={retry} />}
    </Panel>
    {data && <Panel title="Hourly observations" description="The five most recent entries in the selected window.">
      <table className="data-table">
        <thead><tr><th scope="col">Time (MT)</th><th scope="col">Visibility</th></tr></thead>
        <tbody>{data.visibility.slice(-5).reverse().map(sample =>
          <tr key={sample.observed_at}><td>{mountainTime(sample.observed_at)}</td><td>{sample.visibility_mi.toFixed(1)} mi</td></tr>
        )}</tbody>
      </table>
    </Panel>}
  </>
}
