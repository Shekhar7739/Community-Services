import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line,
  LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { useApp } from '../context/AppContext'

const axis = (dark) => ({
  stroke: dark ? '#475569' : '#94A3B8',
  tick: { fill: dark ? '#94A3B8' : '#64748B', fontSize: 11 },
})

const tooltipStyle = (dark) => ({
  contentStyle: {
    background: dark ? '#111C31' : '#fff',
    border: `1px solid ${dark ? '#263A5B' : '#E2E8F0'}`,
    borderRadius: 10,
    fontSize: 12,
  },
  labelStyle: { color: dark ? '#E2E8F0' : '#334155', fontWeight: 600 },
})

const shortTime = (value) => String(value || '').slice(11, 16) || String(value || '').slice(5, 10)

export function LineTrend({ data = [], lines = [], height = 260, xKey = 'timestamp', yLabel }) {
  const { theme } = useApp()
  const dark = theme === 'dark'
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={dark ? '#1E293B' : '#E2E8F0'} vertical={false} />
        <XAxis dataKey={xKey} tickFormatter={shortTime} {...axis(dark)} minTickGap={28} />
        <YAxis {...axis(dark)} domain={['auto', 'auto']} />
        <Tooltip {...tooltipStyle(dark)} />
        {lines.length > 1 && <Legend wrapperStyle={{ fontSize: 11 }} />}
        {lines.map((line) => (
          <Line key={line.key} type="monotone" dataKey={line.key} name={line.name || line.key}
            stroke={line.color || '#2563EB'} strokeWidth={2} dot={false}
            isAnimationActive={false} connectNulls yAxisId={line.yAxisId} />
        ))}
        {yLabel && <text x={8} y={14} fill={dark ? '#94A3B8' : '#64748B'} fontSize={10}>{yLabel}</text>}
      </LineChart>
    </ResponsiveContainer>
  )
}

export function AreaTrend({ data = [], dataKey = 'value', color = '#2563EB', height = 220, xKey = 'timestamp' }) {
  const { theme } = useApp()
  const dark = theme === 'dark'
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
        <defs>
          <linearGradient id={`grad-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.35} />
            <stop offset="100%" stopColor={color} stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke={dark ? '#1E293B' : '#E2E8F0'} vertical={false} />
        <XAxis dataKey={xKey} tickFormatter={shortTime} {...axis(dark)} minTickGap={30} />
        <YAxis {...axis(dark)} domain={['auto', 'auto']} />
        <Tooltip {...tooltipStyle(dark)} />
        <Area type="monotone" dataKey={dataKey} stroke={color} strokeWidth={2}
          fill={`url(#grad-${dataKey})`} isAnimationActive={false} connectNulls />
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function DonutChart({ data = [], height = 240 }) {
  const { theme } = useApp()
  const dark = theme === 'dark'
  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="82%"
          paddingAngle={3} stroke="none" isAnimationActive={false}>
          {(data || []).map((entry) => <Cell key={entry.name} fill={entry.color} />)}
        </Pie>
        <Tooltip {...tooltipStyle(dark)} />
        <Legend wrapperStyle={{ fontSize: 11 }} />
      </PieChart>
    </ResponsiveContainer>
  )
}

export function BarCompare({ data = [], bars = [], height = 240, layout = 'horizontal', xKey = 'name' }) {
  const { theme } = useApp()
  const dark = theme === 'dark'
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout={layout} margin={{ top: 8, right: 12, left: layout === 'vertical' ? -18 : 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={dark ? '#1E293B' : '#E2E8F0'} vertical={layout === 'vertical'} />
        {layout === 'horizontal' ? (
          <>
            <XAxis dataKey={xKey} {...axis(dark)} />
            <YAxis {...axis(dark)} />
          </>
        ) : (
          <>
            <XAxis type="number" {...axis(dark)} />
            <YAxis type="category" dataKey={xKey} width={78} {...axis(dark)} />
          </>
        )}
        <Tooltip {...tooltipStyle(dark)} cursor={{ fill: dark ? '#1E293B55' : '#F1F5F955' }} />
        {bars.length > 1 && <Legend wrapperStyle={{ fontSize: 11 }} />}
        {bars.map((bar) => (
          <Bar key={bar.key} dataKey={bar.key} name={bar.name || bar.key} fill={bar.color || '#2563EB'}
            radius={[4, 4, 0, 0]} isAnimationActive={false} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}

export function MiniSparkline({ data = [], color = '#2563EB', height = 44 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 2, right: 0, left: 0, bottom: 0 }}>
        <Area type="monotone" dataKey="value" stroke={color} strokeWidth={1.8}
          fill={color} fillOpacity={0.12} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  )
}
