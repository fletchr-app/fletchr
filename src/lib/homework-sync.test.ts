import assert from 'node:assert/strict';
import createClient from 'openapi-fetch';
import { test } from 'vitest';

import type { paths } from './api-types.ts';
import type { Homework } from './homework.ts';
import { EMPTY_HOMEWORK, type HomeworkAction, type HomeworkStore, type HomeworkWrite, type NewHomeworkWrite, reduceHomework, shownHomework } from './homework-store.ts';
import { drainHomework, pullHomework, sendHomeworkWrite } from './homework-sync.ts';

type Call = { method: string; path: string; query: string; body: unknown };
const json = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const ME = 5;
const text = { title: '30 arrows', description: '', link: '', due_on: null };
const row = (uid: string, extra: Partial<Homework> = {}): Homework => ({
  ...text, uid, group: 'G', team: 1, archer: 7, archer_name: 'Ann', archer_managed: false, starts_on: '2026-12-01', per_week: null,
  created_by: ME, created_by_name: 'Me', created_at: '2026-12-01T00:00:00Z', updated_at: '2026-12-01T00:00:00Z', ticks: [], ...extra,
});
const tickOn = (day: string) => ({ day, comment: '', ticked_by: 7, ticked_at: 't' });
const give: NewHomeworkWrite = { kind: 'give', group: 'G', archers: [{ uid: 'A', archer: 7, name: 'Ann', managed: true }], homework: { ...text, team: 1, starts_on: '2026-12-01', per_week: null } };

function harness(handler: (call: Call) => Response) {
  let state: HomeworkStore = EMPTY_HOMEWORK;
  let n = 0;
  const dispatch = (a: HomeworkAction) => (state = reduceHomework(state, a));
  const calls: Call[] = [];
  const api = createClient<paths>({
    baseUrl: 'http://server',
    fetch: async (request: Request) => {
      const body = await request.clone().text();
      const url = new URL(request.url);
      const call = { method: request.method, path: url.pathname, query: url.search, body: body ? JSON.parse(body) : null };
      calls.push(call);
      return handler(call);
    },
  });
  const write = (w: NewHomeworkWrite) => dispatch({ type: 'write', write: { ...w, at: `2026-12-02T10:00:0${n}Z`, id: `w${++n}` } as HomeworkWrite });
  const run = () => drainHomework(() => state, dispatch, (w) => sendHomeworkWrite(api, w));
  const days = (uid: string) => shownHomework(state, ME).find((h) => h.uid === uid)?.ticks.map((t) => t.day);
  return { api, dispatch, calls, write, run, days, state: () => state };
}

test('homework given on the phone shows at once and goes up before its ticks', async () => {
  const h = harness((c) => json(200, c.path.includes('groups') ? [row('A')] : row('A', { ticks: [tickOn('2026-12-02')], updated_at: '2026-12-02T10:00:05Z' })));
  h.write(give);
  h.write({ kind: 'tick', uid: 'A', day: '2026-12-02', done: true, comment: '' });
  assert.deepEqual(shownHomework(h.state(), ME).map((x) => [x.archer_name, x.waiting]), [['Ann', true]]);
  assert.deepEqual(h.days('A'), ['2026-12-02']);
  await h.run();
  assert.deepEqual(h.calls.map((c) => `${c.method} ${c.path}`), ['PUT /api/homework/groups/G/', 'PUT /api/homework/A/ticks/2026-12-02/']);
  assert.deepEqual(h.calls[0]!.body, { ...text, team: 1, starts_on: '2026-12-01', per_week: null, archers: [{ uid: 'A', archer: 7 }] });
  assert.deepEqual([h.state().writes.length, h.days('A'), shownHomework(h.state(), ME)[0]!.waiting], [0, ['2026-12-02'], false]);
});

test('only the last word on a day goes up, and a pull does not undo a waiting tick', async () => {
  const h = harness(() => json(200, row('A')));
  h.dispatch({ type: 'saved', rows: [row('A', { ticks: [tickOn('2026-12-02')] })] });
  h.write({ kind: 'tick', uid: 'A', day: '2026-12-02', done: true, comment: 'x' });
  h.write({ kind: 'tick', uid: 'A', day: '2026-12-02', done: false, comment: '' });
  h.dispatch({ type: 'pulled', changed: [row('A', { ticks: [tickOn('2026-12-02')] })], gone: [], full: true });
  assert.deepEqual(h.days('A'), []);
  await h.run();
  assert.deepEqual(h.calls.map((c) => c.method), ['DELETE']);
});

test('homework to do once has one tick, repeating one per day', () => {
  const h = harness(() => json(200));
  h.dispatch({ type: 'saved', rows: [row('A', { ticks: [tickOn('2026-12-01')] }), row('B', { per_week: 3, due_on: '2027-01-01', ticks: [tickOn('2026-12-03')] })] });
  for (const uid of ['A', 'B']) h.write({ kind: 'tick', uid, day: '2026-12-02', done: true, comment: '' });
  assert.deepEqual(h.days('A'), ['2026-12-02']);
  assert.deepEqual(h.days('B'), ['2026-12-02', '2026-12-03']);
});

test('a write for withdrawn homework fails for good, no connection waits', async () => {
  let status = 503;
  const h = harness(() => json(status, { detail: 'withdrawn' }));
  h.write(give);
  await h.run();
  assert.equal(h.state().writes[0]!.error, undefined);
  status = 410;
  await h.run();
  assert.deepEqual([h.state().writes[0]!.gone, shownHomework(h.state(), ME).length], [true, 0]);
  h.dispatch({ type: 'retryFailed' });
  assert.ok(h.state().writes[0]!.error);
  h.dispatch({ type: 'discardFailed' });
  assert.equal(h.state().writes.length, 0);
});

test('the first pull drops what the server leaves out, later ones ask for changes', async () => {
  const h = harness((c) => json(200, c.path === '/api/gone/' ? [{ kind: 'homework', uid: 'A', at: '2026-12-03T00:00:00Z' }] : [row('A')]));
  h.dispatch({ type: 'saved', rows: [row('A'), row('old')] });
  h.dispatch({ type: 'pulled', ...(await pullHomework(h.api))! });
  assert.deepEqual(h.state().rows.map((x) => x.uid), ['A']);
  const next = (await pullHomework(h.api, h.state().lastPull))!;
  assert.match(h.calls.at(-1)!.query, /kind=homework&updated_after=2026-11-30T23/);
  assert.deepEqual([next.full, next.gone, next.lastPull], [false, ['A'], '2026-12-03T00:00:00Z']);
});
