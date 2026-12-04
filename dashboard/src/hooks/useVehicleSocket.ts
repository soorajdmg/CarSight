/**
 * useVehicleSocket — WebSocket connection to the CarSight backend.
 *
 * Connects to ws://localhost:8080/ws (or the URL passed as prop).
 * Reconnects with exponential back-off (1 s → 2 s → 4 s … max 30 s) on close.
 * If no message received for staleTimeoutMs (default 1000 ms), marks all
 * signals STALE locally and calls onStale().
 *
 * Provides:
 *   state     — latest VehicleState parsed from the server
 *   sendCommand(cmd) — sends a JSON command to the server
 */

import { useCallback, useEffect, useRef, useState } from 'react'

// ── Types ────────────────────────────────────────────────────────────────────

export interface SignalEntry {
  v: number
  u: string
  st: 'LIVE' | 'SIMULATED' | 'STALE' | 'FAULT' | 'DEMO'
  age: number
}

export interface ActiveWarning {
  id: string
  level: 'info' | 'warning' | 'critical'
  latched: boolean
}

export interface NavInstruction {
  manoeuvre: string
  distance_m: number
  street: string
}

export interface MediaInfo {
  title: string
  artist?: string
  album?: string
  positionSec?: number
  durationSec?: number
  playing?: boolean
  artworkUrl?: string | null
}

export interface VehicleState {
  type: 'state'
  seq: number
  ts: number
  signals: Record<string, SignalEntry>
  warnings: ActiveWarning[]
  nav: NavInstruction | null
  media: MediaInfo | null
  ble: { connected: boolean }
  mode: string
}

function makeStaleState(prev: VehicleState | null): VehicleState | null {
  if (!prev) return null
  const signals = Object.fromEntries(
    Object.entries(prev.signals).map(([k, v]) => [k, { ...v, st: 'STALE' as const }]),
  )
  return { ...prev, signals }
}

// ── Hook ─────────────────────────────────────────────────────────────────────

export interface UseVehicleSocketOptions {
  url?: string
  staleTimeoutMs?: number
  onStale?: () => void
}

export function useVehicleSocket({
  url = 'ws://localhost:8080/ws',
  staleTimeoutMs = 1000,
  onStale,
}: UseVehicleSocketOptions = {}) {
  const [state, setState] = useState<VehicleState | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const retryDelayRef = useRef<number>(1000)
  const staleTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const isMountedRef = useRef(true)
  const onStaleRef = useRef(onStale)
  onStaleRef.current = onStale

  const resetStaleTimer = useCallback(() => {
    if (staleTimerRef.current) clearTimeout(staleTimerRef.current)
    staleTimerRef.current = setTimeout(() => {
      if (!isMountedRef.current) return
      setState(prev => makeStaleState(prev))
      onStaleRef.current?.()
    }, staleTimeoutMs)
  }, [staleTimeoutMs])

  const connect = useCallback(() => {
    if (!isMountedRef.current) return
    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      retryDelayRef.current = 1000  // reset back-off
      // Stale timer starts only after we receive the first message
    }

    ws.onmessage = (evt: MessageEvent) => {
      try {
        const msg = JSON.parse(evt.data as string) as VehicleState
        if (msg.type === 'state') {
          setState(msg)
          resetStaleTimer()
        }
      } catch {
        // ignore parse errors
      }
    }

    ws.onclose = () => {
      wsRef.current = null
      if (!isMountedRef.current) return
      const delay = retryDelayRef.current
      retryDelayRef.current = Math.min(delay * 2, 30_000)
      setTimeout(connect, delay)
    }

    ws.onerror = () => {
      ws.close()
    }
  }, [url, resetStaleTimer])

  useEffect(() => {
    isMountedRef.current = true
    connect()
    return () => {
      isMountedRef.current = false
      if (staleTimerRef.current) clearTimeout(staleTimerRef.current)
      wsRef.current?.close()
    }
  }, [connect])

  const sendCommand = useCallback((cmd: object) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(cmd))
    }
  }, [])

  return { state, sendCommand }
}
