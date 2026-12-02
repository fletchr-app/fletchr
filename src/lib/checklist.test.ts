import { describe, expect, it } from 'vitest'

import {
  canHaveLists,
  type Checklist,
  type ChecklistSection,
  draftBody,
  draftOf,
  draftOfStarter,
  draftSignature,
  eachInTurn,
  fromEditor,
  gridOf,
  isAnswered,
  listCounts,
  megabytes,
  pdfFileName,
  moved,
  newItem,
  openListArchers,
  progressOf,
  sectionSpans,
  toEditor,
} from './checklist'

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

describe('draft', () => {
  const template = { id: 4, name: 'Basics', description: '', sections }
  it('is unchanged after loading, changed after an edit', () => {
    const d = draftOf(template)
    const before = draftSignature(d)
    d.sections[0]!.items.push(newItem())
    expect(draftSignature(d)).toBe(before)
    d.sections[0]!.items.at(-1)!.title = 'Arrows'
    expect(draftSignature(d)).not.toBe(before)
  })
  it('starts a new template with one empty section', () => {
    expect(draftOf()).toMatchObject({ id: null, name: '', sections: [{ title: '', items: [{ title: '' }] }] })
  })
  it('starts a new template from a checklist Fletchr ships, without keys', () => {
    const starter = {
      key: 'beginners',
      name: 'Course',
      description: 'Six lessons',
      sections: [{ title: 'Lesson 1', text: '', items: [{ title: 'Eye', description: '', kind: 'choice' as const, options: [], field: 'dominant_eye' as const }, { title: 'Stance', description: '', kind: 'tick' as const }] }],
    }
    const d = draftOfStarter(starter)
    expect(d.id).toBeNull()
    expect(draftBody(d)).toEqual({
      name: 'Course',
      description: 'Six lessons',
      badge: null,
      sections: [{ title: 'Lesson 1', text: '', items: [{ title: 'Eye', description: '', kind: 'choice', field: 'dominant_eye' }, { title: 'Stance', description: '', kind: 'tick', options: [] }] }],
    })
  })
})

describe('assigning', () => {
  it('offers archers and coaches who shoot', () => {
    expect(canHaveLists({ role: 'archer' })).toBe(true)
    expect(canHaveLists({ role: 'coach', also_shoots: false })).toBe(false)
    expect(canHaveLists({ role: 'admin', also_shoots: true })).toBe(true)
  })
  it('marks open lists and counts lists per template', () => {
    const lists = [
      { archer: 1, template: 4, finished_at: null },
      { archer: 2, template: 4, finished_at: '2026-11-01T00:00:00Z' },
      { archer: 3, template: 5, finished_at: null },
      { archer: 3, template: null, finished_at: null },
    ]
    expect([...openListArchers(lists, 4)]).toEqual([1])
    expect(Object.fromEntries(listCounts(lists))).toEqual({ 4: 2, 5: 1 })
  })
  it('goes one after the other and answers the failures', async () => {
    const order: number[] = []
    const progress: number[] = []
    const failed = await eachInTurn(
      [1, 2, 3],
      async (n) => {
        order.push(n)
        if (n === 3) throw new Error('offline')
        return n !== 2
      },
      (done) => progress.push(done),
    )
    expect(order).toEqual([1, 2, 3])
    expect(progress).toEqual([1, 2, 3])
    expect(failed).toEqual([2, 3])
  })
})

describe('sectionSpans', () => {
  it('skips empty sections', () => {
    expect(sectionSpans([...sections, { key: 'empty', title: 'Empty', items: [] }])).toEqual([{ key: 'lesson_1', title: 'Lesson 1', span: 3 }])
  })
})

describe('megabytes', () => {
  it('has one decimal and is never 0', () => {
    expect(megabytes(1)).toBe(0.1)
    expect(megabytes(1024 * 1024)).toBe(1)
    expect(megabytes(3.46 * 1024 * 1024)).toBe(3.5)
    expect(megabytes(10 * 1024 * 1024)).toBe(10)
  })
})

describe('pdfFileName', () => {
  it('keeps the name, drops what a file name cannot have and ends in .pdf', () => {
    expect(pdfFileName('Anfängerheft.pdf')).toBe('Anfängerheft.pdf')
    expect(pdfFileName('Heft 2026.PDF')).toBe('Heft 2026.pdf')
    expect(pdfFileName('a/b:c?.pdf')).toBe('a_b_c_.pdf')
    expect(pdfFileName('booklet')).toBe('booklet.pdf')
    expect(pdfFileName('..')).toBe('checklist.pdf')
    expect(pdfFileName('')).toBe('checklist.pdf')
  })
})
