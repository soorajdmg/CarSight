/**
 * Shared SVG gauge base — arc + needle.
 * Used by all five gauge components.
 */

import type { ReactNode } from 'react'

export interface GaugeBaseProps {
  /** 0–1 normalised position (0 = min, 1 = max) */
  fraction: number
  /** Minimum angle (degrees, 0 = right) */
  startAngleDeg?: number
  /** Maximum angle (degrees) */
  endAngleDeg?: number
  /** Colour of the filled arc */
  arcColour?: string
  /** Warning colour threshold (0–1) */
  warnFraction?: number
  /** Critical colour threshold (0–1) */
  critFraction?: number
  status: string
  label: string
  value: string
  unit: string
  children?: ReactNode
}

const CX = 100
const CY = 100
const R = 75
const STROKE = 12
const START_DEG = 220
const END_DEG = -40  // = 320 going anti-clockwise

function polarToXY(deg: number, r: number) {
  const rad = (deg * Math.PI) / 180
  return { x: CX + r * Math.cos(rad), y: CY + r * Math.sin(rad) }
}

function describeArc(startDeg: number, endDeg: number, r: number) {
  const start = polarToXY(startDeg, r)
  const end = polarToXY(endDeg, r)
  const sweep = ((endDeg - startDeg + 360) % 360) > 180 ? 1 : 0
  return `M ${start.x} ${start.y} A ${r} ${r} 0 ${sweep} 1 ${end.x} ${end.y}`
}

export function GaugeBase({
  fraction,
  arcColour = '#22c55e',
  warnFraction,
  critFraction,
  status,
  label,
  value,
  unit,
}: GaugeBaseProps) {
  const isBad = status === 'STALE' || status === 'FAULT'
  const isSim = status === 'SIMULATED'
  const isDemo = status === 'DEMO'

  const totalDeg = 280  // arc spans 280 degrees
  const needleDeg = START_DEG + fraction * totalDeg

  let colour = arcColour
  if (critFraction !== undefined && fraction >= critFraction) colour = '#ef4444'
  else if (warnFraction !== undefined && fraction >= warnFraction) colour = '#f59e0b'

  const trackPath = describeArc(START_DEG, START_DEG + totalDeg, R)
  const fillDeg = START_DEG + fraction * totalDeg
  const fillPath = describeArc(START_DEG, fillDeg, R)

  const needlePt = polarToXY(needleDeg, R - 10)

  return (
    <svg
      viewBox="0 0 200 200"
      width="160"
      height="160"
      aria-label={label}
      data-testid={`gauge-${label.toLowerCase().replace(/\s/g, '-')}`}
      data-status={status}
    >
      {/* Background track */}
      <path
        d={trackPath}
        fill="none"
        stroke="#334155"
        strokeWidth={STROKE}
        strokeLinecap="round"
      />
      {/* Filled arc */}
      {!isBad && (
        <path
          d={fillPath}
          fill="none"
          stroke={colour}
          strokeWidth={STROKE}
          strokeLinecap="round"
          style={{ transition: 'stroke-dashoffset 0.1s linear' }}
        />
      )}
      {/* Needle */}
      <line
        x1={CX}
        y1={CY}
        x2={needlePt.x}
        y2={needlePt.y}
        stroke={isBad ? '#64748b' : colour}
        strokeWidth={3}
        strokeLinecap="round"
        style={{ transition: 'x2 0.1s linear, y2 0.1s linear' }}
      />
      <circle cx={CX} cy={CY} r={5} fill={isBad ? '#64748b' : colour} />
      {/* Value text */}
      <text
        x={CX}
        y={CY + 28}
        textAnchor="middle"
        fontSize={isBad ? 18 : 20}
        fill={isBad ? '#64748b' : '#f1f5f9'}
        fontFamily="monospace"
      >
        {isBad ? '--' : value}
      </text>
      {/* Unit */}
      <text x={CX} y={CY + 44} textAnchor="middle" fontSize={10} fill="#94a3b8">
        {unit}
      </text>
      {/* Label */}
      <text x={CX} y={185} textAnchor="middle" fontSize={11} fill="#94a3b8">
        {label}
      </text>
      {/* SIM badge */}
      {isSim && (
        <text x={170} y={20} textAnchor="end" fontSize={8} fill="#38bdf8">
          SIM
        </text>
      )}
      {/* DEMO badge */}
      {isDemo && (
        <text x={170} y={20} textAnchor="end" fontSize={8} fill="#a78bfa">
          DEMO
        </text>
      )}
    </svg>
  )
}
