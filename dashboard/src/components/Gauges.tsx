/**
 Gauges.tsx
 * Gauge components for the 800×480 instrument cluster.
 *
 * Speedometer  — circular dial, 0–180 km/h
 * Tachometer   — circular dial, 0–8k RPM
 * BottomBar    — full-width strip (CarSight cluster design):
 *
 *   [⛽ FUEL ········· 62 %]  | TEMP |  DISTANCE | DURATION | AVG SPEED | MAX SPEED  | [🔋 BATTERY SIM ···· 13.8 V]
 *   [( |||||||||||||||:::: )]  | 92°C |    0.00 km |   0:00   |   0 km/h  |   0 km/h   | [( |||||||||||||||:::: )]
 *    E        ½        F       | ▬▬── |                                                |  9 V     12.5     16 V
 *
 * Fuel / battery are tick bars in a rounded capsule; temp is a readout with a
 * slim bar; trip stats are label-over-value columns with hairline dividers.
 * Colours follow the cluster's day/night CSS variables via clusterTheme.
 */

import type { CSSProperties } from 'react'
import type { SignalEntry } from '../hooks/useVehicleSocket'
import { DialGauge } from './GaugeBase'
import { C, MONO, SANS, STATUS } from './clusterTheme'
import type { TripData } from './TripPanel'

function clamp(v: number, lo: number, hi: number) {
  return Math.max(lo, Math.min(hi, v))
}

interface GaugeProps {
  signal?: SignalEntry | null
}

// Normal-state fill colours (warn / crit still come from STATUS)
const FUEL_OK = C.text      // white ticks at night, dark ticks by day
const BATT_OK = '#0a84ff'   // blue, as on the canvas design
const TEMP_OK = '#64d2ff'

// ── Speedometer ───────────────────────────────────────────────────────────────

const SPEED_LABELS = ['0', '20', '40', '60', '80', '100', '120', '140', '160', '180']

export function Speedometer({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v      = signal?.v ?? 0
  return (
    <DialGauge
      fraction={clamp(v / 180, 0, 1)}
      status={status}
      label="Speed"
      value={v.toFixed(0)}
      unit="km/h"
      scaleLabels={SPEED_LABELS}
      minorTicks={1}
      arcColour="#30d158"
      redlineFraction={130 / 180}
      redlineColour="#ff3b30"
    />
  )
}

// ── Tachometer ────────────────────────────────────────────────────────────────

const RPM_LABELS = ['0', '1', '2', '3', '4', '5', '6', '7', '8']

export function Tachometer({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v      = signal?.v ?? 0
  return (
    <DialGauge
      fraction={clamp(v / 8000, 0, 1)}
      status={status}
      label="RPM"
      value={v >= 1000 ? `${(v / 1000).toFixed(1)}k` : v.toFixed(0)}
      unit="RPM"
      scaleLabels={RPM_LABELS}
      minorTicks={1}
      arcColour="#0a84ff"
      redlineFraction={6500 / 8000}
      redlineColour="#ff3b30"
    />
  )
}

// ── SVG icons ─────────────────────────────────────────────────────────────────

function FuelIcon({ colour }: { colour: string }) {
  return (
    <svg viewBox="0 0 24 24" width={15} height={15} fill="none"
      strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ stroke: colour, flexShrink: 0 }}>
      <path d="M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16 M2.5 21h13 M6.5 8h5 M14 10h2a2 2 0 0 1 2 2v4a1.5 1.5 0 0 0 3 0V8l-3-3" />
    </svg>
  )
}

function BatteryIcon({ colour }: { colour: string }) {
  return (
    <svg viewBox="0 0 24 24" width={15} height={15} fill="none"
      strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ stroke: colour, flexShrink: 0 }}>
      <path d="M3 7h18v12H3z M6.5 4h3v3 M14.5 4h3v3 M6.5 13h3 M14.5 13h3 M16 11.5v3" />
    </svg>
  )
}

// ── Shared text styles ────────────────────────────────────────────────────────

const LABEL_STYLE: CSSProperties = {
  fontFamily: MONO,
  fontSize: 9,
  letterSpacing: '0.12em',
  color: C.muted,
  textTransform: 'uppercase',
  lineHeight: 1,
  whiteSpace: 'nowrap',
}

const VALUE_STYLE: CSSProperties = {
  fontFamily: SANS,
  fontWeight: 400,
  fontVariantNumeric: 'tabular-nums',
  lineHeight: 1,
  whiteSpace: 'nowrap',
}

const UNIT_STYLE: CSSProperties = {
  fontFamily: MONO,
  fontSize: 10,
  color: C.muted,
  marginLeft: 3,
}

function Badge({ status }: { status: string }) {
  if (status !== 'SIMULATED' && status !== 'DEMO') return null
  const demo = status === 'DEMO'
  return (
    <span style={{
      fontFamily: MONO, fontSize: 8, fontWeight: 700, letterSpacing: '0.1em',
      color: demo ? STATUS.demo : STATUS.sim, lineHeight: 1,
    }}>
      {demo ? 'DEMO' : 'SIM'}
    </span>
  )
}

// ── Shared tick bar (rounded capsule of thin ticks) ───────────────────────────

interface SegBarProps {
  fraction:    number
  status:      string
  fillColour:  string
  segments?:   number
  markers?:    string[]   // labels below bar (e.g. ['E','½','F'] or ['9V','12.5','16V'])
  testId:      string
}

function SegBar({ fraction, status, fillColour, segments = 30, markers, testId }: SegBarProps) {
  const isBad = status === 'STALE' || status === 'FAULT'
  const f     = clamp(fraction, 0, 1)

  return (
    <div data-testid={testId} style={{ minWidth: 0 }}>
      {/* Capsule */}
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        height: 20, padding: '0 10px', boxSizing: 'border-box',
        borderRadius: 10,
        background: C.face,
        border: `1px solid ${C.surfaceEdge}`,
      }}>
        {Array.from({ length: segments }).map((_, i) => {
          const on = !isBad && (i + 0.5) / segments <= f
          return (
            <span key={i} style={{
              width: 2.2, height: 10, borderRadius: 1.1, flexShrink: 0,
              background: on ? fillColour : C.dim,
              transition: 'background 0.15s linear',
            }} />
          )
        })}
      </div>
      {/* Scale markers */}
      {markers && (
        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4, padding: '0 6px' }}>
          {markers.map((m, i) => (
            <span key={i} style={{ fontFamily: MONO, fontSize: 9, color: C.muted, lineHeight: 1 }}>
              {m}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Trip duration formatter ───────────────────────────────────────────────────

function fmtDur(sec: number) {
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  const s = Math.floor(sec % 60)
  if (h > 0) return `${h}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`
  return `${m}:${String(s).padStart(2,'0')}`
}

// ── Thin vertical divider ─────────────────────────────────────────────────────

function VDiv() {
  return (
    <div style={{
      width: 1, alignSelf: 'stretch',
      background: C.surfaceEdge,
      margin: '12px 0',
      flexShrink: 0,
    }} />
  )
}

// ── BottomBar ─────────────────────────────────────────────────────────────────

interface BottomBarProps {
  fuelSignal?: SignalEntry | null
  battSignal?: SignalEntry | null
  tempSignal?: SignalEntry | null
  trip:        TripData
}

export function BottomBar({ fuelSignal, battSignal, tempSignal, trip }: BottomBarProps) {

  // Fuel
  const fuelSt  = fuelSignal?.st ?? 'STALE'
  const fuelV   = fuelSignal?.v  ?? 0
  const fuelBad = fuelSt === 'STALE' || fuelSt === 'FAULT'
  let fuelCol: string = FUEL_OK
  if (fuelV <= 5)       fuelCol = STATUS.crit
  else if (fuelV <= 15) fuelCol = STATUS.warn

  // Battery
  const battSt   = battSignal?.st ?? 'STALE'
  const battV    = battSignal?.v  ?? 0
  const battBad  = battSt === 'STALE' || battSt === 'FAULT'
  const BMIN = 9, BMAX = 16
  let battCol: string = BATT_OK
  if (battV < 11.0 || battV > 15.2)      battCol = STATUS.crit
  else if (battV < 11.8 || battV > 14.8) battCol = STATUS.warn

  // Temp
  const tempSt  = tempSignal?.st ?? 'STALE'
  const tempV   = tempSignal?.v  ?? 0
  const tempBad = tempSt === 'STALE' || tempSt === 'FAULT'
  let tempCol: string = TEMP_OK
  let tempAlert = false
  if (tempV >= 115)      { tempCol = STATUS.crit; tempAlert = true }
  else if (tempV >= 105) { tempCol = STATUS.warn; tempAlert = true }

  const meterBlock: CSSProperties = {
    display: 'flex', flexDirection: 'column', justifyContent: 'center',
    gap: 5,
    minWidth: 160, maxWidth: 200, flex: '1.6',
  }

  return (
    <div style={{
      display: 'flex',
      alignItems: 'stretch',
      height: '100%',
      background: 'transparent',
      borderTop: `1px solid ${C.surfaceEdge}`,
      padding: '0 8px',
      boxSizing: 'border-box',
    }}>

      {/* ── FUEL ── */}
      <div
        data-testid="gauge-fuel"
        data-status={fuelSt}
        style={{ ...meterBlock, padding: '0 10px 0 2px' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <FuelIcon colour={C.muted} />
          <span style={LABEL_STYLE}>Fuel</span>
          <Badge status={fuelSt} />
          <span style={{ marginLeft: 'auto', ...VALUE_STYLE, fontSize: 17, color: fuelBad ? C.muted : C.text }}>
            {fuelBad ? '--' : fuelV.toFixed(0)}
            {!fuelBad && <span style={UNIT_STYLE}>%</span>}
          </span>
        </div>
        <SegBar
          testId="seg-fuel"
          fraction={clamp(fuelV / 100, 0, 1)}
          status={fuelSt}
          fillColour={fuelCol}
          markers={['E', '½', 'F']}
        />
      </div>

      <VDiv />

      {/* ── TEMP ── */}
      <div
        data-testid="gauge-temp"
        data-status={tempSt}
        style={{
          display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center',
          padding: '0 12px',
          gap: 6,
          flexShrink: 0,
          minWidth: 72,
        }}
      >
        <span style={LABEL_STYLE}>Temp</span>
        <span style={{ ...VALUE_STYLE, fontSize: 19, color: tempBad ? C.muted : tempAlert ? tempCol : C.text }}>
          {tempBad ? '--' : tempV.toFixed(0)}
          {!tempBad && <span style={{ ...UNIT_STYLE, marginLeft: 2 }}>°C</span>}
        </span>
        {/* Slim temperature bar */}
        <div style={{ width: 52, height: 3, borderRadius: 1.5, background: C.track, overflow: 'hidden' }}>
          {!tempBad && (
            <div style={{
              width: `${clamp((tempV - 60) / (130 - 60), 0, 1) * 100}%`,
              height: '100%',
              borderRadius: 1.5,
              background: tempCol,
              transition: 'width 0.2s linear, background 0.2s linear',
            }} />
          )}
        </div>
      </div>

      <VDiv />

      {/* ── 4 TRIP COLUMNS ── */}
      {([
        { label: 'Distance',  value: trip.distanceKm.toFixed(2), unit: 'km' },
        { label: 'Duration',  value: fmtDur(trip.durationSec),   unit: '' },
        { label: 'Avg Speed', value: trip.avgSpeedKmh.toFixed(0), unit: 'km/h' },
        { label: 'Max Speed', value: trip.maxSpeedKmh.toFixed(0), unit: 'km/h' },
      ] as const).map((col, i) => (
        <div
          key={i}
          style={{
            flex: 1, minWidth: 0,
            display: 'flex', flexDirection: 'column', justifyContent: 'center',
            alignItems: 'center',
            padding: '0 4px',
            gap: 6,
            margin: '12px 0',
            borderLeft: i > 0 ? `1px solid ${C.surfaceEdge}` : 'none',
          }}
        >
          <span style={LABEL_STYLE}>{col.label}</span>
          <span style={{ ...VALUE_STYLE, fontSize: 16, color: C.text }}>
            {col.value}
            {col.unit && <span style={UNIT_STYLE}>{col.unit}</span>}
          </span>
        </div>
      ))}

      <VDiv />

      {/* ── BATTERY ── */}
      <div
        data-testid="gauge-battery"
        data-status={battSt}
        style={{ ...meterBlock, padding: '0 2px 0 10px' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <BatteryIcon colour={C.muted} />
          <span style={LABEL_STYLE}>Battery</span>
          <Badge status={battSt} />
          <span style={{ marginLeft: 'auto', ...VALUE_STYLE, fontSize: 17, color: battBad ? C.muted : C.text }}>
            {battBad ? '--' : battV.toFixed(1)}
            {!battBad && <span style={UNIT_STYLE}>V</span>}
          </span>
        </div>
        <SegBar
          testId="seg-battery"
          fraction={clamp((battV - BMIN) / (BMAX - BMIN), 0, 1)}
          status={battSt}
          fillColour={battCol}
          markers={['9 V', '12.5', '16 V']}
        />
      </div>

    </div>
  )
}

// ── Backwards-compat individual exports (used in tests) ───────────────────────

export function FuelGauge({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v      = signal?.v  ?? 0
  let colour: string = FUEL_OK
  if (v <= 5)       colour = STATUS.crit
  else if (v <= 15) colour = STATUS.warn
  return (
    <SegBar
      testId="gauge-fuel"
      fraction={clamp(v / 100, 0, 1)}
      status={status} fillColour={colour}
      markers={['E', '½', 'F']}
    />
  )
}

export function BatteryGauge({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v      = signal?.v  ?? 0
  const MIN = 9, MAX = 16
  let colour: string = BATT_OK
  if (v < 11.0 || v > 15.2)      colour = STATUS.crit
  else if (v < 11.8 || v > 14.8) colour = STATUS.warn
  return (
    <SegBar
      testId="gauge-battery"
      fraction={clamp((v - MIN) / (MAX - MIN), 0, 1)}
      status={status} fillColour={colour}
      markers={['9 V', '12.5', '16 V']}
    />
  )
}

export function TemperatureGauge({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v      = signal?.v  ?? 0
  const isBad  = status === 'STALE' || status === 'FAULT'
  let colour: string = C.text
  if (v >= 115)      colour = STATUS.crit
  else if (v >= 105) colour = STATUS.warn
  return (
    <span
      data-testid="gauge-temp"
      data-status={status}
      style={{ ...VALUE_STYLE, fontSize: 17, color: isBad ? C.muted : colour }}
    >
      {isBad ? '--' : v.toFixed(0)}
      <span style={{ ...UNIT_STYLE, marginLeft: 2 }}>°C</span>
    </span>
  )
}