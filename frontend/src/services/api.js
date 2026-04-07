/**
 * AutoOps AI - API Service Layer
 */
import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || ''

const api = axios.create({
  baseURL: API_BASE,
  timeout: 45000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.code === 'ECONNABORTED') console.error('[API] Timeout')
    else if (err.response) console.error(`[API] ${err.response.status}: ${err.response.data?.detail || err.message}`)
    else console.error('[API] Network error:', err.message)
    return Promise.reject(err)
  }
)

// Core endpoints
export const reportIssue       = (data) => api.post('/api/report-issue', data)
export const simulateIncident  = (data) => api.post('/api/simulate-incident', data)
export const getStatus         = (id)   => api.get('/api/get-status', { params: { id } })
export const getAgentLogs      = (id)   => api.get('/api/agent-logs', { params: { id } })
export const getIncidentsHistory = (params = {}) => api.get('/api/incidents-history', { params })
export const getIncidentDetail = (id)   => api.get(`/api/incidents/${id}/detail`)
export const getApprovalStatus = (id)   => api.get(`/api/incidents/${id}/approve`)
export const submitApproval    = (id, data) => api.post(`/api/incidents/${id}/approve`, data)
export const getAgentsStatus   = ()     => api.get('/api/agents/status')
export const getSystemHealth   = ()     => api.get('/api/system/health')
export const getMetrics        = ()     => api.get('/api/metrics')
