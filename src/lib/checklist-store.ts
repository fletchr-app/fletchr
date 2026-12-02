// The checklists on the phone (specs/design/checklists-and-badges.md, "Offline"): a copy of the lists the server shows you
// (your own, and those of the archers you coach), the templates of the teams you coach (to assign a list without a
// connection), and the writes that have not reached the server yet. Pure functions only, so they can be tested.
//
// What the screens show is the copy with the waiting writes laid over it (`shownList`), so a pull can replace a list as a
// whole and never undoes a tick that is still on its way.
import { type Checklist, type ChecklistEntry, type ChecklistTemplate, isAnswered, itemCount } from './checklist.ts';

type WriteBase = {
  /** The write's own id on the phone. */
  id: string;
  /** The list it is for. */
  uid: string;
  /** When it was made on the phone. */
  at: string;
  /** Set when the server refused it. */
  error?: string;
  /** The list was deleted on the server: trying again cannot help. */
  gone?: boolean;
};

export type ChecklistWrite = WriteBase &
  (
    | { kind: 'assign'; archer: number; archer_name: string; template: ChecklistTemplate }
    | { kind: 'entry'; item: string; done: boolean; value: string }
    | { kind: 'note'; section: string; remarks: string; work_on: string }
    | { kind: 'finish'; finished: boolean }
  );

/** A write as the screens make it: id, time and outcome are added by the store. */
export type NewChecklistWrite = ChecklistWrite extends infer W ? (W extends ChecklistWrite ? Omit<W, 'id' | 'at' | 'error' | 'gone'> : never) : never;

export type ChecklistsState = {
  lists: Checklist[];
  templates: ChecklistTemplate[];
  writes: ChecklistWrite[];
  /** Where the last pull got to (the newest change the server sent). */
  lastPull?: string;
};

export const EMPTY_CHECKLISTS: ChecklistsState = { lists: [], templates: [], writes: [] };

export type ChecklistAction =
  | { type: 'load'; state: ChecklistsState }
  | { type: 'reset' }
  /** From a pull. `full`: every list you may read, so a list not among them is dropped (you lost access to it). */
  | { type: 'pulled'; changed: Checklist[]; gone: string[]; templates?: ChecklistTemplate[]; lastPull?: string; full?: boolean }
  /** What a screen just read from the server. With `archer`, all lists of that archer: one not among them is gone. */
  | { type: 'saved'; lists: Checklist[]; archer?: number }
  | { type: 'forget'; uid: string }
  | { type: 'write'; write: ChecklistWrite }
  /** The server took the write and answered with the list as it is now. */
  | { type: 'sent'; id: string; list: Checklist }
  | { type: 'failed'; id: string; error: string; gone?: boolean }
  | { type: 'retryFailed' }
  | { type: 'discardFailed' };

/** Two writes with the same key: the newer replaces the older (the last tick of an item is the one that counts). */
export function writeKey(w: Pick<ChecklistWrite, 'uid'> & NewChecklistWrite): string {
  switch (w.kind) {
    case 'assign':
      return `${w.uid}/assign`;
    case 'entry':
      return `${w.uid}/entry/${w.item}`;
    case 'note':
      return `${w.uid}/note/${w.section}`;
    case 'finish':
      return `${w.uid}/finish`;
  }
}

const newestFirst = (a: Checklist, b: Checklist) => b.created_at.localeCompare(a.created_at);

/** Lays `incoming` over `lists`; a list the phone already knows in a newer state is kept (an answer can overtake a pull). */
function merge(lists: Checklist[], incoming: Checklist[], drop: (l: Checklist) => boolean = () => false): Checklist[] {
  const known = new Map(lists.filter((l) => !drop(l)).map((l) => [l.uid, l]));
  for (const l of incoming) {
    const seen = known.get(l.uid);
    if (!seen || l.updated_at >= seen.updated_at) known.set(l.uid, l);
  }
  return [...known.values()].sort(newestFirst);
}

export function reduceChecklists(state: ChecklistsState, action: ChecklistAction): ChecklistsState {
  switch (action.type) {
    case 'load':
      return { ...EMPTY_CHECKLISTS, ...action.state };
    case 'reset':
      return EMPTY_CHECKLISTS;
    case 'pulled': {
      const gone = new Set(action.gone);
      const fresh = new Set(action.changed.map((l) => l.uid));
      const lists = merge(state.lists, action.changed, (l) => gone.has(l.uid) || (!!action.full && !fresh.has(l.uid)));
      return { ...state, lists, templates: action.templates ?? state.templates, lastPull: action.lastPull ?? state.lastPull };
    }
    case 'saved': {
      const fresh = new Set(action.lists.map((l) => l.uid));
      const lists = merge(state.lists, action.lists, (l) => action.archer !== undefined && l.archer === action.archer && !fresh.has(l.uid));
      // The screens poll: an answer that holds nothing new must not rewrite the file.
      const same = lists.length === state.lists.length && lists.every((l, i) => l === state.lists[i]);
      return same ? state : { ...state, lists };
    }
    case 'forget':
      return state.lists.some((l) => l.uid === action.uid) ? { ...state, lists: state.lists.filter((l) => l.uid !== action.uid) } : state;
    case 'write': {
      const key = writeKey(action.write);
      return { ...state, writes: [...state.writes.filter((w) => writeKey(w) !== key), action.write] };
    }
    case 'sent':
      return { ...state, writes: state.writes.filter((w) => w.id !== action.id), lists: merge(state.lists, [action.list]) };
    case 'failed':
      return { ...state, writes: state.writes.map((w) => (w.id === action.id ? { ...w, error: action.error, ...(action.gone ? { gone: true } : {}) } : w)) };
    case 'retryFailed':
      // A write for a deleted list stays failed: it can only be given up.
      return { ...state, writes: state.writes.map((w) => (w.error && !w.gone ? (({ error: _error, ...rest }) => rest)(w) : w)) as ChecklistWrite[] };
    case 'discardFailed':
      return { ...state, writes: state.writes.filter((w) => !w.error) };
  }
}

/** An entry that is still on its way shows who ticked it as "you" until the server answers. */
export type ShownEntry = ChecklistEntry & { waiting?: boolean };
export type ShownChecklist = Omit<Checklist, 'entries'> & { entries: ShownEntry[]; waiting: boolean };

/** A list assigned on the phone, before the server has it: the template as it was, nothing ticked. */
function assigned(w: Extract<ChecklistWrite, { kind: 'assign' }>, me: number): Checklist {
  const t = w.template;
  return {
    uid: w.uid, team: t.team, archer: w.archer, archer_name: w.archer_name, template: t.id, name: t.name, description: t.description ?? '',
    pdf: t.pdf ?? null, sections: t.sections, entries: [], notes: [], assigned_by: me, assigned_by_name: '', created_at: w.at, updated_at: w.at, finished_at: null,
    done: 0, total: itemCount(t.sections),
  };
}

/** The list as the screens show it: the copy (or the list assigned on the phone) with its waiting writes laid over. */
export function shownList(state: ChecklistsState, uid: string, me: number): ShownChecklist | null {
  const writes = state.writes.filter((w) => w.uid === uid && !w.gone);
  const assign = writes.find((w) => w.kind === 'assign');
  const base = state.lists.find((l) => l.uid === uid) ?? (assign?.kind === 'assign' ? assigned(assign, me) : null);
  if (!base) return null;
  const entries = new Map<string, ShownEntry>(base.entries.map((e) => [e.item, e]));
  const notes = new Map(base.notes.map((n) => [n.section, n]));
  let finished_at = base.finished_at ?? null;
  for (const w of writes) {
    if (w.kind === 'entry') {
      if (w.done || w.value) entries.set(w.item, { item: w.item, done: w.done || !!w.value, value: w.value, ticked_by: me, ticked_by_name: '', ticked_at: w.at, waiting: true });
      else entries.delete(w.item);
    } else if (w.kind === 'note') {
      if (w.remarks || w.work_on) notes.set(w.section, { section: w.section, remarks: w.remarks, work_on: w.work_on, updated_by: me, updated_by_name: '', updated_at: w.at });
      else notes.delete(w.section);
    } else if (w.kind === 'finish') {
      finished_at = w.finished ? (finished_at ?? w.at) : null;
    }
  }
  const shown = [...entries.values()];
  return {
    ...base,
    entries: shown,
    notes: [...notes.values()],
    finished_at,
    done: shown.filter(isAnswered).length,
    waiting: writes.length > 0,
  };
}

/** The lists of an archer as the screens show them, newest first, those assigned on the phone included. */
export function shownListsOf(state: ChecklistsState, archer: number, me: number): ShownChecklist[] {
  const uids = new Set([
    ...state.lists.filter((l) => l.archer === archer).map((l) => l.uid),
    ...state.writes.flatMap((w) => (w.kind === 'assign' && w.archer === archer && !w.gone ? [w.uid] : [])),
  ]);
  return [...uids].flatMap((uid) => shownList(state, uid, me) ?? []).sort((a, b) => b.created_at.localeCompare(a.created_at));
}

