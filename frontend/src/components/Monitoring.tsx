import { Bell, Clock3, Pause, Radar, RefreshCw, Route } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useApi } from '../api'
import { cloudApi, type Journey, type JourneyRequest, type Notification } from '../cloudApi'
import type { CloudSession } from '../cloudAuth'
import { routeDate, scoreText } from '../routeRiskApi'
import { ErrorState, Loading, Panel } from './UI'

const delivery: Record<Notification['status'], string> = {
  pending: 'Pending SNS delivery', published: 'Accepted by SNS', in_app: 'In-app alert', cancelled: 'Cancelled', failed: 'SNS delivery failed',
}

export function Monitoring({ session, sns, draft }: {
  session: CloudSession; sns: boolean; draft: { origin: string; destination: string }
}) {
  const load = useCallback(async (signal: AbortSignal) => {
    const [journeys, alerts] = await Promise.all([cloudApi.journeys(session, signal), cloudApi.alerts(session, signal)])
    return { journeys, alerts }
  }, [session])
  const history = useApi(load)
  const { retry } = history
  const [pending, setPending] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  useEffect(() => {
    const interval = window.setInterval(retry, 60000)
    return () => window.clearInterval(interval)
  }, [retry])
  async function update(id: string, action: () => Promise<Journey>) {
    setPending(id)
    setError('')
    setNotice('')
    try {
      const result = await action()
      setNotice(result.active ? (result.email_notifications
        ? 'Monitoring scheduled. Confirm the SNS subscription email to receive email alerts.'
        : 'Monitoring scheduled. Alerts will appear here.') : 'Monitoring paused.')
      history.retry()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Monitoring could not be updated.')
    } finally {
      setPending(null)
    }
  }

  return <div className="agent-monitor">
    <Panel title="Route monitoring" description="Check the OSRM primary route on a schedule." icon={<Radar size={18} />}>
      <SubscribeForm key={draft.origin + '|' + draft.destination} draft={draft} sns={sns} pending={pending !== null}
        onSubmit={input => update('new', () => cloudApi.subscribe(session, input, AbortSignal.timeout(30000)))} />
      {error && <ErrorState message={error} />}
      {notice && <div className="agent-notice" role="status">{notice}</div>}
    </Panel>
    <Panel title="Journeys and alerts" description="Scheduled checks and SNS delivery history." icon={<Bell size={18} />}
      action={<button type="button" onClick={history.retry} aria-label="Refresh monitoring history" className="icon-button"><RefreshCw size={16} /></button>}>
      {history.state.status === 'loading' && <Loading label="Loading monitoring history…" />}
      {history.state.status === 'error' && <ErrorState message={history.state.message} retry={history.retry} />}
      {history.state.status === 'ready' && <div className="agent-monitor-history">
        {!history.state.data.journeys.length && <p className="agent-muted">No journeys scheduled.</p>}
        {history.state.data.journeys.map(journey => <article key={journey.id} className="agent-journey">
          <div><strong><Route size={15} /> {journey.origin} → {journey.destination}</strong>
            <p>{journey.latest ? scoreText(journey.latest.score, journey.latest.quality) + ' · ' + routeDate(journey.latest.checked_at) : 'Awaiting the first check'}</p>
            {journey.next_check_at && <small><Clock3 size={12} /> Due {routeDate(journey.next_check_at)}</small>}
          </div>
          {journey.active ? <button className="button secondary compact" type="button" disabled={pending !== null}
            onClick={() => update(journey.id, () => cloudApi.pause(session, journey.id, AbortSignal.timeout(15000)))}><Pause size={14} /> Pause</button>
            : <span className="agent-pill">Paused</span>}
        </article>)}
        <h3>Recent notifications</h3>
        {!history.state.data.alerts.length && <p className="agent-muted">No alerts recorded.</p>}
        {history.state.data.alerts.map(alert => <article key={alert.id} className="agent-notification">
          <div><strong>{alert.route}</strong><span>{scoreText(alert.score, alert.quality)}</span></div>
          <p>{alert.reason}</p><small>{delivery[alert.status]} · {routeDate(alert.created_at)}</small>
        </article>)}
      </div>}
    </Panel>
  </div>
}

function SubscribeForm({ draft, sns, pending, onSubmit }: {
  draft: { origin: string; destination: string }; sns: boolean; pending: boolean
  onSubmit: (input: JourneyRequest) => void
}) {
  const [origin, setOrigin] = useState(draft.origin)
  const [destination, setDestination] = useState(draft.destination)
  const [interval, setInterval] = useState(30)
  const [threshold, setThreshold] = useState(45)
  const [delta, setDelta] = useState(15)
  const [email, setEmail] = useState(sns)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSubmit({
      origin: origin.trim(), destination: destination.trim(), interval_minutes: interval,
      threshold, escalation_delta: delta, email_notifications: email && sns,
    })
  }

  return <form className="agent-monitor-form" onSubmit={submit}>
    <label>Monitor origin<input value={origin} required minLength={2} maxLength={100} onChange={event => setOrigin(event.target.value)} placeholder="Denver" /></label>
    <label>Monitor destination<input value={destination} required minLength={2} maxLength={100} onChange={event => setDestination(event.target.value)} placeholder="Vail" /></label>
    <label>Check interval<select value={interval} onChange={event => setInterval(Number(event.target.value))}>
      {[15, 30, 60, 120].map(minutes => <option value={minutes} key={minutes}>{minutes} minutes</option>)}
    </select></label>
    <label>Alert threshold<input required type="number" min={1} max={100} value={threshold} onChange={event => setThreshold(Number(event.target.value))} /></label>
    <label className="agent-span">Additional alert after a score increase of<input required type="number" min={1} max={100} value={delta} onChange={event => setDelta(Number(event.target.value))} /></label>
    {sns && <label className="agent-checkbox agent-span"><input type="checkbox" checked={email} onChange={event => setEmail(event.target.checked)} /> Send SNS alerts to my verified email</label>}
    <button type="submit" className="button primary agent-span" disabled={pending}><Radar size={16} /> {pending ? 'Updating monitoring…' : 'Subscribe to route'}</button>
  </form>
}
