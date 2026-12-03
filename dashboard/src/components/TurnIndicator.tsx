/**
 * TurnIndicator — the green turn-signal lamp either side of the view switcher.
 * The backend only needs to say "on"; the lamp does the blinking itself
 * (steady when the viewer prefers reduced motion).
 */

import { C } from './clusterTheme'

const GREEN = '#30d158'
const BLINK_CSS = `
@keyframes cs-blink { 0%, 55% { opacity: 1 } 56%, 100% { opacity: 0.18 } }
@media (prefers-reduced-motion: reduce) { .cs-blink { animation: none !important } }
`

interface Props {
  side: 'left' | 'right'
  on: boolean
}

export function TurnIndicator({ side, on }: Props) {
  return (
    <span
      data-testid={`indicator-${side}`}
      data-on={on}
      role="img"
      aria-label={`${side === 'left' ? 'Left' : 'Right'} indicator: ${on ? 'on' : 'off'}`}
      style={{
        position: 'relative',
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        width: 56,
        height: 56,
        flexShrink: 0,
        borderRadius: '50%',
        background: on
          ? 'radial-gradient(circle at 50% 40%, rgba(48,209,88,0.22), rgba(48,209,88,0.04) 72%)'
          : `radial-gradient(circle at 50% 35%, ${C.surfaceEdge}, ${C.surface})`,
        border: `1px solid ${on ? 'rgba(48,209,88,0.5)' : C.shellEdge}`,
        boxShadow: on
          ? '0 0 22px rgba(48,209,88,0.35), inset 0 0 10px rgba(48,209,88,0.18)'
          : 'inset 0 1px 0 rgba(255,255,255,0.05), 0 2px 8px rgba(0,0,0,0.4)',
      }}
    >
      {on && <style>{BLINK_CSS}</style>}
      <svg
        viewBox="0 0 24 24"
        width={26}
        height={26}
        aria-hidden="true"
        className={on ? 'cs-blink' : undefined}
        style={{
          transform: side === 'right' ? 'scaleX(-1)' : undefined,
          animation: on ? 'cs-blink 0.7s steps(1, end) infinite' : undefined,
          filter: on ? 'drop-shadow(0 0 6px rgba(48,209,88,0.9))' : undefined,
        }}
      >
        <path d="M2.5 12l8.5-7.5v4.6H21.5v5.8H11v4.6z" style={{ fill: on ? GREEN : C.dim }} />
      </svg>
    </span>
  )
}
