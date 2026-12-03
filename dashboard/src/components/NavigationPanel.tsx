/**
 * NavigationPanel — shows manoeuvre icon, distance, street name.
 * Hidden when no active instruction.
 */

import type { NavInstruction } from '../hooks/useVehicleSocket'

const MANOEUVRE_ICONS: Record<string, string> = {
  straight:      '↑',
  left:          '←',
  right:         '→',
  'slight-left': '↖',
  'slight-right':'↗',
  'U-turn':      '↩',
  roundabout:    '⟳',
  arrive:        '⬛',
}

interface Props {
  nav?: NavInstruction | null
}

export function NavigationPanel({ nav }: Props) {
  if (!nav || nav.manoeuvre === 'clear') return null

  const icon = MANOEUVRE_ICONS[nav.manoeuvre] ?? '•'
  const distText =
    nav.distance_m >= 1000
      ? `${(nav.distance_m / 1000).toFixed(1)} km`
      : `${nav.distance_m} m`

  return (
    <div
      data-testid="navigation-panel"
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        background: '#0f172a',
        border: '1px solid #334155',
        borderRadius: 8,
        padding: '8px 16px',
      }}
    >
      <span
        data-testid="nav-icon"
        data-manoeuvre={nav.manoeuvre}
        style={{ fontSize: 32, lineHeight: 1 }}
      >
        {icon}
      </span>
      <div>
        <div
          data-testid="nav-distance"
          style={{ fontSize: 20, fontWeight: 700, color: '#f1f5f9' }}
        >
          {distText}
        </div>
        <div
          data-testid="nav-street"
          style={{ fontSize: 13, color: '#94a3b8' }}
        >
          {nav.street}
        </div>
      </div>
    </div>
  )
}
