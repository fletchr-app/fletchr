import assert from 'node:assert/strict';
import { test } from 'vitest';

import type { LogEnd } from './log-model.ts';
import { cardFace, fallbackTitle, maxScore } from './session-card.ts';

const plotted = (id: string) => ({ id, value: 9, is_x: false, is_miss: false, x: 0.1, y: 0.1, spot: 0 });
const typed = (id: string) => ({ id, value: 9, is_x: false, is_miss: false });
const end = (id: string, distance_m: string, face: string, shots: LogEnd['shots'], arrows_per_end = 3): LogEnd => ({
  id, index: Number(id), distance_m, face, arrows_per_end, shots,
});

test('one face: all plotted arrows are on the card', () => {
  const card = cardFace({ ends: [end('1', '18.0', 'wa-40', [plotted('a'), plotted('b')]), end('2', '18.0', 'wa-40', [plotted('c')])] });
  assert.equal(card?.face, 'wa-40');
  assert.deepEqual(card?.shots.map((s) => s.id), ['a', 'b', 'c']);
});

test('mixed faces: the one with the most arrows, typed ones counted too', () => {
  const card = cardFace({
    ends: [end('1', '30.0', 'wa-80', [plotted('a'), plotted('b')]), end('2', '18.0', 'wa-40', [plotted('c'), typed('d'), typed('e')])],
  });
  assert.equal(card?.face, 'wa-40');
  assert.equal(card?.distance_m, '18.0');
  assert.deepEqual(card?.shots.map((s) => s.id), ['c']);
});

test('a tie goes to the face shot first', () => {
  const card = cardFace({ ends: [end('1', '30.0', 'wa-80', [plotted('a')]), end('2', '18.0', 'wa-40', [plotted('b')])] });
  assert.equal(card?.face, 'wa-80');
});

test('no face without ends or without plotted arrows', () => {
  assert.equal(cardFace({ ends: [] }), null);
  assert.equal(cardFace({ ends: [end('1', '18.0', 'wa-40', [typed('a'), typed('b')])] }), null);
});

test('max score counts the arrows shot with the best ring of each face', () => {
  assert.equal(maxScore([end('1', '18.0', 'wa-40', [typed('a'), typed('b'), typed('c')]), end('2', '50.0', 'wa-field-80', [typed('d')])]), 3 * 10 + 6);
});

test('an end that is not full counts only its arrows', () => {
  assert.equal(maxScore([end('1', '18.0', 'wa-40', [typed('a')], 6)]), 10);
});

test('no max score without a scoring face', () => {
  assert.equal(maxScore([]), null);
  assert.equal(maxScore([end('1', '18.0', 'blank', [typed('a')])]), null);
});

test('the fallback title is the training, else the session type', () => {
  assert.deepEqual(fallbackTitle({ type: 'scoring', event: { name: 'Squad', kind: 'training' } }), { text: 'Squad' });
  assert.deepEqual(fallbackTitle({ type: 'scoring', event: { name: '', kind: 'competition' } }), { key: 'event.kind.competition' });
  assert.deepEqual(fallbackTitle({ type: 'scoring' }), { key: 'sessionType.scoring' });
  assert.deepEqual(fallbackTitle({ type: '' }), { key: 'sessionType.unset' });
});
