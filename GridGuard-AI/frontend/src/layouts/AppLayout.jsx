import {
  Activity, AlertTriangle, BarChart3, BatteryCharging, BrainCircuit, ChevronRight,
  CircleGauge, Cpu, HeartHandshake, Menu, Moon, Search, ShieldCheck, Sun, Wrench, X,
} from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { useApp } from '../context/AppContext'

const navigation = [
  { group: 'Overview', items: [
    { to: '/', label: 'Dashboard', icon: CircleGauge, end: true },
    { to: '/monitoring', label: 'Live Monitoring', icon: Activity },
    { to: '/batteries', label: 'Battery Fleet', icon: BatteryCharging },
  ] },
  { group: 'Intelligence', items: [
    { to: '/predictions', label: 'AI Predictions', icon: BrainCircuit },
    { to: '/faults', label: 'Fault Detection', icon: AlertTriangle },
    { to: '/maintenance', label: 'Maintenance', icon: Wrench },
    { to: '/alerts', label: 'Alerts', icon: ShieldCheck },
  ] },
  { group: 'System', items: [
    { to: '/analytics', label: 'Historical Analytics', icon: BarChart3 },
    { to: '/edge', label: 'Edge Computing', icon: Cpu },
    { to: '/impact', label: 'Community Impact', icon: HeartHandshake },
  ] },
]

const titles = {
  '/': 'Operations Dashboard',
  '/monitoring': 'Live IoT Sensor Monitoring',
  '/batteries': 'Battery Fleet Management',
  '/predictions': 'AI Predictive Maintenance',
  '/faults': 'Fault Detection & Diagnosis',
  '/maintenance': 'Maintenance Recommendations',
  '/alerts': 'Alert Management',
  '/analytics': 'Historical Analytics',
  '/edge': 'Edge Computing Simulation',
  '/impact': 'Community Impact & SDG',
}

function SidebarContent({ onNavigate }) {
  return (
    <div className="flex h-full flex-col bg-navy-950 text-slate-300">
      <div className="flex items-center gap-3 px-5 py-5">
        <div className="relative flex h-9 w-9 items-center justify-center rounded-lg bg-brand-600 text-white shadow-lg shadow-brand-600/25">
          <ShieldCheck size={20} />
        </div>
        <div className="leading-tight">
          <div className="text-[15px] font-bold tracking-tight text-white">GridGuard <span className="text-brand-500">AI</span></div>
          <div className="text-[10px] uppercase tracking-widest text-slate-500">Predictive Maintenance</div>
        </div>
      </div>

      <div className="mx-3 mb-2 rounded-lg border border-white/5 bg-white/[0.03] px-3 py-2.5">
        <div className="flex items-center justify-between text-[11px]">
          <span className="text-slate-400">System status</span>
          <span className="flex items-center gap-1.5 font-medium text-energy-500">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-energy-500" /> LIVE
          </span>
        </div>
        <p className="mt-1 text-[10px] text-slate-500">Smart grid storage fleet · Demo</p>
      </div>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-3">
        {navigation.map((section) => (
          <div key={section.group}>
            <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-widest text-slate-600">{section.group}</p>
            <div className="space-y-0.5">
              {section.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={onNavigate}
                  className={({ isActive }) => `group flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors ${
                    isActive
                      ? 'bg-brand-600 text-white shadow-sm'
                      : 'text-slate-400 hover:bg-white/5 hover:text-white'
                  }`}
                >
                  <item.icon size={17} strokeWidth={1.9} />
                  <span className="flex-1">{item.label}</span>
                  <ChevronRight size={13} className="opacity-0 transition-opacity group-hover:opacity-60" />
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-white/5 px-5 py-4">
        <p className="text-[10px] leading-relaxed text-slate-600">
          GridGuard AI · Community Service / SDG project<br />
          Synthetic demonstration data
        </p>
      </div>
    </div>
  )
}

export default function AppLayout() {
  const { theme, toggleTheme, sidebarOpen, setSidebarOpen, wsStatus, lastMessageAt, backendStatus } = useApp()
  const location = useLocation()
  const title = titles[location.pathname] || 'GridGuard AI'

  const streamStatus = Object.values(wsStatus).includes('connected')
    ? 'connected'
    : Object.values(wsStatus).includes('connecting') ? 'connecting' : 'offline'
  const status = backendStatus === 'waking' || backendStatus === 'offline' || backendStatus === 'checking'
    ? backendStatus
    : streamStatus
  const statusText = {
    checking: 'Checking backend…',
    waking: 'Waking backend…',
    offline: 'Backend offline',
    connected: 'Live stream active',
    connecting: 'Connecting…',
  }[status] || 'Stream offline'

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-navy-950">
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 bg-black/50 lg:hidden" onClick={() => setSidebarOpen(false)} />
      )}
      <aside className={`fixed inset-y-0 left-0 z-50 w-[248px] transform transition-transform duration-200 lg:translate-x-0 ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}`}>
        <SidebarContent onNavigate={() => setSidebarOpen(false)} />
      </aside>

      <div className="lg:pl-[248px]">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur dark:border-navy-800 dark:bg-navy-900/90 md:px-6">
          <button className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-navy-800 lg:hidden" onClick={() => setSidebarOpen(true)} aria-label="Open navigation">
            <Menu size={20} />
          </button>
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-sm font-semibold text-slate-900 dark:text-white md:text-base">{title}</h2>
            <p className="hidden text-[11px] text-slate-500 md:block">
              Last stream update {lastMessageAt ? new Date(lastMessageAt).toLocaleTimeString() : 'awaiting data…'}
            </p>
          </div>
          <div className="hidden items-center gap-2 rounded-full bg-slate-100 px-3 py-1.5 text-[11px] font-medium text-slate-600 md:flex dark:bg-navy-800 dark:text-slate-300">
            <span className={`h-1.5 w-1.5 rounded-full ${status === 'connected' ? 'bg-energy-500' : ['connecting', 'checking', 'waking'].includes(status) ? 'bg-warn-500' : 'bg-danger-500'}`} />
            {statusText}
          </div>
          <button className="rounded-lg p-2 text-slate-500 transition hover:bg-slate-100 dark:hover:bg-navy-800" onClick={toggleTheme} aria-label="Toggle dark mode">
            {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-600 text-xs font-bold text-white">GG</div>
        </header>

        <main className="mx-auto max-w-[1600px] px-4 py-6 md:px-6 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
