// The coach notes of an archer as a history (the browser's notes page, #207). No Vue.
type Dated = { at?: string; created_at: string }
export type NoteFilter = { session: string; from: string; to: string }
export const NO_FILTER: NoteFilter = { session: '', from: '', to: '' }

/** The time a note is about. */
export const noteTime = (n: Dated): string => n.at ?? n.created_at

/** Midnight at the start of a local day (`YYYY-MM-DD`), `add` days later. */
function dayStart(day: string, add = 0): Date {
  const [y, m, d] = day.split('-').map(Number)
  return new Date(y!, m! - 1, d! + add)
}

/** Newest first; only those of the session and the days asked for (both days included, on this device's clock). */
export function noteHistory<T extends Dated & { session?: string | null }>(notes: readonly T[], filter: NoteFilter = NO_FILTER): T[] {
  const when = (n: T) => new Date(noteTime(n)).getTime()
  return notes
    .filter((n) => !filter.session || n.session === filter.session)
    .filter((n) => !filter.from || when(n) >= dayStart(filter.from).getTime())
    .filter((n) => !filter.to || when(n) < dayStart(filter.to, 1).getTime())
    .sort((a, b) => when(b) - when(a))
}

/** The time of a note about this day: noon, so it stays on that day nearby; for today (or no day) undefined, the server takes now. */
export function timeAbout(day: string, today: string): string | undefined {
  if (!day || day === today) return undefined
  const noon = dayStart(day)
  noon.setHours(12)
  return noon.toISOString()
}
