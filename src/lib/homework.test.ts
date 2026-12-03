import assert from 'node:assert/strict';
import { test } from 'vitest';

import { byGroup, cleanLink, forToday, isUpToDate, stateOf, weekAt, weeksOf, weeksReached } from './homework.ts';

const ticks = (...days: string[]) => days.map((day) => ({ day, comment: '', ticked_by: 1, ticked_at: 't' }));
const once = (due_on: string | null = null, ...days: string[]) => ({ starts_on: '2026-12-01', due_on, per_week: null, ticks: ticks(...days) });
const weekly = (per_week: number, due_on: string, ...days: string[]) => ({ starts_on: '2026-12-05', due_on, per_week, ticks: ticks(...days) });

test('homework to do once is open, overdue or done', () => {
  assert.equal(stateOf(once(), '2027-05-01'), 'open');
  assert.equal(stateOf(once('2026-12-10'), '2026-12-10'), 'open');
  assert.equal(stateOf(once('2026-12-10'), '2026-12-11'), 'overdue');
  assert.equal(stateOf(once('2026-12-10', '2026-12-12'), '2026-12-13'), 'done');
});

test('weeks count from the day it was given, and a short last week asks for less', () => {
  const h = weekly(3, '2026-12-13', '2026-12-05', '2026-12-11', '2026-12-12');
  assert.deepEqual(weeksOf(h), [
    { from: '2026-12-05', to: '2026-12-11', target: 3, done: 2 },
    { from: '2026-12-12', to: '2026-12-13', target: 2, done: 1 },
  ]);
  assert.equal(weekAt(h, '2026-12-12')!.from, '2026-12-12');
  assert.equal(weekAt(h, '2026-12-14'), null);
  assert.equal(stateOf(h, '2026-12-13'), 'open');
  assert.equal(stateOf(h, '2026-12-14'), 'ended');
  assert.deepEqual(weeksReached(h), { reached: 0, total: 2 });
});

test('the weeks go on over the change of the year and of the clock', () => {
  const weeks = weeksOf({ starts_on: '2026-12-28', due_on: '2027-04-04', per_week: 1, ticks: [] });
  assert.equal(weeks.length, 14);
  assert.equal(weeks[1]!.from, '2027-01-04');
  assert.ok(weeks.every((w) => w.target === 1));
});

test('up to date is done, or this week reached', () => {
  assert.equal(isUpToDate(once(null), '2026-12-02'), false);
  assert.equal(isUpToDate(once(null, '2026-12-02'), '2026-12-02'), true);
  const h = weekly(1, '2026-12-18', '2026-12-06');
  assert.equal(isUpToDate(h, '2026-12-11'), true);
  assert.equal(isUpToDate(h, '2026-12-12'), false);
  assert.equal(isUpToDate(h, '2026-12-19'), false);
});

test('today shows what is left, soonest first, and what was ticked today at the end', () => {
  const rows = [
    { id: 'no date', ...once() },
    { id: 'ticked', ...once('2026-12-07', '2026-12-08') },
    { id: 'done before', ...once(null, '2026-12-07') },
    { id: 'later', ...once('2026-12-20') },
    { id: 'overdue', ...once('2026-12-06') },
    { id: 'this week', ...weekly(2, '2027-02-01', '2026-12-06') },
    { id: 'week reached', ...weekly(1, '2027-02-01', '2026-12-06') },
    { id: 'ended', ...weekly(1, '2026-12-07') },
  ];
  assert.deepEqual(forToday(rows, '2026-12-08').map((h) => h.id), ['overdue', 'this week', 'later', 'no date', 'ticked']);
});

test('homework given together is one group', () => {
  assert.deepEqual(byGroup([{ group: 'b', n: 1 }, { group: 'a', n: 2 }, { group: 'b', n: 3 }]).map((g) => g.map((h) => h.n)), [[1, 3], [2]]);
});

test('a link gets https and nothing else is taken', () => {
  assert.equal(cleanLink('  '), '');
  assert.equal(cleanLink('example.org/clip?x=1'), 'https://example.org/clip?x=1');
  assert.equal(cleanLink('https://example.org'), 'https://example.org');
  for (const bad of ['http://example.org', 'javascript:alert(1)', 'two words', 'word']) assert.equal(cleanLink(bad), null, bad);
});
