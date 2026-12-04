/**
 * TripPanel — distance, duration, avg speed, max speed.
 * Laid out as the cluster's bottom stat row (label over value, thin dividers).
 */

import type { CSSProperties } from 'react'
import { C, MONO, SANS } from './clusterTheme'

export interface TripData {
  distanceKm: number
  durationSec: number
  avgSpeedKmh: number
  maxSpeedKmh: number
}

interface Props {
  trip: TripData
}

function formatDuration(sec: number) {
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  const s = Math.floor(sec % 60)
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  return `${m}:${String(s).padStart(2, '0')}`
}

const cell = (first: boolean): CSSProperties => ({
  textAlign: 'center',
  padding: '0 4px',
  minWidth: 0,
  borderLeft: first ? 'none' : `1px solid ${C.surfaceEdge}`,
})

const labelStyle: CSSProperties = {
  fontFamily: MONO,
  fontSize: 9,
  letterSpacing: '0.1em',
  color: C.muted,
  whiteSpace: 'nowrap',
}

const valueStyle: CSSProperties = {
  marginTop: 4,
  fontFamily: SANS,
  fontSize: 16,
  fontWeight: 400,
  color: C.text,
  fontVariantNumeric: 'tabular-nums',
  whiteSpace: 'nowrap',
}

const unitStyle: CSSProperties = {
  fontFamily: MONO,
  fontSize: 10,
  color: C.muted,
}

export function TripPanel({ trip }: Props) {
  return (
    <div
      data-testid="trip-panel"
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
        alignItems: 'center',
        flex: 1,
        minWidth: 0,
      }}
    >
      <div style={cell(true)}>
        <div style={labelStyle}>DISTANCE</div>
        <div data-testid="trip-distance" style={valueStyle}>
          {trip.distanceKm.toFixed(2)}<span style={unitStyle}> km</span>
        </div>
      </div>
      <div style={cell(false)}>
        <div style={labelStyle}>DURATION</div>
        <div data-testid="trip-duration" style={valueStyle}>
          {formatDuration(trip.durationSec)}
        </div>
      </div>
      <div style={cell(false)}>
        <div style={labelStyle}>AVG SPEED</div>
        <div data-testid="trip-avg" style={valueStyle}>
          {trip.avgSpeedKmh.toFixed(0)}<span style={unitStyle}> km/h</span>
        </div>
      </div>
      <div style={cell(false)}>
        <div style={labelStyle}>MAX SPEED</div>
        <div data-testid="trip-max" style={valueStyle}>
          {trip.maxSpeedKmh.toFixed(0)}<span style={unitStyle}> km/h</span>
        </div>
      </div>
    </div>
  )
}