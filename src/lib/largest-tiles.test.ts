import { expect, it } from 'vitest';

import { largestTiles } from './largest-tiles';

it('fills the box with one square, beside its label', () => {
  expect(largestTiles(1, 300, 600, 40)).toBe(300);
  expect(largestTiles(1, 300, 200, 40)).toBe(160);
});

it('puts several where they get largest: below each other in a tall box, next to each other in a wide one', () => {
  expect(largestTiles(2, 300, 640, 40, 20)).toBe(270);
  expect(largestTiles(2, 640, 300, 40, 20)).toBe(260);
  expect(largestTiles(4, 320, 600, 40, 20)).toBe(150);
});

it('is 0 without room', () => {
  expect(largestTiles(3, 0, 0, 40, 20)).toBe(0);
});
