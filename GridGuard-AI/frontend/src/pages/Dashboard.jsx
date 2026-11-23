import {
  Activity, AlertTriangle, BatteryFull, BatteryWarning, CircleGauge, Gauge, HeartPulse,
  Thermometer, Wrench, Zap,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { BarCompare, DonutChart, LineTrend } from '../charts/charts'
import { ErrorState, KpiCard, LoadingState, PageHeader, Panel, StatusBadge } from '../components/ui'
import { useApp } from '../context/AppContext'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

export default function Dashboard() {
  const { refreshKey, connected } = useApp()
  const { data, error, loading, refresh } = useApi(endpoints.dashboard, [refreshKey])
  const sensors = useApi(endpoints.sensorsLatest, [refreshKey])

  if (loading && !data) return <LoadingState rows={8} />
  if (error && !data) return <ErrorState message={error} onRetry={refresh} />
  if (!data) return null

  const k = data.kpis
  const alerts = data.recent_alerts || []
  const live = (sensors.data || []).slice(0, 6)

  return (
    <div className="space-y-6">
      <PageHeader
        title="Operations Dashboard"
        description="Fleet-wide health, live sensor trends and maintenance signals from the GridGuard AI backend."
        actions={
          <div className="flex items-center gap-2">
            <Link to="/monitoring" className="gg-btn-primary"><Activity size={15} /> Open live monitor</Link>
            <button className="gg-btn-ghost" onClick={refresh}><Gauge size={15} /> Refresh</button>
          </div>
        }
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <KpiCard label="Total units" value={k.total_units} icon={BatteryFull} tone="brand" hint="Registered storage units" loading={loading && !data} />
        <KpiCard label="Active batteries" value={k.active_units} icon={Activity} tone="energy" hint="Reporting telemetry" />
        <KpiCard label="Healthy" value={k.healthy_units} icon={HeartPulse} tone="energy" hint="Normal operating range" />
        <KpiCard label="Warning" value={k.warning_units} icon={BatteryWarning} tone="warn" hint="Requires attention" />
        <KpiCard label="Critical" value={k.critical_units} icon={AlertTriangle} tone="danger" hint="Immediate action" />
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <KpiCard label="Average health" value={k.average_health} unit="% SOH" icon={CircleGauge} tone="brand" />
        <KpiCard label="Energy stored" value={k.total_energy_stored_kwh} unit="kWh" icon={Zap} tone="energy" />
        <KpiCard label="Predicted maintenance" value={k.predicted_maintenance} icon={Wrench} tone="warn" hint="Units with priority actions" />
        <KpiCard label="Active faults" value={k.active_faults} icon={AlertTriangle} tone="danger" hint="Unresolved alerts" />
        <KpiCard label="Stream" value={connected ? 'Online' : 'Offline'} icon={Thermometer} tone={connected ? 'energy' : 'danger'} hint={`${data.simulator?.units || 0} simulated units`} />
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Real-time sensor trends" subtitle="Fleet-average temperature, voltage and current" className="xl:col-span-2" bodyClass="pt-2">
          <LineTrend
            data={data.timeseries || []}
            height={290}
            lines={[
              { key: 'temperature', name: 'Temperature (°C)', color: '#F59E0B' },
              { key: 'voltage', name: 'Voltage (V)', color: '#2563EB' },
              { key: 'current', name: 'Current (A)', color: '#10B981' },
            ]}
          />
        </Panel>
        <Panel title="Health distribution" subtitle="Current operational status by unit" bodyClass="pt-2">
          <DonutChart data={data.health_distribution || []} height={250} />
          <div className="mt-2 grid grid-cols-3 gap-2 text-center">
            {data.health_distribution?.map((item) => (
              <div key={item.name} className="rounded-lg bg-slate-50 py-2 dark:bg-navy-800/60">
                <div className="text-lg font-bold text-slate-800 dark:text-white">{item.value}</div>
                <div className="text-[10px] uppercase tracking-wide text-slate-500">{item.name}</div>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Battery degradation & RUL" subtitle="ML-predicted SOH, degradation level and remaining life" className="xl:col-span-2" bodyClass="pt-2">
          <BarCompare
            data={(data.degradation || []).slice(0, 12)}
            xKey="battery_id"
            bars={[{ key: 'soh', name: 'SOH (%)', color: '#2563EB' }, { key: 'predicted_soh', name: 'Predicted SOH (%)', color: '#10B981' }]}
            height={270}
          />
        </Panel>
        <Panel title="Recent alerts" subtitle="Generated from threshold and ML detection" action={<Link className="text-xs font-medium text-brand-600 hover:underline" to="/alerts">View all</Link>} bodyClass="pt-1">
          {alerts.length === 0 ? <p className="py-8 text-center text-sm text-slate-500">No alerts recorded.</p> : (
            <div className="divide-y divide-slate-100 dark:divide-navy-800">
              {alerts.map((alert) => (
                <div key={alert.alert_id} className="flex items-start gap-3 py-2.5">
                  <StatusBadge status={alert.severity} dot={false}>{alert.severity}</StatusBadge>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-slate-800 dark:text-slate-100">{alert.title}</p>
                    <p className="text-[11px] text-slate-500">{alert.battery_id} · {new Date(alert.created_at).toLocaleTimeString()}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Live sensor snapshot" subtitle="Latest frame per battery unit" className="xl:col-span-2" bodyClass="p-0">
          <div className="overflow-x-auto">
            <table className="gg-table">
              <thead><tr><th>Unit</th><th>Temp</th><th>Voltage</th><th>Current</th><th>SOC</th><th>SOH</th><th>Status</th></tr></thead>
              <tbody>
                {live.map((unit) => (
                  <tr key={unit.battery_id}>
                    <td className="font-mono text-xs font-semibold">{unit.battery_id}</td>
                    <td className="font-mono text-xs">{unit.temperature}°C</td>
                    <td className="font-mono text-xs">{unit.voltage} V</td>
                    <td className="font-mono text-xs">{unit.current} A</td>
                    <td className="font-mono text-xs">{unit.soc}%</td>
                    <td className="font-mono text-xs">{unit.soh}%</td>
                    <td><StatusBadge status={unit.status}>{unit.status}</StatusBadge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
        <Panel title="System activity" subtitle="Alerts, faults and maintenance events" bodyClass="pt-1">
          <div className="space-y-3">
            {(data.activity || []).slice(0, 8).map((item) => (
              <div key={item.id} className="flex gap-3">
                <div className={`mt-1 h-2 w-2 shrink-0 rounded-full ${item.severity === 'critical' ? 'bg-danger-500' : item.severity === 'warning' ? 'bg-warn-500' : 'bg-brand-500'}`} />
                <div>
                  <p className="text-xs font-medium text-slate-800 dark:text-slate-100">{item.title}</p>
                  <p className="text-[10px] text-slate-500">{item.battery_id} · {new Date(item.time).toLocaleString()}</p>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  )
}
