import { describe, expect, it } from 'vitest'
import { accountAge, mergeEvents } from './events.js'

describe('mergeEvents', () => {
  it('removes duplicates, keeps the latest copy and sorts newest first', () => {
    const merged = mergeEvents(
      [{ event_id: '1', v: 'old' }],
      [{ event_id: '2' }, { event_id: '1', v: 'new' }],
    )
    expect(merged.map((e) => e.event_id)).toEqual(['2', '1'])
    expect(merged[1].v).toBe('new')
  })
})

describe('accountAge', () => {
  it('picks a readable unit', () => {
    expect(accountAge('2026-01-01T00:00:00Z', '2026-01-01T05:00:00Z')).toBe('5 hours')
    expect(accountAge('2026-01-01T00:00:00Z', '2026-01-11T00:00:00Z')).toBe('10 days')
    expect(accountAge('2020-01-01T00:00:00Z', '2026-06-01T00:00:00Z')).toBe('6 years')
  })
})
