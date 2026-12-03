/**
 * WarningPanel — lists active warnings sorted by severity (critical first).
 * Acknowledge button sends ack_warning command.
 */

import type { ActiveWarning } from '../hooks/useVehicleSocket'

const LEVEL_ORDER: Record<string, number> = { critical: 0, warning: 1, info: 2 }

const LEVEL_COLOUR: Record<string, string> = {
  critical: '#ef4444',
  warning:  '#f59e0b',
  info:     '#38bdf8',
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
        background: '#0f172a',
        border: '1px solid #334155',
        borderRadius: 8,
        padding: '8px 12px',
        minWidth: 220,
      }}
    >
      {sorted.map(w => (
        <div
          key={w.id}
          data-testid={`warning-${w.id}`}
          data-level={w.level}
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 8,
            padding: '4px 0',
            color: LEVEL_COLOUR[w.level] ?? '#f1f5f9',
          }}
        >
          <span style={{ fontWeight: w.level === 'critical' ? 700 : 400 }}>
            {w.id.replace(/_/g, ' ')}
          </span>
          {w.latched && (
            <button
              data-testid={`ack-${w.id}`}
              onClick={() => onAck(w.id)}
              style={{
                fontSize: 10,
                padding: '2px 6px',
                background: '#1e293b',
                border: `1px solid ${LEVEL_COLOUR[w.level]}`,
                color: LEVEL_COLOUR[w.level],
                borderRadius: 4,
                cursor: 'pointer',
              }}
            >
              ACK
            </button>
          )}
        </div>
      ))}
    </div>
  )
}
