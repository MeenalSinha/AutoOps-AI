import React, { useState, useEffect } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { useQuery } from 'react-query'
import {
  LayoutGrid, AlertOctagon, FilePlus2, Cpu,
  Menu, X, Radio, Activity, ChevronRight,
  Shield, Circle
} from 'lucide-react'

const NAV = [
  { to: '/dashboard', icon: LayoutGrid,    label: 'Command Center', sub: 'Live overview' },
  { to: '/report',    icon: FilePlus2,     label: 'Report Incident', sub: 'Submit new' },
  { to: '/incidents', icon: AlertOctagon,  label: 'Incidents', sub: 'History & status' },
  { to: '/agents',    icon: Cpu,           label: 'Agent Monitor', sub: 'System topology' },
]

function SidebarMetric({ label, value, color = 'text-gray-900' }) {
  return (
    <div className="flex items-center justify-between py-1.5">
      <span className="text-[11px] font-medium" style={{ color: 'var(--tx-muted)' }}>{label}</span>
      <span className={`font-mono font-bold text-xs ${color}`}>{value}</span>
    </div>
  )
}

export default function Layout({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [time, setTime] = useState(new Date())
  const location = useLocation()

  const { data: metrics } = useQuery(
    'sidebar-metrics',
    () => fetch('/api/metrics').then(r => r.json()).catch(() => null),
    { refetchInterval: 5000, staleTime: 4000 }
  )

  useEffect(() => {
    const t = setInterval(() => setTime(new Date()), 1000)
    return () => clearInterval(t)
  }, [])

  const active = metrics?.counters?.incidents_active ?? 0
  const total  = metrics?.counters?.incidents_total ?? 0
  const resolved = metrics?.counters?.incidents_resolved ?? 0
  const awaiting = metrics?.counters?.incidents_awaiting_approval ?? 0
  const pageTitle = NAV.find(n => location.pathname.startsWith(n.to))?.label || 'AutoOps AI'

  return (
    <div className="flex h-screen overflow-hidden bg-[var(--bg)]">

      {/* ── Sidebar ────────────────────────────────────────── */}
      <aside
        className={`
          fixed inset-y-0 left-0 z-50 w-64 flex flex-col flex-shrink-0
          transition-transform duration-200 shadow-xl lg:shadow-none
          ${mobileOpen ? 'translate-x-0' : '-translate-x-full'}
          lg:relative lg:translate-x-0
          bg-white border-r border-[var(--border)]
        `}
      >
        {/* Logo ── */}
        <div className="px-6 py-6 flex items-center gap-3 border-b border-[var(--border-s)]">
          <div className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 bg-[var(--accent)] shadow-lg shadow-indigo-100">
            <Activity size={20} className="text-white" />
          </div>
          <div>
            <p className="text-sm font-bold text-slate-900 tracking-tight">AutoOps AI</p>
            <p className="text-[11px] font-medium text-slate-500 uppercase tracking-wider">Multi-Agent System</p>
          </div>
        </div>

        {/* Live clock ── */}
        <div className="px-6 py-3 flex items-center gap-2 border-b border-[var(--border-s)] bg-slate-50/50">
          <span className="live-dot flex-shrink-0" />
          <span className="font-mono text-xs font-semibold text-slate-600">
            {time.toLocaleTimeString('en-US', { hour12: false })} UTC+5:30
          </span>
        </div>

        {/* Nav ── */}
        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          <p className="section-header mb-4 px-2">Navigation</p>
          {NAV.map(({ to, icon: Icon, label, sub }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) => `nav-link group ${isActive ? 'active' : ''}`}
              onClick={() => setMobileOpen(false)}
            >
              <div className="flex-shrink-0 transition-transform group-hover:scale-110">
                <Icon size={18} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-[13px] font-semibold leading-tight">{label}</p>
                <p className="text-[11px] font-medium opacity-60 leading-tight truncate">{sub}</p>
              </div>
              {to === '/incidents' && awaiting > 0 && (
                <span className="w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold bg-amber-500 text-white shadow-sm">
                  {awaiting}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        {/* Live metrics panel ── */}
        <div className="px-6 py-5 border-t border-[var(--border)] bg-slate-50/50">
          <p className="section-header mb-3">Live System</p>
          <div className="space-y-0.5">
            <SidebarMetric label="Total incidents"  value={total}    />
            <SidebarMetric label="Active"           value={active}   color={active > 0 ? 'text-amber-600' : 'text-slate-900'} />
            <SidebarMetric label="Resolved"         value={resolved} color="text-green-600" />
            <SidebarMetric label="Awaiting approval" value={awaiting} color={awaiting > 0 ? 'text-amber-600' : 'text-slate-900'} />
          </div>
          <div className="mt-4 pt-4 border-t border-[var(--border-s)] flex items-center gap-2">
            <span className="live-dot" />
            <span className="text-xs font-medium text-slate-500">7 agents operational</span>
          </div>
        </div>
      </aside>

      {/* Mobile overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 bg-slate-900/40 backdrop-blur-sm lg:hidden transition-opacity"
          onClick={() => setMobileOpen(false)} />
      )}

      {/* ── Main Area ──────────────────────────────────────── */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden relative z-10">

        {/* Topbar */}
        <header className="h-16 flex items-center px-8 gap-4 flex-shrink-0 bg-white border-b border-[var(--border)] shadow-sm">

          <button className="lg:hidden p-2 rounded-lg hover:bg-slate-100 transition-colors" onClick={() => setMobileOpen(o => !o)}>
            {mobileOpen ? <X size={20} className="text-slate-600" /> : <Menu size={20} className="text-slate-600" />}
          </button>

          {/* Breadcrumb */}
          <div className="flex items-center gap-3">
             <div className="w-6 h-6 rounded-md bg-indigo-50 flex items-center justify-center border border-indigo-100">
               <Activity size={12} className="text-indigo-600" />
             </div>
            <span className="text-xs font-mono font-bold text-slate-400">autoops-ai</span>
            <ChevronRight size={14} className="text-slate-300" />
            <span className="text-sm font-bold text-slate-800">{pageTitle}</span>
          </div>

          <div className="ml-auto flex items-center gap-4">
            {/* System status chip */}
            <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-bold transition-all hover:shadow-md"
              style={{
                background: '#f0fdf4',
                border: '1px solid #dcfce7',
                color: '#166534'
              }}>
              <span className="live-dot w-2 h-2" />
              All Systems Operational
            </div>

            {/* Agents count */}
            <div className="hidden sm:flex items-center gap-2 text-xs font-semibold text-slate-500 bg-slate-100 px-3 py-1.5 rounded-lg border border-slate-200">
              <Cpu size={14} />
              <span>7 agents active</span>
            </div>
          </div>
        </header>

        {/* Page content */}
        <main className="flex-1 overflow-y-auto p-8 lg:p-10">
          <div className="max-w-[1400px] mx-auto">
            {children}
          </div>
        </main>
      </div>
    </div>
  )
}
