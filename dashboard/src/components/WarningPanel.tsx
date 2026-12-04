/**
 * WarningPanel — lists active warnings sorted by severity (critical first).
 * Acknowledge button sends ack_warning command.
 */

import type { ActiveWarning } from '../hooks/useVehicleSocket'
import { MONO } from './clusterTheme'

const LEVEL_ORDER: Record<string, number> = { critical: 0, warning: 1, info: 2 }

const LEVEL_COLOUR: Record<string, string> = {
  critical: '#ff453a',
  warning:  '#ff9f0a',
  info:     '#64d2ff',
}

interface Props {
  warnings: ActiveWarning[]
  onAck: (id: string) => void
}

export function WarningPanel({ warnings, onAck }: Props) {
  if (warnings.length === 0) return null

  const sorted = [...warnings].sort(
    (a, b) => (LEVEL_ORDER[a.level] ?? 9) - (LEVEL_ORDER[b.level] ?? 9),
  )

  return (
    <div
      data-testid="warning-panel"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        minWidth: 0,
      }}
    >
      {sorted.map(w => {
        const col = LEVEL_COLOUR[w.level] ?? '#f5f5f7'
        return (
          <div
            key={w.id}
            data-testid={`warning-${w.id}`}
            data-level={w.level}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 8,
              minHeight: 36,
              padding: '3px 3px 3px 10px',
              borderRadius: 10,
              boxSizing: 'border-box',
              background: `${col}1a`,
              border: `1px solid ${col}59`,
              color: col,
            }}
          >
            <span style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
              <span
                aria-hidden="true"
                style={{
                  width: 8,
                  height: 8,
                  borderRadius: '50%',
                  background: col,
                  boxShadow: `0 0 10px ${col}`,
                  flexShrink: 0,
                }}
              />
              <span
                style={{
                  fontWeight: w.level === 'critical' ? 700 : 400,
                  fontFamily: MONO,
                  fontSize: 11,
                  letterSpacing: '0.06em',
                  textTransform: 'uppercase',
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                }}
              >
                {w.id.replace(/_/g, ' ')}
              </span>
            </span>
            {w.latched && (
              <button
                data-testid={`ack-${w.id}`}
                onClick={() => onAck(w.id)}
                style={{
                  minHeight: 30,
                  minWidth: 50,
                  padding: '0 10px',
                  fontFamily: MONO,
                  fontSize: 10,
                  fontWeight: 700,
                  letterSpacing: '0.12em',
                  background: `${col}26`,
                  border: `1px solid ${col}`,
                  color: col,
                  borderRadius: 8,
                  cursor: 'pointer',
                  flexShrink: 0,
                }}
              >
                ACK
              </button>
            )}
          </div>
        )
      })}
    </div>
  )
}