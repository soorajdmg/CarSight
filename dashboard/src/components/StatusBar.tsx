/**
 * StatusBar — unified top strip for the CarSight cluster.
 *
 * Layout (matches hardware reference):
 *   [BLE indicator]  [5 left telltales]  [clock pill]  [5 right telltales]  [theme toggle]
 *
 * Absorbs TelltaleBar so the top strip is a single DOM element with no
 * z-index stacking tricks.
 */

import { useEffect, useRef, useState } from 'react'
import type { ActiveWarning, SignalEntry } from '../hooks/useVehicleSocket'
import { C, MONO, STATUS } from './clusterTheme'
import { TELLTALES, resolveTelltale } from './clusterSignals'

// ── Telltale icon paths ───────────────────────────────────────────────────────

function TelltaleIcon({ id }: { id: string }) {
  switch (id) {
    case 'steering': return (
      <>
        <circle cx={10} cy={12} r={7} />
        <circle cx={10} cy={12} r={2} />
        <path d="M3.3 10.6h4.8M12 10.6h4.7M10 14v4.8M21.2 7v6.2" />
        <circle cx={21.2} cy={17} r={0.9} fill="currentColor" stroke="none" />
      </>
    )
    case 'airbag': return (
      <>
        <circle cx={7} cy={4.8} r={2.1} />
        <path d="M6 9v6.2h4.6l2.2 5.8M4 20.5l2-5.3" />
        <circle cx={17.2} cy={9.6} r={4.3} />
      </>
    )
    case 'abs': return (
      <>
        <circle cx={12} cy={12} r={7.4} />
        <path d="M3.2 6.6a10.5 10.5 0 0 0 0 10.8M20.8 6.6a10.5 10.5 0 0 1 0 10.8" />
        <text x={12} y={14.3} textAnchor="middle" fontSize={6.2} fontWeight={700} fill="currentColor" stroke="none" style={{ fontFamily: MONO }}>ABS</text>
      </>
    )
    case 'tpms': return (
      <>
        <path d="M6.2 4.5c-2.6 3.6-2.6 9.7 0 13.3h11.6c2.6-3.6 2.6-9.7 0-13.3" />
        <path d="M12 8v4.8M4.5 21h2.2M8.8 21h2.2M13 21h2.2M17.3 21h2.2" />
        <circle cx={12} cy={15.4} r={0.9} fill="currentColor" stroke="none" />
      </>
    )
    case 'parking-brake': return (
      <>
        <circle cx={12} cy={12} r={7.4} />
        <path d="M3.2 6.6a10.5 10.5 0 0 0 0 10.8M20.8 6.6a10.5 10.5 0 0 1 0 10.8" />
        <text x={12} y={15.2} textAnchor="middle" fontSize={9} fontWeight={700} fill="currentColor" stroke="none" style={{ fontFamily: MONO }}>P</text>
      </>
    )
    case 'seatbelt': return (
      <>
        <circle cx={12} cy={4.6} r={2.1} />
        <path d="M7.6 21v-7a4.4 4.4 0 0 1 8.8 0v7M8.2 11l8.2 8.6" />
      </>
    )
    case 'auto-headlights': return (
      <>
        <path d="M12.8 5.6c4.7 0 8.2 2.9 8.2 6.4s-3.5 6.4-8.2 6.4z" />
        <path d="M3 8.2h6.4M3 12h6.4M3 15.8h6.4" />
        <text x={16.6} y={14.6} textAnchor="middle" fontSize={7.2} fontWeight={700} fill="currentColor" stroke="none" style={{ fontFamily: MONO }}>A</text>
      </>
    )
    case 'auto-start-stop': return (
      <>
        <path d="M19.2 12a7.2 7.2 0 1 1-2.1-5.1" />
        <path d="M17.6 3.4v3.9h-3.9" />
        <text x={12} y={15} textAnchor="middle" fontSize={8} fontWeight={700} fill="currentColor" stroke="none" style={{ fontFamily: MONO }}>A</text>
      </>
    )
    case 'lane-assist': return (
      <>
        <path d="M3.5 21L8.5 3M20.5 21L15.5 3" />
        <path d="M8.8 18.4v-3.6l1.4-3.2h3.6l1.4 3.2v3.6zM8.8 15h6.4" />
      </>
    )
    case 'traction': return (
      <>
        <path d="M5 12.2V9.4l2-4.2h10l2 4.2v2.8zM5 9.6h14M7 12.2v1.9M17 12.2v1.9" />
        <path d="M5.5 17.4c1.4-1.4 1.6 1.4 3 0s1.6 1.4 3 0M12.5 21c1.4-1.4 1.6 1.4 3 0s1.6 1.4 3 0" />
      </>
    )
    default: return null
  }
}

// ── Clock (live, ticks every second) ─────────────────────────────────────────

function fmtTime() {
  const d = new Date()
  const h = d.getHours()
  const m = d.getMinutes().toString().padStart(2, '0')
  const ampm = h >= 12 ? 'PM' : 'AM'
  const h12 = ((h % 12) || 12).toString().padStart(2, '0')
  return `${h12}:${m} ${ampm}`
}

function LiveClock() {
  const [time, setTime] = useState(fmtTime)
  const rafRef = useRef<number>(0)
  useEffect(() => {
    const tick = () => {
      setTime(fmtTime())
      const now = Date.now()
      const msToNextSec = 1000 - (now % 1000)
      rafRef.current = window.setTimeout(tick, msToNextSec)
    }
    rafRef.current = window.setTimeout(tick, 1000 - (Date.now() % 1000))
    return () => clearTimeout(rafRef.current)
  }, [])

  return (
    <div style={{
      padding: '5px 18px',
      background: 'rgba(255,255,255,0.07)',
      border: '1.5px solid rgba(255,255,255,0.55)',
      borderRadius: 24,
      fontFamily: MONO,
      fontSize: 15,
      fontWeight: 700,
      letterSpacing: '0.10em',
      color: '#ffffff',
      whiteSpace: 'nowrap',
      userSelect: 'none',
    }}>
      {time}
    </div>
  )
}

// ── Props ─────────────────────────────────────────────────────────────────────

interface Props {
  bleConnected:  boolean
  theme:         'day' | 'night'
  onToggleTheme: () => void
  signals:       Record<string, SignalEntry | undefined>
  warnings:      ActiveWarning[]
}

// ── Component ─────────────────────────────────────────────────────────────────

export function StatusBar({ bleConnected, theme, onToggleTheme, signals, warnings }: Props) {

  const renderTelltales = (side: 'left' | 'right') =>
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
            filter: s.on ? `drop-shadow(0 0 5px ${s.colour})` : 'none',
            transition: 'color 0.15s, filter 0.15s',
            flexShrink: 0,
          }}
        >
          <svg
            viewBox="0 0 24 24"
            width={22}
            height={22}
            fill="none"
            stroke="currentColor"
            strokeWidth={1.6}
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <TelltaleIcon id={t.id} />
          </svg>
        </span>
      )
    })

  // BLE indicator
  const bleColour = bleConnected ? STATUS.ble : '#3a3a4a'
  const bleLabel  = bleConnected ? 'ON' : 'OFF'

  // Theme icon: sun (night→switch to day) / crescent (day→switch to night)
  const themeIcon = theme === 'night' ? (
    <svg viewBox="0 0 24 24" width={18} height={18} fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" aria-hidden="true">
      <circle cx={12} cy={12} r={4.2} />
      <path d="M12 2v2M12 20v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M2 12h2M20 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42" />
    </svg>
  ) : (
    <svg viewBox="0 0 24 24" width={18} height={18} fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" aria-hidden="true">
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
    </svg>
  )

  return (
    <div
      data-testid="status-bar"
      style={{
        display: 'grid',
        gridTemplateColumns: 'auto 1fr auto 1fr auto',
        alignItems: 'center',
        height: 52,
        padding: '0 10px',
        gap: 8,
        background: '#0a0a0d',
        borderBottom: '1px solid rgba(255,255,255,0.07)',
        userSelect: 'none',
      }}
    >
      {/* BLE indicator */}
      <div
        data-testid="ble-icon"
        data-connected={bleConnected}
        title={bleConnected ? 'BLE connected' : 'BLE disconnected'}
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 5,
          flexShrink: 0,
        }}
      >
        <svg viewBox="0 0 24 24" width={14} height={14} aria-hidden="true">
          <circle cx={12} cy={12} r={10} fill={bleColour} opacity={bleConnected ? 0.9 : 0.35} />
          <circle cx={12} cy={12} r={10} fill="none" stroke={bleColour} strokeWidth={1.5} opacity={bleConnected ? 0.5 : 0.2} />
        </svg>
        <span style={{
          fontFamily: MONO,
          fontSize: 10,
          fontWeight: 600,
          letterSpacing: '0.12em',
          color: bleConnected ? STATUS.ble : '#3a3a4a',
          transition: 'color 0.2s',
        }}>
          BLE {bleLabel}
        </span>
      </div>

      {/* Left telltales (5 icons) */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-evenly',
        gap: 4,
      }}>
        {renderTelltales('left')}
      </div>

      {/* Clock pill */}
      <LiveClock />

      {/* Right telltales (5 icons) */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-evenly',
        gap: 4,
      }}>
        {renderTelltales('right')}
      </div>

      {/* Theme toggle */}
      <button
        data-testid="theme-toggle"
        onClick={onToggleTheme}
        title={theme === 'night' ? 'Switch to day mode' : 'Switch to night mode'}
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          width: 28,
          height: 28,
          background: 'rgba(255,255,255,0.07)',
          border: '1px solid rgba(255,255,255,0.1)',
          borderRadius: '50%',
          color: 'rgba(255,255,255,0.65)',
          cursor: 'pointer',
          flexShrink: 0,
          transition: 'background 0.15s, color 0.15s',
        }}
        onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.background = 'rgba(255,255,255,0.14)' }}
        onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.background = 'rgba(255,255,255,0.07)' }}
      >
        {themeIcon}
      </button>
    </div>
  )
}
