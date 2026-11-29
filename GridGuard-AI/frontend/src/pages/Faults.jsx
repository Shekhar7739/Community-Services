import { useState } from 'react'
import { AlertTriangle, Search } from 'lucide-react'
import { BarCompare, DonutChart } from '../charts/charts'
import { EmptyState, ErrorState, LoadingState, PageHeader, Panel, StatusBadge } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

export default function Faults() {
  const [severity, setSeverity] = useState('all')
  const [battery, setBattery] = useState('')
  const [selected, setSelected] = useState(null)
  const faults = useApi(() => endpoints.faults({ severity: severity === 'all' ? undefined : severity, battery_id: battery || undefined, limit: 300 }), [severity, battery])
  const stats = useApi(endpoints.faultStats)

  return (
    <div className="space-y-6">
      <PageHeader title="Fault Detection & Diagnosis"
        description="Threshold rules, rate checks and ML anomaly scores identify overheating, voltage/current faults, degradation and sensor anomalies."
        actions={<span className="inline-flex items-center gap-2 text-xs font-medium text-danger-600"><AlertTriangle size={15} /> {stats.data?.total ?? '—'} events logged</span>} />

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Faults by category" subtitle="Detected events across the fleet" className="xl:col-span-2" bodyClass="pt-2">
          {stats.loading && !stats.data ? <LoadingState rows={4} /> : stats.error ? <ErrorState message={stats.error} onRetry={stats.refresh} /> : <BarCompare data={stats.data?.by_category || []} height={260} bars={[{ key: 'value', name: 'Events', color: '#EF4444' }]} layout="vertical" />}
        </Panel>
        <Panel title="Severity split" subtitle="Critical vs warning detections" bodyClass="pt-2">
          {stats.error ? <ErrorState message={stats.error} onRetry={stats.refresh} /> : <DonutChart data={(stats.data?.by_severity || []).map((item) => ({
            ...item, color: item.name === 'critical' ? '#EF4444' : item.name === 'warning' ? '#F59E0B' : '#2563EB',
          }))} height={240} />}
        </Panel>
      </div>

      <Panel title="Fault log" subtitle="Click a row for diagnosis details" bodyClass="p-0"
        action={
          <div className="flex flex-wrap gap-2">
            <div className="relative"><Search size={14} className="absolute left-3 top-2.5 text-slate-400" />
              <input className="gg-input w-40 pl-8" placeholder="Battery ID" value={battery} onChange={(e) => setBattery(e.target.value)} />
            </div>
            <select className="gg-input" value={severity} onChange={(e) => setSeverity(e.target.value)}>
              <option value="all">All severities</option><option value="critical">Critical</option><option value="warning">Warning</option>
            </select>
          </div>
        }>
        {faults.loading && !faults.data ? <div className="p-5"><LoadingState rows={6} /></div> : faults.error ? <div className="p-5"><ErrorState message={faults.error} onRetry={faults.refresh} /></div> : !faults.data?.length ? <EmptyState message="No faults match these filters" /> : (
          <div className="overflow-x-auto">
            <table className="gg-table">
              <thead><tr><th>Fault ID</th><th>Battery</th><th>Category</th><th>Severity</th><th>Source</th><th>Detected</th></tr></thead>
              <tbody>
                {faults.data.map((fault) => (
                  <tr key={fault.fault_id} className="cursor-pointer" onClick={() => setSelected(fault)}>
                    <td className="font-mono text-[10px] text-slate-500">{fault.fault_id}</td>
                    <td className="font-mono text-xs font-semibold">{fault.battery_id}</td>
                    <td className="text-xs font-medium capitalize">{fault.category.replaceAll('_', ' ')}</td>
                    <td><StatusBadge status={fault.severity}>{fault.severity}</StatusBadge></td>
                    <td className="text-xs"><span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] dark:bg-navy-800">{fault.source}</span></td>
                    <td className="text-xs text-slate-500">{new Date(fault.detected_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={() => setSelected(null)}>
          <div className="gg-panel w-full max-w-lg p-6" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-3">
              <div><h3 className="text-base font-bold capitalize text-slate-900 dark:text-white">{selected.category.replaceAll('_', ' ')}</h3><p className="font-mono text-xs text-slate-500">{selected.fault_id}</p></div>
              <StatusBadge status={selected.severity}>{selected.severity}</StatusBadge>
            </div>
            <div className="mt-5 space-y-4 text-sm">
              <div><p className="gg-label mb-1">Sensor values responsible</p><pre className="rounded-lg bg-slate-50 p-3 font-mono text-xs dark:bg-navy-800">{JSON.stringify(selected.sensor_values, null, 2)}</pre></div>
              <div><p className="gg-label mb-1">Possible cause</p><p className="text-slate-700 dark:text-slate-200">{selected.possible_cause}</p></div>
              <div><p className="gg-label mb-1">Recommended corrective action</p><p className="text-slate-700 dark:text-slate-200">{selected.recommended_action}</p></div>
              <p className="text-xs text-slate-500">Detected {new Date(selected.detected_at).toLocaleString()} · {selected.battery_id} · source: {selected.source}</p>
            </div>
            <button className="gg-btn-ghost mt-5 w-full" onClick={() => setSelected(null)}>Close</button>
          </div>
        </div>
      )}
    </div>
  )
}
