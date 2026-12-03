// Smoke test — verifies vitest and @testing-library/jest-dom are wired up.
import { expect, it } from 'vitest'

it('vitest is configured', () => {
  expect(1 + 1).toBe(2)
})
