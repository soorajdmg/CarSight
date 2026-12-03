import { useCallback, useEffect, useRef, useState } from 'react'
import { useVehicleSocket } from './hooks/useVehicleSocket'
import {
  Speedometer,
  Tachometer,
  FuelGauge,
  BatteryGauge,
  TemperatureGauge,
} from './components/Gauges'
import { WarningPanel } from './components/WarningPanel'
import { NavigationPanel } from './components/NavigationPanel'
import { StatusBar } from './components/StatusBar'
import { TripPanel } from './components/TripPanel'
import { DiagnosticsScreen } from './components/DiagnosticsScreen'
import type { TripData } from './components/TripPanel'

// ── Trip tracker ──────────────────────────────────────────────────────────────

function useTripTracker(speedKmh: number, running: boolean): TripData {
  const tripRef = useRef<{
    distanceKm: number
    durationSec: number
    totalSpeed: number
    ticks: number
    maxSpeed: number
    lastTick: number
  }>({ distanceKm: 0, durationSec: 0, totalSpeed: 0, ticks: 0, maxSpeed: 0, lastTick: Date.now() })

  const [trip, setTrip] = useState<TripData>({
    distanceKm: 0,
    durationSec: 0,
    avgSpeedKmh: 0,
    maxSpeedKmh: 0,
  })

  useEffect(() => {
    if (!running) return
    const id = setInterval(() => {
      const t = tripRef.current
      const now = Date.now()
      const dtSec = (now - t.lastTick) / 1000
      t.lastTick = now
      t.durationSec += dtSec
      t.distanceKm += (speedKmh * dtSec) / 3600
      t.totalSpeed += speedKmh
      t.ticks += 1
      if (speedKmh > t.maxSpeed) t.maxSpeed = speedKmh
      setTrip({
        distanceKm: t.distanceKm,
        durationSec: t.durationSec,
        avgSpeedKmh: t.ticks > 0 ? t.totalSpeed / t.ticks : 0,
        maxSpeedKmh: t.maxSpeed,
      })
    }, 1000)
    return () => clearInterval(id)
  }, [running, speedKmh])

  return trip
}

// ── Layout styles ─────────────────────────────────────────────────────────────

const styles = {
  root: {
    minHeight: '100dvh',
    display: 'flex',
    flexDirection: 'column' as const,
  },
  gaugeRow: {
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 12,
    padding: '16px 16px 8px',
    flexWrap: 'wrap' as const,
  },
  bottomRow: {
    display: 'flex',
    gap: 12,
    padding: '8px 16px 16px',
    alignItems: 'flex-start',
    flexWrap: 'wrap' as const,
  },
}

// ── App ───────────────────────────────────────────────────────────────────────

export default function App() {
  const [theme, setTheme] = useState<'day' | 'night'>('night')
  const toggleTheme = useCallback(() => setTheme(t => (t === 'night' ? 'day' : 'night')), [])

  const { state, sendCommand } = useVehicleSocket()

  const backendReady = state !== null
  const signals = state?.signals ?? {}
  const warnings = state?.warnings ?? []
  const nav = state?.nav ?? null
  const bleConnected = state?.ble.connected ?? false

  const speedSignal = signals['speed'] ?? null
  const rpmSignal   = signals['rpm']   ?? null
  const tempSignal  = signals['engine_temp'] ?? null
  const battSignal  = signals['battery'] ?? null
  const fuelSignal  = signals['fuel']   ?? null

  const speedKmh =
    speedSignal?.st === 'LIVE' || speedSignal?.st === 'SIMULATED'
      ? (speedSignal.v ?? 0)
      : 0

  const trip = useTripTracker(speedKmh, backendReady)

  const handleAck = useCallback(
    (id: string) => sendCommand({ type: 'ack_warning', id }),
    [sendCommand],
  )

  const bgColour = theme === 'night' ? '#020617' : '#f8fafc'
  const fgColour = theme === 'night' ? '#f1f5f9' : '#0f172a'

  return (
    <div
      style={{
        ...styles.root,
        background: bgColour,
        color: fgColour,
        fontFamily: 'system-ui, sans-serif',
      }}
    >
      {/* Boot splash — hidden once backend connects */}
      <DiagnosticsScreen
        results={[{ subsystem: 'WebSocket', passed: backendReady }]}
        backendReady={backendReady}
      />

      <StatusBar bleConnected={bleConnected} theme={theme} onToggleTheme={toggleTheme} />

      {/* Nav banner */}
      <div style={{ padding: '8px 16px 0' }}>
        <NavigationPanel nav={nav} />
      </div>

      {/* Gauge row */}
      <div style={styles.gaugeRow}>
        <Speedometer signal={speedSignal} />
        <Tachometer signal={rpmSignal} />
        <TemperatureGauge signal={tempSignal} />
        <FuelGauge signal={fuelSignal} />
        <BatteryGauge signal={battSignal} />
      </div>

      {/* Bottom row: warnings + trip */}
      <div style={styles.bottomRow}>
        <div style={{ flex: 1, minWidth: 220 }}>
          <WarningPanel warnings={warnings} onAck={handleAck} />
        </div>
        <TripPanel trip={trip} />
      </div>
    </div>
  )
}
