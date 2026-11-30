import { describe, expect, it } from 'vitest'

import type { LogShot } from './log-model'
import { arrowCall, changedShot, endCall } from './speech'

const shot = (id: string, value: number | null, extra: Partial<LogShot> = {}): LogShot => ({ id, value, is_x: false, is_miss: false, ...extra })

describe('arrowCall', () => {
  it('says the value, X or miss', () => {
    expect(arrowCall(shot('a', 9))).toEqual({ key: 'speech.value', params: { n: 9 } })
    expect(arrowCall(shot('a', 10, { is_x: true }))).toEqual({ key: 'speech.x' })
    expect(arrowCall(shot('a', 0, { is_miss: true }))).toEqual({ key: 'speech.miss' })
    expect(arrowCall(shot('a', null))).toBeNull()
  })
})

describe('changedShot', () => {
  it('finds a new arrow', () => {
    expect(changedShot([shot('a', 9)], [shot('a', 9), shot('b', 7)])?.id).toBe('b')
  })
  it('finds an arrow moved into another ring', () => {
    expect(changedShot([shot('a', 9), shot('b', 7)], [shot('a', 10), shot('b', 7)])?.id).toBe('a')
  })
  it('stays quiet for a move within the ring, a removal or a new number', () => {
    expect(changedShot([shot('a', 9)], [{ ...shot('a', 9), x: 0.1 } as LogShot])).toBeNull()
    expect(changedShot([shot('a', 9), shot('b', 7)], [shot('a', 9)])).toBeNull()
    expect(changedShot([shot('a', 9)], [shot('a', 9, { arrow_number: 3 })])).toBeNull()
  })
})

describe('endCall', () => {
  it('carries the end number and both totals', () => {
    expect(endCall(4, 28, 112)).toEqual({ key: 'speech.end', params: { n: 4, total: 28, sum: 112 } })
  })
})
