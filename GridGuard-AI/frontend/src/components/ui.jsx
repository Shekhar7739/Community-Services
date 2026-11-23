import { AlertCircle, Inbox, Loader2, RefreshCw } from 'lucide-react'

export function Panel({ title, subtitle, action, children, className = '', bodyClass = '' }) {
  return (
    <section className={`gg-panel flex flex-col ${className}`}>
      {(title || action) && (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-navy-800">
          <div>
            {title && <h2 className="text-sm font-semibold text-slate-900 dark:text-white">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      <div className={`flex-1 p-5 ${bodyClass}`}>{children}</div>
    </section>
  )
}

export function KpiCard({ label, value, unit, icon: Icon, tone = 'brand', hint, loading }) {
  const tones = {
    brand: 'bg-brand-50 text-brand-600 dark:bg-brand-600/15 dark:text-brand-500',
    energy: 'bg-energy-50 text-energy-600 dark:bg-energy-500/15 dark:text-energy-500',
    warn: 'bg-warn-50 text-warn-600 dark:bg-warn-500/15 dark:text-warn-500',
    danger: 'bg-danger-50 text-danger-600 dark:bg-danger-500/15 dark:text-danger-500',
    slate: 'bg-slate-100 text-slate-600 dark:bg-navy-800 dark:text-slate-300',
  }
  return (
    <div className="gg-panel p-4 transition-transform duration-200 hover:-translate-y-0.5">
      <div className="flex items-start justify-between gap-2">
        <span className="gg-label">{label}</span>
        {Icon && <span className={`rounded-lg p-2 ${tones[tone] || tones.brand}`}><Icon size={16} strokeWidth={2} /></span>}
      </div>
      {loading ? (
        <div className="mt-3 h-8 w-24 animate-pulse rounded bg-slate-200 dark:bg-navy-700" />
      ) : (
        <div className="mt-3 flex items-baseline gap-1.5">
          <span className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">{value ?? '—'}</span>
          {unit && <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{unit}</span>}
        </div>
      )}
      {hint && <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">{hint}</p>}
    </div>
  )
}

const statusStyles = {
  healthy: 'bg-energy-50 text-energy-600 ring-energy-500/20 dark:bg-energy-500/10 dark:text-energy-500',
  warning: 'bg-warn-50 text-warn-600 ring-warn-500/20 dark:bg-warn-500/10 dark:text-warn-500',
  critical: 'bg-danger-50 text-danger-600 ring-danger-500/20 dark:bg-danger-500/10 dark:text-danger-500',
  info: 'bg-brand-50 text-brand-600 ring-brand-500/20 dark:bg-brand-500/10 dark:text-brand-500',
  resolved: 'bg-slate-100 text-slate-500 ring-slate-400/20 dark:bg-navy-800 dark:text-slate-400',
}

export function StatusBadge({ status, children, dot = true }) {
  const key = String(status || 'info').toLowerCase()
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold capitalize ring-1 ring-inset ${statusStyles[key] || statusStyles.info}`}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children || key}
    </span>
  )
}

export function LoadingState({ rows = 5, label = 'Loading live data…' }) {
  return (
    <div className="space-y-3" role="status" aria-label={label}>
      {Array.from({ length: rows }).map((_, index) => (
        <div key={index} className="h-10 animate-pulse rounded-lg bg-slate-100 dark:bg-navy-800" />
      ))}
      <span className="sr-only">{label}</span>
    </div>
  )
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-10 text-center">
      <span className="rounded-full bg-danger-50 p-3 text-danger-600 dark:bg-danger-500/10">
        <AlertCircle size={20} />
      </span>
      <p className="text-sm font-medium text-slate-700 dark:text-slate-200">{message || 'Something went wrong'}</p>
      {onRetry && <button className="gg-btn-ghost" onClick={onRetry}><RefreshCw size={14} /> Retry</button>}
    </div>
  )
}

export function EmptyState({ message = 'No records available yet' }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-10 text-center text-slate-500 dark:text-slate-400">
      <Inbox size={22} />
      <p className="text-sm">{message}</p>
      <p className="text-xs">Live data appears automatically as the simulator streams readings.</p>
    </div>
  )
}

export function PageHeader({ title, description, actions }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-white md:text-2xl">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-slate-500 dark:text-slate-400">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function Disclaimer({ children }) {
  return (
    <div className="rounded-lg border border-warn-500/30 bg-warn-50 px-4 py-3 text-xs leading-relaxed text-warn-600 dark:bg-warn-500/10 dark:text-warn-500">
      <strong className="font-semibold">Demonstration notice:</strong> {children}
    </div>
  )
}

export function Metric({ label, value, unit }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2.5 dark:bg-navy-800/70">
      <div className="gg-label">{label}</div>
      <div className="mt-1 font-mono text-sm font-semibold text-slate-800 dark:text-slate-100">
        {value ?? '—'}{unit && <span className="ml-1 text-xs font-normal text-slate-500">{unit}</span>}
      </div>
    </div>
  )
}

export function Spinner({ size = 14 }) {
  return <Loader2 size={size} className="animate-spin" />
}
