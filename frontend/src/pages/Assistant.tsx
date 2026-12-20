import { Activity, ArrowRight, Bell, CircleCheck, CloudFog, Database, LockKeyhole, LogIn, LogOut, Radar, Send, Sparkles, TriangleAlert } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useApi } from '../api'
import { cloudApi, type AgentReply, type Evidence } from '../cloudApi'
import { completeSignIn, currentSession, loginConfigured, signIn, signOut, type CloudSession } from '../cloudAuth'
import { Monitoring } from '../components/Monitoring'
import { RouteEvidenceFallback } from '../components/RouteEvidenceFallback'
import { ErrorState, Loading, PageHeader, Panel } from '../components/UI'
import { routeDate, scoreText } from '../routeRiskApi'
import './agent.css'

type Turn = { question: string; reply?: AgentReply; error?: string }
const draftKey = 'fogguard.monitor.draft'
const starters = ['Compare departures from Denver to Vail', 'Check fog at Denver International', 'Review official advisories near Georgetown']

function EvidenceCard({ evidence, onDraft }: { evidence: Evidence; onDraft: (draft: { origin: string; destination: string }) => void }) {
  const { details } = evidence
  const values = details.forecast
  return <article className={'agent-evidence ' + evidence.status}>
    <header>
      <span className="agent-evidence-icon">{evidence.status === 'ok' ? <CircleCheck size={17} /> : <TriangleAlert size={17} />}</span>
      <div><h3>{evidence.title}</h3><p>{evidence.source}{evidence.as_of ? ' · ' + routeDate(evidence.as_of) : ''}</p></div>
      <span className="agent-pill evidence-state">{evidence.status === 'ok' ? 'Retrieved' : evidence.status}</span>
    </header>
    <p>{evidence.message}</p>
    {values && <div className="agent-evidence-stats">
      {[['Temperature', values.temperature_c, '°C'], ['Humidity', values.relative_humidity_pct, '%'], ['Dew point', values.dew_point_c, '°C'], ['Visibility', values.visibility_m, 'm'], ['Wind', values.wind_speed_kmh, 'km/h'], ['Precipitation', values.precipitation_mm, 'mm']].map(([label, value, unit]) =>
        <div key={String(label)}><small>{label}</small><strong>{value === null ? 'Unavailable' : value + ' ' + unit}</strong></div>
      )}
    </div>}
    {details.departure_windows && <ul className="agent-evidence-rows">{details.departure_windows.map(window =>
      <li key={window.departure_at}><span>{routeDate(window.departure_at)}</span><strong>{scoreText(window.score, window.data_quality)}</strong></li>
    )}</ul>}
    {details.peak_factors?.length ? <ul className="agent-evidence-rows">{details.peak_factors.map(factor =>
      <li key={factor.label}><span>{factor.label} · {factor.detail}</span><strong>+{factor.points}</strong></li>
    )}</ul> : null}
    {details.alerts?.length ? <ul className="agent-evidence-rows">{details.alerts.map((alert, index) =>
      <li key={alert.event + index}><span>{alert.event} · {alert.headline}</span><strong>{alert.severity}</strong></li>
    )}</ul> : null}
    {details.model_version && <small className="agent-muted">Model {details.model_version}</small>}
    {details.draft && <button type="button" className="button secondary compact" onClick={() => onDraft(details.draft!)}>Use route in monitoring form <ArrowRight size={14} /></button>}
  </article>
}

function AgentChat({ session, onDraft }: { session: CloudSession; onDraft: (draft: { origin: string; destination: string }) => void }) {
  const [message, setMessage] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [pending, setPending] = useState(false)
  const [validation, setValidation] = useState('')
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])

  async function ask(question: string, replaceLast = false) {
    if (pending) return
    const context = replaceLast ? turns.slice(0, -1) : turns
    setTurns([...context, { question }])
    setPending(true)
    setMessage('')
    const request = new AbortController()
    controller.current = request
    const deadline = window.setTimeout(() => request.abort('timeout'), 66000)
    try {
      const reply = await cloudApi.ask(session, question, context.slice(-6).map(turn => turn.question), request.signal)
      setTurns([...context, { question, reply }])
    } catch (failure) {
      if (!request.signal.aborted || request.signal.reason === 'timeout') {
        const error = request.signal.reason === 'timeout' ? 'The assistant timed out. Try a narrower question.'
          : failure instanceof Error ? failure.message : 'The assistant is unavailable.'
        setTurns([...context, { question, error }])
      }
    } finally {
      window.clearTimeout(deadline)
      setPending(false)
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const question = message.trim()
    if (question.length < 3) {
      setValidation('Enter at least 3 characters.')
      return
    }
    setValidation('')
    void ask(question)
  }

  return <Panel title="Travel assistant" description="Amazon Bedrock · Strands Agents" icon={<Sparkles size={18} />}>
    <div className="assistant-body">
      {!turns.length && <div className="agent-starters">
        <h3>Plan with current evidence</h3>
        {starters.map(starter => <button className="button secondary compact" type="button" key={starter} onClick={() => setMessage(starter)}>{starter} <ArrowRight size={14} /></button>)}
      </div>}
      {turns.map((turn, index) => <section className="agent-turn" key={index}>
        <div className="chat-message"><strong>Your question</strong><p>{turn.question}</p></div>
        {turn.error && <ErrorState message={turn.error} retry={!pending && index === turns.length - 1 ? () => void ask(turn.question, true) : undefined} />}
        {turn.reply && <>
          <div className="agent-answer"><Sparkles size={17} /><p>{turn.reply.message}</p></div>
          {turn.reply.evidence.length > 0 && <div className="agent-tool-log">
            <h3><Activity size={16} /> Tool activity</h3>
            {turn.reply.evidence.map(evidence => <EvidenceCard key={evidence.id} evidence={evidence} onDraft={onDraft} />)}
          </div>}
        </>}
      </section>)}
      {pending && <Loading label="Retrieving tool evidence…" />}
      <form onSubmit={submit} className="assistant-form">
        <label htmlFor="agent-message">Your travel question</label>
        <textarea id="agent-message" maxLength={600} rows={3} placeholder="How does leaving in three hours change risk on my route?" value={message}
          onChange={event => { setMessage(event.target.value); setValidation('') }} />
        {validation && <span role="alert" className="field-error">{validation}</span>}
        <div><span>{message.length}/600</span><button className="button primary" type="submit" disabled={pending}>Send question <Send size={15} /></button></div>
      </form>
    </div>
  </Panel>
}

export function Assistant() {
  const status = useApi(cloudApi.status)
  const [session, setSession] = useState(currentSession)
  const [authError, setAuthError] = useState('')
  const [params] = useSearchParams()
  const [draft, setDraft] = useState({ origin: params.get('origin') || 'Denver', destination: params.get('destination') || 'Vail' })
  useEffect(() => {
    let active = true
    completeSignIn().then(
      value => {
        if (!active) return
        setSession(value)
        const savedDraft = sessionStorage.getItem(draftKey)
        if (value && savedDraft) {
          sessionStorage.removeItem(draftKey)
          try {
            const saved = JSON.parse(savedDraft)
            if (typeof saved.origin === 'string' && typeof saved.destination === 'string') setDraft(saved)
          } catch { /* Ignore an incomplete draft. */ }
        }
      },
      error => { if (active) setAuthError(error.message) },
    )
    return () => { active = false }
  }, [])
  const availability = status.state.status === 'ready' ? status.state.data : null
  const authenticated = Boolean(session)
  const available = availability?.agent_configured || availability?.monitoring_configured
  return <>
    <PageHeader title="AI travel assistant" description="Ask about forecasts, departure windows, road risk, and official advisories."
      action={session ? <button className="button secondary" type="button" onClick={() => { setSession(null); signOut() }}><LogOut size={16} /> Sign out</button>
        : available && loginConfigured && <button className="button primary" type="button" onClick={() => {
          sessionStorage.setItem(draftKey, JSON.stringify(draft))
          void signIn().catch(error => setAuthError(error.message))
        }}><LogIn size={16} /> Sign in</button>} />
    {authError && <ErrorState message={authError} />}
    {status.state.status === 'loading' && <Loading label="Checking cloud services…" />}
    {status.state.status === 'error' && <ErrorState message={status.state.message} retry={status.retry} />}
    {availability && <div className="agent-grid">
      <div className="agent-monitor">
      {session && availability.agent_configured ? <AgentChat session={session} onDraft={setDraft} />
        : <Panel title="Travel assistant" description="Forecast and route evidence" icon={<Sparkles size={18} />}>
          <div className="agent-empty">
            <span className="metric-icon cyan">{authenticated ? <Database size={21} /> : <LockKeyhole size={21} />}</span>
            <h3>{availability.agent_configured ? 'Connect your account' : 'Cloud assistant offline'}</h3>
            <p>{availability.agent_configured && loginConfigured ? 'Sign in to ask a question and review the tools used in the answer.'
              : 'The assistant needs a configured Bedrock model and Cognito sign-in. Live forecasts and route risk are available directly.'}</p>
            <div><Link className="button secondary" to="/route-risk">Open route risk <ArrowRight size={15} /></Link>
              <Link className="button secondary" to="/weather"><CloudFog size={16} /> Weather intelligence</Link></div>
          </div>
        </Panel>}
        <RouteEvidenceFallback key={JSON.stringify(draft)} origin={draft.origin} destination={draft.destination} />
      </div>
      {session && availability.monitoring_configured ? <Monitoring session={session} sns={availability.sns_configured} draft={draft} />
        : <Panel title="Route monitoring" icon={<Radar size={18} />} description="Journey checks and notification history">
          <div className="agent-empty compact-empty"><Bell size={21} />
            <p>{availability.monitoring_configured ? 'Sign in to configure a journey and view its monitoring history.'
              : 'DynamoDB monitoring is unavailable in this environment.'}</p>
          </div>
        </Panel>}
    </div>}
  </>
}
