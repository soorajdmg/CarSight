/**
 * NavigationPanel — shows manoeuvre icon, distance, street name.
 * Hidden when no active instruction.
 * Laid out as the large turn-by-turn view in the centre of the cluster.
 */

import type { NavInstruction } from '../hooks/useVehicleSocket'
import { C, MONO, SANS } from './clusterTheme'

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

const GREEN = '#30d158'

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
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 14,
        height: '100%',
        minWidth: 0,
        textAlign: 'center',
      }}
    >
      <span
        data-testid="nav-icon"
        data-manoeuvre={nav.manoeuvre}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
          width: 96,
          height: 96,
          flexShrink: 0,
          borderRadius: 28,
          fontSize: 52,
          fontWeight: 700,
          lineHeight: 1,
          color: GREEN,
          background: 'radial-gradient(circle at 50% 35%, rgba(48,209,88,0.2), rgba(48,209,88,0.04) 75%)',
          border: '1px solid rgba(48,209,88,0.45)',
          boxShadow: '0 0 28px rgba(48,209,88,0.3), inset 0 0 14px rgba(48,209,88,0.16)',
          textShadow: '0 0 12px rgba(48,209,88,0.8)',
        }}
      >
        {icon}
      </span>
      <div style={{ minWidth: 0, maxWidth: '100%' }}>
        <div
          data-testid="nav-distance"
          style={{
            fontFamily: SANS,
            fontSize: 44,
            fontWeight: 300,
            letterSpacing: '-0.02em',
            lineHeight: 1.05,
            color: C.text,
            fontVariantNumeric: 'tabular-nums',
          }}
        >
          {distText}
        </div>
        <div
          data-testid="nav-street"
          style={{
            marginTop: 6,
            fontFamily: MONO,
            fontSize: 14,
            color: C.muted,
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
          }}
        >
          {nav.street}
        </div>
      </div>
    </div>
  )
}
