/**
 * ViewSwitcher — the pill menu that picks what the centre of the cluster shows.
 */

import type { KeyboardEvent, ReactNode } from 'react'
import { C, MONO } from './clusterTheme'

export type ClusterView = 'car' | 'nav' | 'efficiency' | 'music'

const VIEWS: { id: ClusterView; label: string; icon: ReactNode }[] = [
  {
    id: 'car',
    label: 'Car',
    icon: <path d="M4 16.5v-4.3l2.1-5.4h11.8l2.1 5.4v4.3zM4 12.2h16M6.5 16.5v2M17.5 16.5v2M7 14.4h1.5M15.5 14.4H17" />,
  },
  {
    id: 'nav',
    label: 'Nav',
    icon: <path d="M20.5 3.5L3.5 10.8l7.2 2.3 2.4 7.4z" fill="currentColor" />,
  },
  {
    id: 'efficiency',
    label: 'Efficiency',
    icon: <path d="M5 19.5c0-8.6 5.3-13.8 14.5-14.5 0 9.3-5.3 14.5-14 14.5zM5 19.5l7.4-7.4" />,
  },
  {
    id: 'music',
    label: 'Music',
    icon: <path d="M3.5 10.5v3M7 7.5v9M10.5 4.5v15M14 8v8M17.5 6v12M21 10.5v3" />,
  },
]

interface Props {
  value: ClusterView
  onChange: (v: ClusterView) => void
}

export function ViewSwitcher({ value, onChange }: Props) {
  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
    e.preventDefault()
    const i = VIEWS.findIndex(v => v.id === value)
    const next = VIEWS[(i + (e.key === 'ArrowRight' ? 1 : VIEWS.length - 1)) % VIEWS.length]
    onChange(next.id)
    const btn = e.currentTarget.querySelector<HTMLButtonElement>(`[data-view="${next.id}"]`)
    btn?.focus()
  }

  return (
    <div
      role="tablist"
      aria-label="Centre display"
      data-testid="view-switcher"
      onKeyDown={onKeyDown}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 2,
        padding: 4,
        borderRadius: 999,
        background: C.surface,
        border: `1px solid ${C.surfaceEdge}`,
        boxShadow: 'inset 0 1px 2px rgba(0,0,0,0.5)',
      }}
    >
      {VIEWS.map(v => {
        const selected = v.id === value
        return (
          <button
            key={v.id}
            type="button"
            role="tab"
            aria-selected={selected}
            aria-controls="cluster-view"
            aria-label={v.label}
            tabIndex={selected ? 0 : -1}
            data-testid={`view-tab-${v.id}`}
            data-view={v.id}
            onClick={() => onChange(v.id)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 8,
              height: 44,
              minWidth: 48,
              padding: selected ? '0 16px 0 12px' : '0 10px',
              border: 'none',
              borderRadius: 999,
              cursor: 'pointer',
              fontFamily: MONO,
              fontSize: 14,
              fontWeight: 600,
              color: selected ? C.face : C.muted,
              background: selected ? C.text : 'transparent',
              boxShadow: selected ? '0 2px 10px rgba(0,0,0,0.45)' : 'none',
              transition: 'background 0.15s, color 0.15s, padding 0.15s',
            }}
          >
            <svg
              viewBox="0 0 24 24"
              width={22}
              height={22}
              fill="none"
              stroke="currentColor"
              strokeWidth={1.8}
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              {v.icon}
            </svg>
            {selected && <span aria-hidden="true">{v.label}</span>}
          </button>
        )
      })}
    </div>
  )
}
