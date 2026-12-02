// Evaluations: a form (criteria in groups, rated 1 to `scale`) filled in for an archer on a date.

export type Criterion = { key: string; label: string; group: string; description: string; low: string; high: string }
/** A form that ships with Fletchr (#202). Its criteria carry the keys of the built-in texts, so the team's copy keeps them. */
export type FormStarter = { key: string; name: string; description: string; scale: number; criteria: Criterion[] }
export type RatedScore = { criterion: string; rating: number; comment?: string; media?: string | null; frame?: number | null; time_ms?: number | null }

/** The criteria in the order of the form, with the groups in the order they first appear. */
export function groupCriteria<T extends { group: string }>(criteria: T[]): { group: string; items: T[] }[] {
  const groups: { group: string; items: T[] }[] = []
  for (const item of criteria) {
    const last = groups.find((g) => g.group === item.group)
    if (last) last.items.push(item)
    else groups.push({ group: item.group, items: [item] })
  }
  return groups
}

/** The mean of the ratings, or null when nothing is rated. Rounded to one decimal. */
export function average(scores: { rating: number }[]): number | null {
  if (scores.length === 0) return null
  return Math.round((scores.reduce((sum, s) => sum + s.rating, 0) / scores.length) * 10) / 10
}

/** Ratings 1 to `scale`. */
export const ratings = (scale: number): number[] => Array.from({ length: scale }, (_, i) => i + 1)

/** The criterion rows of a form with what is rated for each, in the order of the form. Unrated criteria are left out of the scores that go to the server. */
export function toScores(rated: Record<string, { rating: number | null; comment: string; media: string | null; frame: number | null; timeMs: number | null }>): RatedScore[] {
  return Object.entries(rated)
    .filter(([, r]) => r.rating !== null)
    .map(([criterion, r]) => ({
      criterion,
      rating: r.rating!,
      comment: r.comment.trim(),
      ...(r.media ? { media: r.media, ...(r.frame !== null ? { frame: r.frame, time_ms: r.timeMs } : {}) } : {}), // a photo has no frame
    }))
}

/** A new key for a criterion typed in the app: the server makes it from the label when none is given, so a new row has none. */
export const blankCriterion = (group = ''): Partial<Criterion> & { label: string; group: string } => ({ label: '', group })

// The form editor in the browser works on groups: a criterion's group is the title of the group it is in. `id` is null for
// a new form; `ref` only keeps a group apart in the editor while its title is typed (it does not go to the server).
export type CriterionRow = { key?: string; label: string; description: string; low: string; high: string }
export type FormGroup = { ref: number; title: string; rows: CriterionRow[] }
export type FormDraft = { id: number | null; name: string; groups: FormGroup[] }

let nextRef = 0
export const newCriterionRow = (): CriterionRow => ({ label: '', description: '', low: '', high: '' })
export const newGroup = (): FormGroup => ({ ref: ++nextRef, title: '', rows: [newCriterionRow()] })

export function formDraftOf(form?: { id: number | null; name: string; criteria: Criterion[] }): FormDraft {
  if (!form) return { id: null, name: '', groups: [newGroup()] }
  const groups = groupCriteria(form.criteria).map((g) => ({
    ref: ++nextRef,
    title: g.group,
    rows: g.items.map((c) => ({ key: c.key, label: c.label, description: c.description ?? '', low: c.low ?? '', high: c.high ?? '' })),
  }))
  return { id: form.id, name: form.name, groups: groups.length ? groups : [newGroup()] }
}

/** A new form that starts from one Fletchr ships: saving makes it the team's own. */
export const formDraftOfStarter = (starter: FormStarter): FormDraft => formDraftOf({ id: null, name: starter.name, criteria: starter.criteria })

/** What the server takes: criteria in the order of the groups, each with its group's title. Rows without a label are left out. */
export function formBody(d: FormDraft) {
  return {
    name: d.name.trim(),
    criteria: d.groups.flatMap((g) =>
      g.rows
        .filter((r) => r.label.trim())
        .map((r) => ({ ...(r.key ? { key: r.key } : {}), label: r.label.trim(), group: g.title.trim(), description: r.description.trim(), low: r.low.trim(), high: r.high.trim() })),
    ),
  }
}

/** Equal for two drafts that would save the same form: tells whether there are unsaved changes. */
export const formSignature = (d: FormDraft) => JSON.stringify(formBody(d))

type Dated = { archer: number; date?: string | null; updated_at: string }
/** Per archer the newest evaluation: the later date, on the same date the later change. */
export function latestByArcher<T extends Dated>(evaluations: T[]): Map<number, T> {
  const latest = new Map<number, T>()
  for (const e of evaluations) {
    const seen = latest.get(e.archer)
    if (!seen || newer(e, seen)) latest.set(e.archer, e)
  }
  return latest
}
const newer = (a: Dated, b: Dated) => (a.date ?? '') > (b.date ?? '') || ((a.date ?? '') === (b.date ?? '') && a.updated_at > b.updated_at)

/** Oldest first, for a history read left to right. */
export const byDate = <T extends Dated>(evaluations: T[]): T[] => [...evaluations].sort((a, b) => (newer(a, b) ? 1 : newer(b, a) ? -1 : 0))

/** The rows of an archer's history: the criteria of the newest form, then those only older versions had (rated then, so
 * they stay readable), in the order of their groups. */
export function historyCriteria(newest: Criterion[], evaluations: { criteria: Criterion[] }[]): Criterion[] {
  const seen = new Set(newest.map((c) => c.key))
  const older: Criterion[] = []
  for (const e of evaluations)
    for (const c of e.criteria)
      if (!seen.has(c.key)) {
        seen.add(c.key)
        older.push(c)
      }
  return groupCriteria([...newest, ...older]).flatMap((g) => g.items)
}

/** The rating of one criterion, or null when it was not rated. */
export const ratingOf = (evaluation: { scores: { criterion: string; rating: number }[] }, key: string): number | null =>
  evaluation.scores.find((s) => s.criterion === key)?.rating ?? null

/** Moves item `from` to `to` in a copy of the list. */
export function moved<T>(list: T[], from: number, to: number): T[] {
  if (to < 0 || to >= list.length || from === to) return list
  const copy = [...list]
  copy.splice(to, 0, copy.splice(from, 1)[0]!)
  return copy
}
