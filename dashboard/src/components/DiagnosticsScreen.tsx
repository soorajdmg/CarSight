/**
 * DiagnosticsScreen — shown at boot until backend reports `ready`.
 * Lists pass/fail per subsystem; hides when backendReady = true.
 */

export interface DiagResult {
  subsystem: string
  passed: boolean
  message?: string
}

interface Props {
  results: DiagResult[]
  backendReady: boolean
}

export function DiagnosticsScreen({ results, backendReady }: Props) {
  if (backendReady) return null

  return (
    <div
      data-testid="diagnostics-screen"
      style={{
        position: 'fixed',
        inset: 0,
        background: '#020617',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 999,
      }}
    >
      <h1 style={{ color: '#f1f5f9', marginBottom: 24 }}>CarSight — Starting up</h1>
      <div style={{ minWidth: 300 }}>
        {results.map(r => (
          <div
            key={r.subsystem}
            data-testid={`diag-${r.subsystem}`}
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              padding: '6px 0',
              borderBottom: '1px solid #1e293b',
              color: r.passed ? '#22c55e' : '#ef4444',
            }}
          >
            <span>{r.subsystem}</span>
            <span>{r.passed ? '✓ PASS' : '✗ FAIL'}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
