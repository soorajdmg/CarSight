/**
 * TelltaleBar — the row of warning / status lamps across the top of the
 * cluster, five each side of the clock. Lamps are indicators, not controls.
 *
 * Laid over the StatusBar (pointer-events: none), so StatusBar keeps its
 * props and test ids and its theme button stays clickable.
 */

import type { ReactNode } from 'react'
import type { ActiveWarning, SignalEntry } from '../hooks/useVehicleSocket'
import { C, MONO } from './clusterTheme'
import { TELLTALES, resolveTelltale, type TelltaleIcon } from './clusterSignals'

const ICONS: Record<TelltaleIcon, ReactNode> = {
  steering: (
    <>
      <circle cx={10} cy={12} r={7} />
      <circle cx={10} cy={12} r={2} />
      <path d="M3.3 10.6h4.8M12 10.6h4.7M10 14v4.8M21.2 7v6.2" />
      <circle cx={21.2} cy={17} r={0.9} fill="currentColor" stroke="none" />
    </>
  ),
  airbag: (
    <>
      <circle cx={7} cy={4.8} r={2.1} />
      <path d="M6 9v6.2h4.6l2.2 5.8M4 20.5l2-5.3" />
      <circle cx={17.2} cy={9.6} r={4.3} />
    </>
  ),
  abs: (
    <>
      <circle cx={12} cy={12} r={7.4} />
      <path d="M3.2 6.6a10.5 10.5 0 0 0 0 10.8M20.8 6.6a10.5 10.5 0 0 1 0 10.8" />
      <text x={12} y={14.3} textAnchor="middle" fontSize={6.2} fontWeight={700} fill="currentColor" stroke="none" style={{ fontFamily: MONO }}>ABS</text>
    </>
  ),
  tpms: (
    <>
      <path d="M6.2 4.5c-2.6 3.6-2.6 9.7 0 13.3h11.6c2.6-3.6 2.6-9.7 0-13.3" />
      <path d="M12 8v4.8M4.5 21h2.2M8.8 21h2.2M13 21h2.2M17.3 21h2.2" />
      <circle cx={12} cy={15.4} r={0.9} fill="currentColor" stroke="none" />
    </>
  ),
  'parking-brake': (
    <>
      <circle cx={12} cy={12} r={7.4} />
      <path d="M3.2 6.6a10.5 10.5 0 0 0 0 10.8M20.8 6.6a10.5 10.5 0 0 1 0 10.8" />
      <text x={12} y={15.2} textAnchor="middle" fontSize={9} fontWeight={700} fill="currentColor" stroke="none" style={{ fontFamily: MONO }}>P</text>
    </>
  ),
  seatbelt: (
    <>
      <circle cx={12} cy={4.6} r={2.1} />
      <path d="M7.6 21v-7a4.4 4.4 0 0 1 8.8 0v7M8.2 11l8.2 8.6" />
    </>
  ),
  'auto-headlights': (
    <>
      <path d="M12.8 5.6c4.7 0 8.2 2.9 8.2 6.4s-3.5 6.4-8.2 6.4z" />
      <path d="M3 8.2h6.4M3 12h6.4M3 15.8h6.4" />
      <text x={16.6} y={14.6} textAnchor="middle" fontSize={7.2} fontWeight={700} fill="currentColor" stroke="none" style={{ fontFamily: MONO }}>A</text>
    </>
  ),
  'auto-start-stop': (
    <>
      <path d="M19.2 12a7.2 7.2 0 1 1-2.1-5.1" />
      <path d="M17.6 3.4v3.9h-3.9" />
      <text x={12} y={15} textAnchor="middle" fontSize={8} fontWeight={700} fill="currentColor" stroke="none" style={{ fontFamily: MONO }}>A</text>
    </>
  ),
  'lane-assist': (
    <>
      <path d="M3.5 21L8.5 3M20.5 21L15.5 3" />
      <path d="M8.8 18.4v-3.6l1.4-3.2h3.6l1.4 3.2v3.6zM8.8 15h6.4" />
    </>
  ),
  traction: (
    <>
      <path d="M5 12.2V9.4l2-4.2h10l2 4.2v2.8zM5 9.6h14M7 12.2v1.9M17 12.2v1.9" />
      <path d="M5.5 17.4c1.4-1.4 1.6 1.4 3 0s1.6 1.4 3 0M12.5 21c1.4-1.4 1.6 1.4 3 0s1.6 1.4 3 0" />
    </>
  ),
}

interface Props {
  signals: Record<string, SignalEntry | undefined>
  warnings: ActiveWarning[]
}

export function TelltaleBar({ signals, warnings }: Props) {
  const render = (side: 'left' | 'right') =>
    TELLTALES.filter(t => t.side === side).map(t => {
      const s = resolveTelltale(t, signals, warnings)
      return (
        <span
          key={t.id}
          data-testid={`telltale-${t.id}`}
          data-on={s.on}
          role="img"
          aria-label={`${t.label}: ${s.on ? 'on' : 'off'}`}
          title={t.label}
          style={{
            display: 'inline-flex',
            color: s.on ? s.colour : C.dim,
            opacity: s.on ? 1 : 0.7,
            filter: s.on ? `drop-shadow(0 0 6px ${s.colour})` : 'none',
            transition: 'color 0.15s, filter 0.15s',
          }}
        >
          <svg
            viewBox="0 0 24 24"
            width={26}
            height={26}
            fill="none"
            stroke="currentColor"
            strokeWidth={1.7}
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            {ICONS[t.id]}
          </svg>
        </span>
      )
    })

  const group = {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-evenly',
    gap: 6,
    minWidth: 0,
    overflow: 'hidden',
  } as const

  return (
    <div
      data-testid="telltale-bar"
      style={{
        position: 'absolute',
        inset: 0,
        display: 'grid',
        gridTemplateColumns: 'minmax(0, 1fr) 176px minmax(0, 1fr)',
        alignItems: 'center',
        padding: '0 64px 0 104px', // clear of the BLE label (left) and theme button (right)
        pointerEvents: 'none',
      }}
    >
      <div style={group}>{render('left')}</div>
      <div />
      <div style={group}>{render('right')}</div>
    </div>
  )
}
