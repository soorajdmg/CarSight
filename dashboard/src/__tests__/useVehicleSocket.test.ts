/**
 * T-06-02 acceptance tests for useVehicleSocket.
 *
 * Key acceptance criterion:
 *   "mock server goes away, hook calls onStale callback within 1 s"
 *
 * We mock the WebSocket class with a controllable fake.
 */

import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useVehicleSocket, type VehicleState } from '../hooks/useVehicleSocket'

// ── Fake WebSocket ────────────────────────────────────────────────────────────

type WsEventMap = { onopen: null; onmessage: null; onclose: null; onerror: null }

class FakeWebSocket {
  static OPEN = 1
  static CLOSED = 3

  readyState = FakeWebSocket.OPEN
  onopen: (() => void) | null = null
  onmessage: ((evt: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null

  sentMessages: string[] = []

  static instances: FakeWebSocket[] = []

  constructor(_url: string) {
    FakeWebSocket.instances.push(this)
    // Simulate async open
    setTimeout(() => this.onopen?.(), 0)
  }

  send(data: string) {
    this.sentMessages.push(data)
  }

  close() {
    this.readyState = FakeWebSocket.CLOSED
    this.onclose?.()
  }

  /** Test helper: push a message to the hook */
  simulateMessage(state: VehicleState) {
    this.onmessage?.({ data: JSON.stringify(state) })
  }

  /** Test helper: simulate server disconnect */
  simulateClose() {
    this.readyState = FakeWebSocket.CLOSED
    this.onclose?.()
  }
}

function makeFakeState(seq = 1): VehicleState {
  return {
    type: 'state',
    seq,
    ts: Date.now(),
    signals: {
      fuel: { v: 50, u: '%', st: 'LIVE', age: 10 },
    },
    warnings: [],
    nav: null,
    ble: { connected: false },
    mode: 'normal',
  }
}

// ── Setup ─────────────────────────────────────────────────────────────────────

beforeEach(() => {
  FakeWebSocket.instances = []
  vi.stubGlobal('WebSocket', FakeWebSocket)
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('useVehicleSocket', () => {
  it('state is null before connection', () => {
    const { result } = renderHook(() => useVehicleSocket({ staleTimeoutMs: 1000 }))
    expect(result.current.state).toBeNull()
  })

  it('updates state on message', async () => {
    const { result } = renderHook(() => useVehicleSocket({ staleTimeoutMs: 1000 }))
    await act(async () => { vi.runAllTimers() })

    const ws = FakeWebSocket.instances[0]
    act(() => { ws.simulateMessage(makeFakeState(42)) })

    expect(result.current.state?.seq).toBe(42)
    expect(result.current.state?.signals.fuel.st).toBe('LIVE')
  })

  it('calls onStale and marks signals STALE after staleTimeoutMs with no message', async () => {
    const onStale = vi.fn()
    const { result } = renderHook(() =>
      useVehicleSocket({ staleTimeoutMs: 1000, onStale }),
    )

    // Open connection and receive one message
    await act(async () => { vi.runAllTimers() })
    const ws = FakeWebSocket.instances[0]
    act(() => { ws.simulateMessage(makeFakeState(1)) })
    expect(result.current.state?.signals.fuel.st).toBe('LIVE')

    // Advance past stale timeout without any new message
    act(() => { vi.advanceTimersByTime(1001) })

    expect(onStale).toHaveBeenCalledOnce()
    expect(result.current.state?.signals.fuel.st).toBe('STALE')
  })

  it('resets stale timer on each new message', async () => {
    const onStale = vi.fn()
    const { result } = renderHook(() =>
      useVehicleSocket({ staleTimeoutMs: 1000, onStale }),
    )
    await act(async () => { vi.runAllTimers() })
    const ws = FakeWebSocket.instances[0]

    // Send messages at 400 ms intervals — should never stale
    act(() => { ws.simulateMessage(makeFakeState(1)) })
    act(() => { vi.advanceTimersByTime(400) })
    act(() => { ws.simulateMessage(makeFakeState(2)) })
    act(() => { vi.advanceTimersByTime(400) })
    act(() => { ws.simulateMessage(makeFakeState(3)) })
    act(() => { vi.advanceTimersByTime(400) })

    expect(onStale).not.toHaveBeenCalled()
    expect(result.current.state?.signals.fuel.st).toBe('LIVE')
  })

  it('sendCommand sends JSON to the WebSocket', async () => {
    const { result } = renderHook(() => useVehicleSocket({ staleTimeoutMs: 1000 }))
    await act(async () => { vi.runAllTimers() })
    const ws = FakeWebSocket.instances[0]

    act(() => { result.current.sendCommand({ type: 'ack_warning', id: 'FUEL_LOW' }) })
    expect(ws.sentMessages).toHaveLength(1)
    expect(JSON.parse(ws.sentMessages[0])).toEqual({ type: 'ack_warning', id: 'FUEL_LOW' })
  })
})
