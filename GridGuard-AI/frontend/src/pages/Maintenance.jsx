import { useState } from 'react'
import { CalendarClock, ClipboardList, Wrench } from 'lucide-react'
import { BarCompare } from '../charts/charts'
import { Disclaimer, EmptyState, ErrorState, LoadingState, PageHeader, Panel, StatusBadge } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

export default function Maintenance() {
  const [priority, setPriority] = useState('all')
  const { data, loading, error, refresh } = useApi(() => endpoints.maintenance({ priority: priority === 'all' ? undefined : priority, limit: 300 }), [priority])
  const summary = useApi(endpoints.maintenanceSummary)

  return (
    <div className="space-y-6">
      <PageHeader title="Maintenance Recommendations"
        description="Priority-ranked actions generated from each unit's sensor condition, ML prediction and active faults."
        actions={<span className="inline-flex items-center gap-2 text-xs text-slate-500"><ClipboardList size={15} /> {summary.data?.total_recommendations ?? '—'} recommendations issued</span>} />
      <Disclaimer>Remaining useful life is an approximation from a model trained on synthetic data, not a guaranteed service interval.</Disclaimer>

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Priority distribution" subtitle="Latest recommendation per unit" className="xl:col-span-2" bodyClass="pt-2">
          {summary.loading && !summary.data ? <LoadingState rows={4} /> : summary.error ? <ErrorState message={summary.error} onRetry={summary.refresh} /> : <BarCompare data={summary.data?.priority_breakdown || []} height={230} bars={[{ key: 'value', name: 'Units', color: '#F59E0B' }]} />}
        </Panel>
        <Panel title="How priorities are assigned" subtitle="Recommendation engine rules" bodyClass="space-y-3 text-xs text-slate-600 dark:text-slate-300">
          <p><strong className="text-danger-600">Immediate:</strong> critical model classification or hard threshold breach — act within 24 hours.</p>
          <p><strong className="text-warn-600">High:</strong> warning condition or sensor anomaly — act within 7 days.</p>
          <p><strong className="text-brand-600">Low:</strong> healthy condition — continue scheduled service.</p>
          <p className="rounded-lg bg-slate-50 p-3 dark:bg-navy-800">Actions combine cooling inspection, voltage regulation checks, capacity testing and sensor calibration depending on the detected fault categories.</p>
        </Panel>
      </div>

      <Panel title="Maintenance actions" subtitle="Most recent recommendations first" bodyClass="p-0"
        action={<select className="gg-input" value={priority} onChange={(e) => setPriority(e.target.value)}>
          <option value="all">All priorities</option><option>Immediate</option><option>High</option><option>Medium</option><option>Low</option>
        </select>}>
        {loading && !data ? <div className="p-5"><LoadingState rows={6} /></div> : error ? <div className="p-5"><ErrorState message={error} onRetry={refresh} /></div> : !data?.length ? <EmptyState message="No maintenance recommendations yet" /> : (
          <div className="overflow-x-auto">
            <table className="gg-table">
              <thead><tr><th>Battery</th><th>Condition</th><th>SOH</th><th>RUL (approx.)</th><th>Priority</th><th>Recommended action</th><th>Timeline</th><th>Created</th></tr></thead>
              <tbody>
                {data.map((record) => (
                  <tr key={record.record_id}>
                    <td className="font-mono text-xs font-semibold">{record.battery_id}</td>
                    <td><StatusBadge status={record.health_condition?.toLowerCase()}>{record.health_condition}</StatusBadge></td>
                    <td className="font-mono text-xs">{record.predicted_soh}%</td>
                    <td className="font-mono text-xs whitespace-nowrap">{record.estimated_rul_days} d</td>
                    <td><StatusBadge status={record.maintenance_priority === 'Immediate' ? 'critical' : record.maintenance_priority === 'High' ? 'warning' : 'info'}>{record.maintenance_priority}</StatusBadge></td>
                    <td className="max-w-md text-xs text-slate-600 dark:text-slate-300">{record.recommended_action}</td>
                    <td className="whitespace-nowrap text-xs"><span className="inline-flex items-center gap-1"><CalendarClock size={12} />{record.suggested_timeline}</span></td>
                    <td className="whitespace-nowrap text-[11px] text-slate-500">{new Date(record.created_at).toLocaleTimeString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  )
}
