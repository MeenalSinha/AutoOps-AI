/**
 * AutoOps AI - Incident Flow Summary
 * Clean visual checklist judges see after resolution.
 */
import React, { useState } from 'react'
import { CheckCircle2, XCircle, RotateCcw, Clock, ChevronDown, ChevronUp, Zap, Database, Shield, Code } from 'lucide-react'

function parseLine(line) {
  const t = line.trim()
  if (!t || t === '') return null
  if (t.startsWith('✔')) return { type: 'success', text: t.slice(1).trim() }
  if (t.startsWith('✘')) return { type: 'error',   text: t.slice(1).trim() }
  if (t.startsWith('↺')) return { type: 'reroute', text: t.slice(1).trim() }
  if (t.startsWith('⏸')) return { type: 'paused',  text: t.slice(1).trim() }
  if (t.startsWith('▶')) return { type: 'resumed', text: t.slice(1).trim() }
  if (t.startsWith('→')) return { type: 'routing', text: t.slice(1).trim() }
  if (t.startsWith('══')) return { type: 'divider', text: '' }
  if (t.includes('INCIDENT FLOW')) return { type: 'header', text: t }
  if (t.startsWith('OUTCOME:')) return { type: 'outcome', text: t.replace('OUTCOME:', '').trim() }
  if (t.startsWith('DYNAMIC ROUTING:')) return { type: 'routing_header', text: t }
  return { type: 'meta', text: t }
}

const STEP_ICONS = {
  'INTAKE':    { icon: Zap,         color: 'text-blue-500' },
  'CLASSIFIED':{ icon: null,        color: 'text-orange-500' },
  'RESEARCH':  { icon: Database,    color: 'text-purple-500' },
  'COMPLIANCE':{ icon: Shield,      color: 'text-yellow-600' },
  'GITHUB':    { icon: Code,        color: 'text-gray-600' },
  'JIRA':      { icon: Code,        color: 'text-blue-600' },
  'CODE FIX':  { icon: Code,        color: 'text-cyan-600' },
  'NOTIFIED':  { icon: Zap,         color: 'text-pink-500' },
  'APPROVED':  { icon: CheckCircle2,color: 'text-green-600' },
  'MEMORY':    { icon: Database,    color: 'text-green-600' },
}

function getStepMeta(text) {
  for (const [key, meta] of Object.entries(STEP_ICONS)) {
    if (text.toUpperCase().startsWith(key)) return meta
  }
  return { icon: null, color: 'text-gray-500' }
}

export default function FlowSummary({ summary }) {
  const [showRouting, setShowRouting] = useState(false)
  if (!summary) return null

  const lines = summary.split('\n').map(parseLine).filter(Boolean)
  const steps    = lines.filter(p => ['success','error','reroute','paused','resumed'].includes(p.type))
  const outcome  = lines.find(p => p.type === 'outcome')
  const metaLines = lines.filter(p => p.type === 'meta' && p.text &&
    !p.text.includes('INCIDENT FLOW') && !p.text.includes('══'))
  const routingLines = lines.filter(p => p.type === 'routing')
  const isResolved = outcome?.text === 'RESOLVED'
  const hasReroute = steps.some(s => s.type === 'reroute')

  // Parse quick-stat meta lines (OUTCOME, agents, risk, etc.)
  const quickStats = metaLines.filter(m =>
    m.text.includes('agent') || m.text.includes('Risk') ||
    m.text.includes('action') || m.text.includes('Memory') ||
    m.text.includes('routing') || m.text.includes('Code fix') ||
    m.text.startsWith('OUTCOME')
  )

  return (
    <div className={`card overflow-hidden border-2 ${isResolved ? 'border-green-200' : 'border-red-200'}`}>
      {/* Header */}
      <div className={`px-5 py-3.5 flex items-center gap-2 ${isResolved ? 'bg-green-50' : 'bg-red-50'}`}>
        {isResolved
          ? <CheckCircle2 size={16} className="text-green-600 flex-shrink-0" />
          : <XCircle size={16} className="text-red-500 flex-shrink-0" />
        }
        <p className={`text-sm font-bold ${isResolved ? 'text-green-800' : 'text-red-700'}`}>
          {isResolved ? 'Incident Resolved — Full Flow' : 'Incident Flow'}
        </p>
        {hasReroute && (
          <span className="ml-auto text-xs bg-yellow-100 text-yellow-700 border border-yellow-300 px-2 py-0.5 rounded-full font-medium">
            Dynamic Routing Active
          </span>
        )}
      </div>

      <div className="p-5 space-y-1.5">
        {/* Step list */}
        {steps.map((step, i) => {
          const meta = getStepMeta(step.text)
          const isReroute  = step.type === 'reroute'
          const isError    = step.type === 'error'
          const isSuccess  = step.type === 'success'

          // Split on first colon to separate label from detail
          const colonIdx = step.text.indexOf(':')
          const label  = colonIdx > -1 ? step.text.slice(0, colonIdx) : step.text
          const detail = colonIdx > -1 ? step.text.slice(colonIdx + 1).trim() : ''

          return (
            <div key={i} className={`flex items-start gap-3 px-3 py-2 rounded-lg ${
              isReroute ? 'bg-yellow-50 border border-yellow-200' :
              isError   ? 'bg-red-50' :
              isSuccess ? 'hover:bg-gray-50' : 'bg-gray-50'
            }`}>
              {/* Icon */}
              <div className="flex-shrink-0 mt-0.5">
                {isReroute ? <RotateCcw size={14} className="text-yellow-600" /> :
                 isError   ? <XCircle   size={14} className="text-red-500"    /> :
                             <CheckCircle2 size={14} className="text-green-500" />}
              </div>

              {/* Content */}
              <div className="flex-1 min-w-0">
                <span className={`text-xs font-bold ${meta.color} uppercase tracking-wide`}>{label}</span>
                {detail && <span className="text-xs text-gray-600 ml-2">{detail}</span>}
              </div>

              {isReroute && (
                <span className="text-xs bg-yellow-200 text-yellow-800 px-1.5 py-0.5 rounded flex-shrink-0 font-semibold">
                  Re-route
                </span>
              )}
            </div>
          )
        })}

        {/* Quick stats */}
        {quickStats.length > 0 && (
          <div className="mt-3 pt-3 border-t border-gray-100 grid grid-cols-1 sm:grid-cols-2 gap-1.5">
            {quickStats.map((m, i) => {
              const isRisk    = m.text.includes('Risk')
              const isMemory  = m.text.includes('Memory')
              const isCode    = m.text.includes('Code fix')
              const isRouting = m.text.includes('routing')
              return (
                <div key={i} className={`flex items-center gap-2 text-xs px-2.5 py-1.5 rounded-lg ${
                  isRisk    ? 'bg-green-50 text-green-800' :
                  isMemory  ? 'bg-purple-50 text-purple-800' :
                  isCode    ? 'bg-cyan-50 text-cyan-800' :
                  isRouting ? 'bg-yellow-50 text-yellow-800' :
                  'bg-gray-50 text-gray-700'
                }`}>
                  {isRisk    && <span className="font-bold text-green-600">Risk</span>}
                  {isMemory  && <Database size={11} className="text-purple-500 flex-shrink-0" />}
                  {isCode    && <Code     size={11} className="text-cyan-500 flex-shrink-0"   />}
                  <span>{m.text}</span>
                </div>
              )
            })}
          </div>
        )}

        {/* Dynamic routing decisions (collapsible) */}
        {routingLines.length > 0 && (
          <div className="mt-2 pt-2 border-t border-gray-100">
            <button
              onClick={() => setShowRouting(r => !r)}
              className="flex items-center gap-1.5 text-xs text-brand-600 hover:text-brand-700 font-medium"
            >
              {showRouting ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
              {showRouting ? 'Hide' : 'Show'} dynamic routing decisions ({routingLines.length})
            </button>
            {showRouting && (
              <div className="mt-2 space-y-1">
                {routingLines.map((r, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs text-brand-700 bg-brand-50 px-3 py-1.5 rounded">
                    <span className="text-brand-400 flex-shrink-0">→</span>
                    <span>{r.text}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
