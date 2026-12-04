/**
 * TelltaleBar — the row of warning / status lamps across the top of the
 * cluster, five each side of the clock. Lamps are indicators, not controls.
 *
 * Laid over the StatusBar (pointer-events: none), so StatusBar keeps its
 * props and test ids. The clock sits exactly between the two trays, and the
 * right tray leaves a slot at its outer end for StatusBar's BLE light.
 */

import type { CSSProperties, ReactNode } from 'react'
import type { ActiveWarning, SignalEntry } from '../hooks/useVehicleSocket'
import { C, MONO } from './clusterTheme'
import { TELLTALES, resolveTelltale, type TelltaleIcon } from './clusterSignals'
import { BLE_SLOT_PX } from './StatusBar'

// Icons: 24×24, bold strokes (2px) and solid fills so they read at 22 px.
const F = { fill: 'currentColor', stroke: 'none' } as const
const TXT = { fill: 'currentColor', stroke: 'none', fontWeight: 800, textAnchor: 'middle' as const, style: { fontFamily: MONO } }

const ICONS: Record<TelltaleIcon, ReactNode> = {
  steering: (
    <>
      <circle cx={10} cy={12} r={7.4} />
      <circle cx={10} cy={12} r={2.3} {...F} />
      <path d="M2.9 11h4.8M12.3 11h4.8M10 14.3v5" strokeWidth={2.2} />
      <path d="M21 6.2v7" strokeWidth={2.5} />
      <circle cx={21} cy={17.4} r={1.35} {...F} />
    </>
  ),
  airbag: (
    <>
      <circle cx={6.6} cy={4.4} r={2.4} {...F} />
      <path d="M4.3 8.4h3.8l1.2 5.9h4.4l2.1 6.7h-2.7l-1.6-4.5H7.3z" {...F} />
      <circle cx={17.6} cy={8.6} r={4.6} {...F} />
    </>
  ),
  abs: (
    <>
      <circle cx={12} cy={12} r={7.6} strokeWidth={1.9} />
      <path d="M3.1 6.3a11 11 0 0 0 0 11.4M20.9 6.3a11 11 0 0 1 0 11.4" strokeWidth={1.9} />
      <text x={12} y={14.7} fontSize={7.4} {...TXT}>ABS</text>
    </>
  ),
  tpms: (
    <>
      <path d="M6.4 3.8C3.6 7.5 3.6 13.6 6.4 17.4h11.2c2.8-3.8 2.8-9.9 0-13.6" />
      <path d="M12 7.4v5" strokeWidth={2.5} />
      <circle cx={12} cy={15.2} r={1.35} {...F} />
      <path d="M4.6 21h2.8M10.6 21h2.8M16.6 21h2.8" />
    </>
  ),
  'parking-brake': (
    <>
      <circle cx={12} cy={12} r={7.6} strokeWidth={1.9} />
      <path d="M3.1 6.3a11 11 0 0 0 0 11.4M20.9 6.3a11 11 0 0 1 0 11.4" strokeWidth={1.9} />
      <text x={12.2} y={15.6} fontSize={10.5} {...TXT}>P</text>
    </>
  ),
  seatbelt: (
    <>
      <circle cx={12} cy={4.2} r={2.5} {...F} />
      <path d="M6.8 21.2v-7.6a5.2 5.2 0 0 1 10.4 0v7.6" />
      <path d="M7.8 10.3l9 9.2" strokeWidth={2.3} />
    </>
  ),
  'auto-headlights': (
    <>
      <path d="M12.4 4.8c5 0 8.6 3.2 8.6 7.2s-3.6 7.2-8.6 7.2z" />
      <path d="M2.5 8h6M2.5 12h6M2.5 16h6" />
      <text x={16.3} y={14.9} fontSize={7.6} {...TXT}>A</text>
    </>
  ),
  'auto-start-stop': (
    <>
      <path d="M19.6 12a7.6 7.6 0 1 1-2.3-5.4" />
      <path d="M20.4 3v5.6h-5.6z" {...F} />
      <text x={12} y={15.1} fontSize={8.6} {...TXT}>A</text>
    </>
  ),
  'lane-assist': (
    <>
      <path d="M3.4 21.5L8 2.5M20.6 21.5L16 2.5" />
      <path d="M8.5 19.2v-4.3l1.7-3.8h3.6l1.7 3.8v4.3z" {...F} />
    </>
  ),
  traction: (
    <>
      <path d="M4.4 13.4V9.8l2.3-4.8h10.6l2.3 4.8v3.6z" {...F} />
      <path d="M6.6 13.4v2.2M17.4 13.4v2.2" strokeWidth={2.4} />
      <path d="M4.2 19c1.5-1.6 1.8 1.6 3.3 0s1.8 1.6 3.3 0M13.2 21.8c1.5-1.6 1.8 1.6 3.3 0s1.8 1.6 3.3 0" strokeWidth={1.8} />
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
            color: s.on ? s.colour : C.muted,
            opacity: s.on ? 1 : 0.42,
            filter: s.on ? `drop-shadow(0 0 5px ${s.colour}aa)` : 'none',
            transition: 'color 0.15s, opacity 0.15s, filter 0.15s',
          }}
        >
          <svg
            viewBox="0 0 24 24"
            width={22}
            height={22}
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            {ICONS[t.id]}
          </svg>
        </span>
      )
    })

  // Two equal-width trays fill each side of the clock; lamps are spaced evenly.
  // The right tray keeps a slot at its outer end for the BLE light (drawn by StatusBar).
  const tray = (side: 'left' | 'right'): CSSProperties => ({
    position: 'relative',
    margin: side === 'left' ? '0 10px 0 0' : '0 0 0 10px',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-evenly',
    height: 30,
    padding: side === 'left' ? '0 6px' : `0 ${BLE_SLOT_PX}px 0 6px`,
    boxSizing: 'border-box',
    borderRadius: 999,
    background: C.surface,
    border: `1px solid ${C.surfaceEdge}`,
    boxShadow: 'inset 0 1px 2px rgba(0,0,0,0.45)',
    minWidth: 0,
    overflow: 'hidden',
  })

  return (
    <div
      data-testid="telltale-bar"
      style={{
        position: 'absolute',
        inset: 0,
        display: 'grid',
        // Centre column matches the clock pill; side columns are equal, so the clock stays dead centre
        gridTemplateColumns: 'minmax(0, 1fr) 112px minmax(0, 1fr)',
        alignItems: 'center',
        pointerEvents: 'none',
      }}
    >
      <div style={tray('left')}>{render('left')}</div>
      <div />
      <div style={tray('right')}>
        {render('right')}
        {/* Divider before the BLE slot */}
        <span
          aria-hidden="true"
          style={{ position: 'absolute', right: BLE_SLOT_PX, top: 7, bottom: 7, width: 1, background: C.surfaceEdge }}
        />
      </div>
    </div>
  )
}