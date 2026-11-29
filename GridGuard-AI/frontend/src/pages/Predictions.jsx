import { useEffect, useState } from 'react'
import { BrainCircuit, CheckCircle2, Play, RefreshCw } from 'lucide-react'
import { BarCompare } from '../charts/charts'
import { Disclaimer, ErrorState, LoadingState, Metric, PageHeader, Panel, StatusBadge } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

export default function Predictions() {
  const predictions = useApi(endpoints.predictions)
  const model = useApi(endpoints.modelMetrics)
  const info = useApi(endpoints.modelInfo)
  const [selected, setSelected] = useState(null)
  const [form, setForm] = useState({ temperature: '', voltage: '', current: '', soc: '' })
  const [result, setResult] = useState(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisError, setAnalysisError] = useState(null)

  useEffect(() => {
    if (!selected && predictions.data?.length) setSelected(predictions.data[0].battery_id)
  }, [predictions.data, selected])

  const runAnalysis = async () => {
    if (!selected) return
    setAnalyzing(true)
    setAnalysisError(null)
    try {
      const payload = { battery_id: selected }
      for (const key of ['temperature', 'voltage', 'current', 'soc']) {
        if (form[key] !== '') payload[key] = Number(form[key])
      }
      const response = await endpoints.analyze(payload)
      setResult(response)
    } catch (error) {
      setAnalysisError(error.message)
    } finally {
      setAnalyzing(false)
    }
  }

  const metrics = model.data
  const regression = metrics?.regression || {}
  const metricRows = Object.entries(regression).map(([name, values]) => ({
    name: name.toUpperCase(), mae: values.mae, rmse: values.rmse, r2: values.r2,
  }))

  return (
    <div className="space-y-6">
      <PageHeader title="AI-Powered Predictive Maintenance"
        description="TensorFlow/Keras regression models estimate SOH, degradation and RUL; a Random Forest classifier assigns failure risk from real telemetry."
        actions={<button className="gg-btn-ghost" onClick={() => { predictions.refresh(); model.refresh() }}><RefreshCw size={15} /> Refresh</button>} />
      <Disclaimer>Synthetic-data results are demonstration results, not validated industrial performance. RUL and SOH are approximations.</Disclaimer>

      {predictions.loading && !predictions.data ? <LoadingState rows={6} /> : predictions.error && !predictions.data ? <ErrorState message={predictions.error} onRetry={predictions.refresh} /> : (
        <div className="grid gap-5 xl:grid-cols-3">
          <Panel title="Latest predictions" subtitle="One row per battery unit" bodyClass="p-0" className="xl:col-span-2">
            <div className="max-h-[520px] overflow-auto">
              <table className="gg-table">
                <thead><tr><th>Unit</th><th>Predicted SOH</th><th>Degradation</th><th>RUL</th><th>Risk</th><th>Priority</th><th>Model</th></tr></thead>
                <tbody>
                  {(predictions.data || []).map((item) => (
                    <tr key={item.battery_id} onClick={() => setSelected(item.battery_id)} className={`cursor-pointer ${selected === item.battery_id ? 'bg-brand-50 dark:bg-brand-500/10' : ''}`}>
                      <td className="font-mono text-xs font-semibold">{item.battery_id}</td>
                      <td className="font-mono text-xs">{item.predicted_soh}%</td>
                      <td className="font-mono text-xs">{item.degradation_level}%</td>
                      <td className="font-mono text-xs">{item.rul_days} d</td>
                      <td><StatusBadge status={item.risk_category?.toLowerCase()}>{item.risk_category}</StatusBadge></td>
                      <td className="text-xs">{item.maintenance_priority}</td>
                      <td className="text-[10px] text-slate-500">{item.model_source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel title="On-demand analysis" subtitle="Run the trained pipeline with optional sensor overrides" bodyClass="space-y-4">
            <label className="block">
              <span className="gg-label">Battery unit</span>
              <select className="gg-input mt-1 w-full" value={selected || ''} onChange={(e) => setSelected(e.target.value)}>
                {(predictions.data || []).map((item) => <option key={item.battery_id} value={item.battery_id}>{item.battery_id}</option>)}
              </select>
            </label>
            <div className="grid grid-cols-2 gap-2">
              {['temperature', 'voltage', 'current', 'soc'].map((key) => (
                <label key={key} className="block">
                  <span className="gg-label">{key === 'soc' ? 'SOC %' : key}</span>
                  <input className="gg-input mt-1 w-full" type="number" step="any" placeholder="use live" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
                </label>
              ))}
            </div>
            <button className="gg-btn-primary w-full" onClick={runAnalysis} disabled={analyzing || !selected}>
              {analyzing ? <RefreshCw size={15} className="animate-spin" /> : <Play size={15} />} Run AI analysis
            </button>
            {analysisError && <ErrorState message={analysisError} />}
            {result && (
              <div className="space-y-3 rounded-lg border border-energy-500/30 bg-energy-50 p-3 dark:bg-energy-500/10">
                <div className="flex items-center gap-2 text-xs font-semibold text-energy-600"><CheckCircle2 size={15} /> Analysis complete</div>
                <div className="grid grid-cols-2 gap-2">
                  <Metric label="Predicted SOH" value={result.prediction.predicted_soh} unit="%" />
                  <Metric label="RUL (approx.)" value={result.prediction.rul_days} unit="days" />
                  <Metric label="Risk" value={result.prediction.risk_category} />
                  <Metric label="Priority" value={result.prediction.maintenance_priority} />
                </div>
                <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">{result.maintenance.recommended_action}</p>
              </div>
            )}
          </Panel>
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Model performance" subtitle="Held-out test set (grouped by battery unit)" className="xl:col-span-2" bodyClass="pt-2">
          {model.loading && !metrics ? <LoadingState rows={4} /> : model.error ? <ErrorState message={model.error} onRetry={model.refresh} /> : (
            <>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
                <Metric label="Accuracy" value={metrics?.classification?.accuracy} />
                <Metric label="Precision" value={metrics?.classification?.precision} />
                <Metric label="Recall" value={metrics?.classification?.recall} />
                <Metric label="F1 score" value={metrics?.classification?.f1} />
                <Metric label="Records" value={metrics?.dataset?.records_total} />
              </div>
              <div className="mt-5">
                <BarCompare data={metricRows} xKey="name" height={230}
                  bars={[{ key: 'mae', name: 'MAE', color: '#2563EB' }, { key: 'rmse', name: 'RMSE', color: '#F59E0B' }]} />
              </div>
              <div className="mt-3 overflow-x-auto">
                <table className="gg-table text-xs">
                  <thead><tr><th>Target</th><th>Model</th><th>MAE</th><th>RMSE</th><th>R²</th></tr></thead>
                  <tbody>
                    {Object.entries(regression).map(([name, values]) => (
                      <tr key={name}>
                        <td className="font-semibold uppercase">{name}</td>
                        <td>{values.model || values.fallback_model}</td>
                        <td className="font-mono">{values.mae}</td>
                        <td className="font-mono">{values.rmse}</td>
                        <td className="font-mono">{values.r2}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </Panel>
        <Panel title="Pipeline & features" subtitle="Reproducible training methodology" bodyClass="space-y-3">
          {info.error ? <ErrorState message={info.error} onRetry={info.refresh} /> : (
            <>
              <div className="space-y-2 text-xs text-slate-600 dark:text-slate-300">
                <p><strong className="text-slate-800 dark:text-white">Dataset:</strong> {metrics?.dataset?.records_total || '—'} synthetic records across {metrics?.dataset?.battery_units || '—'} units.</p>
                <p><strong className="text-slate-800 dark:text-white">Split:</strong> {metrics?.dataset?.split || 'Grouped train/test split'}.</p>
                <p><strong className="text-slate-800 dark:text-white">Models:</strong> Keras MLP regressors, RandomForest classifier, Isolation Forest anomaly detector, DecisionTree edge model.</p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(info.data?.features || []).map((feature) => (
                  <span key={feature} className="rounded-md bg-slate-100 px-2 py-1 font-mono text-[10px] text-slate-600 dark:bg-navy-800 dark:text-slate-300">{feature}</span>
                ))}
              </div>
              <div className="flex items-center gap-2 text-xs font-medium text-energy-600">
                <BrainCircuit size={15} /> {model.data?.keras_available ? `TensorFlow ${model.data.tensorflow_version} loaded` : 'sklearn fallback active'}
              </div>
            </>
          )}
        </Panel>
      </div>
    </div>
  )
}
