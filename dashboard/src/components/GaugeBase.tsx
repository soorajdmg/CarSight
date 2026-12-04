/**
 * GaugeBase.tsx
 * DialGauge — instrument-cluster circular dial.
 *
 * Rendered at a 240×260 SVG viewBox (dial centred, label in the dial's open bottom).
 * Parent controls display size via CSS width/height on the wrapper div.
 *
 * Visual design (CarSight cluster):
 *   ┌──────────────────────────────────────────────────────┐
 *   │  Graduated bezel ring + black dial face              │
 *   │    Soft coloured wash filling the swept sector       │
 *   │    Thin lit band on the rim (track behind it)        │
 *   │    Dim redline zone on the track                     │
 *   │    Tick marks + scale numbers inside the band        │
 *   │    White needle from hub edge to past the band       │
 *   │    Raised centre hub: thin large value + unit        │
 *   │  SIM / DEMO / STALE pill + LABEL in the open bottom  │
 *   └──────────────────────────────────────────────────────┘
 *
 * Colours follow the cluster's day/night CSS variables (--cs-*) when the app
 * sets them, and fall back to the night palette when it doesn't.
 */

// ── Geometry ──────────────────────────────────────────────────────────────────

const VB = 240          // viewBox width
const VBH = 260          // viewBox height
const CX = 120          // centre X
const CY = 130          // centre Y (dial centred in the 260 height)

// Radii
const BEZEL_R = 118      // outer bezel
const FACE_R = 113      // black dial face
const BAND_R = 100      // centre-line of the lit band
const BAND_W = 7        // lit band thickness
const NUM_R = 70       // centre of scale numbers
const HUB_R = 52       // centre hub

// Arc sweep: 270°, from lower-left clockwise over the top to lower-right
const START_DEG = 135
const SWEEP_DEG = 270

// Theme (CSS variables with night-palette fallbacks)
const T = {
  shellEdge: 'var(--cs-shell-edge, #26262a)',
  face: 'var(--cs-face, #000000)',
  hubHi: 'var(--cs-hub-hi, #2c2c2f)',
  hubLo: 'var(--cs-hub-lo, #161618)',
  track: 'var(--cs-track, #2a2a2d)',
  text: 'var(--cs-text, #f5f5f7)',
  muted: 'var(--cs-muted, #8e8e93)',
  dim: 'var(--cs-dim, #48484a)',
  surfaceEdge: 'var(--cs-surface-edge, #2c2c2f)',
}
const SANS = '"Inter", "SF Pro Display", "Segoe UI", system-ui, sans-serif'
const MONO = '"JetBrains Mono", "IBM Plex Mono", "SF Mono", ui-monospace, monospace'

function deg2rad(d: number) { return (d * Math.PI) / 180 }

function polar(deg: number, r: number) {
  const a = deg2rad(deg)
  return { x: +(CX + r * Math.cos(a)).toFixed(3), y: +(CY + r * Math.sin(a)).toFixed(3) }
}

function arcPath(startDeg: number, endDeg: number, r: number) {
  const p1 = polar(startDeg, r)
  const p2 = polar(endDeg, r)
  const large = endDeg - startDeg > 180 ? 1 : 0
  return `M${p1.x} ${p1.y} A${r} ${r} 0 ${large} 1 ${p2.x} ${p2.y}`
}

function sectorPath(startDeg: number, endDeg: number, r: number) {
  const p1 = polar(startDeg, r)
  const p2 = polar(endDeg, r)
  const large = endDeg - startDeg > 180 ? 1 : 0
  return `M${CX} ${CY} L${p1.x} ${p1.y} A${r} ${r} 0 ${large} 1 ${p2.x} ${p2.y} Z`
}

// ── Types ─────────────────────────────────────────────────────────────────────

export interface DialGaugeProps {
  fraction: number      // 0–1
  status: string
  value: string      // text shown in centre disc
  unit: string      // unit shown below value (tinted with arcColour)
  label: string      // gauge name shown below dial + aria label
  scaleLabels: string[]    // labels for each major tick
  minorTicks?: number      // minor ticks between each major pair (default 4)
  arcColour?: string      // thick arc + unit colour
  redlineFraction?: number      // fraction where redline starts
  redlineColour?: string
  needleColour?: string      // needle line colour (default white)
}

// ── Component ─────────────────────────────────────────────────────────────────

export function DialGauge({
  fraction,
  status,
  value,
  unit,
  label,
  scaleLabels,
  minorTicks = 4,
  arcColour = '#30d158',
  redlineFraction,
  redlineColour = '#ff453a',
  needleColour = '#ffffff',
}: DialGaugeProps) {
  const isBad = status === 'STALE' || status === 'FAULT'
  const isSim = status === 'SIMULATED'
  const isDemo = status === 'DEMO'

  const f = Math.max(0, Math.min(1, fraction))
  const endDeg = START_DEG + SWEEP_DEG
  const needleDeg = START_DEG + f * SWEEP_DEG
  const inRedline = redlineFraction !== undefined && f >= redlineFraction

  // Band, wash and needle glow switch to the redline colour once the needle is in the redline
  const colour = inRedline ? redlineColour : arcColour
  const hasFill = !isBad && f > 0.002

  const uid = label.replace(/\s+/g, '-').toLowerCase()

  // ── Build ticks ───────────────────────────────────────────────────────────
  const steps = Math.max(scaleLabels.length - 1, 1)
  const perStep = minorTicks + 1
  const totalSegs = steps * perStep
  type Tick = { deg: number; frac: number; major: boolean; lbl?: string }
  const ticks: Tick[] = []
  for (let i = 0; i <= totalSegs; i++) {
    const frac = i / totalSegs
    const major = i % perStep === 0
    ticks.push({ deg: START_DEG + frac * SWEEP_DEG, frac, major, lbl: major ? scaleLabels[i / perStep] : undefined })
  }

  // Bottom pill: SIM / DEMO / fault status
  const badge = isSim
    ? { text: 'SIM', colour: '#64d2ff' }
    : isDemo
      ? { text: 'DEMO', colour: '#bf5af2' }
      : isBad
        ? { text: status, colour: '#8e8e93' }
        : null

  return (
    <svg
      viewBox={`0 0 ${VB} ${VBH}`}
      style={{ width: '100%', height: '100%', display: 'block', overflow: 'visible' }}
      aria-label={label}
      data-testid={`gauge-${uid}`}
      data-status={status}
    >
      <defs>
        {/* Bezel — lighter at the top, fading into the face */}
        <linearGradient id={`bezel-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" style={{ stopColor: T.shellEdge }} />
          <stop offset="1" style={{ stopColor: T.face }} />
        </linearGradient>

        {/* Sector wash — clear near the hub, coloured at the rim */}
        <radialGradient id={`wash-${uid}`} cx={CX} cy={CY} r={BAND_R + 3} gradientUnits="userSpaceOnUse">
          <stop offset="0.45" stopColor={colour} stopOpacity={0} />
          <stop offset="1" stopColor={colour} stopOpacity={0.4} />
        </radialGradient>

        {/* Centre hub — raised, lit from above */}
        <radialGradient id={`hub-${uid}`} cx="50%" cy="30%" r="75%">
          <stop offset="0" style={{ stopColor: T.hubHi }} />
          <stop offset="1" style={{ stopColor: T.hubLo }} />
        </radialGradient>
      </defs>

      {/* ── Bezel + dial face ── */}
      <circle cx={CX} cy={CY} r={BEZEL_R} fill={`url(#bezel-${uid})`} />
      <circle cx={CX} cy={CY} r={FACE_R} style={{ fill: T.face }} />

      {/* ── Lit sector behind the band ── */}
      {hasFill && <path d={sectorPath(START_DEG, needleDeg, BAND_R + 3)} fill={`url(#wash-${uid})`} />}

      {/* ── Track (full sweep) ── */}
      <path d={arcPath(START_DEG, endDeg, BAND_R)} fill="none" strokeWidth={BAND_W} strokeLinecap="butt" style={{ stroke: T.track }} />

      {/* ── Redline zone ── */}
      {redlineFraction !== undefined && (
        <path
          d={arcPath(START_DEG + redlineFraction * SWEEP_DEG, endDeg, BAND_R)}
          fill="none"
          stroke={redlineColour}
          strokeOpacity={0.35}
          strokeWidth={BAND_W}
        />
      )}

      {/* ── Lit band: soft glow underlay + solid band (no SVG filters — cheap on a Pi) ── */}
      {hasFill && (
        <>
          <path d={arcPath(START_DEG, needleDeg, BAND_R)} fill="none" stroke={colour} strokeOpacity={0.22} strokeWidth={BAND_W + 8} />
          <path
            d={arcPath(START_DEG, needleDeg, BAND_R)}
            fill="none"
            stroke={colour}
            strokeWidth={BAND_W}
            strokeLinecap="butt"
            style={{ transition: 'stroke 0.2s linear' }}
          />
        </>
      )}

      {/* ── Tick marks (inside the band) ── */}
      <g aria-hidden="true">
        {ticks.map((t, i) => {
          const a = polar(t.deg, t.major ? BAND_R - 17 : BAND_R - 12)
          const b = polar(t.deg, BAND_R - 7)
          return (
            <line
              key={i}
              x1={a.x} y1={a.y}
              x2={b.x} y2={b.y}
              strokeWidth={t.major ? 2 : 1.1}
              strokeLinecap="round"
              style={{ stroke: t.major ? T.text : T.dim, opacity: t.major && t.frac > f ? 0.55 : 1 }}
            />
          )
        })}

        {/* ── Scale numbers ── */}
        {ticks.filter(t => t.lbl !== undefined).map((t, i) => {
          const pt = polar(t.deg, NUM_R)
          return (
            <text
              key={i}
              x={pt.x} y={pt.y}
              textAnchor="middle" dominantBaseline="central"
              fontSize={11}
              style={{ fill: T.text, fontFamily: MONO, opacity: t.frac > f ? 0.6 : 0.95 }}
            >
              {t.lbl}
            </text>
          )
        })}
      </g>

      {/* ── Needle — drawn pointing right, rotated into place (smooth CSS transition) ── */}
      <g
        style={{
          transform: `rotate(${needleDeg}deg)`,
          transformOrigin: `${CX}px ${CY}px`,
          transition: 'transform 0.12s linear',
        }}
      >
        {!isBad && (
          <line
            x1={CX + HUB_R} y1={CY}
            x2={CX + BAND_R + 9} y2={CY}
            stroke={colour}
            strokeOpacity={0.45}
            strokeWidth={8}
            strokeLinecap="round"
          />
        )}
        <line
          x1={CX + HUB_R} y1={CY}
          x2={CX + BAND_R + 9} y2={CY}
          strokeWidth={3}
          strokeLinecap="round"
          style={{ stroke: isBad ? T.dim : needleColour }}
        />
      </g>

      {/* ── Centre hub ── */}
      <circle cx={CX} cy={CY} r={HUB_R + 4} fill="#000000" fillOpacity={0.35} />
      <circle cx={CX} cy={CY} r={HUB_R} fill={`url(#hub-${uid})`} strokeWidth={1} style={{ stroke: T.surfaceEdge }} />

      {/* ── Centre readout ── */}
      <text
        x={CX} y={CY + 2}
        textAnchor="middle" dominantBaseline="central"
        fontSize={isBad ? 34 : 40}
        fontWeight={300}
        style={{ fill: isBad ? T.muted : T.text, fontFamily: SANS, letterSpacing: '-0.02em' }}
      >
        {isBad ? '--' : value}
      </text>

      {/* Unit */}
      <text
        x={CX} y={CY + 30}
        textAnchor="middle"
        fontSize={11}
        style={{ fill: T.muted, fontFamily: MONO, letterSpacing: '0.08em' }}
      >
        {unit}
      </text>

      {/* ── Status pill, sign-style, in the open bottom of the dial ── */}
      {badge && (
        <g>
          <rect
            x={CX - 24} y={CY + 62}
            width={48} height={18}
            rx={5}
            fill="none"
            stroke={badge.colour}
            strokeWidth={1.25}
          />
          <text
            x={CX} y={CY + 71}
            textAnchor="middle" dominantBaseline="central"
            fontSize={9}
            fontWeight={700}
            fill={badge.colour}
            style={{ fontFamily: MONO, letterSpacing: '0.1em' }}
          >
            {badge.text}
          </text>
        </g>  
      )}

      {/* ── Gauge label ── */}
      <text
        x={CX} y={CY + 100}
        textAnchor="middle"
        fontSize={11}
        style={{ fill: T.muted, fontFamily: MONO, letterSpacing: '0.16em' }}
      >
        {label.toUpperCase()}
      </text>
    </svg>
  )
}

// Keep old name exported so existing code that imports GaugeBase still compiles
export { DialGauge as GaugeBase }
export type { DialGaugeProps as GaugeBaseProps }