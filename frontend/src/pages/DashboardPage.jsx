/**
 * DashboardPage — AutoOps AI Command Center (Light Theme)
 */
import React, { useState } from 'react'
import { useQuery } from 'react-query'
import { Link, useNavigate } from 'react-router-dom'
import {
  Activity, AlertOctagon, CheckCircle2, Clock, Zap, Shield,
  Code, Search, Users, Database, AlertTriangle, ArrowRight,
  TrendingDown, Cpu, Globe, RefreshCw, ChevronRight
} from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, CartesianGrid } from 'recharts'
import { simulateIncident, getAgentsStatus, getIncidentsHistory, getMetrics } from '../services/api'
import { SeverityBadge, StatusBadge, Spinner } from '../components/shared/Badges'
import { formatDistanceToNow } from 'date-fns'
import toast from 'react-hot-toast'

const AGENT_META = {
  support:       { icon: Zap,           color: '#0ea5e9', lbl: 'Support' },
  incident:      { icon: AlertTriangle, color: '#f97316', lbl: 'Incident' },
  research:      { icon: Search,        color: '#8b5cf6', lbl: 'Research' },
  compliance:    { icon: Shield,        color: '#f59e0b', lbl: 'Compliance' },
  dev_execution: { icon: Code,          color: '#0d9488', lbl: 'Dev Exec' },
  communication: { icon: Users,         color: '#db2777', lbl: 'Comms' },
  memory:        { icon: Database,      color: '#059669', lbl: 'Memory' },
}

const SCENARIOS = [
  { key: 'payment_failure',       label: 'Payment Failure',   severity: 'critical', icon: '💳' },
  { key: 'critical_outage',       label: 'Critical Outage',   severity: 'critical', icon: '🔴' },
  { key: 'security_breach',       label: 'Security Breach',   severity: 'high',     icon: '🔐' },
  { key: 'performance_degradation', label: 'Perf Degradation', severity: 'high',   icon: '📉' },
]

function Metric({ label, value, sub, icon: Icon, color }) {
  return (
    <div className="card p-6 flex flex-col gap-2 hover:shadow-lg transition-all group">
      <div className="flex items-start justify-between">
        <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">{label}</span>
        <div className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 transition-all group-hover:scale-110"
          style={{ background: `${color}15`, border: `1px solid ${color}30` }}>
          <Icon size={18} style={{ color }} />
        </div>
      </div>
      <p className="text-3xl font-bold tabular-nums text-slate-900">{value ?? '—'}</p>
      {sub && <p className="text-xs font-semibold" style={{ color: 'var(--tx-muted)' }}>{sub}</p>}
    </div>
  )
}

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-slate-900 text-white p-3 rounded-lg shadow-xl border border-slate-800 text-xs">
      <p className="font-bold mb-1">{label}</p>
      <p className="opacity-80 font-semibold">{payload[0].value} incident{payload[0].value !== 1 ? 's' : ''}</p>
    </div>
  )
}

export default function DashboardPage() {
  const navigate = useNavigate()
  const [simLoading, setSimLoading] = useState(null)

  const { data: metricsData, refetch, isFetching: metricsFetching } = useQuery(
    'metrics', () => getMetrics().then(r => r.data), { refetchInterval: 6000 }
  )
  const { data: agentsData } = useQuery(
    'agents-status', () => getAgentsStatus().then(r => r.data), { refetchInterval: 5000 }
  )
  const { data: historyData, isLoading: loadingHistory } = useQuery(
    'incidents-dash', () => getIncidentsHistory({ limit: 8 }).then(r => r.data), { refetchInterval: 8000 }
  )

  const counters = metricsData?.counters || {}
  const recentIncidents = historyData?.items || []
  const agents = agentsData?.agents || Object.keys(AGENT_META).map(k => ({ role: k, status: 'idle' }))

  const SEV_COLORS = { critical: '#ef4444', high: '#f97316', medium: '#eab308', low: '#22c55e' }
  const sevData = Object.entries(metricsData?.by_severity || {})
    .map(([k, v]) => ({ name: k, count: v, fill: SEV_COLORS[k] || '#64748b' }))

  const resRate = metricsData?.resolution_rate
    ? `${(metricsData.resolution_rate * 100).toFixed(0)}%` : '—'

  async function handleSimulate(scenario) {
    setSimLoading(scenario.key)
    try {
      const res = await simulateIncident({ scenario: scenario.key, auto_approve: true })
      toast.success(`Launched ${scenario.label} Incident`)
      navigate(`/incidents/${res.data.incident_id}`)
    } catch (err) {
      toast.error('Could not start simulation')
    } finally {
      setSimLoading(null)
    }
  }

  return (
    <div className="space-y-8 slide-up">

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">System Dashboard</h1>
          <p className="text-sm font-semibold text-slate-500 mt-1 uppercase tracking-wide">Command Center & Analytics</p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={() => refetch()} className="btn-secondary text-xs h-10 px-5 font-bold uppercase tracking-wider">
            <RefreshCw size={14} className={metricsFetching ? 'animate-spin' : ''} /> Refresh
          </button>
          <Link to="/report" className="btn-primary text-xs h-10 px-6 font-bold uppercase tracking-wider shadow-indigo-100">
            <Zap size={15} /> Raise Incident
          </Link>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <Metric label="Total Workflows"     value={counters.incidents_total}    icon={Activity}       color="#6366f1" />
        <Metric label="Live Incidents"      value={counters.incidents_active}   icon={Clock}          color="#f59e0b"
          sub={counters.incidents_awaiting_approval ? `${counters.incidents_awaiting_approval} queueing for approval` : 'No manual intervention required'} />
        <Metric label="Resolved Taskforce"  value={counters.incidents_resolved} icon={CheckCircle2}   color="#10b981"
          sub={resRate !== '—' ? `${resRate} automation success` : null} />
        <Metric label="Agent Force"         value="7/7"                         icon={Cpu}            color="#8b5cf6"
          sub="Parallelized task execution" />
      </div>

      {/* Simulation */}
      <div className="card-2 p-8 border-indigo-100 bg-white/50 backdrop-blur-md shadow-inner">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-3">
             <div className="p-2 bg-indigo-600 rounded-lg shadow-lg">
                <Zap size={20} className="text-white" />
             </div>
            <div>
              <p className="text-sm font-black text-slate-900 uppercase">Simulate Service Interruption</p>
              <p className="text-xs font-bold text-slate-500 mt-0.5">Test the 7-agent response logic in real-time</p>
            </div>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {SCENARIOS.map(s => (
            <button
              key={s.key}
              disabled={simLoading !== null}
              onClick={() => handleSimulate(s)}
              className="flex flex-col items-start gap-2 p-5 rounded-2xl transition-all text-left bg-white border border-slate-100 hover:border-indigo-300 hover:shadow-xl hover:shadow-indigo-50 shadow-sm"
              style={{
                opacity: simLoading !== null && simLoading !== s.key ? 0.3 : 1,
              }}
            >
              {simLoading === s.key
                ? <div className="p-1"><Spinner size={5} /></div>
                : <span className="text-2xl drop-shadow-sm">{s.icon}</span>}
              <p className="text-[13px] font-black text-slate-800 uppercase">{s.label}</p>
              <p className="text-[11px] font-bold text-slate-400">
                Type: {s.severity.toUpperCase()}
              </p>
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-8">
        {/* Incident List */}
        <div className="xl:col-span-2 card">
          <div className="flex items-center justify-between px-6 py-5 border-b border-slate-50">
            <h2 className="text-[15px] font-black text-slate-800 uppercase tracking-tight">Active Workflows</h2>
            <Link to="/incidents" className="flex items-center gap-1.5 text-xs font-black text-indigo-600 uppercase hover:underline">
              Historical <ChevronRight size={14} />
            </Link>
          </div>
          <div>
            {loadingHistory
              ? <div className="flex justify-center py-16"><Spinner /></div>
              : recentIncidents.length === 0
                ? <div className="py-20 text-center">
                    <AlertOctagon size={40} className="mx-auto mb-4 text-slate-200" />
                    <p className="text-sm font-bold text-slate-400">System baseline healthy. No active incidents.</p>
                  </div>
                : recentIncidents.map((inc, idx) => (
                  <Link
                    key={inc.incident_id}
                    to={`/incidents/${inc.incident_id}`}
                    className="flex items-center gap-5 px-6 py-5 transition-all hover:bg-slate-50 border-b border-slate-50/80 group"
                  >
                    <div className={`w-3 h-3 rounded-full flex-shrink-0 ${
                      inc.status === 'resolved' ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.3)]' : inc.status === 'failed' ? 'bg-rose-500' : 'animate-pulse bg-amber-500 shadow-[0_0_8px_rgba(245,158,11,0.3)]'
                    }`} />

                    <div className="flex-1 min-w-0">
                      <p className="text-[15px] font-bold text-slate-800 truncate group-hover:text-indigo-600">{inc.title}</p>
                      <div className="flex items-center gap-3 mt-1 text-[11px] font-bold text-slate-400 uppercase tracking-widest">
                        <span>{inc.incident_id}</span>
                        <span>•</span>
                        <span>{inc.created_at ? formatDistanceToNow(new Date(inc.created_at), { addSuffix: true }) : 'N/A'}</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-3 flex-shrink-0 scale-90 sm:scale-100">
                      <SeverityBadge severity={inc.severity} />
                      <StatusBadge   status={inc.status} />
                    </div>
                  </Link>
                ))
            }
          </div>
        </div>

        {/* Agent Monitor */}
        <div className="card">
          <div className="px-6 py-5 border-b border-slate-50 bg-slate-50/20">
            <h2 className="text-[15px] font-black text-slate-800 uppercase">Agent Ecosystem</h2>
            <p className="text-[11px] font-bold text-slate-400 mt-1 uppercase">Real-time role status</p>
          </div>
          <div className="p-4 space-y-2">
            {agents.map(agent => {
              const meta = AGENT_META[agent.role]
              if (!meta) return null
              const Icon = meta.icon
              const isRunning   = agent.status === 'running'
              const isCompleted = agent.status === 'completed'
              return (
                <div
                  key={agent.role}
                  className="flex items-center gap-4 px-4 py-3 rounded-xl transition-all border border-transparent hover:bg-white hover:border-slate-100 hover:shadow-sm"
                  style={{
                    background: isRunning ? `${meta.color}08` : 'transparent',
                  }}
                >
                   <div className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 shadow-sm transition-all"
                    style={{ background: `${meta.color}15`, border: `1px solid ${meta.color}10` }}>
                    <Icon size={16} style={{ color: meta.color }} />
                  </div>
                  <p className="text-xs font-black flex-1 text-slate-700 uppercase">{meta.lbl}</p>
                  {isRunning && <span className="w-2 h-2 rounded-full bg-amber-500 animate-pulse shadow-[0_0_8px_rgba(245,158,11,0.5)]" />}
                  {isCompleted && <span className="w-2 h-2 rounded-full bg-emerald-500" />}
                  {!isRunning && !isCompleted && (
                    <span className="w-2 h-2 rounded-full bg-slate-200" />
                  )}
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Analytics */}
      {sevData.length > 0 && (
        <div className="card p-8">
          <h2 className="text-[15px] font-black text-slate-800 uppercase mb-8">Incident Surface Area</h2>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={sevData} barSize={40} margin={{ top: 10, right: 10, bottom: 20, left: -20 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#94a3b8', fontWeight: 800, textTransform: 'uppercase' }}
                axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: '#94a3b8', fontWeight: 800 }}
                axisLine={false} tickLine={false} allowDecimals={false} />
              <Tooltip content={<CustomTooltip />} cursor={{ fill: '#f8fafc' }} />
              <Bar dataKey="count" radius={[8, 8, 0, 0]}>
                {sevData.map((e, idx) => <Cell key={idx} fill={e.fill} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Rationale */}
      <div className="bg-slate-900 rounded-[2rem] p-10 relative overflow-hidden text-slate-100">
        <div className="relative z-10 flex flex-col md:flex-row items-center gap-10">
          <div className="w-20 h-20 bg-indigo-600 rounded-3xl flex items-center justify-center shadow-2xl flex-shrink-0 group hover:rotate-6 transition-transform">
             <Cpu size={40} className="text-white" />
          </div>
          <div>
            <h3 className="text-2xl font-black mb-3">Orchestrated Intelligence</h3>
            <p className="text-sm font-medium leading-relaxed text-slate-400 max-w-2xl">
              Unlike single-prompt RAG agents, AutoOps AI uses a specialized <strong className="text-slate-100">Taskforce of 7 Agents</strong>. 
              The Orchestrator directs atomic operations across research, compliance, and execution. 
              When the <span className="text-amber-400 font-bold">Compliance Agent</span> flags a risk, it doesn't just block; it re-triggers the 
              <span className="text-sky-400 font-bold">Research Agent</span> with mandatory safety constraints.
            </p>
            <div className="flex flex-wrap gap-4 mt-8">
               <Link to="/agents" className="inline-flex items-center gap-2 text-xs font-black uppercase text-indigo-400 group">
                 Explore Infrastructure <ArrowRight size={14} className="group-hover:translate-x-1 transition-transform" />
               </Link>
            </div>
          </div>
        </div>
        {/* Background blobs */}
        <div className="absolute top-0 right-0 w-64 h-64 bg-indigo-600/10 blur-[100px] -z-1" />
        <div className="absolute bottom-0 left-0 w-64 h-64 bg-slate-100/5 blur-[100px] -z-1" />
      </div>
    </div>
  )
}
