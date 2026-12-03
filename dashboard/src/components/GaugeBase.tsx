/**
 * DialGauge — instrument-cluster circular dial, tuned for 800×480 canvas.
 *
 * Rendered at a 200×200 SVG viewBox; parent controls display size via CSS.
 * Matches the reference design: dark bezel, tick marks + numbers, coloured arc,
 * redline arc, tapered needle, pivot cap, digital centre readout.
 */

// ── Geometry ─────────────────────────────────────────────────────────────────

const VB   = 200       // viewBox (square)
const CX   = 100       // centre X
const CY   = 106       // centre Y — slightly low so scale numbers sit above centre
const R    = 82        // arc radius
const BEZEL_R  = 99    // outer bezel
const FACE_R   = 93    // inner face

// Arc sweep: 230° starting bottom-left, going clockwise
const START_DEG = 145
const SWEEP_DEG = 250

function deg2rad(d: number) { return (d * Math.PI) / 180 }
function polar(deg: number, r: number) {
  const a = deg2rad(deg)
  return { x: +(CX + r * Math.cos(a)).toFixed(3), y: +(CY + r * Math.sin(a)).toFixed(3) }
}

function arcPath(startDeg: number, endDeg: number, r: number) {
  const p1 = polar(startDeg, r)
  const p2 = polar(endDeg, r)
  const dDeg = ((endDeg - startDeg) % 360 + 360) % 360
  const large = dDeg > 180 ? 1 : 0
  return `M${p1.x} ${p1.y} A${r} ${r} 0 ${large} 1 ${p2.x} ${p2.y}`
}

// ── Types ─────────────────────────────────────────────────────────────────────

export interface DialGaugeProps {
  fraction:        number      // 0–1
  status:          string
  value:           string      // text shown in centre
  unit:            string
  label:           string      // aria label + test id
  scaleLabels:     string[]    // labels for each major tick (index 0 = start)
  minorTicks?:     number      // minor ticks between each major pair (default 4)
  arcColour?:      string
  redlineFraction?: number     // fraction at which redline starts
  redlineColour?:  string
  needleColour?:   string
}

// ── Component ─────────────────────────────────────────────────────────────────

export function DialGauge({
  fraction,
  status,
  value,
  unit,
  label,
  scaleLabels,
  minorTicks     = 4,
  arcColour      = '#30d158',
  redlineFraction,
  redlineColour  = '#ff453a',
  needleColour   = '#e8e8ea',
}: DialGaugeProps) {
  const isBad  = status === 'STALE' || status === 'FAULT'
  const isSim  = status === 'SIMULATED'
  const isDemo = status === 'DEMO'

  const f       = Math.max(0, Math.min(1, fraction))
  const endDeg  = START_DEG + SWEEP_DEG
  const needleDeg = START_DEG + f * SWEEP_DEG
  const rlStart = redlineFraction !== undefined
    ? START_DEG + redlineFraction * SWEEP_DEG
    : endDeg

  // ── Ticks ────────────────────────────────────────────────────────────────
  const steps      = scaleLabels.length - 1
  const perStep    = minorTicks + 1
  const totalSegs  = steps * perStep
  type TickEntry = { deg: number; major: boolean; lbl?: string }
  const ticks: TickEntry[] = []
  for (let i = 0; i <= totalSegs; i++) {
    const frac  = i / totalSegs
    const deg   = START_DEG + frac * SWEEP_DEG
    const major = i % perStep === 0
    ticks.push({ deg, major, lbl: major ? scaleLabels[i / perStep] : undefined })
  }

  // ── Needle geometry ───────────────────────────────────────────────────────
  const tipPt   = polar(needleDeg, R - 6)
  const basePt  = polar(needleDeg + 180, 14)
  const lftPt   = polar(needleDeg + 90, 4)
  const rgtPt   = polar(needleDeg - 90, 4)
  const nColour = isBad ? 'rgba(255,255,255,0.15)' : needleColour

  const uid = label.replace(/\s+/g, '-').toLowerCase()

  return (
    <svg
      viewBox={`0 0 ${VB} ${VB}`}
      style={{ width: '100%', height: '100%', display: 'block', overflow: 'visible' }}
      aria-label={label}
      data-testid={`gauge-${uid}`}
      data-status={status}
    >
      <defs>
        <radialGradient id={`bz-${uid}`} cx="50%" cy="28%" r="72%">
          <stop offset="0%"   stopColor="#252528" />
          <stop offset="100%" stopColor="#0d0d10" />
        </radialGradient>
        <radialGradient id={`fc-${uid}`} cx="50%" cy="28%" r="88%">
          <stop offset="0%"   stopColor="#1a1a1e" />
          <stop offset="100%" stopColor="#111114" />
        </radialGradient>
        <filter id={`glow-${uid}`} x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="2.5" result="b" />
          <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>

      {/* Outer bezel */}
      <circle cx={CX} cy={CY} r={BEZEL_R} fill={`url(#bz-${uid})`} />
      <circle cx={CX} cy={CY} r={BEZEL_R} fill="none" stroke="rgba(255,255,255,0.10)" strokeWidth={1} />

      {/* Inner face */}
      <circle cx={CX} cy={CY} r={FACE_R} fill={`url(#fc-${uid})`} />
      <circle cx={CX} cy={CY} r={FACE_R} fill="none" stroke="rgba(255,255,255,0.04)" strokeWidth={0.5} />

      {/* Background track arc */}
      <path d={arcPath(START_DEG, endDeg, R)} fill="none"
        stroke="rgba(255,255,255,0.06)" strokeWidth={5} strokeLinecap="round" />

      {/* Active arc — normal range */}
      {!isBad && f > 0.005 && (
        <path
          d={arcPath(START_DEG, Math.min(needleDeg, rlStart), R)}
          fill="none" stroke={arcColour} strokeWidth={5} strokeLinecap="round"
          filter={`url(#glow-${uid})`}
          style={{ transition: 'all 0.07s linear' }}
        />
      )}

      {/* Redline arc — always visible (dimmed when bad) */}
      {redlineFraction !== undefined && (
        <path d={arcPath(rlStart, endDeg, R)} fill="none"
          stroke={redlineColour} strokeWidth={5} strokeLinecap="round"
          opacity={isBad ? 0.18 : 0.6}
        />
      )}

      {/* Tick marks */}
      {ticks.map((t, i) => {
        const len    = t.major ? 12 : 7
        const outer  = polar(t.deg, R + 2)
        const inner  = polar(t.deg, R + 2 - len)
        return (
          <line key={i}
            x1={outer.x} y1={outer.y} x2={inner.x} y2={inner.y}
            stroke={t.major ? 'rgba(255,255,255,0.72)' : 'rgba(255,255,255,0.28)'}
            strokeWidth={t.major ? 1.6 : 0.9}
          />
        )
      })}

      {/* Scale numbers */}
      {ticks.filter(t => t.lbl !== undefined).map((t, i) => {
        const pt = polar(t.deg, R + 2 - 12 - 11)
        return (
          <text key={i} x={pt.x} y={pt.y}
            textAnchor="middle" dominantBaseline="middle"
            fontSize={10} fontFamily='"SF Mono","Fira Code",ui-monospace,monospace'
            fill="rgba(255,255,255,0.50)"
          >
            {t.lbl}
          </text>
        )
      })}

      {/* Needle */}
      <polygon
        points={`${tipPt.x},${tipPt.y} ${lftPt.x},${lftPt.y} ${basePt.x},${basePt.y} ${rgtPt.x},${rgtPt.y}`}
        fill={nColour}
        filter={isBad ? undefined : `url(#glow-${uid})`}
        style={{ transition: 'points 0.07s linear' }}
      />

      {/* Pivot cap */}
      <circle cx={CX} cy={CY} r={9}  fill="#18181c" stroke="rgba(255,255,255,0.12)" strokeWidth={1} />
      <circle cx={CX} cy={CY} r={3.5} fill={isBad ? 'rgba(255,255,255,0.12)' : needleColour} />

      {/* Centre digital readout */}
      <text x={CX} y={CY + 28}
        textAnchor="middle" dominantBaseline="middle"
        fontSize={isBad ? 20 : 28}
        fontFamily='"SF Mono","Fira Code",ui-monospace,monospace'
        fontWeight={300} fill={isBad ? 'rgba(255,255,255,0.18)' : '#f5f5f7'}
        style={{ transition: 'fill 0.15s' }}
      >
        {isBad ? '--' : value}
      </text>
      <text x={CX} y={CY + 44}
        textAnchor="middle" dominantBaseline="middle"
        fontSize={10} fontFamily='"SF Mono","Fira Code",ui-monospace,monospace'
        fill="rgba(255,255,255,0.32)" letterSpacing="0.5"
      >
        {unit}
      </text>

      {/* Badge */}
      {isSim  && <text x={CX} y={CY - 28} textAnchor="middle" fontSize={9} fill="#64d2ff"  fontFamily="monospace">SIM</text>}
      {isDemo && <text x={CX} y={CY - 28} textAnchor="middle" fontSize={9} fill="#bf5af2"  fontFamily="monospace">DEMO</text>}
      {isBad  && <text x={CX} y={CY - 28} textAnchor="middle" fontSize={9} fill="rgba(255,255,255,0.28)" fontFamily="monospace">{status}</text>}
    </svg>
  )
}

// Keep old name exported so existing code that imports GaugeBase still compiles
export { DialGauge as GaugeBase }
export type { DialGaugeProps as GaugeBaseProps }
