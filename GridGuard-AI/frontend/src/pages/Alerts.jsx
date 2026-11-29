import { useState } from 'react'
import { BellRing, CheckCheck, Filter } from 'lucide-react'
import { ErrorState, KpiCard, LoadingState, PageHeader, Panel, StatusBadge } from '../components/ui'
import { useApp } from '../context/AppContext'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

export default function Alerts() {
  const { liveAlerts } = useApp()
  const [category, setCategory] = useState('all')
  const [resolved, setResolved] = useState('false')
  const [battery, setBattery] = useState('')
  const [busy, setBusy] = useState(null)
  const [actionError, setActionError] = useState(null)
  const stats = useApi(endpoints.alertStats)
  const alerts = useApi(() => endpoints.alerts({
    category: category === 'all' ? undefined : category,
    resolved: resolved === 'all' ? undefined : resolved,
    battery_id: battery || undefined,
    limit: 300,
  }), [category, resolved, battery])

  const resolve = async (id) => {
    setBusy(id)
    setActionError(null)
    try {
      await endpoints.resolveAlert(id)
      await Promise.all([alerts.refresh(), stats.refresh()])
    } catch (err) {
      setActionError(err.userMessage || err.message || 'Could not resolve the alert.')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader title="Alert Management" description="Automatic alerts from threshold and ML fault detection, with filtering and resolution tracking."
        actions={<span className="inline-flex items-center gap-2 text-xs font-medium text-brand-600"><BellRing size={15} /> {liveAlerts.length} live events this session</span>} />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <KpiCard label="Active alerts" value={stats.data?.active} icon={BellRing} tone="brand" />
        <KpiCard label="Critical" value={stats.data?.critical} icon={BellRing} tone="danger" />
        <KpiCard label="Warning" value={stats.data?.warning} icon={BellRing} tone="warn" />
        <KpiCard label="Information" value={stats.data?.information} icon={BellRing} tone="slate" />
        <KpiCard label="Resolved" value={stats.data?.resolved} icon={CheckCheck} tone="energy" />
      </div>

      {stats.error && (
        <div className="flex items-center justify-between gap-3 rounded-lg bg-danger-50 px-4 py-2 text-xs text-danger-700 dark:bg-danger-500/10 dark:text-danger-300">
          <span>Alert statistics unavailable: {stats.error}</span>
          <button className="gg-btn-ghost !px-2 !py-1 text-[11px]" onClick={stats.refresh}>Retry</button>
        </div>
      )}
      {actionError && (
        <div className="rounded-lg bg-danger-50 px-4 py-2 text-xs text-danger-700 dark:bg-danger-500/10 dark:text-danger-300">{actionError}</div>
      )}

      {liveAlerts.length > 0 && (
        <Panel title="Live notification feed" subtitle="Received over WebSocket during this session" bodyClass="p-0">
          <div className="max-h-40 divide-y overflow-y-auto divide-slate-100 dark:divide-navy-800">
            {liveAlerts.slice(0, 6).map((item, index) => (
              <div key={`${item.timestamp}-${index}`} className="flex items-center gap-3 px-5 py-2 text-xs">
                <StatusBadge status={item.fault?.severity}>{item.fault?.severity}</StatusBadge>
                <span className="font-medium">{item.fault?.category?.replaceAll('_', ' ')}</span>
                <span className="font-mono text-slate-500">{item.fault?.battery_id}</span>
                <span className="ml-auto text-slate-400">{new Date(item.timestamp).toLocaleTimeString()}</span>
              </div>
            ))}
          </div>
        </Panel>
      )}

      <Panel title="Alert history" subtitle="All generated alerts" bodyClass="p-0"
        action={<div className="flex flex-wrap gap-2">
          <div className="relative"><Filter size={13} className="absolute left-3 top-2.5 text-slate-400" />
            <input className="gg-input w-36 pl-8" placeholder="Battery ID" value={battery} onChange={(e) => setBattery(e.target.value)} />
          </div>
          <select className="gg-input" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="all">All categories</option><option value="critical">Critical</option><option value="warning">Warning</option><option value="info">Information</option>
          </select>
          <select className="gg-input" value={resolved} onChange={(e) => setResolved(e.target.value)}>
            <option value="false">Open</option><option value="true">Resolved</option><option value="all">All</option>
          </select>
        </div>}>
        {alerts.loading && !alerts.data ? <div className="p-5"><LoadingState rows={6} /></div> : alerts.error ? <div className="p-5"><ErrorState message={alerts.error} onRetry={alerts.refresh} /></div> : !alerts.data?.length ? <div className="p-8 text-center text-sm text-slate-500">No alerts match these filters.</div> : (
          <div className="overflow-x-auto">
            <table className="gg-table">
              <thead><tr><th>Alert</th><th>Battery</th><th>Category</th><th>Message</th><th>Created</th><th>Status</th><th /></tr></thead>
              <tbody>
                {alerts.data.map((alert) => (
                  <tr key={alert.alert_id}>
                    <td className="max-w-[180px] truncate text-xs font-semibold">{alert.title}</td>
                    <td className="font-mono text-xs">{alert.battery_id}</td>
                    <td><StatusBadge status={alert.severity}>{alert.severity}</StatusBadge></td>
                    <td className="max-w-md truncate text-xs text-slate-500" title={alert.message}>{alert.message}</td>
                    <td className="whitespace-nowrap text-[11px] text-slate-500">{new Date(alert.created_at).toLocaleString()}</td>
                    <td><StatusBadge status={alert.resolved ? 'resolved' : 'info'}>{alert.resolved ? 'resolved' : 'open'}</StatusBadge></td>
                    <td>{!alert.resolved && <button className="gg-btn-ghost !px-2 !py-1 text-[11px]" disabled={busy === alert.alert_id} onClick={() => resolve(alert.alert_id)}>Resolve</button>}</td>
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
