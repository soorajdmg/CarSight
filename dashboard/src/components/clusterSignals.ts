/**
 * Which backend data drives the cluster's extra lights and views.
 *
 * EDIT THIS FILE to match your backend. Nothing here is invented data:
 * a light stays dark unless a listed signal is on or a listed warning is active.
 *
 * - signalKeys: keys in `state.signals`. The light is on when the signal is
 *   LIVE / SIMULATED / DEMO and its value is > 0.
 * - warningIds: ids in `state.warnings`. An active one lights the telltale in
 *   that warning's level colour (critical = red, warning = amber).
 */

import type { ActiveWarning, SignalEntry } from '../hooks/useVehicleSocket'

export type TelltaleIcon =
  | 'steering' | 'airbag' | 'abs' | 'tpms' | 'parking-brake'
  | 'seatbelt' | 'auto-headlights' | 'auto-start-stop' | 'lane-assist' | 'traction'

export interface TelltaleDef {
  id: TelltaleIcon
  label: string
  side: 'left' | 'right'
  /** Colour when lit by a signal (status lights green/blue, faults amber/red) */
  colour: string
  signalKeys?: string[]
  warningIds?: string[]
}

const GREEN = '#30d158'
const AMBER = '#ff9f0a'
const RED = '#ff453a'

export const TELLTALES: TelltaleDef[] = [
  // Left of the clock — fault / safety lamps
  { id: 'steering',      label: 'Power steering', side: 'left', colour: AMBER, signalKeys: ['eps_fault'],     warningIds: ['eps_fault', 'steering_fault', 'power_steering'] },
  { id: 'airbag',        label: 'Airbag',         side: 'left', colour: RED,   signalKeys: ['airbag_fault'],  warningIds: ['airbag', 'airbag_fault', 'srs_fault'] },
  { id: 'abs',           label: 'ABS',            side: 'left', colour: AMBER, signalKeys: ['abs_fault'],     warningIds: ['abs', 'abs_fault'] },
  { id: 'tpms',          label: 'Tyre pressure',  side: 'left', colour: AMBER, signalKeys: ['tpms'],          warningIds: ['low_tyre_pressure', 'tyre_pressure', 'tpms'] },
  { id: 'parking-brake', label: 'Parking brake',  side: 'left', colour: RED,   signalKeys: ['parking_brake'], warningIds: ['parking_brake', 'handbrake'] },
  // Right of the clock — occupant + driver-assist lamps
  { id: 'seatbelt',        label: 'Seatbelt',         side: 'right', colour: RED,   signalKeys: ['seatbelt_unfastened'], warningIds: ['seatbelt', 'seatbelt_unfastened'] },
  { id: 'auto-headlights', label: 'Headlights',       side: 'right', colour: GREEN, signalKeys: ['headlights', 'low_beam', 'auto_headlights'] },
  { id: 'auto-start-stop', label: 'Auto start-stop',  side: 'right', colour: GREEN, signalKeys: ['auto_start_stop'] },
  { id: 'lane-assist',     label: 'Lane assist',      side: 'right', colour: GREEN, signalKeys: ['lane_assist'] },
  { id: 'traction',        label: 'Traction control', side: 'right', colour: AMBER, signalKeys: ['traction_control', 'esc_active'], warningIds: ['traction_control', 'esc'] },
]

/** Turn-signal keys in `state.signals` (value > 0 = on). The cluster does the blinking. */
export const TURN_SIGNAL_KEYS = {
  left: ['turn_left', 'indicator_left'],
  right: ['turn_right', 'indicator_right'],
  hazard: ['hazard', 'hazards'],
}

/** Usable fuel-tank size, used to turn fuel % into litres for the efficiency view. */
export const TANK_LITRES = 40

// ── Helpers ─────────────────────────────────────────────────────────────────

const ACTIVE_STATUSES = new Set(['LIVE', 'SIMULATED', 'DEMO'])

export function signalOn(signals: Record<string, SignalEntry | undefined>, keys: string[] = []) {
  return keys.some(k => {
    const s = signals[k]
    return !!s && ACTIVE_STATUSES.has(s.st) && (s.v ?? 0) > 0
  })
}

const LEVEL_COLOUR: Record<string, string> = { critical: RED, warning: AMBER, info: '#64d2ff' }
const LEVEL_ORDER: Record<string, number> = { critical: 0, warning: 1, info: 2 }

export type TelltaleState = { on: false } | { on: true; colour: string }

export function resolveTelltale(
  def: TelltaleDef,
  signals: Record<string, SignalEntry | undefined>,
  warnings: ActiveWarning[],
): TelltaleState {
  const ids = def.warningIds ?? []
  const hit = warnings
    .filter(w => ids.includes(w.id))
    .sort((a, b) => (LEVEL_ORDER[a.level] ?? 9) - (LEVEL_ORDER[b.level] ?? 9))[0]
  if (hit) return { on: true, colour: LEVEL_COLOUR[hit.level] ?? def.colour }
  if (signalOn(signals, def.signalKeys)) return { on: true, colour: def.colour }
  return { on: false }
}
