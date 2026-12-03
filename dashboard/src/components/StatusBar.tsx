/**
 * StatusBar — BLE icon, clock, day/night toggle.
 */

interface Props {
  bleConnected: boolean
  theme: 'day' | 'night'
  onToggleTheme: () => void
}

export function StatusBar({ bleConnected, theme, onToggleTheme }: Props) {
  const now = new Date()
  const time = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

  return (
    <div
      data-testid="status-bar"
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '4px 16px',
        background: '#0f172a',
        borderBottom: '1px solid #1e293b',
        height: 36,
      }}
    >
      <span
        data-testid="ble-icon"
        data-connected={bleConnected}
        title={bleConnected ? 'BLE connected' : 'BLE disconnected'}
        style={{ color: bleConnected ? '#22c55e' : '#64748b', fontSize: 16 }}
      >
        ⬡
      </span>
      <span data-testid="clock" style={{ color: '#94a3b8', fontSize: 14, fontFamily: 'monospace' }}>
        {time}
      </span>
      <button
        data-testid="theme-toggle"
        onClick={onToggleTheme}
        style={{
          background: 'none',
          border: 'none',
          color: '#94a3b8',
          cursor: 'pointer',
          fontSize: 16,
        }}
      >
        {theme === 'night' ? '☀' : '☾'}
      </button>
    </div>
  )
}
