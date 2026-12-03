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

const bsv = { id: 3, name: 'BSV', town: 'Göttingen', country: 'DE', associations: [], confirmed: true, mine: false };

test('rows are trimmed, empty ones dropped, the club sent by its id', () => {
  assert.deepEqual(
    cleanRows([
      { association: 'wa', club: null, licence_number: ' 7 ' },
      { association: '', club: null, licence_number: 'x' },
      { association: '', club: bsv, licence_number: '' },
    ]),
    [
      { association: 'wa', club_id: null, licence_number: '7' },
      { association: '', club_id: 3, licence_number: '' },
    ],
  );
});

test('the same association and club twice is a double, two clubs of one association are not', () => {
  assert.deepEqual(doubled([{ association: 'wa', club: null, licence_number: '' }, { association: 'wa', club: null, licence_number: '1' }, { association: 'dfbv', club: null, licence_number: '' }]), ['wa|']);
  assert.deepEqual(doubled([{ association: 'wa', club: bsv, licence_number: '' }, { association: 'wa', club: null, licence_number: '' }]), []);
  assert.deepEqual(doubled([{ association: 'wa', club: bsv, licence_number: '' }, { association: 'wa', club: { ...bsv }, licence_number: '' }]), ['wa|3']);
});
