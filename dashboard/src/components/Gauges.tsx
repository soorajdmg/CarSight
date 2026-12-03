/**
 * Five gauge components — Speedometer, Tachometer, FuelGauge, BatteryGauge, TemperatureGauge.
 * Each accepts a SignalEntry (or undefined/null for STALE).
 */

import type { SignalEntry } from '../hooks/useVehicleSocket'
import { GaugeBase } from './GaugeBase'

function clamp(v: number, lo: number, hi: number) {
  return Math.max(lo, Math.min(hi, v))
}

// ── Speedometer ──────────────────────────────────────────────────────────────

interface GaugeProps {
  signal?: SignalEntry | null
}

export function Speedometer({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v = signal?.v ?? 0
  const fraction = clamp(v / 180, 0, 1)
  return (
    <GaugeBase
      fraction={fraction}
      status={status}
      label="Speed"
      value={v.toFixed(0)}
      unit="km/h"
      arcColour="#22c55e"
      warnFraction={80 / 180}
    />
  )
}

// ── Tachometer ───────────────────────────────────────────────────────────────

export function Tachometer({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v = signal?.v ?? 0
  const fraction = clamp(v / 8000, 0, 1)
  return (
    <GaugeBase
      fraction={fraction}
      status={status}
      label="RPM"
      value={(v / 1000).toFixed(1) + 'k'}
      unit="RPM"
      arcColour="#38bdf8"
      warnFraction={6500 / 8000}
      critFraction={7000 / 8000}
    />
  )
}

// ── FuelGauge ────────────────────────────────────────────────────────────────

export function FuelGauge({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v = signal?.v ?? 0
  // Fuel: low values are bad → invert fraction for colour logic
  const fraction = clamp(v / 100, 0, 1)
  // Colour: green → amber at ≤15% → red at ≤5%
  const lowWarn = 1 - 15 / 100   // fraction at which we're BELOW 15% threshold
  const lowCrit = 1 - 5 / 100    // fraction at which we're BELOW 5%
  // For fuel, critFraction is inverse: needle near 0 is dangerous
  // We handle colour manually: low fraction = danger
  let arcColour = '#22c55e'
  if (fraction <= 5 / 100) arcColour = '#ef4444'
  else if (fraction <= 15 / 100) arcColour = '#f59e0b'

  return (
    <GaugeBase
      fraction={fraction}
      status={status}
      label="Fuel"
      value={v.toFixed(0)}
      unit="%"
      arcColour={arcColour}
    />
  )
}

// ── BatteryGauge ─────────────────────────────────────────────────────────────

export function BatteryGauge({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v = signal?.v ?? 0
  const MIN = 9.0
  const MAX = 16.0
  const fraction = clamp((v - MIN) / (MAX - MIN), 0, 1)
  let arcColour = '#22c55e'
  if (v < 11.0 || v > 15.2) arcColour = '#ef4444'
  else if (v < 11.8 || v > 14.8) arcColour = '#f59e0b'
  return (
    <GaugeBase
      fraction={fraction}
      status={status}
      label="Battery"
      value={v.toFixed(1)}
      unit="V"
      arcColour={arcColour}
    />
  )
}

// ── TemperatureGauge ─────────────────────────────────────────────────────────

export function TemperatureGauge({ signal }: GaugeProps) {
  const status = signal?.st ?? 'STALE'
  const v = signal?.v ?? 0
  const MIN = 60
  const MAX = 130
  const fraction = clamp((v - MIN) / (MAX - MIN), 0, 1)
  return (
    <GaugeBase
      fraction={fraction}
      status={status}
      label="Temp"
      value={v.toFixed(0)}
      unit="°C"
      arcColour="#f97316"
      warnFraction={(105 - MIN) / (MAX - MIN)}
      critFraction={(115 - MIN) / (MAX - MIN)}
    />
  )
}
