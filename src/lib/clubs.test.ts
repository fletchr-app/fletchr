import assert from 'node:assert/strict';
import { test } from 'vitest';

import { clubLabel, COUNTRIES, countryChoices, suggestion } from './clubs.ts';

test('a club with one association puts it in the row, with several the archer picks', () => {
  assert.deepEqual(suggestion({ associations: ['dsb-ns'] }, ''), { association: 'dsb-ns', choices: [] });
  assert.deepEqual(suggestion({ associations: ['dsb-ns'] }, 'dfbv'), { association: 'dsb-ns', choices: [] });
  assert.deepEqual(suggestion({ associations: ['dsb-ns', 'dfbv'] }, ''), { association: '', choices: ['dsb-ns', 'dfbv'] });
  assert.deepEqual(suggestion({ associations: ['dsb-ns', 'dfbv'] }, 'dfbv'), { association: 'dfbv', choices: [] });
  assert.deepEqual(suggestion({ associations: [] }, 'wa'), { association: 'wa', choices: [] });
});

test('the country choice has every ISO country, Germany first', () => {
  const choices = countryChoices('de');
  assert.equal(choices.length, COUNTRIES.length);
  assert.equal(choices[0].code, 'DE');
  assert.equal(choices.find((c) => c.code === 'AT')?.name, 'Österreich');
});

test('the label names the country only for a club abroad', () => {
  assert.equal(clubLabel({ name: 'BSV Göttingen', town: 'Göttingen', country: 'DE' }, 'de'), 'BSV Göttingen, Göttingen');
  assert.equal(clubLabel({ name: 'BSC Wien', town: 'Wien', country: 'AT' }, 'en'), 'BSC Wien, Wien, Austria');
});
