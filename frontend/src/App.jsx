import React from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/shared/Layout'
import DashboardPage from './pages/DashboardPage'
import ReportPage from './pages/ReportPage'
import IncidentsPage from './pages/IncidentsPage'
import IncidentDetailPage from './pages/IncidentDetailPage'
import AgentsPage from './pages/AgentsPage'

function NotFoundPage() {
  return (
    <div className="flex flex-col items-center justify-center py-32 text-center">
      <p className="text-6xl font-black text-slate-100 mb-2">404</p>
      <p className="text-lg font-black text-slate-400 uppercase tracking-widest mb-6">Trace not found</p>
      <a href="/dashboard" className="btn-primary">
        Return to Command Center
      </a>
    </div>
  )
}

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/report" element={<ReportPage />} />
        <Route path="/incidents" element={<IncidentsPage />} />
        <Route path="/incidents/:id" element={<IncidentDetailPage />} />
        <Route path="/agents" element={<AgentsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Layout>
  )
}
