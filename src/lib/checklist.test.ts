import { describe, expect, it } from 'vitest'

import { type Checklist, type ChecklistSection, fromEditor, gridOf, isAnswered, moved, progressOf, toEditor } from './checklist'

const sections: ChecklistSection[] = [
  {
    key: 'lesson_1',
    title: 'Lesson 1',
    text: '',
    items: [
      { key: 'line', title: 'Shooting line', description: '', kind: 'tick', options: [] },
      { key: 'bow', title: 'Bow', description: '', kind: 'choice', options: ['RH', 'LH'] },
      { key: 'eye', title: 'Eye', description: '', kind: 'choice', options: ['right', 'left'], field: 'dominant_eye' },
    ],
  },
]

describe('editor rows', () => {
  it('round-trips a template', () => {
    expect(fromEditor(toEditor(sections))).toEqual([
      {
        key: 'lesson_1',
        title: 'Lesson 1',
        text: '',
        items: [
          { key: 'line', title: 'Shooting line', description: '', kind: 'tick', options: [] },
          { key: 'bow', title: 'Bow', description: '', kind: 'choice', options: ['RH', 'LH'] },
          { key: 'eye', title: 'Eye', description: '', kind: 'choice', field: 'dominant_eye' },
        ],
      },
    ])
  })
  it('leaves out rows without a title and trims options', () => {
    const rows = toEditor(sections)
    rows[0]!.items.push({ title: ' ', description: '', kind: 'tick', options: '', field: 'dominant_eye' })
    rows[0]!.items[1]!.options = ' RH ,LH,, '
    rows.push({ title: '', text: '', items: [] })
    const out = fromEditor(rows)
    expect(out).toHaveLength(1)
    expect(out[0]!.items).toHaveLength(3)
    expect(out[0]!.items[1]).toMatchObject({ options: ['RH', 'LH'] })
  })
})

describe('progress', () => {
  it('counts ticks and answers', () => {
    expect(isAnswered({ done: false, value: 'LH' })).toBe(true)
    expect(isAnswered({ done: false, value: '' })).toBe(false)
    expect(isAnswered(undefined)).toBe(false)
    expect(progressOf({ done: 3, total: 3 }).complete).toBe(true)
    expect(progressOf({ done: 0, total: 0 }).complete).toBe(false)
  })
})

describe('moved', () => {
  it('moves within bounds only', () => {
    expect(moved([1, 2, 3], 0, 1)).toEqual([2, 1, 3])
    expect(moved([1, 2, 3], 0, -1)).toEqual([1, 2, 3])
  })
})

describe('gridOf', () => {
  const list = (archer: number, name: string, created: string): Checklist =>
    ({ uid: `${archer}-${created}`, archer, archer_name: name, created_at: created, entries: [], sections, done: 0, total: 3 }) as unknown as Checklist
  it('keeps the newest list per archer, by name', () => {
    const rows = gridOf([list(2, 'Zoe', '2026-11-01'), list(1, 'Anna', '2026-11-01'), list(2, 'Zoe', '2026-11-20')])
    expect(rows.map((r) => r.list.uid)).toEqual(['1-2026-11-01', '2-2026-11-20'])
  })
})
