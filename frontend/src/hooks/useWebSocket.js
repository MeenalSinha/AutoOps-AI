/**
 * AutoOps AI - WebSocket hook for real-time log streaming
 */
import { useState, useEffect, useRef, useCallback } from 'react'

const WS_BASE = (() => {
  if (import.meta.env.VITE_API_URL) {
    return import.meta.env.VITE_API_URL.replace(/^http/, 'ws')
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}`
})()

export function useIncidentWebSocket(incidentId, enabled = true) {
  const [wsLogs, setWsLogs] = useState([])
  const [wsStatus, setWsStatus] = useState(null)
  const [connected, setConnected] = useState(false)
  const [wsComplete, setWsComplete] = useState(false)
  const wsRef = useRef(null)
  const reconnectTimer = useRef(null)
  const reconnectCount = useRef(0)
  const MAX_RECONNECTS = 5

  const connect = useCallback(() => {
    if (!incidentId || !enabled || wsComplete) return
    if (wsRef.current?.readyState === WebSocket.OPEN) return

    const url = `${WS_BASE}/ws/incidents/${incidentId}/logs`
    let ws
    try {
      ws = new WebSocket(url)
    } catch {
      return
    }
    wsRef.current = ws

    ws.onopen = () => {
      setConnected(true)
      reconnectCount.current = 0
    }

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data)
        if (msg.type === 'log')      setWsLogs(prev => [...prev, msg.data])
        if (msg.type === 'status')   setWsStatus(msg.data)
        if (msg.type === 'complete') { setWsComplete(true); ws.close(1000) }
      } catch {}
    }

    ws.onclose = (event) => {
      setConnected(false)
      if (!wsComplete && event.code !== 1000 && reconnectCount.current < MAX_RECONNECTS) {
        const delay = Math.min(1000 * 2 ** reconnectCount.current, 16000)
        reconnectCount.current++
        reconnectTimer.current = setTimeout(connect, delay)
      }
    }

    ws.onerror = () => {}
  }, [incidentId, enabled, wsComplete])

  useEffect(() => {
    connect()
    return () => {
      clearTimeout(reconnectTimer.current)
      wsRef.current?.close(1000, 'unmounted')
    }
  }, [connect])

  return { wsLogs, wsStatus, connected, wsComplete }
}
