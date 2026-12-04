/**
 * App — CarSight instrument cluster root.
 *
 * Fixed 800 × 480 px canvas (5-inch HDMI TFT, WVGA). No scrollbars.
 * Every size below is worked out from W and H, so if your panel is really
 * 800 × 400, set H = 400 and the layout still fits.
 *
 * Layout (px, at 800 × 480):
 *   top strip    :  40 h — telltale tray · clock · telltale tray + BLE
 *   main row     : 368 h — speedo (250) | centre column (284) | tacho (250)
 *                          centre column = turn ○ · view tabs · turn ○
 *                                          active view (nav / music / car / eco)
 *                                          warnings (2 rows visible, rest scroll)
 *   bottom strip :  72 h — fuel | temp | trip × 4 | battery
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { useVehicleSocket } from './hooks/useVehicleSocket'
import { Speedometer, Tachometer, BottomBar } from './components/Gauges'
import { WarningPanel }      from './components/WarningPanel'
import { NavigationPanel }   from './components/NavigationPanel'
import { StatusBar }         from './components/StatusBar'
import { TelltaleBar }       from './components/Telltales'
import { DiagnosticsScreen } from './components/DiagnosticsScreen'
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

const W         = 800
const H         = 480                     // set to 400 for an 800 × 400 panel
const PAD_X     = 8                       // left/right inset of the whole cluster
const TOP_H     = 40                      // telltales + clock
const BOTTOM_H  = 72                      // bottom info strip
const MAIN_H    = H - TOP_H - BOTTOM_H    // 368 at 480 · 288 at 400
const DIAL_W    = 250                     // each dial column
const CENTRE_W  = W - PAD_X * 2 - DIAL_W * 2   // 284 — fits turn lights + view tabs
const DIAL_ASPECT = 240 / 260             // DialGauge viewBox (w / h)
// Largest dial that fits both its column and the main row's height
const DIAL_SIZE = Math.floor(Math.min(DIAL_W - 8, (MAIN_H - 8) * DIAL_ASPECT))

// ── Scale the fixed canvas to the window (exactly 1 on an 800 × 480 panel) ───

function useStageScale(w: number, h: number) {
  const calc = () =>
    typeof window === 'undefined' ? 1 : Math.min(window.innerWidth / w, window.innerHeight / h)
  const [scale, setScale] = useState(calc)
  useEffect(() => {
    const onResize = () => setScale(calc())
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])
  return scale
}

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

// ── Layout styles ─────────────────────────────────────────────────────────────

const styles: Record<string, CSSProperties> = {
  root: {
    position: 'fixed',
    inset: 0,
    overflow: 'hidden',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    background: '#000',
  },
  canvas: {
    ...(THEME_VARS.night as CSSProperties),
    position: 'relative',
    width: W, height: H,
    flexShrink: 0,
    overflow: 'hidden',
    display: 'flex', flexDirection: 'column',
    padding: `0 ${PAD_X}px`,
    boxSizing: 'border-box',
    background: `linear-gradient(180deg, ${C.shell} 0%, ${C.face} 100%)`,
    color: C.text,
    fontFamily: SANS,
    transformOrigin: 'center center',
  },
  top: { position: 'relative', height: TOP_H, flexShrink: 0 },
  main: {
    display: 'grid',
    gridTemplateColumns: `${DIAL_W}px ${CENTRE_W}px ${DIAL_W}px`,
    alignItems: 'center',
    height: MAIN_H,
    flexShrink: 0,
  },
  dialCol: { display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' },
  dial: { width: DIAL_SIZE, height: Math.round(DIAL_SIZE / DIAL_ASPECT) },
  centre: {
    height: '100%',
    minWidth: 0,
    display: 'flex', flexDirection: 'column',
    gap: 6,
    padding: '4px 0 6px',
    boxSizing: 'border-box',
  },
  centreTop: {
    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
    gap: 4,
    flexShrink: 0,
  },
  view: { flex: 1, minHeight: 0, minWidth: 0, overflow: 'hidden' },
  warnings: { flexShrink: 0, maxHeight: 82, overflowY: 'auto' },  // two rows visible, critical first
  bottom: { height: BOTTOM_H, flexShrink: 0 },
}

// ── App ───────────────────────────────────────────────────────────────────────

export default function App() {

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

  const scale = useStageScale(W, H)

  return (
    <div style={styles.root}>
      {/* Boot splash — covers the whole window until the backend connects */}
      <DiagnosticsScreen
        results={[{ subsystem: 'WebSocket', passed: backendReady }]}
        backendReady={backendReady}
      />

      {/* Fixed W × H canvas */}
      <div style={{ ...styles.canvas, transform: scale === 1 ? undefined : `scale(${scale})` }}>

        {/* ── TOP STRIP: telltales · clock · telltales + BLE ── */}
        <div style={styles.top}>
          <StatusBar bleConnected={bleConnected} />
          <TelltaleBar signals={signals} warnings={warnings} />
        </div>

        {/* ── MAIN ROW: speedo | centre column | tacho ── */}
        <div style={styles.main}>

          <div style={styles.dialCol}>
            <div style={styles.dial}>
              <Speedometer signal={speedSignal} />
            </div>
          </div>

          <div style={styles.centre}>
            {/* Turn lights + view tabs */}
            <div style={styles.centreTop}>
              <TurnIndicator side="left"  on={leftOn} />
              <ViewSwitcher value={view} onChange={setView} />
              <TurnIndicator side="right" on={rightOn} />
            </div>

            {/* Active view */}
            <div
              id="cluster-view"
              role="tabpanel"
              aria-label={`${view} view`}
              data-view={view}
              style={styles.view}
            >
              {view === 'nav' && (navActive
                ? <NavigationPanel nav={nav} />
                : <EmptyView icon="route" title="No active route" hint="Directions appear here when a route is running." />
              )}
              {view === 'music'      && <MediaPanel media={media} />}
              {view === 'car'        && <VehicleInfoPanel signals={signals} bleConnected={bleConnected} warningCount={warnings.length} />}
              {view === 'efficiency' && <EfficiencyPanel eff={efficiency} avgSpeedKmh={trip.avgSpeedKmh} />}
            </div>

            {/* Warnings */}
            <div style={styles.warnings}>
              <WarningPanel warnings={warnings} onAck={handleAck} />
            </div>
          </div>

          <div style={styles.dialCol}>
            <div style={styles.dial}>
              <Tachometer signal={rpmSignal} />
            </div>
          </div>
        </div>

        {/* ── BOTTOM STRIP ── */}
        <div style={styles.bottom}>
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