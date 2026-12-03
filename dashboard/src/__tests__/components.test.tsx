/**
 * T-07-01 to T-07-05 acceptance tests for all dashboard UI components.
 */

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { BatteryGauge, FuelGauge, Speedometer, Tachometer, TemperatureGauge } from '../components/Gauges'
import { WarningPanel } from '../components/WarningPanel'
import { NavigationPanel } from '../components/NavigationPanel'
import { DiagnosticsScreen } from '../components/DiagnosticsScreen'
import { TripPanel } from '../components/TripPanel'
import type { ActiveWarning, SignalEntry } from '../hooks/useVehicleSocket'

function liveSignal(v: number): SignalEntry {
  return { v, u: '', st: 'LIVE', age: 0 }
}
function simSignal(v: number): SignalEntry {
  return { v, u: '', st: 'SIMULATED', age: 0 }
}
function staleSignal(): SignalEntry {
  return { v: 0, u: '', st: 'STALE', age: 9999 }
}
function faultSignal(): SignalEntry {
  return { v: 0, u: '', st: 'FAULT', age: 0 }
}

// ── Speedometer ─────────────────────────────────────────────────────────────

describe('Speedometer', () => {
  it('shows value and unit when LIVE', () => {
    render(<Speedometer signal={liveSignal(64)} />)
    expect(screen.getByText('64')).toBeTruthy()
    expect(screen.getByText('km/h')).toBeTruthy()
  })

  it('shows -- when STALE', () => {
    render(<Speedometer signal={staleSignal()} />)
    expect(screen.getByText('--')).toBeTruthy()
  })

  it('shows -- when FAULT', () => {
    render(<Speedometer signal={faultSignal()} />)
    expect(screen.getByText('--')).toBeTruthy()
  })

  it('shows SIM badge when SIMULATED', () => {
    render(<Speedometer signal={simSignal(64)} />)
    expect(screen.getByText('SIM')).toBeTruthy()
  })

  it('shows -- when signal is undefined', () => {
    render(<Speedometer />)
    expect(screen.getByText('--')).toBeTruthy()
  })
})

// ── Tachometer ──────────────────────────────────────────────────────────────

describe('Tachometer', () => {
  it('renders RPM label', () => {
    render(<Tachometer signal={liveSignal(3200)} />)
    // The gauge renders "RPM" in both the unit field and the label — use getAllBy
    expect(screen.getAllByText('RPM').length).toBeGreaterThanOrEqual(1)
  })
})

// ── FuelGauge ───────────────────────────────────────────────────────────────

describe('FuelGauge', () => {
  it('shows percentage value', () => {
    render(<FuelGauge signal={liveSignal(42)} />)
    expect(screen.getByText('42')).toBeTruthy()
    expect(screen.getByText('%')).toBeTruthy()
  })

  it('shows -- when STALE', () => {
    render(<FuelGauge signal={staleSignal()} />)
    expect(screen.getByText('--')).toBeTruthy()
  })
})

// ── BatteryGauge ─────────────────────────────────────────────────────────────

describe('BatteryGauge', () => {
  it('shows voltage', () => {
    render(<BatteryGauge signal={liveSignal(12.6)} />)
    expect(screen.getByText('12.6')).toBeTruthy()
    expect(screen.getByText('V')).toBeTruthy()
  })
})

// ── TemperatureGauge ──────────────────────────────────────────────────────────

describe('TemperatureGauge', () => {
  it('shows temperature', () => {
    render(<TemperatureGauge signal={liveSignal(88)} />)
    expect(screen.getByText('88')).toBeTruthy()
    expect(screen.getByText('°C')).toBeTruthy()
  })
})

// ── WarningPanel ─────────────────────────────────────────────────────────────

describe('WarningPanel', () => {
  it('renders nothing when no warnings', () => {
    const { container } = render(<WarningPanel warnings={[]} onAck={vi.fn()} />)
    expect(container.firstChild).toBeNull()
  })

  it('renders active warnings', () => {
    const warnings: ActiveWarning[] = [
      { id: 'FUEL_LOW', level: 'warning', latched: false },
    ]
    render(<WarningPanel warnings={warnings} onAck={vi.fn()} />)
    expect(screen.getByTestId('warning-FUEL_LOW')).toBeTruthy()
  })

  it('sorts critical before warning before info', () => {
    const warnings: ActiveWarning[] = [
      { id: 'OVERSPEED', level: 'info', latched: false },
      { id: 'FUEL_LOW', level: 'warning', latched: false },
      { id: 'BATT_LOW', level: 'critical', latched: true },
    ]
    render(<WarningPanel warnings={warnings} onAck={vi.fn()} />)
    const panel = screen.getByTestId('warning-panel')
    // Check text order: BATT LOW (critical) first, FUEL LOW (warning) second, OVERSPEED (info) third
    const text = panel.textContent ?? ''
    const critIdx = text.indexOf('BATT LOW')
    const warnIdx = text.indexOf('FUEL LOW')
    const infoIdx = text.indexOf('OVERSPEED')
    expect(critIdx).toBeLessThan(warnIdx)
    expect(warnIdx).toBeLessThan(infoIdx)
  })

  it('shows ACK button for latched warnings', () => {
    const warnings: ActiveWarning[] = [
      { id: 'BATT_LOW', level: 'critical', latched: true },
    ]
    render(<WarningPanel warnings={warnings} onAck={vi.fn()} />)
    expect(screen.getByTestId('ack-BATT_LOW')).toBeTruthy()
  })

  it('calls onAck with correct id when ACK clicked', async () => {
    const onAck = vi.fn()
    const warnings: ActiveWarning[] = [
      { id: 'BATT_LOW', level: 'critical', latched: true },
    ]
    render(<WarningPanel warnings={warnings} onAck={onAck} />)
    await userEvent.click(screen.getByTestId('ack-BATT_LOW'))
    expect(onAck).toHaveBeenCalledWith('BATT_LOW')
  })
})

// ── NavigationPanel ──────────────────────────────────────────────────────────

describe('NavigationPanel', () => {
  it('renders nothing when nav is null', () => {
    const { container } = render(<NavigationPanel nav={null} />)
    expect(container.firstChild).toBeNull()
  })

  it('renders nothing when manoeuvre is clear', () => {
    const { container } = render(
      <NavigationPanel nav={{ manoeuvre: 'clear', distance_m: 0, street: '' }} />,
    )
    expect(container.firstChild).toBeNull()
  })

  it('shows correct icon and text for left turn', () => {
    render(
      <NavigationPanel
        nav={{ manoeuvre: 'left', distance_m: 350, street: 'MG Road' }}
      />,
    )
    expect(screen.getByTestId('nav-icon').getAttribute('data-manoeuvre')).toBe('left')
    expect(screen.getByText('←')).toBeTruthy()
    expect(screen.getByTestId('nav-distance').textContent).toBe('350 m')
    expect(screen.getByTestId('nav-street').textContent).toBe('MG Road')
  })

  it('formats distance in km when ≥ 1000 m', () => {
    render(
      <NavigationPanel
        nav={{ manoeuvre: 'right', distance_m: 2500, street: 'Main St' }}
      />,
    )
    expect(screen.getByTestId('nav-distance').textContent).toBe('2.5 km')
  })
})

// ── DiagnosticsScreen ────────────────────────────────────────────────────────

describe('DiagnosticsScreen', () => {
  it('shows screen when backendReady is false', () => {
    render(
      <DiagnosticsScreen
        results={[{ subsystem: 'SPI/ADC', passed: true }]}
        backendReady={false}
      />,
    )
    expect(screen.getByTestId('diagnostics-screen')).toBeTruthy()
  })

  it('hides screen when backendReady is true', () => {
    const { container } = render(
      <DiagnosticsScreen results={[]} backendReady={true} />,
    )
    expect(container.firstChild).toBeNull()
  })

  it('shows pass/fail per subsystem', () => {
    render(
      <DiagnosticsScreen
        results={[
          { subsystem: 'SPI/ADC', passed: true },
          { subsystem: 'BlueZ', passed: false },
        ]}
        backendReady={false}
      />,
    )
    expect(screen.getByTestId('diag-SPI/ADC')).toBeTruthy()
    expect(screen.getByTestId('diag-BlueZ')).toBeTruthy()
    expect(screen.getByText('✓ PASS')).toBeTruthy()
    expect(screen.getByText('✗ FAIL')).toBeTruthy()
  })
})

// ── TripPanel ────────────────────────────────────────────────────────────────

describe('TripPanel', () => {
  it('renders trip data correctly', () => {
    render(
      <TripPanel
        trip={{ distanceKm: 12.34, durationSec: 3661, avgSpeedKmh: 55, maxSpeedKmh: 110 }}
      />,
    )
    expect(screen.getByTestId('trip-distance').textContent).toContain('12.34')
    expect(screen.getByTestId('trip-avg').textContent).toContain('55')
    expect(screen.getByTestId('trip-max').textContent).toContain('110')
  })
})
