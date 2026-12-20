import { ArrowRight, CalendarClock, CloudFog, CloudRain, Droplets, Eye, Gauge, MapPin, RefreshCw, Sparkles, Thermometer, Wind } from 'lucide-react'
import { useCallback, useState } from 'react'
import { useApi } from '../api'
import { ErrorState, Loading, PageHeader, Panel } from '../components/UI'
import { forecastApi, formatForecastTime, stations, type Forecast, type ForecastHour, type ModelInfo, type Prediction, type StationCode } from '../forecastApi'
import './forecast.css'

const weatherFields = [
  { field: 'temperature_c', label: 'Temperature', icon: Thermometer, unit: '°C', tint: 'violet' },
  { field: 'relative_humidity_pct', label: 'Relative humidity', icon: Droplets, unit: '%', tint: 'cyan' },
  { field: 'dew_point_c', label: 'Dew point', icon: Droplets, unit: '°C', tint: 'violet' },
  { field: 'wind_speed_kmh', label: 'Wind speed', icon: Wind, unit: 'km/h', tint: 'blue' },
  { field: 'precipitation_mm', label: 'Precipitation', icon: CloudRain, unit: 'mm', tint: 'blue' },
  { field: 'visibility_m', label: 'Provider visibility', icon: Eye, unit: 'km', tint: 'amber' },
] as const

function ForecastWeather({ hour }: { hour: ForecastHour }) {
  return <div className="forecast-weather">{weatherFields.map(({ field, label, icon: Icon, unit, tint }) => {
    const measurement = hour[field]
    const value = measurement === null ? null : field === 'visibility_m' ? measurement / 1000 : measurement
    return <article key={field}>
      <span className={'metric-icon ' + tint}><Icon size={16} /></span>
      <div><p>{label}</p>
        <strong>{value === null ? 'Unavailable' : <>{value.toLocaleString('en-US', { maximumFractionDigits: 2 })}<small>{unit}</small></>}</strong>
      </div>
    </article>
  })}</div>
}

function AttributionBars({ result }: { result: Prediction }) {
  const { contributions, score_space, base_score } = result.explanation
  const max = Math.max(...contributions.map(item => Math.abs(item.shap_value)), 0.0000001)
  return <Panel title="Why this prediction?" description={'Local TreeSHAP · signed contributions in ' + score_space} icon={<Sparkles size={17} />}>
    <div className="forecast-panel-body">
      <p className="forecast-caption">Base score {base_score.toFixed(3)}. Contributions affect the model score before probability calibration.</p>
      <ul className="attribution-list">{contributions.map(item => {
        const width = (Math.abs(item.shap_value) / max) * 50
        return <li key={item.feature}>
          <div><strong>{item.label}</strong><span>{item.value.toFixed(2)} {item.unit}</span></div>
          <div className="attribution-track" aria-hidden="true">
            <i style={{ width: width + '%', left: (item.shap_value < 0 ? 50 - width : 50) + '%' }} className={item.shap_value < 0 ? 'decreases' : 'increases'} />
          </div>
          <span className="attribution-value">{item.shap_value >= 0 ? '+' : ''}{item.shap_value.toFixed(3)}</span>
        </li>
      })}</ul>
    </div>
  </Panel>
}

function percentage(value: number) {
  if (value > 0 && value < 0.0001) return '<0.01%'
  if (value < 1 && value > 0.9999) return '>99.99%'
  return new Intl.NumberFormat('en-US', {
    style: 'percent', maximumFractionDigits: value < .01 || value > .99 ? 2 : 1,
  }).format(value)
}

function PredictionCards({ result }: { result: Prediction }) {
  const visibility = result.visibility_category === 'fog_limited_le_1km' ? 'Fog-limited · ≤1 km' : 'Fog-limited visibility not indicated'
  return <section className="prediction-area" aria-label="Fog model results">
    <div className="prediction-strip panel">
      <article><span><CloudFog size={17} />Fog probability</span><strong>{percentage(result.fog_probability)}</strong></article>
      <article><span><Eye size={17} />Predicted visibility category</span><strong>{visibility}</strong></article>
      <article><span><Gauge size={17} />Fog risk band</span><strong className={'forecast-risk ' + result.risk_category}>{result.risk_category}</strong></article>
    </div>
    <div className="model-run-label"><span>{formatForecastTime(result.forecast.valid_at)}</span><span>Forecast retrieved {formatForecastTime(result.forecast_retrieved_at)}</span></div>
    <AttributionBars result={result} />
  </section>
}

function ForecastSelection({ forecast, refresh }: { forecast: Forecast; refresh: () => void }) {
  const [selectedAt, setSelectedAt] = useState(forecast.hours[0].valid_at)
  const [submitted, setSubmitted] = useState(0)
  const selected = forecast.hours.find(hour => hour.valid_at === selectedAt) ?? forecast.hours[0]
  return <>
    <Panel title="Hourly weather forecast" icon={<CalendarClock size={17} />}
      description={'Open-Meteo · retrieved ' + formatForecastTime(forecast.retrieved_at)}
      action={<button type="button" className="button secondary compact" onClick={refresh}><RefreshCw size={14} /> Refresh</button>}>
      <div className="forecast-panel-body">
        <form className="forecast-controls" onSubmit={event => { event.preventDefault(); setSubmitted(attempt => attempt + 1) }}>
          <label htmlFor="forecast-hour">Forecast valid at
            <select id="forecast-hour" value={selected.valid_at} onChange={event => {
              setSelectedAt(event.target.value)
              setSubmitted(0)
            }}>
              {forecast.hours.map(hour => <option key={hour.valid_at} value={hour.valid_at}>{formatForecastTime(hour.valid_at)}</option>)}
            </select>
          </label>
          <button type="submit" className="button primary">Predict fog <ArrowRight size={16} /></button>
        </form>
        <ForecastWeather hour={selected} />
        <p className="forecast-caption">Open-Meteo’s visibility is a forecast. Precipitation is the total for the preceding hour.</p>
      </div>
    </Panel>
    {submitted > 0 && <PredictionRun station={forecast.station.code} validAt={selected.valid_at} key={selected.valid_at + submitted} />}
  </>
}

function PredictionRun({ station, validAt }: { station: StationCode; validAt: string }) {
  const load = useCallback((signal: AbortSignal) => forecastApi.predict(station, validAt, signal), [station, validAt])
  const { state, retry } = useApi(load, 45000)
  if (state.status === 'loading') return <Loading label="Running the trained fog model…" />
  if (state.status === 'error') return <ErrorState message={state.message} retry={retry} />
  return <PredictionCards result={state.data} />
}

function ForecastExplorer({ station }: { station: StationCode }) {
  const load = useCallback((signal: AbortSignal) => forecastApi.weather(station, signal), [station])
  const { state, retry } = useApi(load)
  if (state.status === 'ready') return <ForecastSelection forecast={state.data} refresh={retry} />
  return <Panel title="Hourly weather forecast" description="Open-Meteo" icon={<CalendarClock size={17} />}>
    {state.status === 'loading' ? <Loading label="Fetching the latest forecast…" /> : <ErrorState message={state.message} retry={retry} />}
  </Panel>
}

function ModelDetails({ model }: { model: ModelInfo }) {
  const largest = Math.max(...model.feature_importance.map(item => item.mean_abs_shap), 0.0000001)
  const test = model.splits.test
  const deployed = Object.values(model.candidates).find(candidate => candidate.name === model.algorithm)
  return <div className="forecast-model">
    <Panel title="Model information" description="Calibrated on historical airport observations">
      <div className="forecast-panel-body model-summary">
        <span className="eyebrow"><Sparkles size={14} /> Deployed classifier</span>
        <h3>{model.algorithm}</h3><code>{model.version}</code>
        <dl>
          <div><dt>Target</dt><dd>{model.target}</dd></div>
          <div><dt>Decision threshold</dt><dd>{percentage(model.threshold)}</dd></div>
          <div><dt>Training stations</dt><dd>{model.stations.map(code => 'K' + code).join(', ')}</dd></div>
          <div><dt>Observation source</dt><dd>{model.source}</dd></div>
        </dl>
        {deployed && <p className="forecast-caution">
          At the deployed threshold, the model detected {deployed.test.confusion_matrix[1][1]} of {deployed.test.fog_events} fog events in the 2025 airport holdout.
        </p>}
      </div>
    </Panel>
    <Panel title="Feature importance" description={'Mean absolute TreeSHAP on validation · ' + model.score_space}>
      <ul className="importance-list">{model.feature_importance.map(item =>
        <li key={item.feature}><div><strong>{item.label}</strong><span>{item.mean_abs_shap.toFixed(3)}</span></div>
          <div className="importance-track" aria-hidden="true"><i style={{ width: (item.mean_abs_shap / largest) * 100 + '%' }} /></div></li>
      )}</ul>
    </Panel>
    <Panel title="Held-out evaluation" description={test.rows.toLocaleString() + ' airport hours · ' + test.fog_events.toLocaleString() + ' observed fog events'}>
      <div className="forecast-panel-body">
        <div className="forecast-table-wrap" tabIndex={0} role="region" aria-label="Compare model metrics">
          <table className="data-table forecast-table"><thead><tr><th scope="col">Model</th><th scope="col">F1</th><th scope="col">ROC-AUC</th><th scope="col">Precision</th><th scope="col">Recall</th></tr></thead>
            <tbody>{Object.values(model.candidates).map(candidate =>
              <tr key={candidate.name}><th scope="row">{candidate.name}</th><td>{candidate.test.f1.toFixed(3)}</td><td>{candidate.test.roc_auc.toFixed(3)}</td><td>{candidate.test.precision.toFixed(3)}</td><td>{candidate.test.recall.toFixed(3)}</td></tr>
            )}</tbody>
          </table>
        </div>
        <p className="forecast-caption">These scores describe the historical holdout. Live forecasts and road conditions can differ from station observations.</p>
      </div>
    </Panel>
  </div>
}

export function ForecastPage() {
  const [station, setStation] = useState<StationCode>('DEN')
  const model = useApi(forecastApi.modelInfo, 45000)

  return <>
    <PageHeader title="Weather intelligence" description="Explore hourly forecasts and estimate fog risk near a Colorado airport."
      action={<span className="map-tag"><i /> Open-Meteo forecast</span>} />
    <div className="context-strip forecast-context"><span className="corridor"><MapPin size={17} /> Colorado airport locations</span>
      <label htmlFor="forecast-station">Station
        <select id="forecast-station" value={station} onChange={event => setStation(event.target.value as StationCode)}>
          {Object.entries(stations).map(([code, label]) => <option key={code} value={code}>{label} · K{code}</option>)}
        </select>
      </label>
    </div>
    <div className="forecast-grid">
      <div className="forecast-main">
        <ForecastExplorer station={station} key={station} />
        <p className="forecast-caption">Fog risk bands describe the modeled fog event. Other causes of reduced visibility and road hazards are outside the model’s scope.</p>
      </div>
      {model.state.status === 'ready' && <ModelDetails model={model.state.data} />}
      {model.state.status === 'loading' && <Panel title="Model information"><Loading label="Loading the deployed model…" /></Panel>}
      {model.state.status === 'error' && <Panel title="Model information"><ErrorState message={model.state.message} retry={model.retry} /></Panel>}
    </div>
  </>
}
