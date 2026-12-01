import assert from 'node:assert/strict';
import { test } from 'vitest';

import { type FeedSession, feedRow, mergeFeed, nextCursor } from './feed.ts';
import type { SessionRow } from './session-rows.ts';

const shot = (id: string, value: number, x?: number) => ({ id, value, is_x: false, is_miss: false, is_manual: false, ...(x === undefined ? {} : { x, y: 0, spot: 0 }) });
const session = (extra: Partial<FeedSession> = {}): FeedSession => ({
  id: 's1', owner: 7, owner_name: 'Robin', owner_avatar_url: 'https://x/avatar', started_at: '2026-11-28T10:00:00Z', ended_at: '2026-11-28T11:00:00Z',
  type: 'scoring', location: 'Kiessee', title: 'Evening', description: 'Calm', event: '', event_info: null, volume_arrows: 4, social: { thumbs: 0, mine: false, comments: 0, latest: null }, achievements: ['first_x'],
  ends: [{ id: 'e1', index: 0, distance_m: '18.0', face: 'wa-40', arrows_per_end: 3, shots: [shot('a', 10, 0.1), shot('b', 9, 0.2), shot('c', 8)] }],
  ...extra,
});
const row = (id: string, started_at: string): SessionRow => ({
  id, to: `/training/${id}`, started_at, type: 'scoring', location: '', finished: true, ends: 0, arrows: 0, points: 0, title: '', description: '', fallback: { key: 'x' },
});

test("a teammate's session becomes a card row with its owner", () => {
  const r = feedRow(session());
  assert.equal(r.to, '/sessions/s1');
  assert.deepEqual(r.person, { name: 'Robin', avatarUrl: 'https://x/avatar', id: 7 });
  assert.equal(r.points, 27);
  assert.equal(r.maxPoints, 30);
  assert.equal(r.arrows, 7);
  assert.equal(r.face?.shots.length, 2);
  assert.deepEqual(r.achievements, ['first_x']);
  assert.equal(r.title, 'Evening');
  assert.equal(r.visibility, undefined);
});

test('a volume session has no face and no max', () => {
  const r = feedRow(session({ type: 'volume', ends: [], volume_arrows: 60 }));
  assert.equal(r.face, null);
  assert.equal(r.maxPoints, null);
  assert.equal(r.arrows, 60);
});

test('own and teammates rows merge newest first, own wins on the same id', () => {
  const own = [row('a', '2026-11-27T10:00:00Z'), row('dup', '2026-11-26T10:00:00Z')];
  const others = [feedRow(session({ id: 'b', started_at: '2026-11-28T10:00:00Z' })), feedRow(session({ id: 'dup', started_at: '2026-11-26T10:00:00Z' }))];
  const merged = mergeFeed(own, others);
  assert.deepEqual(merged.map((r) => r.id), ['b', 'a', 'dup']);
  assert.equal(merged[2]!.to, '/training/dup');
});

test('the next cursor comes from the link', () => {
  assert.equal(nextCursor('https://app.test/api/feed/?cursor=cD0yMDI2&limit=20'), 'cD0yMDI2');
  assert.equal(nextCursor(null), null);
  assert.equal(nextCursor('not a url'), null);
});
