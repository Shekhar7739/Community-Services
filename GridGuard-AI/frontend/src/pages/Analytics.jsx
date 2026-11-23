import { useState } from 'react'
import { Download, LineChart } from 'lucide-react'
import { AreaTrend, BarCompare, LineTrend } from '../charts/charts'
import { ErrorState, LoadingState, PageHeader, Panel } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { downloadBlob, endpoints } from '../services/api'

const reportTypes = [
  { key: 'readings', label: 'Sensor readings' },
  { key: 'faults', label: 'Fault log' },
  { key: 'maintenance', label: 'Maintenance' },
  { key: 'predictions', label: 'Predictions' },
  { key: 'monthly', label: 'Monthly report' },
]

export default function Analytics() {
  const [days, setDays] = useState('7')
  const [battery, setBattery] = useState('')
  const [exporting, setExporting] = useState(null)
  const { data, loading, error, refresh } = useApi(() => endpoints.analytics({ days: Number(days), battery_id: battery || undefined }), [days, battery])

  const exportCsv = async (report) => {
    setExporting(report)
    try {
      const blob = await endpoints.exportCsv({ report, days: Number(days), battery_id: battery || undefined })
      downloadBlob(blob, `gridguard_${report}_${new Date().toISOString().slice(0, 10)}.csv`)
    } finally { setExporting(null) }
  }

  const degradationRows = Object.entries(data?.degradation_trends || {}).map(([battery_id, points]) => ({
    battery_id,
    predicted_soh: points.at(-1)?.predicted_soh,
    degradation: points.at(-1)?.degradation,
    rul_days: points.at(-1)?.rul_days,
  }))

  return (
    <div className="space-y-6">
      <PageHeader title="Historical Analytics"
        description="Telemetry history, degradation trends, fault frequency and exportable maintenance reports."
        actions={<button className="gg-btn-ghost" onClick={refresh}><LineChart size={15} /> Reload</button>} />

      <Panel title="Report filters" subtitle="Filter by observation window and battery unit" bodyClass="flex flex-wrap items-center gap-3 p-4">
        <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">Period
          <select className="gg-input" value={days} onChange={(e) => setDays(e.target.value)}>
            <option value="1">Last 24 hours</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option><option value="365">Last year</option>
          </select>
        </label>
        <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">Battery
          <input className="gg-input w-40" placeholder="All units" value={battery} onChange={(e) => setBattery(e.target.value)} />
        </label>
        <div className="ml-auto flex flex-wrap gap-2">
          {reportTypes.map((report) => (
            <button key={report.key} className="gg-btn-ghost !px-2.5 !py-1.5 text-[11px]" disabled={exporting === report.key} onClick={() => exportCsv(report.key)}>
              <Download size={12} /> {report.label}
            </button>
          ))}
        </div>
      </Panel>

      {loading && !data ? <LoadingState rows={8} /> : error ? <ErrorState message={error} onRetry={refresh} /> : data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(data.record_counts || {}).map(([key, value]) => (
              <div key={key} className="gg-panel p-4">
                <p className="gg-label">{key.replaceAll('_', ' ')}</p>
                <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">{value}</p>
              </div>
            ))}
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="Temperature history" subtitle="All readings in the selected window" bodyClass="pt-2">
              <AreaTrend data={data.temperature_history} dataKey="value" color="#F59E0B" height={250} />
            </Panel>
            <Panel title="Voltage & current history" subtitle="Electrical performance over time" bodyClass="pt-2">
              <LineTrend data={data.voltage_history.slice(0, 120)} lines={[{ key: 'value', name: 'Voltage (V)', color: '#2563EB' }]} height={250} />
            </Panel>
          </div>

          <div className="grid gap-5 xl:grid-cols-3">
            <Panel title="Battery degradation trends" subtitle="Latest predicted SOH per unit" className="xl:col-span-2" bodyClass="pt-2">
              <BarCompare data={degradationRows} xKey="battery_id" height={250} bars={[{ key: 'predicted_soh', name: 'Predicted SOH (%)', color: '#10B981' }, { key: 'rul_days', name: 'RUL (days)', color: '#2563EB' }]} />
            </Panel>
            <Panel title="Fault frequency" subtitle="Events by detected category" bodyClass="pt-2">
              <BarCompare data={data.fault_frequency} height={250} layout="vertical" bars={[{ key: 'value', name: 'Faults', color: '#EF4444' }]} />
            </Panel>
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="Energy storage performance" subtitle="Accumulated energy by unit" bodyClass="pt-2">
              <BarCompare data={data.energy_performance} height={230} layout="vertical" bars={[{ key: 'energy_kwh', name: 'kWh', color: '#10B981' }]} />
            </Panel>
            <Panel title="Monthly performance report" subtitle="Readings, faults and mean temperature" bodyClass="pt-2">
              {data.monthly_report.length === 0 ? <p className="py-16 text-center text-sm text-slate-500">No monthly records in this window.</p> : (
                <div className="overflow-x-auto">
                  <table className="gg-table text-xs">
                    <thead><tr><th>Month</th><th>Readings</th><th>Faults</th><th>Avg temp</th></tr></thead>
                    <tbody>{data.monthly_report.map((row) => (
                      <tr key={row.month}><td className="font-mono">{row.month}</td><td>{row.readings}</td><td>{row.faults}</td><td className="font-mono">{row.avg_temperature}°C</td></tr>
                    ))}</tbody>
                  </table>
                </div>
              )}
            </Panel>
          </div>

          <Panel title="Maintenance history" subtitle="Generated recommendations" bodyClass="p-0">
            {data.maintenance_history.length === 0 ? <p className="p-8 text-center text-sm text-slate-500">No maintenance records in this window.</p> : (
              <div className="max-h-80 overflow-auto">
                <table className="gg-table text-xs">
                  <thead><tr><th>Battery</th><th>Condition</th><th>Priority</th><th>Action</th><th>Created</th></tr></thead>
                  <tbody>{data.maintenance_history.slice(0, 60).map((row) => (
                    <tr key={row.record_id}><td className="font-mono">{row.battery_id}</td><td>{row.health_condition}</td><td>{row.maintenance_priority}</td><td className="max-w-lg truncate">{row.recommended_action}</td><td>{new Date(row.created_at).toLocaleString()}</td></tr>
                  ))}</tbody>
                </table>
              </div>
            )}
          </Panel>
        </>
      )}
    </div>
  )
}
