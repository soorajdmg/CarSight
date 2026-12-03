/**
 * Design tokens for the CarSight instrument cluster.
 * All colour/font constants live here — components import from this file.
 */

// ── Colour palette (night mode defaults) ─────────────────────────────────────

export const C = {
  // Chrome / shell
  shell:       '#0d0d10',
  shellEdge:   'rgba(255,255,255,0.08)',
  face:        '#111114',

  // Surfaces (cards, pills)
  surface:     '#1a1a1f',
  surfaceEdge: 'rgba(255,255,255,0.07)',

  // Track (progress bars)
  track:       'rgba(255,255,255,0.1)',

  // Text
  text:        '#f5f5f7',
  muted:       '#8e8e93',
  dim:         'rgba(255,255,255,0.18)',
}

// ── Status / signal colours ───────────────────────────────────────────────────

export const STATUS = {
  ok:   '#30d158',   // green
  warn: '#ff9f0a',   // amber
  crit: '#ff453a',   // red
  sim:  '#64d2ff',   // blue
  demo: '#bf5af2',   // purple
  ble:  '#30d158',   // same as ok
}

// ── Typography ────────────────────────────────────────────────────────────────

export const SANS = '-apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", system-ui, sans-serif'
export const MONO = '"SF Mono", "Fira Code", "Fira Mono", "Roboto Mono", ui-monospace, monospace'

// ── Per-theme CSS custom property overrides ───────────────────────────────────

export const THEME_VARS: Record<'night' | 'day', Record<string, string>> = {
  night: {
    '--cs-bg':    '#050506',
    '--cs-fg':    '#f5f5f7',
  },
  day: {
    '--cs-bg':    '#dcdde2',
    '--cs-fg':    '#111113',
  },
}
