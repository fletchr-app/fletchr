import { expect, it } from 'vitest'

import { noteHistory, NO_FILTER, timeAbout } from './note-history'

const local = (day: number, hour: number) => new Date(2026, 10, day, hour).toISOString()
const notes = [
  { id: 1, session: 'a', created_at: local(5, 23) },
  { id: 2, session: null, created_at: local(20, 10), at: local(6, 0) }, // written later, about the 6th
  { id: 3, session: 'a', created_at: local(8, 12) },
]
const ids = (filter = NO_FILTER) => noteHistory(notes, filter).map((n) => n.id)

it('lists notes by the time they are about, newest first', () => {
  expect(ids()).toEqual([3, 2, 1])
})

it('filters by session and by days, both days included', () => {
  expect(ids({ ...NO_FILTER, session: 'a' })).toEqual([3, 1])
  expect(ids({ ...NO_FILTER, from: '2026-11-06' })).toEqual([3, 2])
  expect(ids({ ...NO_FILTER, to: '2026-11-05' })).toEqual([1])
  expect(ids({ session: 'a', from: '2026-11-05', to: '2026-11-08' })).toEqual([3, 1])
})

it('puts a note about an earlier day at noon, and leaves today to the server', () => {
  expect(timeAbout('2026-11-05', '2026-11-08')).toBe(local(5, 12))
  expect(timeAbout('2026-11-08', '2026-11-08')).toBeUndefined()
  expect(timeAbout('', '2026-11-08')).toBeUndefined()
})
