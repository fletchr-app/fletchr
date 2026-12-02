import assert from 'node:assert/strict';
import createClient from 'openapi-fetch';
import { test } from 'vitest';

import type { paths } from './api-types.ts';
import type { Checklist, ChecklistTemplate } from './checklist.ts';
import { type ChecklistAction, type ChecklistsState, type ChecklistWrite, EMPTY_CHECKLISTS, type NewChecklistWrite, reduceChecklists, shownList, shownListsOf } from './checklist-store.ts';
import { drainChecklists, pullChecklists, sendChecklistWrite } from './checklist-sync.ts';

type Call = { method: string; path: string; query: string; body: unknown };
const json = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const ME = 5;

const template: ChecklistTemplate = {
  id: 3, team: 1, name: 'New archers', description: '', pdf: null, created_at: 't', updated_at: 't',
  sections: [{ key: 'l1', title: 'Lesson 1', text: '', items: [{ key: 'line', title: 'Line', kind: 'tick', description: '', options: [] }, { key: 'bow', title: 'Bow', kind: 'choice', description: '', options: ['RH', 'LH'] }] }],
};
const list = (uid: string, extra: Partial<Checklist> = {}): Checklist => ({
  uid, team: 1, archer: 7, archer_name: 'Ann', template: 3, name: 'New archers', description: '', pdf: null, sections: template.sections, entries: [], notes: [],
  assigned_by: ME, assigned_by_name: 'Me', created_at: '2026-11-01T00:00:00Z', updated_at: '2026-11-01T00:00:00Z', finished_at: null, done: 0, total: 2, ...extra,
});

function harness(handler: (call: Call) => Response) {
  let state: ChecklistsState = EMPTY_CHECKLISTS;
  let n = 0;
  const dispatch = (a: ChecklistAction) => (state = reduceChecklists(state, a));
  const calls: Call[] = [];
  const api = createClient<paths>({
    baseUrl: 'http://server',
    fetch: async (request: Request) => {
      const text = await request.clone().text();
      const url = new URL(request.url);
      const call = { method: request.method, path: url.pathname, query: url.search, body: text ? JSON.parse(text) : null };
      calls.push(call);
      return handler(call);
    },
  });
  const write = (w: NewChecklistWrite & { at?: string }) => dispatch({ type: 'write', write: { at: `2026-11-30T10:00:0${n}Z`, ...w, id: `w${++n}` } as ChecklistWrite });
  const run = () => drainChecklists(() => state, dispatch, (w) => sendChecklistWrite(api, w));
  return { api, dispatch, calls, write, run, state: () => state };
}

test('a list assigned on the phone shows at once and goes up before its ticks', async () => {
  const h = harness((c) => json(200, list('L1', c.path.includes('entries') ? { entries: [{ item: 'line', done: true, value: '', ticked_by: ME, ticked_by_name: 'Me', ticked_at: 'x' }], done: 1, updated_at: '2026-11-30T10:00:05Z' } : {})));
  h.write({ kind: 'assign', uid: 'L1', archer: 7, archer_name: 'Ann', template });
  h.write({ kind: 'entry', uid: 'L1', item: 'line', done: true, value: '' });
  const shown = shownList(h.state(), 'L1', ME)!;
  assert.equal(shown.total, 2);
  assert.equal(shown.done, 1);
  assert.equal(shown.entries[0]!.waiting, true);
  assert.deepEqual(shownListsOf(h.state(), 7, ME).map((l) => l.uid), ['L1']);
  await h.run();
  assert.deepEqual(h.calls.map((c) => `${c.method} ${c.path}`), ['PUT /api/checklists/L1/', 'PUT /api/checklists/L1/entries/line/']);
  assert.deepEqual(h.calls[0]!.body, { template: 3, archer: 7 });
  assert.deepEqual(h.calls[1]!.body, { done: true, value: '', ticked_at: '2026-11-30T10:00:01Z' });
  assert.equal(h.state().writes.length, 0);
  assert.equal(shownList(h.state(), 'L1', ME)!.entries[0]!.waiting, undefined);
});

test('ticking an item twice sends only the last answer', async () => {
  const h = harness(() => json(200, list('L1')));
  h.dispatch({ type: 'saved', lists: [list('L1')] });
  h.write({ kind: 'entry', uid: 'L1', item: 'bow', done: true, value: 'RH' });
  h.write({ kind: 'entry', uid: 'L1', item: 'bow', done: true, value: 'LH' });
  h.write({ kind: 'entry', uid: 'L1', item: 'line', done: true, value: '' });
  assert.equal(h.state().writes.length, 2);
  assert.equal(shownList(h.state(), 'L1', ME)!.entries.find((e) => e.item === 'bow')!.value, 'LH');
  await h.run();
  assert.deepEqual(h.calls.map((c) => c.path), ['/api/checklists/L1/entries/bow/', '/api/checklists/L1/entries/line/']);
});

test('taking a tick back and texts and finishing are laid over the copy', () => {
  const h = harness(() => json(200));
  h.dispatch({ type: 'saved', lists: [list('L1', { entries: [{ item: 'line', done: true, value: '', ticked_by: 9, ticked_by_name: 'Bo', ticked_at: 'x' }], done: 1 })] });
  h.write({ kind: 'entry', uid: 'L1', item: 'line', done: false, value: '' });
  h.write({ kind: 'note', uid: 'L1', section: 'l1', remarks: 'Calm', work_on: '' });
  h.write({ kind: 'finish', uid: 'L1', finished: true });
  const shown = shownList(h.state(), 'L1', ME)!;
  assert.equal(shown.done, 0);
  assert.equal(shown.notes[0]!.remarks, 'Calm');
  assert.ok(shown.finished_at);
});

test('a pull never undoes a tick that is still waiting', () => {
  const h = harness(() => json(200));
  h.dispatch({ type: 'saved', lists: [list('L1')] });
  h.write({ kind: 'entry', uid: 'L1', item: 'line', done: true, value: '' });
  h.dispatch({ type: 'pulled', changed: [list('L1', { updated_at: '2026-11-30T11:00:00Z', name: 'Renamed' })], gone: [], full: true });
  const shown = shownList(h.state(), 'L1', ME)!;
  assert.equal(shown.name, 'Renamed');
  assert.equal(shown.done, 1);
});

test('an older answer does not replace a newer list', () => {
  const h = harness(() => json(200));
  h.dispatch({ type: 'saved', lists: [list('L1', { updated_at: '2026-11-30T11:00:00Z', done: 1 })] });
  h.dispatch({ type: 'saved', lists: [list('L1', { updated_at: '2026-11-30T10:00:00Z', done: 0 })] });
  assert.equal(h.state().lists[0]!.done, 1);
});

test('no connection keeps the writes for later', async () => {
  const h = harness(() => {
    throw new TypeError('offline');
  });
  h.write({ kind: 'entry', uid: 'L1', item: 'line', done: true, value: '' });
  await h.run();
  assert.equal(h.state().writes.length, 1);
  assert.equal(h.state().writes[0]!.error, undefined);
});

test('a list deleted while ticks wait: the ticks fail, trying again does not help, giving up removes them', async () => {
  const h = harness(() => json(410, { detail: 'This checklist was deleted' }));
  h.dispatch({ type: 'saved', lists: [list('L1')] });
  h.write({ kind: 'entry', uid: 'L1', item: 'line', done: true, value: '' });
  h.write({ kind: 'entry', uid: 'L1', item: 'bow', done: true, value: 'RH' });
  await h.run();
  assert.deepEqual(h.state().writes.map((w) => [w.error, w.gone]), [['This checklist was deleted', true], ['This checklist was deleted', true]]);
  h.dispatch({ type: 'retryFailed' });
  assert.ok(h.state().writes.every((w) => w.error));
  h.dispatch({ type: 'discardFailed' });
  assert.equal(h.state().writes.length, 0);
});

test('a refused write fails, trying again sends it again', async () => {
  let refuse = true;
  const h = harness(() => (refuse ? json(400, { value: ['Choose one of the options'] }) : json(200, list('L1'))));
  h.write({ kind: 'entry', uid: 'L1', item: 'bow', done: true, value: 'XX' });
  await h.run();
  assert.ok(h.state().writes[0]!.error);
  refuse = false;
  h.dispatch({ type: 'retryFailed' });
  await h.run();
  assert.equal(h.state().writes.length, 0);
});

test('the first pull asks for everything and drops lists no longer readable; later pulls ask since the last', async () => {
  const h = harness((c) => (c.path === '/api/checklist-templates/' ? json(200, [template]) : c.path === '/api/gone/' ? json(200, [{ kind: 'checklist', uid: 'L2', at: '2026-11-30T12:00:00Z' }]) : json(200, [list('L1', { updated_at: '2026-11-30T11:00:00Z' })])));
  h.dispatch({ type: 'saved', lists: [list('L1'), list('L2'), list('L3')] });
  const first = (await pullChecklists(h.api))!;
  assert.equal(first.full, true);
  assert.ok(!h.calls.some((c) => c.path === '/api/gone/'));
  h.dispatch({ type: 'pulled', ...first });
  assert.deepEqual(h.state().lists.map((l) => l.uid), ['L1']);
  assert.deepEqual(h.state().templates.map((t) => t.id), [3]);
  assert.equal(h.state().lastPull, '2026-11-30T11:00:00Z');
  h.dispatch({ type: 'saved', lists: [list('L2')] });
  const next = (await pullChecklists(h.api, h.state().lastPull))!;
  assert.equal(next.full, false);
  assert.ok(h.calls.some((c) => c.path === '/api/checklists/' && c.query.includes('updated_after=2026-11-30T10%3A59%3A00.000Z')));
  h.dispatch({ type: 'pulled', ...next });
  assert.deepEqual(h.state().lists.map((l) => l.uid), ['L1']);
  assert.equal(h.state().lastPull, '2026-11-30T12:00:00Z');
});

test("an archer's lists from the server replace those on the phone", () => {
  const h = harness(() => json(200));
  h.dispatch({ type: 'saved', lists: [list('L1'), list('L2'), list('X', { archer: 8 })] });
  h.dispatch({ type: 'saved', lists: [list('L1')], archer: 7 });
  assert.deepEqual(h.state().lists.map((l) => l.uid).sort(), ['L1', 'X']);
});
