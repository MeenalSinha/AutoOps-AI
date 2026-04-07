/**
 * IncidentDetailPage — Live Incident View (Light Theme)
 */
import React, { useState, useRef, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useQueryClient } from 'react-query'
import toast from 'react-hot-toast'
import {
  ArrowLeft, GitBranch, Ticket, Shield, Search, Zap, Activity,
  CheckCircle2, XCircle, Clock, AlertTriangle, ChevronDown, ChevronUp,
  Code, FileText, Users, Wifi, WifiOff, Database, ThumbsUp, ThumbsDown,
  Globe, ExternalLink, GitMerge, Info, RotateCcw
} from 'lucide-react'
import { getIncidentDetail, getAgentLogs, submitApproval } from '../services/api'
import { useIncidentWebSocket } from '../hooks/useWebSocket'
import {
  SeverityBadge, StatusBadge, TypeBadge, RiskScoreBadge,
  RiskLevelBadge, ProgressBar, Spinner
} from '../components/shared/Badges'
import { formatDistanceToNow, format } from 'date-fns'

const AGENT_META = {
  orchestrator:  { icon: Activity,       color: '#4f46e5', bg: '#eef2ff' },
  support:       { icon: Zap,            color: '#0ea5e9', bg: '#f0f9ff' },
  incident:      { icon: AlertTriangle,  color: '#f97316', bg: '#fff7ed' },
  research:      { icon: Search,         color: '#8b5cf6', bg: '#f5f3ff' },
  compliance:    { icon: Shield,         color: '#d97706', bg: '#fffbeb' },
  dev_execution: { icon: Code,           color: '#0d9488', bg: '#f0fdfa' },
  communication: { icon: Users,          color: '#db2777', bg: '#fdf2f8' },
  memory:        { icon: FileText,       color: '#059669', bg: '#f0fdf4' },
}

const WORKFLOW_STEPS = [
  'support_intake', 'classification', 'research', 'compliance_check',
  'dev_execution', 'communication', 'memory'
]

function LogEntry({ log }) {
  const [open, setOpen] = useState(false)
  const meta = AGENT_META[log.agent] || { icon: Activity, color: '#94a3b8', bg: '#f8fafc' }
  const Icon = meta.icon
  const hasData = log.data && Object.keys(log.data).length > 0
  const isDecisionLog = log.message?.includes('ROUTING DECISION') || log.message?.includes('BLOCKED')

  return (
    <div className="flex gap-4 group">
      <div className="flex flex-col items-center">
        <div className="w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0 shadow-sm border border-slate-100"
          style={{ background: meta.bg }}>
          <Icon size={14} style={{ color: meta.color }} />
        </div>
        <div className="w-px flex-1 mt-1 bg-slate-100 min-height-12" />
      </div>

      <div className="flex-1 pb-6 min-w-0">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="text-[11px] font-black uppercase tracking-widest" style={{ color: meta.color }}>
                {log.agent?.replace(/_/g, ' ')}
              </span>
              {log.status === 'completed' && <CheckCircle2 size={12} className="text-emerald-500" />}
              {log.status === 'failed'    && <XCircle size={12} className="text-rose-500" />}
              {isDecisionLog && (
                <span className="text-[10px] font-black px-1.5 py-0.5 rounded bg-amber-100 text-amber-700 border border-amber-200 uppercase tracking-tight">
                  Dynamic Decision
                </span>
              )}
            </div>
            <div className={`text-sm leading-relaxed ${isDecisionLog ? 'font-black text-amber-800' : 'font-medium text-slate-600'}`}>
              <pre className="whitespace-pre-wrap font-sans">
                 {log.message}
              </pre>
            </div>
          </div>
          <span className="text-[11px] font-black text-slate-400 font-mono tracking-tight uppercase">
            {log.timestamp ? format(new Date(log.timestamp), 'HH:mm:ss') : ''}
          </span>
        </div>

        {hasData && (
          <div className="mt-2">
            <button
               onClick={() => setOpen(!open)}
               className="text-[11px] font-black text-slate-400 uppercase tracking-widest hover:text-indigo-600 transition-colors flex items-center gap-1"
            >
              {open ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
              {open ? 'Hide Context' : 'View Input/Output Data'}
            </button>
            {open && (
               <pre className="mt-3 text-xs rounded-xl p-4 overflow-auto max-h-64 terminal font-mono drop-shadow-lg scale-[0.98] origin-top">
                 {JSON.stringify(log.data, null, 2)}
               </pre>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

function Section({ title, children, badge, icon: Icon }) {
  const [open, setOpen] = useState(true)
  return (
    <div className={`card overflow-hidden transition-all duration-300 ${!open ? 'pb-0 shadow-none' : 'pb-6'}`}>
      <div
        onClick={() => setOpen(!open)}
        className="px-6 py-5 cursor-pointer hover:bg-slate-50 transition-all flex items-center justify-between"
        style={{ borderBottom: open ? '1px solid #f1f5f9' : 'none' }}
      >
        <div className="flex items-center gap-3">
          {Icon && <Icon size={18} className="text-indigo-600" />}
          <h2 className="text-sm font-black text-slate-900 uppercase tracking-tight">{title}</h2>
          {badge}
        </div>
        {open ? <ChevronUp size={16} className="text-slate-300" /> : <ChevronDown size={16} className="text-slate-300" />}
      </div>
      {open && <div className="px-6 pt-5 slide-up">{children}</div>}
    </div>
  )
}

export default function IncidentDetailPage() {
  const { id } = useParams()
  const logsBottomRef = useRef(null)
  const queryClient   = useQueryClient()
  const isTerminal    = s => ['resolved', 'failed', 'rejected'].includes(s)

  const { data: detail, isLoading, refetch } = useQuery(
    ['incident-detail', id],
    () => getIncidentDetail(id).then(r => r.data),
    { refetchInterval: d => (!d || !isTerminal(d?.status)) ? 3000 : false }
  )

  const { data: logsData } = useQuery(
    ['agent-logs', id],
    () => getAgentLogs(id).then(r => r.data),
    { refetchInterval: (!detail || !isTerminal(detail?.status)) ? 3000 : false }
  )

  const isActive = detail && !isTerminal(detail.status)
  const { wsLogs, connected } = useIncidentWebSocket(id, isActive)
  const logs = wsLogs.length > 0 ? wsLogs : (logsData?.logs || detail?.agent_logs || [])

  useEffect(() => {
    logsBottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs.length])

  if (isLoading) return <div className="flex items-center justify-center h-64"><Spinner size={6} /></div>
  if (!detail) return (
    <div className="text-center py-20 bg-white rounded-3xl border border-slate-100 shadow-sm">
      <AlertTriangle size={40} className="mx-auto mb-4 text-slate-200" />
      <p className="text-sm font-black text-slate-400 capitalize mb-4 tracking-wide">Incident trace lost or expired</p>
      <Link to="/incidents" className="btn-primary px-8">Return to Center</Link>
    </div>
  )

  const pct = detail.progress_percent || 0
  const compliance = detail.compliance || {}
  const research   = detail.research   || {}
  const postmortem = detail.postmortem  || {}
  const actions    = detail.actions_taken || []
  const routingDecisions  = detail.routing_decisions || []

  return (
    <div className="max-w-5xl mx-auto space-y-6 slide-up pb-20">
      
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div className="flex items-center gap-4">
           <Link to="/incidents" className="w-10 h-10 rounded-xl bg-white border border-slate-100 shadow-sm hover:shadow-md hover:border-slate-300 transition-all flex items-center justify-center">
              <ArrowLeft size={16} className="text-slate-600" />
           </Link>
           <div>
              <p className="text-[11px] font-black text-indigo-500 uppercase tracking-widest">Trace ID: {detail.incident_id}</p>
              <h1 className="text-xl font-black text-slate-900 tracking-tight">{detail.title}</h1>
           </div>
        </div>
        <div className="flex items-center gap-3">
           <SeverityBadge severity={detail.severity} />
           <StatusBadge   status={detail.status} />
        </div>
      </div>

      {/* Progress */}
      <div className="card-2 overflow-hidden bg-white shadow-xl shadow-indigo-50/20 border-indigo-100">
         <div className="px-8 py-6">
            <div className="flex items-center justify-between mb-4">
               <div className="flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-indigo-500 animate-pulse" />
                  <p className="text-xs font-black text-slate-800 uppercase tracking-wide">Autonomous Engine Active</p>
               </div>
               <p className="text-xs font-black text-indigo-600 uppercase tabular-nums">{pct}% Optimized</p>
            </div>
            <ProgressBar percent={pct} status={detail.status} />
            <div className="mt-4 flex flex-wrap gap-4">
               {WORKFLOW_STEPS.map((s, idx) => (
                 <div key={s} className="flex items-center gap-2">
                   <div className={`w-2 h-2 rounded-full ${detail.completed_steps?.includes(s) || idx < (detail.completed_steps?.length || 0) ? 'bg-emerald-500' : 'bg-slate-200'}`} />
                   <p className="text-[10px] font-black text-slate-400 uppercase">{s.replace('_', ' ')}</p>
                 </div>
               ))}
            </div>
         </div>
      </div>

       {/* Dynamic routing */}
       {routingDecisions.length > 0 && (
        <div className="p-6 rounded-2xl bg-amber-50 border border-amber-200 shadow-sm slide-up">
          <div className="flex items-center gap-3 mb-3">
            <GitMerge size={18} className="text-amber-600" />
            <p className="text-[13px] font-black text-amber-900 uppercase tracking-tight">Decisional Re-Routing Log</p>
          </div>
          <div className="space-y-2">
            {routingDecisions.map((rd, i) => (
              <div key={i} className="flex items-start gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-amber-400 mt-1.5" />
                <p className="text-xs font-bold text-amber-800 leading-relaxed italic">{rd}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-12 space-y-6">
          
          <Section title="Sub-Agent Intelligence Log" icon={Activity}
            badge={<span className="text-[10px] font-black px-2 py-0.5 rounded-full bg-slate-100 text-slate-500">{logs.length} Entries</span>}>
            <div className="max-h-[800px] overflow-y-auto pr-2 custom-scrollbar">
              {logs.map((log, i) => <LogEntry key={i} log={log} />)}
              <div ref={logsBottomRef} />
            </div>
          </Section>

          {/* Compliance */}
          {Object.keys(compliance).length > 0 && (
            <Section title="Compliance Audit" icon={Shield}
              badge={<StatusBadge status={compliance.passed ? 'resolved' : 'failed'} />}>
              <div className="space-y-4">
                 <div className="flex items-center gap-4">
                    <RiskLevelBadge level={compliance.risk_level} />
                    <div className="flex-1 px-4 py-3 rounded-xl bg-slate-50 border border-slate-100 italic text-xs font-medium text-slate-600">
                       {compliance.reasoning}
                    </div>
                 </div>
                 {compliance.flags?.length > 0 && (
                   <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {compliance.flags.map((f, i) => (
                        <div key={i} className="flex items-center gap-2 p-3 rounded-lg bg-orange-50 border border-orange-100 text-xs font-bold text-orange-700">
                          <AlertTriangle size={14} /> {f}
                        </div>
                      ))}
                   </div>
                 )}
              </div>
            </Section>
          )}

          {/* Research */}
          {Object.keys(research).length > 0 && (
            <Section title="Research Findings" icon={Search}>
               <div className="space-y-5">
                  <div className="p-4 rounded-xl bg-indigo-50 border border-indigo-100">
                     <p className="text-[10px] font-black text-indigo-500 uppercase mb-1 tracking-widest font-mono">ROOT CAUSE DETERMINATION</p>
                     <p className="text-sm font-bold text-indigo-900 leading-relaxed italic">
                        {research.root_cause_hypothesis || "Research pending..."}
                     </p>
                  </div>
                  {research.suggested_solutions?.length > 0 && (
                    <div className="grid grid-cols-1 gap-3">
                       {research.suggested_solutions.map((sol, i) => (
                         <div key={i} className="flex gap-4 p-4 rounded-xl bg-white border border-slate-100 shadow-sm group hover:border-indigo-300 transition-all">
                            <span className="w-6 h-6 rounded bg-indigo-600 text-white flex items-center justify-center font-black text-xs transition-transform group-hover:scale-110">
                              {i+1}
                            </span>
                            <p className="text-xs font-bold text-slate-700 leading-relaxed">{sol}</p>
                         </div>
                       ))}
                    </div>
                  )}
               </div>
            </Section>
          )}

           {/* Postmortem */}
           {postmortem.postmortem_summary && (
              <Section title="Digital Postmortem" icon={FileText}>
                 <div className="space-y-4">
                    <p className="text-sm font-medium text-slate-600 leading-relaxed bg-slate-50 p-5 rounded-2xl border border-slate-100 italic">
                       {postmortem.postmortem_summary}
                    </p>
                    <div className="grid grid-cols-2 md:grid-cols-3 gap-6 pt-2">
                       <div className="px-5 py-4 bg-white border border-slate-100 rounded-xl shadow-sm text-center">
                          <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Response Time (MTTR)</p>
                          <p className="text-sm font-black text-slate-800">{postmortem.mean_time_to_resolve || '< 5m'}</p>
                       </div>
                       <div className="px-5 py-4 bg-white border border-slate-100 rounded-xl shadow-sm text-center">
                          <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Recurrence Risk</p>
                          <p className="text-sm font-black text-orange-600 uppercase">{postmortem.recurrence_risk || 'Low'}</p>
                       </div>
                    </div>
                 </div>
              </Section>
            )}
        </div>
      </div>
    </div>
  )
}
