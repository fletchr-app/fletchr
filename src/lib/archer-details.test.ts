import assert from 'node:assert/strict';
import { test } from 'vitest';

import { suggestedBowTypes, toBody, toForm } from './archer-details.ts';

const details = {
  affiliations: [{ association: 'dsb-ns', club: null, licence_number: '12' }],
  bow_types: ['recurve'],
  gender: 'female' as const,
  draw_length: '28.0',
};

test('the form shows the draw length in the profile units and sends inches', () => {
  const form = toForm(details, 'metric');
  assert.equal(form.drawLength, '71.1');
  assert.equal(form.affiliations[0].was, 'dsb-ns');
  const sent = toBody(form, 'metric');
  assert.ok('body' in sent);
  assert.deepEqual(sent.body, { ...details, affiliations: [{ association: 'dsb-ns', club_id: null, licence_number: '12' }], draw_length: '27.99' }); // 71.1 cm
});

test('an empty draw length is null, a wrong one or a doubled association is refused', () => {
  const form = toForm({ ...details, draw_length: null }, 'imperial');
  assert.equal(form.drawLength, '');
  const sent = toBody(form, 'imperial');
  assert.ok('body' in sent && sent.body.draw_length === null);
  assert.deepEqual(toBody({ ...form, drawLength: 'x' }, 'imperial'), { problem: 'competition.drawLengthInvalid' });
  const twice = { ...form, affiliations: [...form.affiliations, { association: 'dsb-ns', club: null, licence_number: '' }] };
  assert.deepEqual(toBody(twice, 'imperial'), { problem: 'competition.doubled' });
});

test('the suggestion is the types of the active bows', () => {
  assert.deepEqual(suggestedBowTypes([{ type: 'longbow' }, { type: 'recurve' }, { type: 'compound', is_active: false }]), ['recurve', 'longbow']);
});
