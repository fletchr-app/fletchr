import assert from 'node:assert/strict';
import { test } from 'vitest';

import type { SessionRow } from './session-rows.ts';
import { latestLine, NO_SOCIAL, socialById, toggledThumb, withSocial } from './social.ts';

const row = (id: string, extra: Partial<SessionRow> = {}): SessionRow => ({
  id, to: `/training/${id}`, started_at: '2026-11-28T10:00:00Z', type: 'scoring', location: '', finished: true, ends: 0, arrows: 0, points: 0,
  title: '', description: '', fallback: { key: 'x' }, ...extra,
});
const social = (thumbs: number, mine = false) => ({ thumbs, mine, comments: 0, latest: null });

test('own rows take their social from the map, others keep theirs, a change wins', () => {
  const own = socialById([{ session: 'a', ...social(2) }]);
  const rows = withSocial([row('a'), row('b'), row('c', { social: social(5) })], own, { c: social(6, true) });
  assert.deepEqual(rows.map((r) => r.social?.thumbs), [2, 0, 6]);
  assert.deepEqual(rows[1]!.social, NO_SOCIAL);
});

test('a team training without a session gets no thumb', () => {
  const [r] = withSocial([row('e', { event: { name: 'Squad', kind: 'training', notes: 1, media: 0 } })], {});
  assert.equal(r!.social, undefined);
});

test('a thumb toggles count and mine', () => {
  assert.deepEqual(toggledThumb(social(1)), social(2, true));
  assert.deepEqual(toggledThumb(social(2, true)), social(1));
  assert.equal(toggledThumb(social(0, true)).thumbs, 0);
});

test('the latest comment is one line with the name', () => {
  assert.equal(latestLine({ ...social(0), latest: { author_name: 'Kim', text: 'Good\n\ngroup  today ' } }), 'Kim: Good group today');
  assert.equal(latestLine(social(0)), '');
});
