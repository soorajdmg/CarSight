/**
 * The views shown between the two dials, picked by ViewSwitcher:
 *   Car        → VehicleInfoPanel
 *   Nav        → NavigationPanel (its own file), or an empty state
 *   Efficiency → EfficiencyPanel  (data from useFuelEfficiency)
 *   Music      → MediaPanel       (data from readMedia)
 */

import { useRef } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import type { SignalEntry } from '../hooks/useVehicleSocket'
import { C, MONO, SANS, STATUS } from './clusterTheme'
import { TANK_LITRES } from './clusterSignals'

// ── Shared bits ─────────────────────────────────────────────────────────────

const caps: CSSProperties = {
  fontFamily: MONO,
  fontSize: 11,
  letterSpacing: '0.14em',
  textTransform: 'uppercase',
  color: C.muted,
}

function Icon({ d, size = 28 }: { d: string; size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth={1.6}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  )
}

const ICON = {
  route: 'M6 19a2.5 2.5 0 1 0 0-.01M18 5a2.5 2.5 0 1 0 0-.01M8.5 19H15a3.5 3.5 0 0 0 0-7H9a3.5 3.5 0 0 1 0-7h6.5',
  music: 'M9 18V5l11-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM20 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z',
  wave: 'M3.5 10.5v3M7 7.5v9M10.5 4.5v15M14 8v8M17.5 6v12M21 10.5v3',
}

export function EmptyView({ icon, title, hint }: { icon: keyof typeof ICON; title: string; hint: string }) {
  return (
    <div
      data-testid="view-empty"
      style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 10, height: '100%', textAlign: 'center', padding: 16 }}
    >
      <span style={{ color: C.dim }}><Icon d={ICON[icon]} size={36} /></span>
      <div style={{ fontFamily: SANS, fontSize: 18, color: C.text }}>{title}</div>
      <div style={{ fontFamily: MONO, fontSize: 12, color: C.muted, maxWidth: 300, lineHeight: 1.5 }}>{hint}</div>
    </div>
  )
}

function fmtTime(sec?: number) {
  if (sec === undefined || !Number.isFinite(sec) || sec < 0) return '--:--'
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${String(s).padStart(2, '0')}`
}

// ── Music ───────────────────────────────────────────────────────────────────

/** Now-playing info, expected at `state.media` (e.g. relayed from the phone over BLE). */
export interface MediaInfo {
  title: string
  artist?: string
  album?: string
  positionSec?: number
  durationSec?: number
  playing?: boolean
  artworkUrl?: string
}

/** Reads `state.media` if the backend sends it; null otherwise. */
export function readMedia(state: unknown): MediaInfo | null {
  if (!state || typeof state !== 'object') return null
  const m = (state as Record<string, unknown>).media
  if (!m || typeof m !== 'object') return null
  return typeof (m as { title?: unknown }).title === 'string' ? (m as MediaInfo) : null
}

export function MediaPanel({ media }: { media: MediaInfo | null }) {
  if (!media) {
    return <EmptyView icon="music" title="Nothing playing" hint="Track info appears here when your phone is playing music." />
  }
  const pct =
    media.durationSec && media.positionSec !== undefined
      ? Math.max(0, Math.min(1, media.positionSec / media.durationSec))
      : 0

  return (
    <div data-testid="media-panel" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10, height: '100%', justifyContent: 'center' }}>
      <div
        style={{
          position: 'relative',
          width: 132,
          height: 132,
          borderRadius: 16,
          overflow: 'hidden',
          flexShrink: 0,
          background: `linear-gradient(145deg, ${C.surfaceEdge}, ${C.surface})`,
          border: `1px solid ${C.surfaceEdge}`,
          boxShadow: '0 12px 30px rgba(0,0,0,0.55)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: C.muted,
        }}
      >
        {media.artworkUrl ? (
          <img src={media.artworkUrl} alt="" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
        ) : (
          <Icon d={ICON.wave} size={44} />
        )}
        {media.playing === false && (
          <span style={{ ...caps, position: 'absolute', bottom: 8, left: 8, padding: '2px 6px', borderRadius: 6, background: 'rgba(0,0,0,0.7)', color: '#f5f5f7', fontSize: 10 }}>
            Paused
          </span>
        )}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 10, width: '100%', maxWidth: 260 }}>
        <span style={{ fontFamily: MONO, fontSize: 12, color: C.text, fontVariantNumeric: 'tabular-nums' }}>{fmtTime(media.positionSec)}</span>
        <span style={{ position: 'relative', flex: 1, height: 3, borderRadius: 2, background: C.track }}>
          <span style={{ position: 'absolute', inset: 0, width: `${pct * 100}%`, borderRadius: 2, background: C.text }} />
        </span>
        <span style={{ fontFamily: MONO, fontSize: 12, color: C.muted, fontVariantNumeric: 'tabular-nums' }}>{fmtTime(media.durationSec)}</span>
      </div>

      <div style={{ textAlign: 'center', width: '100%', minWidth: 0 }}>
        <div data-testid="media-title" style={{ fontFamily: MONO, fontSize: 17, color: C.text, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
          {media.title}
        </div>
        {media.artist && (
          <div data-testid="media-artist" style={{ marginTop: 4, fontFamily: MONO, fontSize: 13, color: C.muted, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
            {media.artist}
          </div>
        )}
      </div>
    </div>
  )
}

// ── Car info ────────────────────────────────────────────────────────────────

const STATUS_CHIP: Record<string, { text: string; colour: string }> = {
  LIVE: { text: 'LIVE', colour: STATUS.ok },
  SIMULATED: { text: 'SIM', colour: STATUS.sim },
  DEMO: { text: 'DEMO', colour: STATUS.demo },
  STALE: { text: 'STALE', colour: '#8e8e93' },
  FAULT: { text: 'FAULT', colour: STATUS.crit },
}

function Tile({ label, value, unit, chip, testId }: { label: string; value: ReactNode; unit?: string; chip?: { text: string; colour: string }; testId: string }) {
  return (
    <div
      data-testid={testId}
      style={{
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        gap: 6,
        minWidth: 0,
        padding: '10px 12px',
        borderRadius: 14,
        background: C.surface,
        border: `1px solid ${C.surfaceEdge}`,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
        <span style={{ ...caps, fontSize: 10 }}>{label}</span>
        {chip && (
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontFamily: MONO, fontSize: 9, fontWeight: 700, letterSpacing: '0.08em', color: chip.colour }}>
            <span aria-hidden="true" style={{ width: 5, height: 5, borderRadius: '50%', background: chip.colour }} />
            {chip.text}
          </span>
        )}
      </div>
      <div style={{ fontFamily: SANS, fontSize: 22, fontWeight: 400, color: C.text, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
        {value}
        {unit && <span style={{ fontFamily: MONO, fontSize: 12, color: C.muted }}> {unit}</span>}
      </div>
    </div>
  )
}

const FEED_KEYS = ['speed', 'rpm', 'engine_temp', 'battery', 'fuel']

interface VehicleInfoProps {
  signals: Record<string, SignalEntry | undefined>
  bleConnected: boolean
  warningCount: number
}

export function VehicleInfoPanel({ signals, bleConnected, warningCount }: VehicleInfoProps) {
  const read = (key: string, digits: number) => {
    const s = signals[key]
    const bad = !s || s.st === 'STALE' || s.st === 'FAULT' || s.v === null || s.v === undefined
    return {
      value: bad ? '--' : (s.v as number).toFixed(digits),
      chip: STATUS_CHIP[s?.st ?? 'STALE'] ?? { text: s?.st ?? '', colour: '#8e8e93' },
    }
  }
  const temp = read('engine_temp', 0)
  const batt = read('battery', 1)
  const fuel = read('fuel', 0)
  const live = FEED_KEYS.filter(k => {
    const st = signals[k]?.st
    return st === 'LIVE' || st === 'SIMULATED' || st === 'DEMO'
  }).length

  return (
    <div
      data-testid="vehicle-info-panel"
      style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gridAutoRows: '1fr', gap: 8, height: '100%' }}
    >
      <Tile testId="info-engine-temp" label="Engine" value={temp.value} unit="°C" chip={temp.chip} />
      <Tile testId="info-battery" label="Battery" value={batt.value} unit="V" chip={batt.chip} />
      <Tile testId="info-fuel" label="Fuel" value={fuel.value} unit="%" chip={fuel.chip} />
      <Tile
        testId="info-phone"
        label="Phone"
        value={bleConnected ? 'Linked' : 'Not linked'}
        chip={bleConnected ? { text: 'BLE', colour: STATUS.ble } : { text: 'OFF', colour: '#8e8e93' }}
      />
      <Tile
        testId="info-warnings"
        label="Warnings"
        value={warningCount === 0 ? 'All clear' : warningCount}
        chip={warningCount === 0 ? { text: 'OK', colour: STATUS.ok } : { text: 'ACTIVE', colour: STATUS.warn }}
      />
      <Tile testId="info-feed" label="Sensors" value={`${live}/${FEED_KEYS.length}`} unit="live" />
    </div>
  )
}

// ── Fuel efficiency ─────────────────────────────────────────────────────────

export interface FuelEfficiency {
  ready: boolean
  /** km covered since the fuel baseline was taken */
  distanceKm: number
  usedL: number
  lPer100: number | null
  kmPerL: number | null
  rangeKm: number | null
}

const MIN_KM = 1      // need at least this distance…
const MIN_L = 0.05    // …and this much fuel used before showing a figure

/**
 * Trip fuel economy from the fuel-level signal and the trip distance.
 * Takes a baseline at the first valid fuel reading, and again after a refuel.
 * Call it in App so it keeps counting while another view is showing.
 */
export function useFuelEfficiency(fuelPct: number | null, tripDistanceKm: number): FuelEfficiency {
  const base = useRef<{ fuel: number; dist: number } | null>(null)

  if (fuelPct !== null && (!base.current || fuelPct > base.current.fuel + 2)) {
    base.current = { fuel: fuelPct, dist: tripDistanceKm }
  }

  const b = base.current
  if (!b || fuelPct === null) {
    return { ready: false, distanceKm: 0, usedL: 0, lPer100: null, kmPerL: null, rangeKm: null }
  }
  const distanceKm = Math.max(0, tripDistanceKm - b.dist)
  const usedL = (Math.max(0, b.fuel - fuelPct) / 100) * TANK_LITRES
  const ready = distanceKm >= MIN_KM && usedL >= MIN_L
  const lPer100 = ready ? (usedL / distanceKm) * 100 : null
  return {
    ready,
    distanceKm,
    usedL,
    lPer100,
    kmPerL: ready ? distanceKm / usedL : null,
    rangeKm: lPer100 ? ((fuelPct / 100) * TANK_LITRES / lPer100) * 100 : null,
  }
}

export function EfficiencyPanel({ eff, avgSpeedKmh }: { eff: FuelEfficiency; avgSpeedKmh: number }) {
  const stat = (label: string, value: string, unit: string, testId: string) => (
    <div data-testid={testId} style={{ textAlign: 'center', minWidth: 0 }}>
      <div style={{ ...caps, fontSize: 10 }}>{label}</div>
      <div style={{ marginTop: 4, fontFamily: SANS, fontSize: 20, color: C.text, fontVariantNumeric: 'tabular-nums' }}>
        {value}<span style={{ fontFamily: MONO, fontSize: 11, color: C.muted }}> {unit}</span>
      </div>
    </div>
  )

  return (
    <div data-testid="efficiency-panel" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 16, height: '100%' }}>
      <div style={{ textAlign: 'center' }}>
        <div style={caps}>Trip average</div>
        <div data-testid="eff-l100" style={{ fontFamily: SANS, fontSize: 56, fontWeight: 300, lineHeight: 1.05, letterSpacing: '-0.02em', color: eff.ready ? STATUS.ok : C.muted, fontVariantNumeric: 'tabular-nums' }}>
          {eff.lPer100 !== null ? eff.lPer100.toFixed(1) : '--'}
        </div>
        <div style={{ fontFamily: MONO, fontSize: 12, color: C.muted }}>
          {eff.ready ? `L/100 km · ${eff.kmPerL!.toFixed(1)} km/L` : `Measuring — needs ${MIN_KM} km and a fuel-level drop`}
        </div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 8, width: '100%', paddingTop: 12, borderTop: `1px solid ${C.surfaceEdge}` }}>
        {stat('Fuel used', eff.usedL.toFixed(1), 'L', 'eff-used')}
        {stat('Est. range', eff.rangeKm !== null ? eff.rangeKm.toFixed(0) : '--', 'km', 'eff-range')}
        {stat('Avg speed', avgSpeedKmh.toFixed(0), 'km/h', 'eff-avg')}
      </div>
    </div>
  )
}
