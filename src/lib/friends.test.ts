import { assert, test } from 'vitest';

import { canSearch, type Person, withoutRequest, withPerson } from './friends';

const person = (id: number, state: Person['state'] = 'none', request: number | null = null): Person => ({ id, name: `P${id}`, avatar_url: '', state, request });

test('a search needs two characters, spaces do not count', () => {
  assert.isFalse(canSearch(' a '));
  assert.isTrue(canSearch('ab'));
});

test('a changed person replaces their row and leaves the others', () => {
  const out = withPerson([person(1), person(2)], person(2, 'sent', 9));
  assert.deepEqual(out.map((p) => [p.state, p.request]), [['none', null], ['sent', 9]]);
});

test('a request taken back or declined puts the person back to none', () => {
  const [p] = withoutRequest([person(1, 'received', 4)], 1);
  assert.deepEqual([p!.state, p!.request], ['none', null]);
});
