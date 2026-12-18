import { useId } from 'react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { mountainTime, type Analytics } from '../api'

export default function VisibilityChart({ analytics }: { analytics: Analytics }) {
  const fillId = useId()
  return <div className="visibility-chart" role="img" aria-label={'Sample visibility over ' + analytics.hours + ' hours, ending at ' + analytics.visibility.at(-1)?.visibility_mi + ' miles.'}>
    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      <AreaChart data={analytics.visibility} margin={{ top: 10, right: 18, left: -13, bottom: 0 }}>
        <defs><linearGradient id={fillId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#68decf" stopOpacity={0.33} />
          <stop offset="100%" stopColor="#68decf" stopOpacity={0.025} />
        </linearGradient></defs>
        <CartesianGrid stroke="#223044" strokeDasharray="3 6" vertical={false} />
        <XAxis dataKey="observed_at" tickFormatter={mountainTime} tick={{ fill: '#95a6bc', fontSize: 11 }} axisLine={false} tickLine={false} minTickGap={30} tickMargin={10} />
        <YAxis tickFormatter={value => value + ' mi'} tick={{ fill: '#95a6bc', fontSize: 11 }} axisLine={false} tickLine={false} />
        <Tooltip
          contentStyle={{ background: '#111d2f', border: '1px solid #29394f', borderRadius: 8 }}
          labelFormatter={value => mountainTime(String(value)) + ' MT'}
          formatter={value => [value + ' mi', 'Visibility']}
        />
        <Area type="monotone" dataKey="visibility_mi" stroke="#6ce4d2" strokeWidth={2} fill={'url(#' + fillId + ')'} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  </div>
}
