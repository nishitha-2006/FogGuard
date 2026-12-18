import type { ReactNode } from 'react'
import { Activity, CloudFog, Eye, FlaskConical, LoaderCircle, ShieldAlert, Thermometer, TriangleAlert, Wind } from 'lucide-react'
import type { ConditionAlert, Hours, Severity, Weather } from '../api'

export function SampleBadge() {
  return <span className="sample-badge"><FlaskConical size={13} /> Development sample</span>
}

export function PageHeader({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <header className="page-heading">
    <div><h1>{title}</h1><p>{description}</p></div>
    {action}
  </header>
}

export function Panel({ title, description, icon, action, children, className = '' }: {
  title: string; description?: string; icon?: ReactNode; action?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={'panel ' + className}>
    <header className="panel-heading">
      <div className="min-w-0"><h2>{icon}{title}</h2>{description && <p>{description}</p>}</div>
      {action}
    </header>
    {children}
  </section>
}

export function Loading({ label = 'Loading sample data…' }: { label?: string }) {
  return <div className="state-box" role="status"><LoaderCircle className="animate-spin" size={21} />{label}</div>
}

export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="state-box error-state" role="alert">
    <TriangleAlert size={20} /><span>{message}</span>
    {retry && <button className="button secondary compact" onClick={retry}>Try again</button>}
  </div>
}

export function WindowPicker({ value, onChange }: { value: Hours; onChange: (hours: Hours) => void }) {
  const windows: Hours[] = [6, 12, 24]
  return <div className="segment-control" role="group" aria-label="Sample time window">{windows.map(hours =>
    <button key={hours} aria-pressed={hours === value} onClick={() => onChange(hours)}>{hours}h</button>
  )}</div>
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={'severity ' + severity}>{severity}</span>
}

const alertIcons = { high: CloudFog, moderate: ShieldAlert, low: Wind }

export function AlertList({ alerts, onSelect }: {
  alerts: ConditionAlert[]; onSelect?: (alert: ConditionAlert) => void
}) {
  if (!alerts.length) return <p className="empty-copy">There are no sample alerts along this segment.</p>
  return <ul className="alert-list">{alerts.map(alert => {
    const Icon = alertIcons[alert.severity]
    const content = <>
      <span className={'alert-icon ' + alert.severity}><Icon size={19} /></span>
      <span className="alert-copy">
        <strong>{alert.title}</strong><span>{alert.location}</span>
      </span>
      <SeverityBadge severity={alert.severity} />
    </>
    return <li key={alert.id}>{onSelect
      ? <button className="alert-row" onClick={() => onSelect(alert)} title={'Show ' + alert.title + ' on map'}>{content}</button>
      : <div className="alert-row">{content}</div>
    }</li>
  })}</ul>
}

export function WeatherCards({ weather }: { weather: Weather }) {
  const cards = [
    { label: 'Visibility', value: weather.visibility_mi, unit: 'mi', note: 'Reduced visibility', icon: Eye, tint: 'cyan' },
    { label: 'Temperature', value: weather.temperature_f + '°', unit: 'F', note: 'Below freezing', icon: Thermometer, tint: 'violet' },
    { label: 'Wind speed', value: weather.wind_mph, unit: 'mph', note: weather.wind_direction + ' direction', icon: Wind, tint: 'blue' },
    { label: 'Road surface', value: weather.road_surface, note: 'Sample condition', icon: Activity, tint: 'amber' },
  ]
  return <div className="weather-grid">{cards.map(({ label, value, unit, note, icon: Icon, tint }) =>
    <article key={label} className="weather-card panel">
      <div className="weather-label"><span className={'metric-icon ' + tint}><Icon size={17} /></span>{label}</div>
      <div className="weather-value">{value}{unit && <span>{unit}</span>}</div>
      <p>{note}</p>
    </article>
  )}</div>
}
