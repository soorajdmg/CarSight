/**
 * StatusBar — clock (centred) and the BLE light.
 * Styled as the cluster's top strip: the clock sits in a raised pill in the
 * exact centre; the BLE light sits at the outer end of the right telltale tray
 * (see Telltales.tsx, which reserves that slot).
 *
 * `theme` / `onToggleTheme` are optional and unused: the cluster no longer
 * shows a theme button. The bar fills its parent's height, so the clock lines
 * up with the telltale trays laid over it.
 */

import { C, MONO, STATUS } from './clusterTheme'

interface Props {
  bleConnected: boolean
  /** No longer used — kept optional so older callers still compile */
  theme?: 'day' | 'night'
  /** No longer used — kept optional so older callers still compile */
  onToggleTheme?: () => void
}

/** Right inset of the BLE light; Telltales.tsx keeps a matching slot in its right tray. */
export const BLE_SLOT_PX = 38

export function StatusBar({ bleConnected }: Props) {
  const now = new Date()
  const time = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

  return (
    <div
      data-testid="status-bar"
      style={{
        display: 'grid',
        gridTemplateColumns: 'minmax(0, 1fr) auto minmax(0, 1fr)',
        alignItems: 'center',
        height: '100%',
        minHeight: 34,
      }}
    >
      <div />

      <span
        data-testid="clock"
        style={{
          justifySelf: 'center',
          padding: '3px 14px',
          borderRadius: 9,
          fontFamily: MONO,
          fontSize: 14,
          fontWeight: 600,
          fontStyle: 'italic',
          letterSpacing: '0.04em',
          fontVariantNumeric: 'tabular-nums',
          whiteSpace: 'nowrap',
          color: C.text,
          background: `linear-gradient(180deg, ${C.surfaceEdge}, ${C.surface})`,
          border: `1px solid ${C.shellEdge}`,
          boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.08), 0 2px 10px rgba(0,0,0,0.45)',
        }}
      >
        {time}
      </span>

      <span
        data-testid="ble-icon"
        data-connected={bleConnected}
        role="img"
        aria-label={bleConnected ? 'BLE connected' : 'BLE disconnected'}
        title={bleConnected ? 'BLE connected' : 'BLE disconnected'}
        style={{
          justifySelf: 'end',
          width: BLE_SLOT_PX,
          display: 'inline-flex',
          justifyContent: 'center',
          // Sits above the telltale tray that is laid over this bar
          position: 'relative',
          zIndex: 1,
          color: bleConnected ? STATUS.ble : C.muted,
          opacity: bleConnected ? 1 : 0.42,
          filter: bleConnected ? 'drop-shadow(0 0 5px rgba(10,132,255,0.7))' : 'none',
          transition: 'color 0.2s, opacity 0.2s, filter 0.2s',
        }}
      >
        {/* Bluetooth rune */}
        <svg viewBox="0 0 24 24" width={20} height={20} fill="none" stroke="currentColor" strokeWidth={2.2}
          strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M6.5 7l11 10-5.5 4.5v-19L17.5 7l-11 10" />
        </svg>
      </span>
    </div>
  )
}