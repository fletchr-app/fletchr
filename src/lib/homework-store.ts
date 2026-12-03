// The homework on the phone (specs/design/homework.md, "Offline"): a copy of what the server shows you, and the writes that have
// not reached it yet. What the screens show is the copy with the waiting writes laid over it (`shownHomework`), so a pull can
// replace a row as a whole and never undoes a tick that is still on its way. Pure functions only.
import type { Homework } from './homework.ts';

type WriteBase = {
  /** The write's own id on the phone. */
  id: string;
  /** When it was made on the phone. */
  at: string;
  /** Set when the server refused it. */
  error?: string;
  /** The homework was withdrawn: trying again cannot help. */
  gone?: boolean;
};

export type HomeworkText = { title: string; description: string; link: string; due_on: string | null };
export type NewHomework = HomeworkText & { team: number; starts_on: string; per_week: number | null };
export type HomeworkArcher = { uid: string; archer: number; name: string; managed: boolean };

export type HomeworkWrite = WriteBase &
  (
    | { kind: 'give'; group: string; archers: HomeworkArcher[]; homework: NewHomework }
    | { kind: 'tick'; uid: string; day: string; done: boolean; comment: string }
  );

/** A write as the screens make it: id, time and outcome are added by the store. */
export type NewHomeworkWrite = HomeworkWrite extends infer W ? (W extends HomeworkWrite ? Omit<W, 'id' | 'at' | 'error' | 'gone'> : never) : never;

export type HomeworkStore = {
  rows: Homework[];
  writes: HomeworkWrite[];
  /** Where the last pull got to (the newest change the server sent). */
  lastPull?: string;
};

export const EMPTY_HOMEWORK: HomeworkStore = { rows: [], writes: [] };

export type HomeworkAction =
  | { type: 'load'; state: HomeworkStore }
  | { type: 'reset' }
  /** From a pull. `full`: everything the phone keeps, so a row not among them is dropped (too old, or you lost access). */
  | { type: 'pulled'; changed: Homework[]; gone: string[]; lastPull?: string; full?: boolean }
  /** What a screen just read from the server. With `archer`, all homework of that archer: a row not among them is gone. */
  | { type: 'saved'; rows: Homework[]; archer?: number }
  | { type: 'forget'; uids: string[] }
  | { type: 'write'; write: HomeworkWrite }
  /** The server took the write and answered with the rows as they are now. */
  | { type: 'sent'; id: string; rows: Homework[] }
  | { type: 'failed'; id: string; error: string; gone?: boolean }
  | { type: 'retryFailed' }
  | { type: 'discardFailed' };

/** Two writes with the same key: the newer replaces the older (the last word on a day is the one that counts). */
const writeKey = (w: NewHomeworkWrite) => (w.kind === 'give' ? `${w.group}/give` : `${w.uid}/${w.day}`);

const newestFirst = (a: Homework, b: Homework) => b.created_at.localeCompare(a.created_at);

/** Lays `incoming` over `rows`; a row the phone already knows in a newer state is kept (an answer can overtake a pull). */
function merge(rows: Homework[], incoming: Homework[], drop: (h: Homework) => boolean = () => false): Homework[] {
  const known = new Map(rows.filter((h) => !drop(h)).map((h) => [h.uid, h]));
  for (const h of incoming) {
    const seen = known.get(h.uid);
    if (!seen || h.updated_at >= seen.updated_at) known.set(h.uid, h);
  }
  return [...known.values()].sort(newestFirst);
}

export function reduceHomework(state: HomeworkStore, action: HomeworkAction): HomeworkStore {
  switch (action.type) {
    case 'load':
      return { ...EMPTY_HOMEWORK, ...action.state };
    case 'reset':
      return EMPTY_HOMEWORK;
    case 'pulled': {
      const gone = new Set(action.gone);
      const fresh = new Set(action.changed.map((h) => h.uid));
      const rows = merge(state.rows, action.changed, (h) => gone.has(h.uid) || (!!action.full && !fresh.has(h.uid)));
      return { ...state, rows, lastPull: action.lastPull ?? state.lastPull };
    }
    case 'saved': {
      const fresh = new Set(action.rows.map((h) => h.uid));
      return { ...state, rows: merge(state.rows, action.rows, (h) => action.archer !== undefined && h.archer === action.archer && !fresh.has(h.uid)) };
    }
    case 'forget':
      return { ...state, rows: state.rows.filter((h) => !action.uids.includes(h.uid)) };
    case 'write': {
      const key = writeKey(action.write);
      return { ...state, writes: [...state.writes.filter((w) => writeKey(w) !== key), action.write] };
    }
    case 'sent':
      return { ...state, writes: state.writes.filter((w) => w.id !== action.id), rows: merge(state.rows, action.rows) };
    case 'failed':
      return { ...state, writes: state.writes.map((w) => (w.id === action.id ? { ...w, error: action.error, ...(action.gone ? { gone: true } : {}) } : w)) };
    case 'retryFailed':
      // A write for withdrawn homework stays failed: it can only be given up.
      return { ...state, writes: state.writes.map((w) => (w.error && !w.gone ? (({ error: _error, ...rest }) => rest)(w) : w)) as HomeworkWrite[] };
    case 'discardFailed':
      return { ...state, writes: state.writes.filter((w) => !w.error) };
  }
}

export type ShownHomework = Homework & { /** Something about it has not reached the server yet. */ waiting: boolean };

/** Everything as the screens show it, newest first: the copy and what was given on the phone, with the waiting ticks laid over. */
export function shownHomework(state: HomeworkStore, me: number): ShownHomework[] {
  const rows = new Map<string, ShownHomework>(state.rows.map((h) => [h.uid, { ...h, waiting: false }]));
  for (const w of state.writes) {
    if (w.gone) continue;
    if (w.kind === 'give') {
      for (const a of w.archers) {
        if (rows.has(a.uid)) continue;
        rows.set(a.uid, {
          ...w.homework, uid: a.uid, group: w.group, archer: a.archer, archer_name: a.name, archer_managed: a.managed,
          created_by: me, created_by_name: '', created_at: w.at, updated_at: w.at, ticks: [], waiting: true,
        });
      }
      continue;
    }
    const h = rows.get(w.uid);
    if (!h) continue;
    // Homework to do once has one tick: a new one takes the place of the old.
    const others = h.ticks.filter((t) => t.day !== w.day && !(w.done && !h.per_week));
    const ticks = w.done ? [...others, { day: w.day, comment: w.comment, ticked_by: me, ticked_at: w.at }].sort((a, b) => a.day.localeCompare(b.day)) : others;
    rows.set(w.uid, { ...h, ticks, waiting: true });
  }
  return [...rows.values()].sort(newestFirst);
}
