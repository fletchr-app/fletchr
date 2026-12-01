import { describe, expect, it } from 'vitest';

import { brokenLine, busiestWeek, dots, share, trendDomain } from './team-stats';

describe('tints', () => {
  it('grows with the value and stays within 0 and 1', () => {
    expect([share(0, 60), share(30, 60), share(90, 60), share(null, 60), share(5, 0), share(5, null)]).toEqual([0, 0.5, 1, 0, 0, 0]);
  });
  it('takes the busiest week of the team', () => {
    expect(busiestWeek([{ weeks: [0, 40] }, { weeks: [72, 3] }])).toBe(72);
    expect(busiestWeek([])).toBe(0);
  });
});

describe('averages chart', () => {
  it('has no range without a scored week', () => {
    expect(trendDomain([{ averages: [null, null] }, { averages: null }], 10)).toBeNull();
  });
  it('spans all archers within the best ring', () => {
    expect(trendDomain([{ averages: [8.4, null] }, { averages: [9.6] }], 10)).toMatchObject({ lo: 7, hi: 10 });
  });
  it('breaks the line at an empty week', () => {
    expect(brokenLine([8, 9, null, 7], (i) => i * 10, (v) => v)).toBe('M0,8 L10,9 M30,7');
    expect(brokenLine([null, null], (i) => i, (v) => v)).toBe('');
  });
  it('keeps a dot for every week with a value', () => {
    expect(dots([null, 8.5, null, 9])).toEqual([{ i: 1, v: 8.5 }, { i: 3, v: 9 }]);
  });
});
