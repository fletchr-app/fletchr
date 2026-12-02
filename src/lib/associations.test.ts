import assert from 'node:assert/strict';
import { test } from 'vitest';

import { ASSOCIATIONS, choiceOrder, cleanRows, doubled, findAssociation } from './associations.ts';

test('the choice lists the state associations by name, then the umbrellas, then other', () => {
  const keys = choiceOrder().map((a) => a.key);
  assert.equal(keys.length, ASSOCIATIONS.length);
  assert.deepEqual(keys.slice(0, 3), ['dsb-bd', 'dsb-by', 'dsb-bl']); // Baden, Bayern, Berlin
  assert.deepEqual(keys.slice(-5), ['dsb', 'dfbv', 'dbsv', 'wa', 'other']);
  assert.equal(findAssociation('dsb-ns')?.short, 'Niedersachsen');
});

test('rows are trimmed, empty ones dropped, doubles found', () => {
  assert.deepEqual(cleanRows([{ association: 'wa', licence_number: ' 7 ' }, { association: '', licence_number: 'x' }]), [{ association: 'wa', licence_number: '7' }]);
  assert.deepEqual(doubled([{ association: 'wa', licence_number: '' }, { association: 'wa', licence_number: '1' }, { association: 'dfbv', licence_number: '' }]), ['wa']);
});
