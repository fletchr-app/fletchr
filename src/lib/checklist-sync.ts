// Sending the checklist writes made on the phone, and pulling what changed on the server. No Vue, so it can be tested.
import type { ApiClient } from './auth-session.ts';
import type { Checklist, ChecklistTemplate } from './checklist.ts';
import type { ChecklistAction, ChecklistsState, ChecklistWrite } from './checklist-store.ts';
import { errorMessage } from './errors.ts';
import { askSince } from './sync-overlap.ts';

/** `gone`: the list was deleted on the server. */
export type SendResult = { kind: 'ok'; list: Checklist } | { kind: 'retry' } | { kind: 'gone'; message: string } | { kind: 'failed'; message: string };

function request(api: ApiClient, w: ChecklistWrite) {
  const uid = w.uid;
  switch (w.kind) {
    case 'assign':
      return api.PUT('/api/checklists/{uid}/', { params: { path: { uid } }, body: { template: w.template.id, archer: w.archer } });
    case 'entry':
      return api.PUT('/api/checklists/{uid}/entries/{item}/', { params: { path: { uid, item: w.item } }, body: { done: w.done, value: w.value, ticked_at: w.at } });
    case 'note':
      return api.PUT('/api/checklists/{uid}/notes/{section}/', { params: { path: { uid, section: w.section } }, body: { remarks: w.remarks, work_on: w.work_on } });
    case 'finish':
      return api.PATCH('/api/checklists/{uid}/', { params: { path: { uid } }, body: { finished: w.finished } });
  }
}

/** Send one write. Every route is safe to repeat: a tick sent twice is one tick. */
export async function sendChecklistWrite(api: ApiClient, w: ChecklistWrite): Promise<SendResult> {
  try {
    const { response, data, error } = await request(api, w);
    if (data) return { kind: 'ok', list: data };
    // No login or a server error is tried again later; a write the server refuses is the write's fault.
    if (response.status === 401 || response.status >= 500) return { kind: 'retry' };
    if (response.status === 410) return { kind: 'gone', message: errorMessage(error) };
    return { kind: 'failed', message: errorMessage(error) };
  } catch {
    return { kind: 'retry' }; // no connection
  }
}

/**
 * Send the waiting writes one by one, oldest first (a list assigned on the phone goes up before its ticks). One the server
 * takes leaves the queue; one it refuses is marked failed; no connection (or a server error) ends the run.
 */
export async function drainChecklists(
  get: () => ChecklistsState,
  dispatch: (action: ChecklistAction) => void,
  sendOne: (w: ChecklistWrite) => Promise<SendResult>,
): Promise<void> {
  for (;;) {
    const next = get().writes.find((w) => !w.error);
    if (!next) return;
    const result = await sendOne(next);
    if (result.kind === 'ok') dispatch({ type: 'sent', id: next.id, list: result.list });
    else if (result.kind === 'gone') dispatch({ type: 'failed', id: next.id, error: result.message, gone: true });
    else if (result.kind === 'failed') dispatch({ type: 'failed', id: next.id, error: result.message });
    else return;
  }
}

export type ChecklistPull = { changed: Checklist[]; gone: string[]; templates: ChecklistTemplate[]; lastPull?: string; full: boolean };

/**
 * The lists that changed since `since` and those deleted since, with the templates of the teams you coach (few, so always
 * all of them). Without `since` every list you may read. Null if the server cannot be reached.
 */
export async function pullChecklists(api: ApiClient, since?: string): Promise<ChecklistPull | null> {
  try {
    const asked = askSince(since);
    const query = asked ? { updated_after: asked } : {};
    const [lists, gone, templates] = await Promise.all([
      api.GET('/api/checklists/', { params: { query } }),
      asked ? api.GET('/api/gone/', { params: { query: { kind: 'checklist', ...query } } }) : Promise.resolve({ data: [] as { uid: string; at: string }[] }),
      api.GET('/api/checklist-templates/'),
    ]);
    if (!lists.data || !gone.data || !templates.data) return null;
    const stamps = [...lists.data.map((l) => l.updated_at), ...gone.data.map((g) => g.at)].sort();
    return { changed: lists.data, gone: gone.data.map((g) => g.uid), templates: templates.data, lastPull: stamps.at(-1) ?? since, full: !asked };
  } catch {
    return null;
  }
}
