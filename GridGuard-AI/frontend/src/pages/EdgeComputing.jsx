import { Activity, Cloud, Cpu, Gauge, Radio, ShieldCheck, Wifi } from 'lucide-react'
import { ErrorState, KpiCard, LoadingState, Metric, PageHeader, Panel, StatusBadge } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

export default function EdgeComputing() {
  const status = useApi(endpoints.edgeStatus)
  const logs = useApi(endpoints.edgeLogs)

  if (status.loading && !status.data) return <LoadingState rows={8} />
  if (status.error && !status.data) return <ErrorState message={status.error} onRetry={status.refresh} />
  if (!status.data) return null
  const s = status.data

  return (
    <div className="space-y-6">
      <PageHeader title="Edge Computing Simulation"
        description="A software gateway validates, classifies and filters sensor frames locally before synchronising important events to the central backend."
        actions={<StatusBadge status={s.online ? 'healthy' : 'critical'}>{s.online ? 'Gateway online' : 'Gateway offline'}</StatusBadge>} />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <KpiCard label="Device" value={s.device_id} icon={Cpu} tone="brand" />
        <KpiCard label="Readings processed" value={s.readings_processed} icon={Activity} tone="energy" />
        <KpiCard label="Anomalies detected" value={s.anomalies_detected} icon={ShieldCheck} tone="danger" />
        <KpiCard label="Processing latency" value={s.last_latency_ms} unit="ms" icon={Gauge} tone="warn" />
        <KpiCard label="Transmission saved" value={s.transmission_reduction_pct} unit="%" icon={Cloud} tone="energy" />
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Gateway telemetry" subtitle="Runtime state of the edge-processing simulation" className="xl:col-span-2">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Metric label="Processing" value={s.processing_status} />
            <Metric label="Model loaded" value={s.model_loaded ? 'Yes' : 'No'} />
            <Metric label="Avg latency" value={s.average_latency_ms} unit="ms" />
            <Metric label="Cloud sync" value={s.cloud_sync_status} />
            <Metric label="Transmitted" value={s.readings_transmitted} />
            <Metric label="Suppressed locally" value={s.transmissions_suppressed} />
            <Metric label="Last sync" value={s.last_sync_at ? new Date(s.last_sync_at).toLocaleTimeString() : '—'} />
            <Metric label="Firmware" value={s.firmware} />
          </div>
          <p className="mt-4 rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-600 dark:bg-navy-800 dark:text-slate-300">{s.explanation}</p>
        </Panel>
        <Panel title="Edge vs cloud" subtitle="Why local processing matters">
          <div className="space-y-4 text-xs">
            <div>
              <p className="mb-2 flex items-center gap-2 font-semibold text-brand-600"><Cpu size={14} /> Edge processing</p>
              <ul className="list-disc space-y-1 pl-5 text-slate-600 dark:text-slate-300">
                {s.comparison?.edge_processing?.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </div>
            <div>
              <p className="mb-2 flex items-center gap-2 font-semibold text-energy-600"><Cloud size={14} /> Cloud processing</p>
              <ul className="list-disc space-y-1 pl-5 text-slate-600 dark:text-slate-300">
                {s.comparison?.cloud_processing?.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </div>
          </div>
        </Panel>
      </div>

      <Panel title="Recent processing decisions" subtitle="Each frame is either forwarded or retained locally" bodyClass="p-0">
        {logs.loading && !logs.data ? <div className="p-5"><LoadingState rows={5} /></div> : logs.error ? <div className="p-5"><ErrorState message={logs.error} onRetry={logs.refresh} /></div> : (
          <div className="overflow-x-auto">
            <table className="gg-table text-xs">
              <thead><tr><th>Log ID</th><th>Battery</th><th>Local condition</th><th>Violations</th><th>Anomaly</th><th>Decision</th><th>Latency</th><th>Time</th></tr></thead>
              <tbody>
                {(logs.data || []).map((log) => (
                  <tr key={log.log_id}>
                    <td className="font-mono text-[10px] text-slate-500">{log.log_id}</td>
                    <td className="font-mono font-semibold">{log.battery_id}</td>
                    <td><StatusBadge status={log.local_condition}>{log.local_condition}</StatusBadge></td>
                    <td className="text-slate-500">{log.threshold_violations?.join(', ') || '—'}</td>
                    <td>{log.anomaly ? <span className="font-semibold text-danger-600">yes</span> : 'no'}</td>
                    <td><span className={`inline-flex items-center gap-1 ${log.cloud_sync ? 'text-brand-600' : 'text-slate-500'}`}>{log.cloud_sync ? <Wifi size={12} /> : <Radio size={12} />}{log.reason}</span></td>
                    <td className="font-mono">{log.processing_latency_ms} ms</td>
                    <td className="text-slate-500">{new Date(log.timestamp).toLocaleTimeString()}</td>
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
