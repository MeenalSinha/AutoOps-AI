/**
 * Shared Badges — clean light ops theme
 */
import React from 'react'
import { AlertTriangle, CheckCircle2, Clock, Loader2, XCircle } from 'lucide-react'

// ── Severity ────────────────────────────────────────────────────
export function SeverityBadge({ severity }) {
  const map = {
    critical: 'bg-red-50 text-red-600 border-red-200',
    high:     'bg-orange-50 text-orange-600 border-orange-200',
    medium:   'bg-amber-50 text-amber-600 border-amber-200',
    low:      'bg-emerald-50 text-emerald-600 border-emerald-200',
  }
  const cls = map[severity?.toLowerCase()] || 'bg-slate-50 text-slate-600 border-slate-200'
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[10px] font-bold uppercase tracking-wider border ${cls}`}>
      {severity?.toUpperCase() || '—'}
    </span>
  )
}

// ── Status ──────────────────────────────────────────────────────
export function StatusBadge({ status }) {
  const s = status?.toLowerCase() || ''
  const map = {
    resolved:           'bg-emerald-50 text-emerald-700 border-emerald-200',
    received:           'bg-indigo-50 text-indigo-700 border-indigo-200',
    classifying:        'bg-violet-50 text-violet-700 border-violet-200',
    researching:        'bg-sky-50 text-sky-700 border-sky-200',
    executing:          'bg-teal-50 text-teal-700 border-teal-200',
    communicating:      'bg-pink-50 text-pink-700 border-pink-200',
    failed:             'bg-rose-50 text-rose-700 border-rose-200',
    rejected:           'bg-orange-50 text-orange-700 border-orange-200',
    awaiting_approval:  'bg-amber-50 text-amber-700 border-amber-200',
    memory:             'bg-indigo-50 text-indigo-700 border-indigo-200',
  }
  const cls = map[s] || 'bg-slate-50 text-slate-700 border-slate-200'
  const label = s === 'awaiting_approval' ? 'Awaiting Approval'
              : s === 'compliance_check'  ? 'Compliance'
              : s.replace(/_/g, ' ')
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-bold capitalize border ${cls}`}>
      {label || '—'}
    </span>
  )
}

// ── Incident Type ───────────────────────────────────────────────
export function TypeBadge({ type }) {
  if (!type || type === 'unknown') return null
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-bold capitalize bg-slate-100 text-slate-600 border border-slate-200">
      {type.replace(/_/g, ' ')}
    </span>
  )
}

// ── Risk Score ──────────────────────────────────────────────────
export function RiskScoreBadge({ score }) {
  if (score === undefined || score === null) return null
  const n = parseFloat(score)
  const color = n >= 7 ? 'text-red-700 bg-red-50 border-red-200' : n >= 4 ? 'text-amber-700 bg-amber-50 border-amber-200' : 'text-emerald-700 bg-emerald-50 border-emerald-200'
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-mono font-bold border ${color}`}>
      {n.toFixed(1)}/10
    </span>
  )
}

// ── Risk Level ──────────────────────────────────────────────────
export function RiskLevelBadge({ level }) {
  const l = level?.toUpperCase()
  const map = {
    CRITICAL: 'bg-red-50 text-red-700 border-red-200',
    HIGH:     'bg-orange-50 text-orange-700 border-orange-200',
    MEDIUM:   'bg-amber-50 text-amber-700 border-amber-200',
    LOW:      'bg-emerald-50 text-emerald-700 border-emerald-200',
  }
  const cls = map[l] || 'bg-slate-50 text-slate-700 border-slate-200'
  return <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-bold border ${cls}`}>{l}</span>
}

// ── Progress Bar ────────────────────────────────────────────────
export function ProgressBar({ percent, status }) {
  const isComplete = percent >= 100
  const isDanger   = status === 'failed' || status === 'rejected'
  return (
    <div className="progress-track bg-slate-100 shadow-inner">
      <div
        className={`progress-fill ${isComplete && !isDanger ? 'bg-emerald-500' : isDanger ? 'bg-red-500' : 'bg-indigo-600'}`}
        style={{ width: `${Math.min(100, Math.max(0, percent))}%` }}
      />
    </div>
  )
}

// ── Spinner ─────────────────────────────────────────────────────
export function Spinner({ size = 4 }) {
  return (
    <Loader2
      size={size * 4}
      className="animate-spin text-indigo-600"
    />
  )
}
