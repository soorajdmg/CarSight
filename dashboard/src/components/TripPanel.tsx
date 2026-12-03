/**
 * TripPanel — distance, duration, avg speed, max speed.
 */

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

export function TripPanel({ trip }: Props) {
  return (
    <div
      data-testid="trip-panel"
      style={{
        display: 'grid',
        gridTemplateColumns: '1fr 1fr',
        gap: 8,
        background: '#0f172a',
        border: '1px solid #334155',
        borderRadius: 8,
        padding: 12,
      }}
    >
      <div>
        <div style={{ fontSize: 10, color: '#64748b' }}>DISTANCE</div>
        <div data-testid="trip-distance" style={{ color: '#f1f5f9' }}>
          {trip.distanceKm.toFixed(2)} km
        </div>
      </div>
      <div>
        <div style={{ fontSize: 10, color: '#64748b' }}>DURATION</div>
        <div data-testid="trip-duration" style={{ color: '#f1f5f9' }}>
          {formatDuration(trip.durationSec)}
        </div>
      </div>
      <div>
        <div style={{ fontSize: 10, color: '#64748b' }}>AVG SPEED</div>
        <div data-testid="trip-avg" style={{ color: '#f1f5f9' }}>
          {trip.avgSpeedKmh.toFixed(0)} km/h
        </div>
      </div>
      <div>
        <div style={{ fontSize: 10, color: '#64748b' }}>MAX SPEED</div>
        <div data-testid="trip-max" style={{ color: '#f1f5f9' }}>
          {trip.maxSpeedKmh.toFixed(0)} km/h
        </div>
      </div>
    </div>
  )
}
