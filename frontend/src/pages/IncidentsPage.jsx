/**
 * IncidentsPage — Global History (Light Theme)
 */
import React, { useState } from 'react'
import { useQuery } from 'react-query'
import { Link } from 'react-router-dom'
import { Search, Filter, ChevronRight, AlertOctagon, RefreshCw } from 'lucide-react'
import { getIncidentsHistory } from '../services/api'
import { SeverityBadge, StatusBadge, TypeBadge, Spinner } from '../components/shared/Badges'
import { formatDistanceToNow } from 'date-fns'

const SEVERITIES = ['', 'critical', 'high', 'medium', 'low']
const STATUSES   = ['', 'resolved', 'failed', 'rejected', 'classifying', 'researching', 'executing']
const TYPES      = ['', 'outage', 'performance', 'security', 'payment', 'database', 'deployment']

export default function IncidentsPage() {
  const [filters, setFilters] = useState({ severity: '', status: '', incident_type: '' })
  const [page, setPage]       = useState(0)
  const LIMIT = 15

  const { data, isLoading, isFetching, refetch } = useQuery(
    ['incidents-list', filters, page],
    () => getIncidentsHistory({ ...filters, limit: LIMIT, offset: page * LIMIT }).then(r => r.data),
    { refetchInterval: 10000, keepPreviousData: true }
  )

  const items = data?.items || []
  const total = data?.total || 0
  const hasMore = data?.has_more

  function setFilter(k) {
    return e => { setFilters(f => ({ ...f, [k]: e.target.value })); setPage(0) }
  }

  return (
    <div className="max-w-7xl mx-auto space-y-10 slide-up pb-20">
      
      <div className="flex items-end justify-between">
        <div>
           <h1 className="text-2xl font-black text-slate-900 tracking-tight">Incident Record</h1>
           <p className="text-sm font-bold text-slate-400 mt-1 uppercase tracking-wider">Archived & Real-time Workflows</p>
        </div>
        <button onClick={() => refetch()} disabled={isFetching} className="btn-secondary h-10 px-5 font-black uppercase tracking-widest text-xs">
          <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} /> Sync Store
        </button>
      </div>

      <div className="card-2 p-8 bg-white/60 backdrop-blur-md shadow-xl shadow-slate-200/50 border-slate-100">
         <div className="flex flex-wrap items-center gap-6">
            <div className="flex items-center gap-3">
               <div className="p-2 bg-slate-900 rounded-lg text-white">
                  <Filter size={16} />
               </div>
               <p className="text-[10px] font-black text-slate-900 uppercase tracking-widest">Filters</p>
            </div>

            <div className="flex flex-1 flex-wrap gap-4 min-w-[300px]">
               <select
                 className="flex-1 min-w-[140px] h-11 px-4 rounded-xl border border-slate-100 bg-white text-xs font-black text-slate-600 uppercase tracking-wider focus:outline-none focus:border-indigo-400 transition-all shadow-sm"
                 value={filters.severity}
                 onChange={setFilter('severity')}
               >
                 <option value="">Any Severity</option>
                 {SEVERITIES.filter(Boolean).map(s => (
                   <option key={s} value={s}>{s}</option>
                 ))}
               </select>

               <select
                 className="flex-1 min-w-[140px] h-11 px-4 rounded-xl border border-slate-100 bg-white text-xs font-black text-slate-600 uppercase tracking-wider focus:outline-none focus:border-indigo-400 transition-all shadow-sm"
                 value={filters.status}
                 onChange={setFilter('status')}
               >
                 <option value="">Any Status</option>
                 {STATUSES.filter(Boolean).map(s => (
                   <option key={s} value={s}>{s}</option>
                 ))}
               </select>

               <select
                 className="flex-1 min-w-[140px] h-11 px-4 rounded-xl border border-slate-100 bg-white text-xs font-black text-slate-600 uppercase tracking-wider focus:outline-none focus:border-indigo-400 transition-all shadow-sm"
                 value={filters.incident_type}
                 onChange={setFilter('incident_type')}
               >
                 <option value="">Any Category</option>
                 {TYPES.filter(Boolean).map(t => (
                   <option key={t} value={t}>{t}</option>
                 ))}
               </select>
            </div>

            {(filters.severity || filters.status || filters.incident_type) && (
              <button
                className="text-xs font-black text-rose-500 uppercase tracking-widest hover:underline"
                onClick={() => { setFilters({ severity: '', status: '', incident_type: '' }); setPage(0) }}
              >
                Reset Store View
              </button>
            )}
         </div>
      </div>

      <div className="card overflow-hidden shadow-2xl shadow-slate-200/50 border-slate-100">
        {isLoading
          ? <div className="flex justify-center py-24"><Spinner size={8} /></div>
          : items.length === 0
            ? (
              <div className="py-24 text-center">
                <AlertOctagon size={40} className="mx-auto mb-4 text-slate-100" />
                <p className="text-sm font-black text-slate-300 uppercase tracking-widest">No matching traces found</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left bg-white">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-100">
                      {['ID Trace', 'Core Information', 'Domain', 'Classification', 'Engine Status', 'Created At', ''].map(h => (
                        <th key={h} className="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50">
                    {items.map((inc, idx) => (
                      <tr
                        key={inc.incident_id}
                        className="group hover:bg-indigo-50/30 transition-all duration-300"
                      >
                        <td className="px-6 py-5">
                          <p className="text-[11px] font-mono font-black text-slate-400 group-hover:text-indigo-600 transition-colors uppercase tracking-tight">
                            {inc.incident_id}
                          </p>
                        </td>
                        <td className="px-6 py-5 min-w-[280px]">
                          <p className="text-[15px] font-black text-slate-800 transition-colors group-hover:text-indigo-900 truncate max-w-[320px]">
                            {inc.title}
                          </p>
                          <p className="text-[10px] font-bold text-slate-400 mt-1 uppercase tracking-wide">
                            Source: {inc.source} • Reporter: {inc.reporter || 'Operator'}
                          </p>
                        </td>
                        <td className="px-6 py-5">
                          <TypeBadge type={inc.incident_type} />
                        </td>
                        <td className="px-6 py-5">
                          <SeverityBadge severity={inc.severity} />
                        </td>
                        <td className="px-6 py-5">
                          <StatusBadge status={inc.status} />
                        </td>
                        <td className="px-6 py-5">
                           <p className="text-[11px] font-bold text-slate-500 uppercase tracking-tighter tabular-nums">
                            {inc.created_at ? formatDistanceToNow(new Date(inc.created_at), { addSuffix: true }) : 'N/A'}
                           </p>
                        </td>
                        <td className="px-6 py-5 text-right">
                          <Link
                            to={`/incidents/${inc.incident_id}`}
                            className="inline-flex items-center gap-2 text-[10px] font-black uppercase text-indigo-500 hover:text-indigo-700 bg-indigo-50 px-4 py-2 rounded-xl border border-indigo-100 transition-all hover:shadow-md active:scale-95"
                          >
                            Enter Trace <ChevronRight size={14} />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
        }

        {total > LIMIT && (
          <div className="px-8 py-6 bg-slate-50 border-t border-slate-100 flex items-center justify-between">
            <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest">
              Visible Trace Range: {page * LIMIT + 1}—{Math.min((page + 1) * LIMIT, total)} [Total: {total}]
            </p>
            <div className="flex gap-4">
              <button
                className="btn-secondary h-9 px-6 text-[10px] font-black uppercase tracking-widest disabled:opacity-30 transition-all hover:bg-white"
                disabled={page === 0}
                onClick={() => setPage(p => p - 1)}
              >Previous</button>
              <button
                className="btn-secondary h-9 px-6 text-[10px] font-black uppercase tracking-widest disabled:opacity-30 transition-all hover:bg-white"
                disabled={!hasMore}
                onClick={() => setPage(p => p + 1)}
              >Next Batch</button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
