import { useEffect, useMemo, useState } from 'react'
import { Activity, BatteryCharging, Clock, Cpu, Gauge, Thermometer, Zap } from 'lucide-react'
import { AreaTrend, LineTrend } from '../charts/charts'
import { EmptyState, ErrorState, LoadingState, Metric, PageHeader, Panel, StatusBadge } from '../components/ui'
import { useApp } from '../context/AppContext'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

const parameters = [
  { key: 'temperature', label: 'Temperature', unit: '°C', icon: Thermometer, color: '#F59E0B' },
  { key: 'voltage', label: 'Voltage', unit: 'V', icon: Zap, color: '#2563EB' },
  { key: 'current', label: 'Current', unit: 'A', icon: Activity, color: '#10B981' },
  { key: 'soc', label: 'State of Charge', unit: '%', icon: BatteryCharging, color: '#8B5CF6' },
  { key: 'soh', label: 'State of Health', unit: '%', icon: Gauge, color: '#0EA5E9' },
  { key: 'power_kw', label: 'Power Output', unit: 'kW', icon: Zap, color: '#14B8A6' },
  { key: 'energy_kwh', label: 'Energy Capacity', unit: 'kWh', icon: BatteryCharging, color: '#6366F1' },
]

export default function LiveMonitoring() {
  const { liveReadings, wsStatus, lastMessageAt, refreshKey } = useApp()
  const sensors = useApi(endpoints.sensorsLatest, [refreshKey])
  const [selected, setSelected] = useState(null)

  useEffect(() => {
    if (!selected && sensors.data?.length) setSelected(sensors.data[0].battery_id)
  }, [sensors.data, selected])

  const history = useApi(() => selected ? endpoints.sensorHistory(selected, { limit: 120 }) : Promise.resolve([]), [selected, refreshKey], { immediate: Boolean(selected) })
  const frame = selected ? liveReadings[selected] : null
  const unit = sensors.data?.find((item) => item.battery_id === selected)

  const abnormal = useMemo(
    () => (sensors.data || []).filter((item) => item.status === 'warning' || item.status === 'critical'),
    [sensors.data],
  )

  if (sensors.loading && !sensors.data) return <LoadingState rows={7} />
  if (sensors.error && !sensors.data) return <ErrorState message={sensors.error} onRetry={sensors.refresh} />

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live IoT Sensor Monitoring"
        description="Simulated sensors stream temperature, voltage, current and battery health every few seconds. Select a unit to inspect its telemetry."
        actions={<StatusBadge status={wsStatus.sensors === 'connected' ? 'healthy' : 'warning'}>{wsStatus.sensors === 'connected' ? 'WebSocket connected' : wsStatus.sensors}</StatusBadge>}
      />

      <Panel title="Select battery unit" subtitle={`${sensors.data?.length || 0} units reporting`} bodyClass="p-3">
        <div className="flex flex-wrap gap-2">
          {(sensors.data || []).map((item) => (
            <button key={item.battery_id}
              onClick={() => setSelected(item.battery_id)}
              className={`rounded-lg border px-3 py-2 text-xs font-semibold transition ${
                selected === item.battery_id
                  ? 'border-brand-600 bg-brand-600 text-white'
                  : item.status === 'critical'
                    ? 'border-danger-500/40 bg-danger-50 text-danger-600 dark:bg-danger-500/10'
                    : item.status === 'warning'
                      ? 'border-warn-500/40 bg-warn-50 text-warn-600 dark:bg-warn-500/10'
                      : 'border-slate-200 bg-white text-slate-600 hover:border-brand-500 dark:border-navy-700 dark:bg-navy-800 dark:text-slate-300'
              }`}>
              {item.battery_id}
            </button>
          ))}
        </div>
      </Panel>

      {!selected ? <EmptyState /> : (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
            {parameters.map((param) => {
              const value = frame?.reading?.[param.key] ?? unit?.[param.key]
              return (
                <div key={param.key} className="gg-panel p-4">
                  <div className="flex items-center justify-between">
                    <span className="gg-label">{param.label}</span>
                    <param.icon size={15} style={{ color: param.color }} />
                  </div>
                  <div className="mt-3 font-mono text-xl font-bold text-slate-900 dark:text-white">
                    {value ?? '—'}<span className="ml-1 text-xs font-normal text-slate-500">{param.unit}</span>
                  </div>
                </div>
              )
            })}
          </div>

          <div className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs dark:border-navy-700 dark:bg-navy-900">
            <span className="flex items-center gap-2 font-semibold text-slate-700 dark:text-slate-200"><Cpu size={14} /> {selected}</span>
            <StatusBadge status={unit?.status || frame?.reading?.status}>{unit?.status || 'unknown'}</StatusBadge>
            <span className="flex items-center gap-1.5 text-slate-500"><Clock size={13} /> {frame?.timestamp || unit?.timestamp ? new Date(frame?.timestamp || unit?.timestamp).toLocaleString() : '—'}</span>
            <span className="text-slate-500">Connection: <strong className="text-energy-600">{unit?.connection_status || 'unknown'}</strong></span>
            {frame?.prediction && <span className="ml-auto text-slate-500">Risk: <strong className="text-slate-800 dark:text-white">{frame.prediction.risk_category}</strong></span>}
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="Temperature history" subtitle="Recent readings for the selected unit" bodyClass="pt-2">
              {history.loading && !history.data ? <LoadingState rows={3} /> : history.error ? <ErrorState message={history.error} onRetry={history.refresh} /> : (
                <AreaTrend data={(history.data || []).map((reading) => ({ ...reading, value: reading.temperature }))} color="#F59E0B" height={250} />
              )}
            </Panel>
            <Panel title="Voltage & current trends" subtitle="Correlated electrical telemetry" bodyClass="pt-2">
              {history.loading && !history.data ? <LoadingState rows={3} /> : (
                <LineTrend
                  data={history.data || []}
                  height={250}
                  lines={[{ key: 'voltage', name: 'Voltage (V)', color: '#2563EB' }, { key: 'current', name: 'Current (A)', color: '#10B981' }]}
                />
              )}
            </Panel>
          </div>

          <Panel title="Abnormal operating conditions" subtitle="Units currently outside normal operating envelope" bodyClass="pt-1">
            {abnormal.length === 0 ? <EmptyState message="No abnormal conditions detected" /> : (
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {abnormal.map((item) => (
                  <div key={item.battery_id} className="rounded-lg border border-slate-200 p-3 dark:border-navy-700">
                    <div className="flex items-center justify-between"><span className="font-mono text-xs font-bold">{item.battery_id}</span><StatusBadge status={item.status}>{item.status}</StatusBadge></div>
                    <div className="mt-3 grid grid-cols-2 gap-2">
                      <Metric label="Temp" value={item.temperature} unit="°C" />
                      <Metric label="Voltage" value={item.voltage} unit="V" />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </>
      )}
    </div>
  )
}
