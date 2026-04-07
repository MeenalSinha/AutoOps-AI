/**
 * AgentTopology — Visual SVG flow graph for Light Theme.
 */
import React, { useEffect, useState } from 'react'
import { Activity, AlertTriangle, Shield, Search, Code, Users, Database, Zap } from 'lucide-react'

const ICONS = {
  orchestrator:  Activity,
  support:       Zap,
  incident:      AlertTriangle,
  research:      Search,
  compliance:    Shield,
  dev_execution: Code,
  communication: Users,
  memory:        Database,
}

const NODE_COLORS = {
  orchestrator:  { bg: '#f1f5f9', border: '#4f46e5', text: '#1e293b', glow: 'rgba(79,70,229,0.1)' },
  support:       { bg: '#f0f9ff', border: '#0ea5e9', text: '#0c4a6e', glow: 'rgba(14,165,233,0.1)' },
  incident:      { bg: '#fff7ed', border: '#f97316', text: '#7c2d12', glow: 'rgba(249,115,22,0.1)' },
  research:      { bg: '#f5f3ff', border: '#8b5cf6', text: '#4c1d95', glow: 'rgba(139,92,246,0.1)' },
  compliance:    { bg: '#fffbeb', border: '#f59e0b', text: '#78350f', glow: 'rgba(245,158,11,0.1)' },
  dev_execution: { bg: '#f0fdfa', border: '#14b8a6', text: '#134e4a', glow: 'rgba(20,184,166,0.1)' },
  communication: { bg: '#fdf2f8', border: '#ec4899', text: '#831843', glow: 'rgba(236,72,153,0.1)' },
  memory:        { bg: '#f0fdf4', border: '#22c55e', text: '#064e3b', glow: 'rgba(34,197,94,0.1)' },
}

const NODES = [
  { id: 'support',       label: 'Support',       x: 90,  y: 60,  desc: 'Structures raw input' },
  { id: 'incident',      label: 'Incident',      x: 90,  y: 160, desc: 'Classifies + severity' },
  { id: 'research',      label: 'Research',      x: 90,  y: 260, desc: 'KB + external search' },
  { id: 'orchestrator',  label: 'Orchestrator',  x: 290, y: 160, desc: 'Central brain', isHub: true },
  { id: 'compliance',    label: 'Compliance',    x: 490, y: 60,  desc: 'Policy validation' },
  { id: 'dev_execution', label: 'Dev Exec',      x: 490, y: 160, desc: 'GitHub + Jira' },
  { id: 'communication', label: 'Comms',         x: 490, y: 260, desc: 'Slack + Email' },
  { id: 'memory',        label: 'Memory',        x: 290, y: 280, desc: 'Postmortem + store' },
]

const EDGES = [
  { from: 'support',       to: 'orchestrator' },
  { from: 'incident',      to: 'orchestrator' },
  { from: 'research',      to: 'orchestrator' },
  { from: 'orchestrator',  to: 'support',      dashed: true },
  { from: 'orchestrator',  to: 'incident',     dashed: true },
  { from: 'orchestrator',  to: 'research',     dashed: true },
  { from: 'orchestrator',  to: 'compliance' },
  { from: 'orchestrator',  to: 'dev_execution' },
  { from: 'orchestrator',  to: 'communication' },
  { from: 'orchestrator',  to: 'memory' },
  { from: 'compliance',    to: 'research',     dynamic: true, label: 'RE-ROUTE' },
]

function nodeCenter(n) { return { x: n.x + 36, y: n.y + 20 } }
function findNode(id)   { return NODES.find(n => n.id === id) }

export default function AgentTopology({ activeAgents = [], completedSteps = [] }) {
  const [hovered, setHovered] = useState(null)
  const [tick, setTick]       = useState(0)

  useEffect(() => {
    const t = setInterval(() => setTick(x => x + 1), 1800)
    return () => clearInterval(t)
  }, [])

  function nodeStatus(id) {
    if (activeAgents.includes(id))     return 'active'
    if (completedSteps.includes(id))   return 'done'
    return 'idle'
  }

  return (
    <div className="relative p-4 bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden select-none">
      <svg viewBox="0 0 600 340" width="100%" className="block overflow-visible">
        <defs>
          <marker id="arrow-normal" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
            <path d="M0,0 L0,6 L6,3 z" fill="#cbd5e1" />
          </marker>
          <marker id="arrow-dynamic" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
            <path d="M0,0 L0,6 L6,3 z" fill="#f59e0b" />
          </marker>
        </defs>

        {/* ── Edges ── */}
        {EDGES.map((e, i) => {
          const src = findNode(e.from), dst = findNode(e.to)
          if (!src || !dst) return null
          const sc = nodeCenter(src), dc = nodeCenter(dst)
          const mx = (sc.x + dc.x) / 2, my = (sc.y + dc.y) / 2
          const isDynamic = e.dynamic
          
          return (
            <g key={i}>
              <line
                x1={sc.x} y1={sc.y} x2={dc.x} y2={dc.y}
                stroke={isDynamic ? '#f59e0b' : '#cbd5e1'}
                strokeWidth={isDynamic ? 2 : 1.5}
                strokeDasharray={e.dashed ? '4 4' : 'none'}
                markerEnd={!e.dashed ? (isDynamic ? 'url(#arrow-dynamic)' : 'url(#arrow-normal)') : undefined}
                className="transition-all duration-500"
              />
              {isDynamic && (
                <text x={mx} y={my - 8} fill="#d97706" fontSize="9" fontWeight="800" textAnchor="middle" fontFamily="Inter, sans-serif">
                  {e.label}
                </text>
              )}
            </g>
          )
        })}

        {/* ── Nodes ── */}
        {NODES.map(node => {
          const clr = NODE_COLORS[node.id] || NODE_COLORS.orchestrator
          const status = nodeStatus(node.id)
          const isActive  = status === 'active'
          const isDone    = status === 'done'
          const isHovered = hovered === node.id
          const Icon = ICONS[node.id] || Activity
          const w = node.isHub ? 80 : 72, h = 40
          const rx = 10

          return (
            <g
              key={node.id}
              transform={`translate(${node.x}, ${node.y})`}
              className="cursor-pointer transition-all duration-300"
              onMouseEnter={() => setHovered(node.id)}
              onMouseLeave={() => setHovered(null)}
            >
              {/* Shadow/Glow */}
              <rect
                width={w} height={h} rx={rx}
                fill={clr.bg}
                stroke={isActive ? clr.border : isDone ? (status === 'done' ? '#16a34a' : clr.border) : '#e2e8f0'}
                strokeWidth={isActive ? 2.5 : 1.5}
                className="transition-all"
                style={{
                   filter: isActive ? `drop-shadow(0 0 4px ${clr.glow})` : 'none'
                }}
              />

              {/* Status pulses */}
              {isActive && (
                <circle cx={w - 8} cy={8} r={3} fill="#d97706" className="animate-pulse" />
              )}
              {isDone && (
                <circle cx={w - 8} cy={8} r={3} fill="#166534" />
              )}

              {/* Label */}
              <text
                x={w / 2} y={h / 2 + 4}
                textAnchor="middle"
                fill={clr.text}
                fontSize={10}
                fontWeight="bold"
                className="select-none"
              >
                {node.label}
              </text>

              {/* Tooltip */}
              {isHovered && (
                <g transform={`translate(${w / 2}, ${h + 10})`}>
                  <rect x="-60" y="0" width="120" height="20" rx="4" fill="#1e293b" />
                  <text x="0" y="13" textAnchor="middle" fill="white" fontSize="9" fontWeight="bold">
                    {node.desc}
                  </text>
                </g>
              )}
            </g>
          )
        })}
      </svg>
    </div>
  )
}
