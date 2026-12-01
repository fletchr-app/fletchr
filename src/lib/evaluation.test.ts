import assert from 'node:assert/strict';
import { test } from 'vitest';

import { average, byDate, formBody, formDraftOf, formDraftOfStarter, formSignature, groupCriteria, historyCriteria, latestByArcher, moved, newCriterionRow, newGroup, ratingOf, ratings, toScores } from './evaluation.ts';

test('criteria are grouped in the order the groups first appear', () => {
  const g = groupCriteria([{ group: 'A', n: 1 }, { group: 'B', n: 2 }, { group: 'A', n: 3 }]);
  assert.deepEqual(g.map((x) => [x.group, x.items.map((i) => i.n)]), [['A', [1, 3]], ['B', [2]]]);
});

test('the average is rounded to one decimal and empty is null', () => {
  assert.equal(average([{ rating: 4 }, { rating: 5 }, { rating: 5 }]), 4.7);
  assert.equal(average([]), null);
});

test('ratings run from 1 to the scale', () => {
  assert.deepEqual(ratings(3), [1, 2, 3]);
});

test('only rated criteria go to the server, with the frame where there is one', () => {
  const scores = toScores({
    a: { rating: 4, comment: ' good ', media: 'm1', frame: 10, timeMs: 83 },
    b: { rating: null, comment: 'x', media: null, frame: null, timeMs: null },
    c: { rating: 2, comment: '', media: null, frame: null, timeMs: null },
    d: { rating: 3, comment: '', media: 'p1', frame: null, timeMs: null },
  });
  assert.deepEqual(scores, [{ criterion: 'a', rating: 4, comment: 'good', media: 'm1', frame: 10, time_ms: 83 }, { criterion: 'c', rating: 2, comment: '' }, { criterion: 'd', rating: 3, comment: '', media: 'p1' }]);
});

test('an item moves up or down and stops at the ends', () => {
  assert.deepEqual(moved([1, 2, 3], 2, 1), [1, 3, 2]);
  assert.deepEqual(moved([1, 2, 3], 0, 1), [2, 1, 3]);
  assert.deepEqual(moved([1, 2, 3], 0, -1), [1, 2, 3]);
  assert.deepEqual(moved([1, 2, 3], 2, 3), [1, 2, 3]);
});

const crit = (key: string, group: string, label = key.toUpperCase()) => ({ key, label, group, description: '', low: '', high: '' });

test('a form goes into groups for the editor and comes back the same, keys kept', () => {
  const form = { id: 7, name: 'Technique', criteria: [crit('a', 'Stance'), crit('b', 'Draw'), crit('c', 'Stance')] };
  const d = formDraftOf(form);
  assert.deepEqual(d.groups.map((g) => [g.title, g.rows.map((r) => r.key)]), [['Stance', ['a', 'c']], ['Draw', ['b']]]);
  assert.deepEqual(formBody(d).criteria.map((c) => [c.key, c.group]), [['a', 'Stance'], ['c', 'Stance'], ['b', 'Draw']]);
});

test('renaming a group renames it on its criteria; empty rows and spaces go', () => {
  const d = formDraftOf({ id: 1, name: ' Form ', criteria: [crit('a', 'Old')] });
  d.groups[0]!.title = ' New ';
  d.groups[0]!.rows.push(newCriterionRow());
  d.groups.push(newGroup());
  d.groups[1]!.rows[0]!.label = ' Grip ';
  assert.deepEqual(formBody(d), {
    name: 'Form',
    criteria: [
      { key: 'a', label: 'A', group: 'New', description: '', low: '', high: '' },
      { label: 'Grip', group: '', description: '', low: '', high: '' },
    ],
  });
});

test('a new form starts with one empty group; the signature changes only when the saved form would', () => {
  const d = formDraftOf();
  assert.equal(d.id, null);
  assert.equal(d.groups.length, 1);
  const before = formSignature(d);
  d.groups[0]!.rows.push(newCriterionRow()); // an empty row is not saved
  assert.equal(formSignature(d), before);
  d.groups[0]!.rows[0]!.label = 'Stance';
  assert.notEqual(formSignature(d), before);
});

test('a form Fletchr ships becomes a new form that keeps its keys', () => {
  const d = formDraftOfStarter({ key: 'technique', name: 'Technique', description: '', scale: 5, criteria: [crit('pre_back', 'Pre'), crit('hold_anchor', 'Hold')] });
  assert.equal(d.id, null);
  assert.deepEqual(formBody(d).criteria.map((c) => c.key), ['pre_back', 'hold_anchor']);
});

test('the latest evaluation per archer is by date, then by change; history runs oldest first', () => {
  const e = (archer: number, date: string, updated_at: string) => ({ archer, date, updated_at });
  const list = [e(1, '2026-10-01', 'b'), e(1, '2026-11-01', 'a'), e(2, '2026-09-01', 'a'), e(2, '2026-09-01', 'c')];
  const latest = latestByArcher(list);
  assert.equal(latest.get(1), list[1]);
  assert.equal(latest.get(2), list[3]);
  assert.deepEqual(byDate(list).map((x) => `${x.date}${x.updated_at}`), ['2026-09-01a', '2026-09-01c', '2026-10-01b', '2026-11-01a']);
});

test('the history keeps criteria that only older versions had, in their group', () => {
  const newest = [crit('a', 'Stance'), crit('b', 'Draw')];
  const older = [{ criteria: [crit('a', 'Stance'), crit('x', 'Stance'), crit('y', 'Gone')] }, { criteria: [crit('y', 'Gone')] }];
  assert.deepEqual(historyCriteria(newest, older).map((c) => c.key), ['a', 'x', 'b', 'y']);
});

test('the rating of a criterion, or null', () => {
  const ev = { scores: [{ criterion: 'a', rating: 4 }] };
  assert.equal(ratingOf(ev, 'a'), 4);
  assert.equal(ratingOf(ev, 'b'), null);
});
