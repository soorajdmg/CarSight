/**
 * Compact gauge visuals for the cluster's bottom strip:
 *  - LinearGauge:  tick-bar meter (fuel, battery)
 *  - ReadoutGauge: label + value readout with a slim bar (temperature)
 *
 * Both keep the same root contract as GaugeBase: an <svg> with
 * aria-label, data-testid="gauge-<label>" and data-status.
 */

import { C, MONO, SANS, STATUS } from './clusterTheme'

function testId(label: string) {
  return `gauge-${label.toLowerCase().replace(/\s/g, '-')}`
}

function badgeFor(status: string) {
  if (status === 'SIMULATED') return { text: 'SIM', colour: STATUS.sim }
  if (status === 'DEMO') return { text: 'DEMO', colour: STATUS.demo }
  return null
}

const ICONS: Record<'fuel' | 'battery', string> = {
  fuel: 'M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16 M2.5 21h13 M6.5 8h5 M14 10h2a2 2 0 0 1 2 2v4a1.5 1.5 0 0 0 3 0V8l-3-3',
  battery: 'M3 7h18v12H3z M6.5 4h3v3 M14.5 4h3v3 M6.5 13h3 M14.5 13h3 M16 11.5v3',
}

// ── LinearGauge ─────────────────────────────────────────────────────────────

interface LinearGaugeProps {
  fraction: number
  status: string
  label: string
  value: string
  unit: string
  /** Colour of lit ticks */
  colour: string
  /** Scale labels, evenly spaced under the bar */
  scale: string[]
  icon: 'fuel' | 'battery'
}

// Drawn at real size for the 800×480 panel (one unit = one pixel)
const W = 192
const H = 56
const TICKS = 30
const BAR_X0 = 11
const BAR_X1 = W - 11

export function LinearGauge({ fraction, status, label, value, unit, colour, scale, icon }: LinearGaugeProps) {
  const isBad = status === 'STALE' || status === 'FAULT'
  const badge = badgeFor(status)
  const step = (BAR_X1 - BAR_X0) / (TICKS - 1)

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      aria-label={label}
      data-testid={testId(label)}
      data-status={status}
      style={{ width: '100%', height: 'auto', display: 'block', overflow: 'visible' }}
    >
      {/* Header: icon + label (left), value (right) */}
      <g transform="translate(0 0) scale(0.62)">
        <path d={ICONS[icon]} fill="none" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" style={{ stroke: C.muted }} />
      </g>
      <text
        x={19}
        y={11.5}
        fontSize={10}
        style={{ fill: C.muted, fontFamily: MONO, letterSpacing: '0.12em', textTransform: 'uppercase' }}
      >
        {label}
      </text>
      {badge && (
        <text x={label.length * 7.4 + 24} y={11.5} fontSize={8} fontWeight={700} fill={badge.colour} style={{ fontFamily: MONO, letterSpacing: '0.1em' }}>
          {badge.text}
        </text>
      )}
      <text x={W - 2} y={13} textAnchor="end">
        <tspan fontSize={17} fontWeight={400} style={{ fill: isBad ? C.muted : C.text, fontFamily: SANS }}>
          {isBad ? '--' : value}
        </tspan>
        <tspan dx={3} fontSize={10} style={{ fill: C.muted, fontFamily: MONO }}>
          {unit}
        </tspan>
      </text>

      {/* Tick bar */}
      <rect x={0.5} y={19} width={W - 1} height={20} rx={10} strokeWidth={1} style={{ fill: C.face, stroke: C.surfaceEdge }} />
      {Array.from({ length: TICKS }, (_, i) => {
        const lit = !isBad && (i + 0.5) / TICKS <= fraction
        const x = BAR_X0 + i * step
        return (
          <line
            key={i}
            x1={x}
            y1={24}
            x2={x}
            y2={34}
            strokeWidth={2.2}
            strokeLinecap="round"
            stroke={lit ? colour : undefined}
            style={lit ? { transition: 'stroke 0.2s linear' } : { stroke: C.dim }}
          />
        )
      })}

      {/* Scale */}
      {scale.map((s, k) => (
        <text
          key={k}
          x={BAR_X0 + (k * (BAR_X1 - BAR_X0)) / Math.max(scale.length - 1, 1)}
          y={52}
          textAnchor="middle"
          fontSize={9}
          style={{ fill: C.muted, fontFamily: MONO }}
        >
          {s}
        </text>
      ))}
    </svg>
  )
}

// ── ReadoutGauge ────────────────────────────────────────────────────────────

interface ReadoutGaugeProps {
  fraction: number
  status: string
  label: string
  value: string
  unit: string
  arcColour: string
  warnFraction?: number
  critFraction?: number
}

export function ReadoutGauge({
  fraction,
  status,
  label,
  value,
  unit,
  arcColour,
  warnFraction,
  critFraction,
}: ReadoutGaugeProps) {
  const isBad = status === 'STALE' || status === 'FAULT'
  const badge = badgeFor(status)

  // Same colour ladder as GaugeBase
  let colour = arcColour
  let alert = false
  if (critFraction !== undefined && fraction >= critFraction) { colour = STATUS.crit; alert = true }
  else if (warnFraction !== undefined && fraction >= warnFraction) { colour = STATUS.warn; alert = true }

  const RW = 76
  const barW = 52
  const barX = (RW - barW) / 2

  return (
    <svg
      viewBox={`0 0 ${RW} 56`}
      aria-label={label}
      data-testid={testId(label)}
      data-status={status}
      style={{ width: '100%', height: 'auto', display: 'block', overflow: 'visible' }}
    >
      <text
        x={RW / 2}
        y={11.5}
        textAnchor="middle"
        fontSize={10}
        style={{ fill: C.muted, fontFamily: MONO, letterSpacing: '0.12em', textTransform: 'uppercase' }}
      >
        {label}
      </text>
      <text x={RW / 2} y={34} textAnchor="middle">
        <tspan
          fontSize={19}
          fontWeight={400}
          fill={!isBad && alert ? colour : undefined}
          style={{ fontFamily: SANS, ...(isBad ? { fill: C.muted } : alert ? {} : { fill: C.text }) }}
        >
          {isBad ? '--' : value}
        </tspan>
        <tspan dx={2} fontSize={10} style={{ fill: C.muted, fontFamily: MONO }}>
          {unit}
        </tspan>
      </text>
      <rect x={barX} y={42} width={barW} height={3} rx={1.5} style={{ fill: C.track }} />
      {!isBad && (
        <rect
          x={barX}
          y={42}
          width={barW * Math.max(0, Math.min(1, fraction))}
          height={3}
          rx={1.5}
          fill={colour}
          style={{ transition: 'width 0.2s linear, fill 0.2s linear' }}
        />
      )}
      {badge && (
        <text x={RW / 2} y={55} textAnchor="middle" fontSize={8} fontWeight={700} fill={badge.colour} style={{ fontFamily: MONO, letterSpacing: '0.1em' }}>
          {badge.text}
        </text>
      )}
    </svg>
  )
}
