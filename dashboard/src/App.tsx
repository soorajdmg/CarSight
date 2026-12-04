/**
 * App — CarSight instrument cluster root.
 *
 * Fixed 800 × 400 px canvas (5-inch TFT HDMI display).
 * No scrollbars. Portrait layout forbidden.
 *
 * Layout (px):
 *   top strip  : 52 h  — BLE · telltales · clock pill · theme toggle
 *   tab row    : 56 h  — left turn ○ | view tabs | right turn ○
 *   main row   : 212 h — left dial (300) | centre (200) | right dial (300)
 *   bottom strip: 80 h — fuel | temp | trip×4 | battery
 *   Total: 400 px
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { useVehicleSocket } from './hooks/useVehicleSocket'
import { Speedometer, Tachometer, BottomBar } from './components/Gauges'
import { WarningPanel }      from './components/WarningPanel'
import { NavigationPanel }   from './components/NavigationPanel'
import { StatusBar }         from './components/StatusBar'
import { DiagnosticsScreen } from './components/DiagnosticsScreen'
import { TurnIndicator }     from './components/TurnIndicator'
import { ViewSwitcher }      from './components/ViewSwitcher'
import type { ClusterView }  from './components/ViewSwitcher'
import {
  EfficiencyPanel, EmptyView, MediaPanel,
  VehicleInfoPanel, readMedia, useFuelEfficiency,
} from './components/CentreViews'
import { TURN_SIGNAL_KEYS, signalOn } from './components/clusterSignals'
import { SANS, THEME_VARS }           from './components/clusterTheme'
import type { TripData } from './components/TripPanel'

// ── Canvas constants ──────────────────────────────────────────────────────────

const W          = 800
const H          = 400
const TOP_H      = 52    // top status bar
const TAB_H      = 56    // turn indicators + view switcher row
const BOTTOM_H   = 80    // bottom info strip
const DIAL_W     = 300   // each dial column
const MAIN_H     = H - TOP_H - TAB_H - BOTTOM_H  // 212
const CENTRE_W   = W - DIAL_W * 2                 // 200

// ── Trip tracker ──────────────────────────────────────────────────────────────

function useTripTracker(speedKmh: number, running: boolean): TripData {
  const ref = useRef({
    distanceKm: 0, durationSec: 0, totalSpeed: 0,
    ticks: 0, maxSpeed: 0, lastTick: Date.now(),
  })
  const [trip, setTrip] = useState<TripData>({
    distanceKm: 0, durationSec: 0, avgSpeedKmh: 0, maxSpeedKmh: 0,
  })

  useEffect(() => {
    if (!running) return
    const id = setInterval(() => {
      const t = ref.current
      const now = Date.now()
      const dt = (now - t.lastTick) / 1000
      t.lastTick    = now
      t.durationSec += dt
      t.distanceKm  += (speedKmh * dt) / 3600
      t.totalSpeed  += speedKmh
      t.ticks       += 1
      if (speedKmh > t.maxSpeed) t.maxSpeed = speedKmh
      setTrip({
        distanceKm:  t.distanceKm,
        durationSec: t.durationSec,
        avgSpeedKmh: t.ticks > 0 ? t.totalSpeed / t.ticks : 0,
        maxSpeedKmh: t.maxSpeed,
      })
    }, 1000)
    return () => clearInterval(id)
  }, [running, speedKmh])

  return trip
}

// ── App ───────────────────────────────────────────────────────────────────────

export default function App() {
  const [theme, setTheme]   = useState<'day' | 'night'>('night')
  const toggleTheme = useCallback(() => setTheme(t => t === 'night' ? 'day' : 'night'), [])

  const { state, sendCommand } = useVehicleSocket()

  const backendReady  = state !== null
  const signals       = state?.signals  ?? {}
  const warnings      = state?.warnings ?? []
  const nav           = state?.nav      ?? null
  const bleConnected  = state?.ble.connected ?? false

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

  const fuelPct    = (fuelSignal?.st === 'LIVE' || fuelSignal?.st === 'SIMULATED' || fuelSignal?.st === 'DEMO')
    ? (fuelSignal?.v ?? null) : null
  const efficiency = useFuelEfficiency(fuelPct, trip.distanceKm)
  const media      = readMedia(state)
  const navActive  = !!nav && nav.manoeuvre !== 'clear'

  const leftOn  = signalOn(signals, [...TURN_SIGNAL_KEYS.left,  ...TURN_SIGNAL_KEYS.hazard])
  const rightOn = signalOn(signals, [...TURN_SIGNAL_KEYS.right, ...TURN_SIGNAL_KEYS.hazard])

  const bgColour = theme === 'night' ? '#0a0a0d' : '#d8d9de'
  const fgColour = theme === 'night' ? '#f5f5f7' : '#111113'

  return (
    <div style={{
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      minWidth: W, minHeight: H,
      background: '#000',
      ...(THEME_VARS[theme] as CSSProperties),
    }}>
      {/* Boot splash */}
      <DiagnosticsScreen
        results={[{ subsystem: 'WebSocket', passed: backendReady }]}
        backendReady={backendReady}
      />

      {/* Fixed 800×400 canvas */}
      <div style={{
        position: 'relative',
        width: W, height: H,
        flexShrink: 0,
        overflow: 'hidden',
        background: bgColour,
        color: fgColour,
        fontFamily: SANS,
      }}>

        {/* ── TOP STRIP (52 px) ── */}
        <StatusBar
          bleConnected={bleConnected}
          theme={theme}
          onToggleTheme={toggleTheme}
          signals={signals}
          warnings={warnings}
        />

        {/* ── TAB ROW (56 px): turn indicators + view switcher ── */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          height: TAB_H,
          padding: '0 16px',
          gap: 12,
          borderBottom: '1px solid rgba(255,255,255,0.06)',
        }}>
          <TurnIndicator side="left"  on={leftOn} />
          <ViewSwitcher value={view} onChange={setView} />
          <TurnIndicator side="right" on={rightOn} />
        </div>

        {/* ── MAIN ROW (212 px) ── */}
        <div style={{ display: 'flex', height: MAIN_H }}>

          {/* Left — Speedometer */}
          <div style={{
            width: DIAL_W, flexShrink: 0,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            overflow: 'visible',
            clipPath: 'inset(-9999px -9999px 0 -9999px)',
          }}>
            <div style={{ width: DIAL_W - 10, aspectRatio: '240 / 260', overflow: 'visible' }}>
              <Speedometer signal={speedSignal} />
            </div>
          </div>

          {/* Centre — view content + warnings */}
          <div style={{
            width: CENTRE_W, flexShrink: 0,
            display: 'flex', flexDirection: 'column',
            padding: '8px 6px 4px',
            gap: 6,
            overflow: 'hidden',
          }}>
            {/* View content */}
            <div
              id="cluster-view"
              role="tabpanel"
              aria-label={`${view} view`}
              data-view={view}
              style={{ flex: 1, minHeight: 0, overflow: 'hidden' }}
            >
              {view === 'nav' && (navActive
                ? <NavigationPanel nav={nav} />
                : <EmptyView icon="route" title="No route" hint="Directions appear here." />
              )}
              {view === 'music'      && <MediaPanel media={media} />}
              {view === 'car'        && <VehicleInfoPanel signals={signals} bleConnected={bleConnected} warningCount={warnings.length} />}
              {view === 'efficiency' && <EfficiencyPanel eff={efficiency} avgSpeedKmh={trip.avgSpeedKmh} />}
            </div>

            {/* Warning panel */}
            <div style={{ flexShrink: 0, overflow: 'hidden' }}>
              <WarningPanel warnings={warnings} onAck={handleAck} />
            </div>
          </div>

          {/* Right — Tachometer */}
          <div style={{
            width: DIAL_W, flexShrink: 0,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            overflow: 'visible',
            clipPath: 'inset(-9999px -9999px 0 -9999px)',
          }}>
            <div style={{ width: DIAL_W - 10, aspectRatio: '240 / 260', overflow: 'visible' }}>
              <Tachometer signal={rpmSignal} />
            </div>
          </div>
        </div>

        {/* ── BOTTOM STRIP (80 px) ── */}
        <div style={{ position: 'relative', zIndex: 10, height: BOTTOM_H }}>
          <BottomBar
            fuelSignal={fuelSignal}
            battSignal={battSignal}
            tempSignal={tempSignal}
            trip={trip}
          />
        </div>

      </div>
    </div>
  )
}
