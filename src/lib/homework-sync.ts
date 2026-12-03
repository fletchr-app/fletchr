// Sending the homework writes made on the phone, and pulling what changed on the server. No Vue, so it can be tested.
import type { ApiClient } from './auth-session.ts';
import { errorMessage } from './errors.ts';
import type { Homework } from './homework.ts';
import type { HomeworkAction, HomeworkStore, HomeworkWrite } from './homework-store.ts';
import { askSince } from './sync-overlap.ts';

/** `gone`: the homework was withdrawn. */
export type SendResult = { kind: 'ok'; rows: Homework[] } | { kind: 'retry' } | { kind: 'failed'; message: string; gone?: boolean };

async function request(api: ApiClient, w: HomeworkWrite) {
  if (w.kind === 'give') {
    const body = { ...w.homework, archers: w.archers.map(({ uid, archer }) => ({ uid, archer })) };
    return api.PUT('/api/homework/groups/{group}/', { params: { path: { group: w.group } }, body });
  }
  const params = { path: { uid: w.uid, day: w.day } };
  const { data, ...rest } = w.done
    ? await api.PUT('/api/homework/{uid}/ticks/{day}/', { params, body: { comment: w.comment } })
    : await api.DELETE('/api/homework/{uid}/ticks/{day}/', { params });
  return { ...rest, data: data && [data] };
}

/** Send one write. Every route is safe to repeat: homework given twice is given once, a tick sent twice is one tick. */
export async function sendHomeworkWrite(api: ApiClient, w: HomeworkWrite): Promise<SendResult> {
  try {
    const { response, data, error } = await request(api, w);
    if (data) return { kind: 'ok', rows: data };
    // No login or a server error is tried again later; a write the server refuses is the write's fault.
    if (response.status === 401 || response.status >= 500) return { kind: 'retry' };
    return { kind: 'failed', message: errorMessage(error), ...(response.status === 410 ? { gone: true } : {}) };
  } catch {
    return { kind: 'retry' }; // no connection
  }
}

/**
 * Send the waiting writes one by one, oldest first (homework given on the phone goes up before its ticks). One the server
 * refuses is marked failed; no connection (or a server error) ends the run.
 */
export async function drainHomework(get: () => HomeworkStore, dispatch: (action: HomeworkAction) => void, sendOne: (w: HomeworkWrite) => Promise<SendResult>): Promise<void> {
  for (;;) {
    const next = get().writes.find((w) => !w.error);
    if (!next) return;
    const result = await sendOne(next);
    if (result.kind === 'ok') dispatch({ type: 'sent', id: next.id, rows: result.rows });
    else if (result.kind === 'failed') dispatch({ type: 'failed', id: next.id, error: result.message, gone: result.gone });
    else return;
  }
}

export type HomeworkPull = { changed: Homework[]; gone: string[]; lastPull?: string; full: boolean };

/** What changed since `since` and what was withdrawn since; without `since` everything the phone keeps. Null if the server cannot be reached. */
export async function pullHomework(api: ApiClient, since?: string): Promise<HomeworkPull | null> {
  try {
    const asked = askSince(since);
    const query = asked ? { updated_after: asked } : {};
    const [rows, gone] = await Promise.all([
      api.GET('/api/homework/', { params: { query } }),
      asked ? api.GET('/api/gone/', { params: { query: { kind: 'homework', ...query } } }) : Promise.resolve({ data: [] as { uid: string; at: string }[] }),
    ]);
    if (!rows.data || !gone.data) return null;
    const stamps = [...rows.data.map((h) => h.updated_at), ...gone.data.map((g) => g.at)].sort();
    return { changed: rows.data, gone: gone.data.map((g) => g.uid), lastPull: stamps.at(-1) ?? since, full: !asked };
  } catch {
    return null;
  }
}
