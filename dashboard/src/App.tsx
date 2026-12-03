/**
 * App — CarSight instrument cluster root.
 *
 * Fixed 800 × 480 px canvas (Raspberry Pi 7″ touchscreen).
 * No scrollbars. Portrait layout forbidden.
 *
 * Layout (px):
 *   top strip  : 36 h  — BLE · telltales · clock · theme toggle
 *   main row   : 400 h — left dial (200) | centre (rest) | right dial (200)
 *   bottom strip: 44 h — fuel bar | temp + trip | battery bar
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { useVehicleSocket } from './hooks/useVehicleSocket'
import {
  Speedometer, Tachometer,
  FuelGauge, BatteryGauge, TemperatureGauge,
} from './components/Gauges'
import { WarningPanel }      from './components/WarningPanel'
import { NavigationPanel }   from './components/NavigationPanel'
import { StatusBar }         from './components/StatusBar'
import { TripPanel }         from './components/TripPanel'
import { DiagnosticsScreen } from './components/DiagnosticsScreen'
import { TelltaleBar }       from './components/Telltales'
import { TurnIndicator }     from './components/TurnIndicator'
import { ViewSwitcher }      from './components/ViewSwitcher'
import type { ClusterView }  from './components/ViewSwitcher'
import {
  EfficiencyPanel, EmptyView, MediaPanel,
  VehicleInfoPanel, readMedia, useFuelEfficiency,
} from './components/CentreViews'
import { TURN_SIGNAL_KEYS, signalOn } from './components/clusterSignals'
import { C, SANS, THEME_VARS }        from './components/clusterTheme'
import type { TripData } from './components/TripPanel'

// ── Canvas constants ──────────────────────────────────────────────────────────

const W = 800
const H = 480
const TOP_H    = 36    // top strip
const BOTTOM_H = 44    // bottom strip
const DIAL_W   = 200   // each dial column
const MAIN_H   = H - TOP_H - BOTTOM_H  // 400

// ── Trip tracker ──────────────────────────────────────────────────────────────

function useTripTracker(speedKmh: number, running: boolean): TripData {
  const ref = useRef({ distanceKm: 0, durationSec: 0, totalSpeed: 0, ticks: 0, maxSpeed: 0, lastTick: Date.now() })
  const [trip, setTrip] = useState<TripData>({ distanceKm: 0, durationSec: 0, avgSpeedKmh: 0, maxSpeedKmh: 0 })

  useEffect(() => {
    if (!running) return
    const id = setInterval(() => {
      const t = ref.current
      const now = Date.now()
      const dt = (now - t.lastTick) / 1000
      t.lastTick = now
      t.durationSec += dt
      t.distanceKm  += (speedKmh * dt) / 3600
      t.totalSpeed  += speedKmh
      t.ticks       += 1
      if (speedKmh > t.maxSpeed) t.maxSpeed = speedKmh
      setTrip({
        distanceKm:   t.distanceKm,
        durationSec:  t.durationSec,
        avgSpeedKmh:  t.ticks > 0 ? t.totalSpeed / t.ticks : 0,
        maxSpeedKmh:  t.maxSpeed,
      })
    }, 1000)
    return () => clearInterval(id)
  }, [running, speedKmh])

  return trip
}

// ── App ───────────────────────────────────────────────────────────────────────

export default function App() {
  const [theme, setTheme] = useState<'day' | 'night'>('night')
  const toggleTheme = useCallback(() => setTheme(t => t === 'night' ? 'day' : 'night'), [])

  const { state, sendCommand } = useVehicleSocket()

  const backendReady = state !== null
  const signals      = state?.signals  ?? {}
  const warnings     = state?.warnings ?? []
  const nav          = state?.nav      ?? null
  const bleConnected = state?.ble.connected ?? false

  const speedSignal = signals['speed']       ?? null
  const rpmSignal   = signals['rpm']         ?? null
  const tempSignal  = signals['engine_temp'] ?? null
  const battSignal  = signals['battery']     ?? null
  const fuelSignal  = signals['fuel']        ?? null

  const speedKmh = (speedSignal?.st === 'LIVE' || speedSignal?.st === 'SIMULATED')
    ? (speedSignal.v ?? 0) : 0

  const trip = useTripTracker(speedKmh, backendReady)

  const handleAck = useCallback(
    (id: string) => sendCommand({ type: 'ack_warning', id }),
    [sendCommand],
  )

  const [view, setView] = useState<ClusterView>('nav')

  const fuelPct = (fuelSignal?.st === 'LIVE' || fuelSignal?.st === 'SIMULATED' || fuelSignal?.st === 'DEMO')
    ? (fuelSignal?.v ?? null) : null
  const efficiency = useFuelEfficiency(fuelPct, trip.distanceKm)
  const media      = readMedia(state)
  const navActive  = !!nav && nav.manoeuvre !== 'clear'

  const leftOn  = signalOn(signals, [...TURN_SIGNAL_KEYS.left,  ...TURN_SIGNAL_KEYS.hazard])
  const rightOn = signalOn(signals, [...TURN_SIGNAL_KEYS.right, ...TURN_SIGNAL_KEYS.hazard])

  const bgColour = theme === 'night' ? '#080809' : '#d8d9de'
  const fgColour = theme === 'night' ? '#f5f5f7' : '#111113'

  // Centre column width
  const centreW = W - DIAL_W * 2  // 400 px

  return (
    // Outer page: centres the 800×480 canvas on whatever screen size
    <div style={{
      width: '100vw', height: '100vh',
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: '#000',
      ...(THEME_VARS[theme] as CSSProperties),
    }}>
      {/* Boot splash */}
      <DiagnosticsScreen
        results={[{ subsystem: 'WebSocket', passed: backendReady }]}
        backendReady={backendReady}
      />

      {/* Fixed 800×480 canvas */}
      <div style={{
        position: 'relative',
        width:  W, height: H,
        flexShrink: 0,
        overflow: 'hidden',
        background: bgColour,
        color: fgColour,
        fontFamily: SANS,
        borderRadius: 16,
        boxShadow: '0 0 60px rgba(0,0,0,0.8)',
      }}>

        {/* ── TOP STRIP (36 px) ── */}
        <div style={{ position: 'relative', height: TOP_H, borderBottom: `1px solid ${C.surfaceEdge}` }}>
          <StatusBar bleConnected={bleConnected} theme={theme} onToggleTheme={toggleTheme} />
          <TelltaleBar signals={signals} warnings={warnings} />
        </div>

        {/* ── MAIN ROW (400 px) ── */}
        <div style={{
          display: 'flex', height: MAIN_H,
          borderBottom: `1px solid ${C.surfaceEdge}`,
        }}>
          {/* Left dial */}
          <div style={{
            width: DIAL_W, flexShrink: 0,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            padding: '8px 4px 8px 8px',
            borderRight: `1px solid ${C.surfaceEdge}`,
          }}>
            <Speedometer signal={speedSignal} />
          </div>

          {/* Centre panel */}
          <div style={{
            width: centreW, flexShrink: 0,
            display: 'flex', flexDirection: 'column',
            padding: '8px 10px 4px',
            gap: 6,
            overflow: 'hidden',
          }}>
            {/* Tab row: left indicator · switcher · right indicator */}
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 4, flexShrink: 0 }}>
              <TurnIndicator side="left" on={leftOn} />
              <ViewSwitcher value={view} onChange={setView} />
              <TurnIndicator side="right" on={rightOn} />
            </div>

            {/* View content */}
            <div
              id="cluster-view" role="tabpanel"
              aria-label={`${view} view`} data-view={view}
              style={{ flex: 1, minHeight: 0, overflow: 'hidden' }}
            >
              {view === 'nav' && (navActive
                ? <NavigationPanel nav={nav} />
                : <EmptyView icon="route" title="No active route" hint="Turn-by-turn directions appear here when a route is running." />
              )}
              {view === 'music'      && <MediaPanel media={media} />}
              {view === 'car'        && <VehicleInfoPanel signals={signals} bleConnected={bleConnected} warningCount={warnings.length} />}
              {view === 'efficiency' && <EfficiencyPanel eff={efficiency} avgSpeedKmh={trip.avgSpeedKmh} />}
            </div>

            {/* Warning panel — compact, below view */}
            <div style={{ flexShrink: 0, maxHeight: 80, overflow: 'hidden' }}>
              <WarningPanel warnings={warnings} onAck={handleAck} />
            </div>
          </div>

          {/* Right dial */}
          <div style={{
            width: DIAL_W, flexShrink: 0,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            padding: '8px 8px 8px 4px',
            borderLeft: `1px solid ${C.surfaceEdge}`,
          }}>
            <Tachometer signal={rpmSignal} />
          </div>
        </div>

        {/* ── BOTTOM STRIP (44 px) ── */}
        <div style={{
          display: 'flex', alignItems: 'center',
          height: BOTTOM_H,
          padding: '0 12px',
          gap: 12,
        }}>
          {/* Fuel bar */}
          <div style={{ flex: 1, minWidth: 0 }}>
            <FuelGauge signal={fuelSignal} />
          </div>

          {/* Divider */}
          <div style={{ width: 1, alignSelf: 'stretch', background: C.surfaceEdge, margin: '6px 0' }} />

          {/* Temp + trip */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
            <TemperatureGauge signal={tempSignal} />
            <div style={{ width: 1, alignSelf: 'stretch', background: C.surfaceEdge, margin: '4px 0' }} />
            <TripPanel trip={trip} />
          </div>

          {/* Divider */}
          <div style={{ width: 1, alignSelf: 'stretch', background: C.surfaceEdge, margin: '6px 0' }} />

          {/* Battery bar */}
          <div style={{ flex: 1, minWidth: 0 }}>
            <BatteryGauge signal={battSignal} />
          </div>
        </div>

      </div>
    </div>
  )
}
