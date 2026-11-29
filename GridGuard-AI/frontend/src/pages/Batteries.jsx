import { useEffect, useMemo, useState } from 'react'
import { ArrowUpDown, BatteryCharging, Search, X } from 'lucide-react'
import { EmptyState, ErrorState, LoadingState, Metric, PageHeader, Panel, StatusBadge } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

const columns = [
  { key: 'battery_id', label: 'Battery ID' },
  { key: 'battery_type', label: 'Type' },
  { key: 'site', label: 'Site' },
  { key: 'nominal_capacity_kwh', label: 'Capacity' },
  { key: 'soh', label: 'SOH' },
  { key: 'soc', label: 'SOC' },
  { key: 'temperature', label: 'Temp' },
  { key: 'status', label: 'Status' },
  { key: 'predicted_rul_days', label: 'RUL' },
  { key: 'maintenance_status', label: 'Maintenance' },
]

export default function Batteries() {
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('all')
  const [sortBy, setSortBy] = useState('battery_id')
  const [order, setOrder] = useState('asc')
  const [selected, setSelected] = useState(null)

  const { data, error, loading, refresh } = useApi(
    () => endpoints.batteries({ search, status, sort_by: sortBy, order }),
    [search, status, sortBy, order],
  )
  const detail = useApi(() => selected ? endpoints.battery(selected) : Promise.resolve(null), [selected], { immediate: Boolean(selected) })

  useEffect(() => {
    if (selected && detail.data?.battery) detail.refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected])

  const rows = useMemo(() => data || [], [data])
  const toggleSort = (key) => {
    if (sortBy === key) setOrder((value) => (value === 'asc' ? 'desc' : 'asc'))
    else { setSortBy(key); setOrder('asc') }
  }

  return (
    <div className="space-y-6">
      <PageHeader title="Battery Fleet Management" description="Registered energy storage units with live health, operational status and predicted remaining useful life." />

      <Panel title="Fleet inventory" subtitle={`${rows.length} units matched`} bodyClass="p-0"
        action={
          <div className="flex flex-wrap gap-2">
            <div className="relative">
              <Search size={14} className="absolute left-3 top-2.5 text-slate-400" />
              <input className="gg-input w-52 pl-8" placeholder="Search ID, type, site…" value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <select className="gg-input" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="all">All statuses</option>
              <option value="healthy">Healthy</option>
              <option value="warning">Warning</option>
              <option value="critical">Critical</option>
            </select>
          </div>
        }>
        {loading && !data ? <div className="p-5"><LoadingState rows={6} /></div> : error && !data ? <div className="p-5"><ErrorState message={error} onRetry={refresh} /></div> : rows.length === 0 ? <EmptyState message="No batteries match these filters" /> : (
          <div className="overflow-x-auto">
            <table className="gg-table">
              <thead><tr>
                {columns.map((column) => (
                  <th key={column.key}>
                    <button className="inline-flex items-center gap-1 hover:text-brand-600" onClick={() => toggleSort(column.key)}>
                      {column.label}<ArrowUpDown size={11} />
                    </button>
                  </th>
                ))}
              </tr></thead>
              <tbody>
                {rows.map((battery) => (
                  <tr key={battery.battery_id} className="cursor-pointer" onClick={() => setSelected(battery.battery_id)}>
                    <td className="whitespace-nowrap font-mono text-xs font-semibold text-brand-600 dark:text-brand-500">{battery.battery_id}</td>
                    <td className="whitespace-nowrap text-xs">{battery.battery_type}</td>
                    <td className="whitespace-nowrap text-xs text-slate-500">{battery.site}</td>
                    <td className="font-mono text-xs">{battery.nominal_capacity_kwh} kWh</td>
                    <td className="font-mono text-xs">{battery.soh?.toFixed?.(1) ?? battery.soh}%</td>
                    <td className="font-mono text-xs">{battery.soc?.toFixed?.(1) ?? battery.soc}%</td>
                    <td className="font-mono text-xs">{battery.temperature}°C</td>
                    <td><StatusBadge status={battery.status}>{battery.status}</StatusBadge></td>
                    <td className="font-mono text-xs">{battery.predicted_rul_days} d</td>
                    <td><StatusBadge status={battery.maintenance_status}>{battery.maintenance_status}</StatusBadge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {selected && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/40" onClick={() => setSelected(null)}>
          <div className="h-full w-full max-w-lg overflow-y-auto bg-white p-6 shadow-2xl dark:bg-navy-900" onClick={(e) => e.stopPropagation()}>
            <div className="mb-5 flex items-start justify-between">
              <div>
                <h3 className="font-mono text-lg font-bold text-slate-900 dark:text-white">{selected}</h3>
                <p className="text-xs text-slate-500">Unit detail & latest analysis</p>
              </div>
              <button className="rounded-lg p-2 hover:bg-slate-100 dark:hover:bg-navy-800" onClick={() => setSelected(null)}><X size={18} /></button>
            </div>
            {detail.loading && !detail.data ? <LoadingState rows={5} /> : detail.error ? <ErrorState message={detail.error} onRetry={detail.refresh} /> : detail.data && (
              <div className="space-y-5">
                <div className="grid grid-cols-2 gap-2">
                  <Metric label="Type" value={detail.data.battery.battery_type} />
                  <Metric label="Site" value={detail.data.battery.site} />
                  <Metric label="Installed" value={detail.data.battery.installation_date} />
                  <Metric label="Capacity" value={detail.data.battery.nominal_capacity_kwh} unit="kWh" />
                  <Metric label="SOH" value={detail.data.battery.soh} unit="%" />
                  <Metric label="Predicted RUL" value={detail.data.battery.predicted_rul_days} unit="days" />
                </div>
                <div>
                  <h4 className="gg-label mb-2">Latest ML prediction</h4>
                  {detail.data.latest_prediction ? (
                    <div className="grid grid-cols-2 gap-2">
                      <Metric label="Predicted SOH" value={detail.data.latest_prediction.predicted_soh} unit="%" />
                      <Metric label="Risk" value={detail.data.latest_prediction.risk_category} />
                      <Metric label="Degradation" value={detail.data.latest_prediction.degradation_level} unit="%" />
                      <Metric label="Priority" value={detail.data.latest_prediction.maintenance_priority} />
                    </div>
                  ) : <p className="text-xs text-slate-500">Awaiting first inference.</p>}
                </div>
                <div>
                  <h4 className="gg-label mb-2">Recent faults</h4>
                  {detail.data.recent_faults?.length ? detail.data.recent_faults.slice(0, 4).map((fault) => (
                    <div key={fault.fault_id} className="mb-2 flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs dark:bg-navy-800">
                      <span>{fault.category.replaceAll('_', ' ')}</span><StatusBadge status={fault.severity}>{fault.severity}</StatusBadge>
                    </div>
                  )) : <p className="text-xs text-slate-500">No faults recorded.</p>}
                </div>
                <div>
                  <h4 className="gg-label mb-2">Maintenance recommendation</h4>
                  {detail.data.maintenance_history?.[0] ? (
                    <div className="rounded-lg border border-brand-500/20 bg-brand-50 p-3 text-xs leading-relaxed text-brand-700 dark:bg-brand-500/10 dark:text-brand-500">
                      {detail.data.maintenance_history[0].recommended_action}
                    </div>
                  ) : <p className="text-xs text-slate-500">No recommendation yet.</p>}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
