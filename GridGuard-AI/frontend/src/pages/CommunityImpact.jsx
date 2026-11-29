import { Globe2, HeartHandshake, Leaf, Recycle, ShieldCheck, Zap } from 'lucide-react'
import { Disclaimer, ErrorState, LoadingState, Metric, PageHeader, Panel } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { endpoints } from '../services/api'

const icons = [Zap, Globe2, HeartHandshake, Recycle]

export default function CommunityImpact() {
  const { data, loading, error, refresh } = useApi(endpoints.impact)
  if (loading && !data) return <LoadingState rows={6} />
  if (error && !data) return <ErrorState message={error} onRetry={refresh} />
  if (!data) return null

  return (
    <div className="space-y-6">
      <PageHeader title="Community Impact & SDG Alignment"
        description="How AI-assisted predictive maintenance can strengthen sustainable energy infrastructure — and where the limits of this demonstration lie." />

      <Panel title="Demonstration context" subtitle="Live counts from this running system (not measured community outcomes)">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Metric label="Monitored units" value={data.live_demonstration_context.monitored_units} />
          <Metric label="Sensor frames" value={data.live_demonstration_context.recorded_sensor_frames} />
          <Metric label="Open alerts" value={data.live_demonstration_context.open_alerts} />
          <Metric label="Recommendations" value={data.live_demonstration_context.maintenance_recommendations} />
        </div>
      </Panel>

      <div>
        <h2 className="mb-3 text-base font-bold text-slate-900 dark:text-white">Sustainable Development Goals</h2>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {data.sdgs.map((sdg, index) => {
            const Icon = icons[index]
            return (
              <div key={sdg.goal} className="gg-panel p-5">
                <div className="mb-3 flex items-center justify-between">
                  <span className="rounded-lg bg-brand-50 p-2 text-brand-600 dark:bg-brand-500/10"><Icon size={18} /></span>
                  <span className="font-mono text-xs font-semibold text-slate-400">SDG {sdg.goal}</span>
                </div>
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">{sdg.title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">{sdg.relevance}</p>
              </div>
            )
          })}
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Community benefits" subtitle="Potential, not measured, outcomes" className="xl:col-span-2" bodyClass="grid gap-3 sm:grid-cols-2">
          {data.benefits.map((benefit) => (
            <div key={benefit.title} className="rounded-lg border border-slate-200 p-4 dark:border-navy-700">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white"><Leaf size={14} className="text-energy-600" /> {benefit.title}</h3>
              <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">{benefit.description}</p>
            </div>
          ))}
        </Panel>
        <div className="space-y-5">
          <Panel title="Responsible claims" subtitle="What this project does not assert">
            <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-300">
              {data.limitations.map((item) => <li key={item} className="flex gap-2"><ShieldCheck size={14} className="mt-0.5 shrink-0 text-warn-600" />{item}</li>)}
            </ul>
          </Panel>
          <Disclaimer>No quantified CO₂, cost or outage reductions are presented because no field measurements were collected.</Disclaimer>
        </div>
      </div>
    </div>
  )
}
