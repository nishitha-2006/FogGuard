import { ArrowRight, MessageSquare, Send, Sparkles } from 'lucide-react'
import { useCallback, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError, useApi } from '../api'
import { ErrorState, Loading, PageHeader, Panel } from '../components/UI'

function AssistantStatus({ message }: { message: string }) {
  const load = useCallback(async (signal: AbortSignal) => {
    try {
      return await api.assistant(message, signal)
    } catch (error) {
      if (error instanceof ApiError && error.status === 501) return { detail: error.message }
      throw error
    }
  }, [message])
  const { state, retry } = useApi(load)
  if (state.status === 'loading') return <Loading label="Checking assistant availability…" />
  if (state.status === 'error') return <ErrorState message={state.message} retry={retry} />
  return <p className="notice" role="status">{state.data.detail}</p>
}

export function Assistant() {
  const [message, setMessage] = useState('')
  const [submitted, setSubmitted] = useState({ message: '', attempt: 0 })
  const [error, setError] = useState('')
  function send(event: FormEvent) {
    event.preventDefault()
    if (message.trim().length < 3) {
      setError('Enter at least 3 characters.')
      return
    }
    setError('')
    setSubmitted(previous => ({ message: message.trim(), attempt: previous.attempt + 1 }))
    setMessage('')
  }
  return <>
    <PageHeader title="AI travel assistant" description="Winter trip questions and assistant availability." />
    <div className="assistant-grid">
      <Panel title="Assistant preview" icon={<Sparkles size={19} />}>
        <div className="assistant-body">
          <div className="assistant-intro"><span className="metric-icon cyan"><MessageSquare size={23} /></span>
            <div><h3>Assistant integration pending</h3><p>Phase 1 supports message validation and an availability response.</p></div>
          </div>
          {submitted.message && <>
            <div className="chat-message"><strong>Your message</strong><p>{submitted.message}</p></div>
            <AssistantStatus key={submitted.attempt} message={submitted.message} />
          </>}
          <form onSubmit={send} className="assistant-form">
            <label htmlFor="message">Your travel question</label>
            <textarea id="message" maxLength={600} rows={4} placeholder="What conditions appear in the Vail Pass sample?" value={message} onChange={event => { setMessage(event.target.value); setError('') }} />
            {error && <span className="field-error" role="alert">{error}</span>}
            <div><span>{message.length}/600</span><button className="button primary" type="submit">Send message <Send size={15} /></button></div>
          </form>
        </div>
      </Panel>
      <Panel title="Explore the scenario" description="Browse the route and weather data available in Phase 1.">
        <div className="assistant-links"><Link to="/route-planner" className="text-link">Plan a sample route <ArrowRight size={16} /></Link><Link to="/risk-analysis" className="text-link">Review sample hazards <ArrowRight size={16} /></Link></div>
      </Panel>
    </div>
  </>
}
