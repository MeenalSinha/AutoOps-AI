/**
 * ReportPage — Incident Submission (Light Theme)
 */
import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import {
  Zap, FilePlus2, Info, ChevronRight,
  CheckCircle2, Shield, Brain, Activity, ArrowLeft
} from 'lucide-react'
import { reportIssue, simulateIncident } from '../services/api'

const DEMO_SCENARIOS = [
  {
    key: 'payment_failure',
    label: '💳 Payment Failure',
    desc: 'Triggers PCI-DSS check + Critical priority',
    auto_approve: false,
  },
  {
    key: 'security_breach',
    label: '🔐 Security Breach',
    desc: 'Triggers GDPR flags + CISO mandate',
    auto_approve: false,
  },
  {
    key: 'critical_outage',
    label: '🔴 Critical Outage',
    desc: 'Triggers Escalated Research Path',
    auto_approve: true,
  },
  {
    key: 'performance_degradation',
    label: '📉 Perf Degradation',
    desc: 'Triggers Database Performance Audit',
    auto_approve: true,
  },
]

const SOURCES = ['api', 'monitoring', 'slack', 'email', 'pagerduty', 'manual']

export default function ReportPage() {
  const navigate = useNavigate()
  const [submitting, setSubmitting] = useState(false)
  const [simLoading, setSimLoading] = useState(null)
  const [form, setForm] = useState({
    title: '',
    description: '',
    source: 'api',
    reporter: '',
    require_approval: false,
  })

  function set(field) {
    return e => setForm(f => ({ ...f, [field]: e.target.value }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    if (!form.title.trim() || !form.description.trim()) {
      toast.error('Required fields: Title/Description')
      return
    }
    setSubmitting(true)
    try {
      const res = await reportIssue({
        ...form,
        reporter: form.reporter || 'Operator Console',
      })
      toast.success(`Success - ID: ${res.data.incident_id}`)
      navigate(`/incidents/${res.data.incident_id}`)
    } catch {
      toast.error('System delivery failed')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleSimulate(scenario) {
    setSimLoading(scenario.key)
    try {
      const res = await simulateIncident({
        scenario: scenario.key,
        auto_approve: scenario.auto_approve,
      })
      toast.success('Simulation Initiated')
      navigate(`/incidents/${res.data.incident_id}`)
    } catch {
      toast.error('Simulation Failed')
    } finally {
      setSimLoading(null)
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-10 slide-up pb-20">
      
      <div className="flex items-center gap-4">
          <button onClick={() => navigate(-1)} className="w-10 h-10 rounded-xl bg-white border border-slate-100 shadow-sm hover:shadow-md hover:border-slate-300 transition-all flex items-center justify-center">
             <ArrowLeft size={16} className="text-slate-600" />
          </button>
          <div>
             <h1 className="text-2xl font-black text-slate-900 tracking-tight">Report Incident</h1>
             <p className="text-sm font-bold text-slate-400 mt-1 uppercase tracking-wider">Multi-Agent Protocol Initiation</p>
          </div>
      </div>

      <div className="p-8 rounded-3xl bg-indigo-600 shadow-2xl relative overflow-hidden">
          <div className="relative z-10 flex flex-col md:flex-row items-center justify-between gap-6">
             <div>
                <p className="text-[13px] font-black text-indigo-200 uppercase tracking-widest mb-1">Pre-built Scenarios</p>
                <h3 className="text-lg font-black text-white leading-tight uppercase">Launch Simulation</h3>
                <p className="text-xs font-medium text-indigo-300 mt-1">Directly trigger the 7-agent pipeline for testing.</p>
             </div>
             <div className="grid grid-cols-2 gap-3 w-full md:w-auto">
               {DEMO_SCENARIOS.map(s => (
                <button
                  key={s.key}
                  disabled={simLoading !== null}
                  onClick={() => handleSimulate(s)}
                  className="bg-white/10 hover:bg-white/20 border border-white/20 p-4 rounded-xl text-left transition-all active:scale-95 group relative overflow-hidden"
                >
                  <p className="text-xs font-black text-white uppercase">{s.label}</p>
                  <p className="text-[10px] text-white/60 font-medium mt-1 uppercase tracking-tighter truncate max-w-[100px]">{s.desc}</p>
                  {simLoading === s.key && (
                    <div className="absolute inset-0 bg-indigo-700 flex items-center justify-center">
                       <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    </div>
                  )}
                </button>
               ))}
             </div>
          </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-1 gap-10">
          <div className="card-2 bg-white/60 backdrop-blur-md p-10 border-slate-100 shadow-xl shadow-slate-200/50">
             <form onSubmit={handleSubmit} className="space-y-8">
                <div className="space-y-2">
                   <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest px-1">Incident Profile Title</label>
                   <input
                      className="w-full h-14 px-5 rounded-xl border border-slate-100 bg-slate-50/50 text-slate-800 font-bold placeholder-slate-300 focus:outline-none focus:border-indigo-400 focus:bg-white transition-all shadow-inner"
                      placeholder="e.g. Critical API Latency in Payment Region"
                      value={form.title}
                      onChange={set('title')}
                   />
                </div>

                <div className="space-y-2">
                   <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest px-1">Technical Context & Logs</label>
                   <textarea
                      className="w-full p-5 rounded-xl border border-slate-100 bg-slate-50/50 text-slate-800 font-medium placeholder-slate-300 focus:outline-none focus:border-indigo-400 focus:bg-white transition-all shadow-inner"
                      rows={6}
                      placeholder="Enter raw alert data, stack traces, or manual description..."
                      value={form.description}
                      onChange={set('description')}
                   />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                   <div className="space-y-2">
                      <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest px-1">Source Interface</label>
                      <select className="w-full h-12 px-4 rounded-xl border border-slate-100 bg-slate-50/50 text-slate-700 font-bold uppercase tracking-wider focus:outline-none focus:border-indigo-400"
                        value={form.source} onChange={set('source')}>
                         {SOURCES.map(s => <option key={s} value={s}>{s}</option>)}
                      </select>
                   </div>
                   <div className="space-y-2">
                      <label className="text-[10px] font-black text-slate-400 uppercase tracking-widest px-1">Operator/Service Identity</label>
                      <input
                          className="w-full h-12 px-5 rounded-xl border border-slate-100 bg-slate-50/50 text-slate-800 font-bold placeholder-slate-300 focus:outline-none focus:border-indigo-400"
                          placeholder="ID (Default: Operator Console)"
                          value={form.reporter}
                          onChange={set('reporter')}
                      />
                   </div>
                </div>

                <div className="p-6 rounded-2xl bg-indigo-50 border border-indigo-100 flex items-center justify-between group">
                   <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-xl bg-white flex items-center justify-center text-indigo-600 shadow-sm border border-indigo-100">
                         <Shield size={20} />
                      </div>
                      <div>
                         <p className="text-xs font-black text-slate-800 uppercase tracking-tight">Human-in-the-Loop Protocol</p>
                         <p className="text-[10px] font-bold text-slate-500 uppercase tracking-wide">Pause before executing dev-actions</p>
                      </div>
                   </div>
                   <button
                     type="button"
                     onClick={() => setForm(f => ({ ...f, require_approval: !f.require_approval }))}
                     className={`w-12 h-6 rounded-full transition-all relative ${form.require_approval ? 'bg-indigo-600' : 'bg-slate-300'}`}
                   >
                     <div className={`w-4 h-4 rounded-full bg-white absolute top-1 transition-all ${form.require_approval ? 'left-7' : 'left-1'}`} />
                   </button>
                </div>

                <button
                  type="submit"
                  disabled={submitting || !form.title.trim() || !form.description.trim()}
                  className="w-full h-16 bg-slate-900 hover:bg-black text-white rounded-2xl font-black uppercase tracking-widest shadow-xl shadow-slate-200 transition-all active:scale-[0.98] disabled:opacity-30 disabled:pointer-events-none"
                >
                   {submitting ? 'Transmitting...' : 'Initiate Agent Pipeline'}
                </button>
             </form>
          </div>
      </div>
    </div>
  )
}
