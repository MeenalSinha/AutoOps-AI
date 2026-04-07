/**
 * AgentsPage — System Architecture + Live Agent Monitor (Light Theme)
 */
import React, { useState } from 'react'
import { useQuery } from 'react-query'
import {
  Zap, AlertTriangle, Search, Shield, Code, Users, Database,
  Activity, CheckCircle2, RefreshCw, GitBranch, ArrowRight,
  Cpu, Settings, ChevronDown, ChevronUp
} from 'lucide-react'
import { getAgentsStatus } from '../services/api'
import { Spinner } from '../components/shared/Badges'
import AgentTopology from '../components/AgentTopology'

const AGENT_META = {
  support: {
    icon: Zap, color: '#0284c7', bg: '#f0f9ff', border: '#bae6fd',
    label: 'Support Agent',
    tagline: 'Structured Intake & Normalization',
    why: 'Raw incident text is often messy. This agent extracts critical signals like urgency, affected components, and user impact to normalize the workflow input.',
    capabilities: ['NLP Signal Extraction', 'Priority Detection', 'Component Mapping'],
    outputs: ['extracted_title', 'urgency_signals', 'impact_data'],
  },
  incident: {
    icon: AlertTriangle, color: '#d97706', bg: '#fffbeb', border: '#fde68a',
    label: 'Incident Agent',
    tagline: 'Classification & Severity Scoring',
    why: 'Determines the path of escalation. High severity triggers immediate research bursts and compliance priority.',
    capabilities: ['Taxonomy Scoring', 'Severity Mapping', 'Risk Assessment'],
    outputs: ['incident_type', 'severity', 'risk_score'],
  },
  research: {
    icon: Search, color: '#7c3aed', bg: '#f5f3ff', border: '#ddd6fe',
    label: 'Research Agent',
    tagline: 'Solution Synthesis & Vector Search',
    why: 'Uses TF-IDF semantic search on local KB and external web data to find battle-tested fixes for recurrent issues.',
    capabilities: ['Vector Search', 'Web Retrieval', 'Constraint Injection'],
    outputs: ['solutions', 'root_cause', 'time_estimate'],
  },
  compliance: {
    icon: Shield, color: '#b45309', bg: '#fff7ed', border: '#fed7aa',
    label: 'Compliance Agent',
    tagline: 'Policy & Safety Validation',
    why: 'The safety gate. It determines if a proposed solution violates legal (GDPR/PCI) or technical norms and can RE-ROUTE back to research.',
    capabilities: ['Privacy Auditing', 'PCI/GDPR Compliance', 'Action Blocking'],
    outputs: ['passed', 'flags', 'blocked_actions'],
    special: true,
  },
  dev_execution: {
    icon: Code, color: '#0f766e', bg: '#f0fdfa', border: '#ccfbf1',
    label: 'Dev Exec Agent',
    tagline: 'Ticket Creation & Code Suggestion',
    why: 'Automates the documentation trail in GitHub and Jira. Saves engineers up to 20 minutes of status reporting during crises.',
    capabilities: ['GitHub/Jira Integration', 'Code Fix Generation', 'Context Preservation'],
    outputs: ['github_issue', 'jira_ticket', 'patch_link'],
  },
  communication: {
    icon: Users, color: '#be185d', bg: '#fdf2f8', border: '#fbcfe8',
    label: 'Communication Agent',
    tagline: 'Stakeholder Notification Pipeline',
    why: 'Disseminates technical fixes to engineers and reassuring updates to stakeholders across Slack and Email.',
    capabilities: ['Multi-channel Alerts', 'Public Status Copying', 'Audit Trailing'],
    outputs: ['slack_data', 'email_log', 'status_text'],
  },
  memory: {
    icon: Database, color: '#15803d', bg: '#f0fdf4', border: '#bbf7d0',
    label: 'Memory Agent',
    tagline: 'Postmortem & Long-term Learning',
    why: 'The system learns. Every resolved incident is vectorized and stored for the Research Agent to use in future cycles.',
    capabilities: ['Postmortem Generation', 'Vector Indexing', 'Risk Retracing'],
    outputs: ['lessons_learned', 'indexed_id', 'mttr_metrics'],
  },
}

const ROUTING_DECISIONS = [
  { id: 'R1', title: 'Compliance Safety Burst', condition: 'Flags > 0', action: 'Re-dispatches Research with explicit policy constraints (e.g. No PII access)', color: '#d97706' },
  { id: 'R2', title: 'Critical Escalation', condition: 'Severity = Critical', action: 'Bypasses standard queue, triggers immediate webhook notifications', color: '#ef4444' },
  { id: 'R3', title: 'Past Match Reuse', condition: 'Memory Score > 0.8', action: 'Directly suggests battle-tested resolution from previous incidents', color: '#6366f1' },
]

function AgentCard({ agentKey, agentData }) {
  const [expanded, setExpanded] = useState(false)
  const meta = AGENT_META[agentKey] || AGENT_META.support
  const Icon = meta.icon
  const status = agentData?.status || 'idle'
  const isRunning = status === 'running'

  return (
    <div
      className={`card transition-all overflow-hidden ${expanded ? 'shadow-xl scale-[1.01] z-10' : 'hover:shadow-md'}`}
      style={{
        borderLeft: `4px solid ${meta.color}`,
      }}
    >
      <div className="p-5 cursor-pointer flex items-center gap-4" onClick={() => setExpanded(!expanded)}>
        <div className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 transition-transform group-hover:scale-110"
          style={{ background: meta.bg, border: `1px solid ${meta.border}` }}>
          <Icon size={18} style={{ color: meta.color }} />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-black text-slate-800 uppercase tracking-tight">{meta.label}</h3>
            {isRunning && (
               <span className="flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-black bg-amber-100 text-amber-700 animate-pulse border border-amber-200">
                 ACTIVE
               </span>
            )}
          </div>
          <p className="text-[11px] font-bold text-slate-400 mt-0.5 uppercase tracking-wide">{meta.tagline}</p>
        </div>
        <div>
          {expanded ? <ChevronUp size={16} className="text-slate-300" /> : <ChevronDown size={16} className="text-slate-300" />}
        </div>
      </div>
      {expanded && (
        <div className="px-5 pb-5 pt-2 border-t border-slate-50 bg-slate-50/10 slide-up">
           <div className="mb-4">
              <p className="text-[10px] font-black text-slate-400 uppercase mb-2 tracking-widest">Architectural Purpose</p>
              <p className="text-xs font-medium text-slate-600 leading-relaxed">{meta.why}</p>
           </div>
           <div className="grid grid-cols-2 gap-4">
              <div>
                <p className="text-[10px] font-black text-slate-400 uppercase mb-2 tracking-widest">Operations</p>
                <div className="space-y-1">
                  {meta.capabilities.map(c => (
                    <div key={c} className="flex items-center gap-2 text-xs font-bold text-slate-500">
                      <div className="w-1 h-1 rounded-full bg-slate-300" /> {c}
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <p className="text-[10px] font-black text-slate-400 uppercase mb-2 tracking-widest">Data Outputs</p>
                <div className="space-y-1">
                  {meta.outputs.map(o => (
                    <div key={o} className="text-[10px] font-mono font-black border border-slate-100 bg-white px-2 py-0.5 rounded text-indigo-500">
                      {o}
                    </div>
                  ))}
                </div>
              </div>
           </div>
        </div>
      )}
    </div>
  )
}

export default function AgentsPage() {
  const { data, isLoading } = useQuery('agents-status', () => getAgentsStatus().then(r => r.data), { refetchInterval: 5000 })
  const agents = data?.agents || []
  const activeAgents = agents.filter(a => a.status === 'running').map(a => a.role)
  const completedAgents = agents.filter(a => a.status === 'completed').map(a => a.role)
  const agentMap = Object.fromEntries(agents.map(a => [a.role, a]))

  return (
    <div className="max-w-6xl mx-auto space-y-10 slide-up">
      <div className="flex items-end justify-between">
        <div>
           <h1 className="text-2xl font-black text-slate-900 tracking-tight">Agent Infrastructure</h1>
           <p className="text-sm font-bold text-slate-400 mt-1 uppercase">Topology & Runtime State</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10">
        <div className="lg:col-span-12">
            <div className="card-2 overflow-hidden border-indigo-100 shadow-xl shadow-indigo-50/50">
               <div className="px-8 py-6 bg-white border-b border-indigo-50 flex items-center justify-between">
                  <div>
                    <h2 className="text-base font-black text-slate-900 uppercase">Communication Topology</h2>
                    <p className="text-xs font-bold text-slate-400 uppercase mt-0.5">7 specialized agents • 1 orchestrator • async pipeline</p>
                  </div>
                  <div className="flex items-center gap-2">
                     <span className="flex items-center gap-2 px-3 py-1.5 rounded-full text-[11px] font-black bg-indigo-50 text-indigo-700 border border-indigo-100 uppercase tracking-wider">
                       Active: {activeAgents.length}
                     </span>
                  </div>
               </div>
               <div className="p-8 bg-white overflow-x-auto">
                 <AgentTopology activeAgents={activeAgents} completedSteps={completedAgents} />
               </div>
            </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-10">
          <div className="space-y-4">
              <div className="flex items-center gap-3 mb-6">
                <div className="p-2 bg-indigo-600 rounded-lg shadow-lg">
                   <GitBranch size={18} className="text-white" />
                </div>
                <div>
                   <h2 className="text-sm font-black text-slate-900 uppercase">Routing Logic Engine</h2>
                   <p className="text-xs font-bold text-slate-400 mt-0.5 uppercase tracking-wide">Context-aware state transitions</p>
                </div>
              </div>
              {ROUTING_DECISIONS.map(dec => (
                <div key={dec.id} className="p-5 group rounded-2xl border border-slate-100 bg-white shadow-sm hover:shadow-md transition-all">
                   <div className="flex items-center gap-4">
                      <div className="w-8 h-8 rounded-lg flex items-center justify-center font-black text-xs" style={{ background: `${dec.color}10`, color: dec.color }}>
                        {dec.id}
                      </div>
                      <div>
                        <p className="text-xs font-black text-slate-800 uppercase">{dec.title}</p>
                        <p className="text-[11px] font-bold text-slate-400 mt-0.5 uppercase tracking-wide italic">If: {dec.condition}</p>
                      </div>
                   </div>
                   <p className="text-[11px] font-bold text-slate-500 mt-3 pl-12 group-hover:text-amber-700 transition-colors">
                     Action: {dec.action}
                   </p>
                </div>
              ))}
          </div>

          <div className="space-y-3">
              <div className="flex items-center gap-3 mb-6">
                 <div className="p-2 bg-slate-800 rounded-lg shadow-lg">
                    <Cpu size={18} className="text-white" />
                 </div>
                 <div>
                    <h2 className="text-sm font-black text-slate-900 uppercase">Sub-Agent Detail</h2>
                    <p className="text-xs font-bold text-slate-400 mt-0.5 uppercase tracking-wide">Domain-specific capabilities</p>
                 </div>
              </div>
              {Object.keys(AGENT_META).map(key => (
                <AgentCard key={key} agentKey={key} agentData={agentMap[key]} />
              ))}
          </div>
      </div>
    </div>
  )
}
