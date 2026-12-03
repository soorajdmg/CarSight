/**
 * Five gauge components for the 800×480 instrument cluster.
 *
 * Speedometer    — 200×200 dial, 0–180 km/h
 * Tachometer     — 200×200 dial, 0–8k RPM
 * FuelGauge      — horizontal 20-segment bar, fits bottom strip
 * BatteryGauge   — horizontal 20-segment bar, fits bottom strip
 * TemperatureGauge — compact vertical bar + numeric readout
 */

import type { SignalEntry } from '../hooks/useVehicleSocket'
import { DialGauge } from './GaugeBase'
import { MONO, STATUS } from './clusterTheme'

function clamp(v: number, lo: number, hi: number) {
  return Math.max(lo, Math.min(hi, v))
}

interface GaugeProps {
  signal?: SignalEntry | null
}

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
      minorTicks={3}
      arcColour="#30d158"
      redlineFraction={130 / 180}
      redlineColour="#ff453a"
      needleColour="#f0f0f2"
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
      value={v >= 1000 ? (v / 1000).toFixed(1) : v.toFixed(0)}
      unit="RPM"
      scaleLabels={RPM_LABELS}
      minorTicks={4}
      arcColour="#64d2ff"
      redlineFraction={6500 / 8000}
      redlineColour="#ff453a"
      needleColour="#f0f0f2"
    />
  )
}

// ── Shared: segmented horizontal bar ─────────────────────────────────────────

interface SegBarProps {
  label:       string
  value:       string
  unit:        string
  fraction:    number
  status:      string
  fillColour:  string
  segments?:   number
  testId:      string
}

function SegmentedBar({ label, value, unit, fraction, status, fillColour, segments = 20, testId }: SegBarProps) {
  const isBad  = status === 'STALE' || status === 'FAULT'
  const filled = Math.round(clamp(fraction, 0, 1) * segments)

  return (
    <div data-testid={testId} data-status={status}
      style={{ display: 'flex', flexDirection: 'column', gap: 3, minWidth: 0 }}
    >
      {/* Label + value */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 4 }}>
        <span style={{ fontFamily: MONO, fontSize: 10, letterSpacing: '0.1em', color: 'rgba(255,255,255,0.38)', textTransform: 'uppercase' }}>
          {label}
        </span>
        <span style={{ fontFamily: MONO, fontSize: 18, fontWeight: 300, color: isBad ? 'rgba(255,255,255,0.18)' : '#f5f5f7', fontVariantNumeric: 'tabular-nums', lineHeight: 1 }}>
          {isBad ? '--' : value}
          <span style={{ fontSize: 10, color: 'rgba(255,255,255,0.38)', marginLeft: 3 }}>{unit}</span>
        </span>
      </div>

      {/* Segment track */}
      <div style={{ display: 'flex', gap: 2 }}>
        {Array.from({ length: segments }).map((_, i) => {
          const on = !isBad && i < filled
          return (
            <div key={i} style={{
              flex: 1, height: 8, borderRadius: 2,
              background: on ? fillColour : 'rgba(255,255,255,0.07)',
              boxShadow: on ? `0 0 4px ${fillColour}66` : 'none',
              transition: 'background 0.09s',
            }} />
          )
        })}
      </div>

      {/* Tick labels */}
      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
        {['0', '25', '50', '75', '100'].map(l => (
          <span key={l} style={{ fontFamily: MONO, fontSize: 9, color: 'rgba(255,255,255,0.28)' }}>{l}</span>
        ))}
      </div>
    </div>
  )
}

// ── FuelGauge ─────────────────────────────────────────────────────────────────

export function FuelGauge({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v      = signal?.v ?? 0
  let colour   = STATUS.ok
  if (v <= 5)       colour = STATUS.crit
  else if (v <= 15) colour = STATUS.warn
  return (
    <SegmentedBar
      testId="gauge-fuel"
      label="Fuel" value={v.toFixed(0)} unit="%"
      fraction={clamp(v / 100, 0, 1)}
      status={status} fillColour={colour}
    />
  )
}

// ── BatteryGauge ──────────────────────────────────────────────────────────────

export function BatteryGauge({ signal }: GaugeProps) {
  const status   = signal?.st ?? 'STALE'
  const v        = signal?.v ?? 0
  const MIN = 9, MAX = 16
  let colour     = STATUS.ok
  if (v < 11.0 || v > 15.2)  colour = STATUS.crit
  else if (v < 11.8 || v > 14.8) colour = STATUS.warn
  return (
    <SegmentedBar
      testId="gauge-battery"
      label="Battery" value={v.toFixed(1)} unit="V"
      fraction={clamp((v - MIN) / (MAX - MIN), 0, 1)}
      status={status} fillColour={colour}
    />
  )
}

// ── TemperatureGauge ──────────────────────────────────────────────────────────

export function TemperatureGauge({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v      = signal?.v ?? 0
  const isBad  = status === 'STALE' || status === 'FAULT'
  const MIN = 60, MAX = 130
  const filled = Math.round(clamp((v - MIN) / (MAX - MIN), 0, 1) * 10)
  let colour   = STATUS.ok
  if (v >= 115)      colour = STATUS.crit
  else if (v >= 105) colour = STATUS.warn

  return (
    <div data-testid="gauge-temp" data-status={status}
      style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 }}
    >
      <span style={{ fontFamily: MONO, fontSize: 10, letterSpacing: '0.1em', color: 'rgba(255,255,255,0.38)', textTransform: 'uppercase' }}>Temp</span>
      <div style={{ display: 'flex', flexDirection: 'column-reverse', gap: 2 }}>
        {Array.from({ length: 10 }).map((_, i) => (
          <div key={i} style={{
            width: 10, height: 6, borderRadius: 2,
            background: !isBad && i < filled ? colour : 'rgba(255,255,255,0.07)',
          }} />
        ))}
      </div>
      <span style={{ fontFamily: MONO, fontSize: 16, fontWeight: 300, color: isBad ? 'rgba(255,255,255,0.18)' : '#f5f5f7', fontVariantNumeric: 'tabular-nums' }}>
        {isBad ? '--' : v.toFixed(0)}
        <span style={{ fontSize: 10, color: 'rgba(255,255,255,0.38)', marginLeft: 2 }}>°C</span>
      </span>
    </div>
  )
}
