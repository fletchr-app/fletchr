import { describe, expect, it } from 'vitest';

import { type Achievement, bySession, fresh, known, markOf, nameOf, type Progress, profileList, shortNumber, streakDue } from './achievements';

const a = (key: string, session: string | null = 's1'): Achievement => ({ key, reached_at: '2026-03-01T09:00:00Z', session });
const progress: Progress = { sessions: 12, arrows: 2340, tournaments: 0, streak_days: 47, streak_since: '2026-01-14T09:00:00Z', streak_last: '2026-03-01T09:00:00Z' };

describe('marks', () => {
  it('shortens thousands', () => {
    expect([shortNumber(1), shortNumber(250), shortNumber(1000), shortNumber(25000), shortNumber(1500)]).toEqual(['1', '250', '1k', '25k', '1500']);
  });
  it('gives shape, step colour and label', () => {
    expect(markOf('arrows_10000')).toMatchObject({ shape: 'hex', tier: 2, label: '10k' });
    expect(markOf('first_x')).toMatchObject({ shape: 'star', tier: 2, label: 'X' });
    expect(markOf('first_gold')).toMatchObject({ tier: 0, label: '9' });
    expect(markOf('streak_365')).toMatchObject({ shape: 'flame', tier: 4, label: '365' });
    expect(markOf('nope_1')).toBeNull();
  });
  it('names', () => {
    expect(nameOf('sessions_1')).toEqual({ key: 'achievements.sessionsOne', n: 1 });
    expect(nameOf('sessions_50')).toEqual({ key: 'achievements.sessions', n: 50 });
    expect(nameOf('first_ten')).toEqual({ key: 'achievements.first.ten' });
    expect(nameOf('streak_30')).toEqual({ key: 'achievements.streak', n: 30 });
  });
});

describe('lists', () => {
  it('keeps the catalogue order and drops unknown keys', () => {
    expect(known(['first_x', 'future_1', 'sessions_1'])).toEqual(['sessions_1', 'first_x']);
  });
  it('shows everything with progress on your own profile', () => {
    const groups = profileList([a('sessions_1'), a('sessions_10'), a('arrows_1000')], progress);
    const arrows = groups.find((g) => g.key === 'arrows')!.items;
    expect(arrows.map((i) => [i.mark.key, !!i.reached, i.current, i.target])).toEqual([
      ['arrows_1000', true, undefined, undefined],
      ['arrows_5000', false, 2340, 5000],
      ['arrows_10000', false, 2340, 10000],
      ['arrows_25000', false, 2340, 25000],
    ]);
    expect(groups.find((g) => g.key === 'first')!.items.every((i) => i.target === undefined)).toBe(true);
    expect(groups.find((g) => g.key === 'streak')!.items[0]).toMatchObject({ current: 30, target: 30 });
  });
  it('shows only what was reached on someone else\'s', () => {
    expect(profileList([a('first_x', null)], null)).toEqual([{ key: 'first', items: [{ mark: markOf('first_x'), reached: a('first_x', null) }] }]);
  });
  it('groups your own by session', () => {
    expect(bySession([a('first_x', 's2'), a('sessions_1', 's1'), a('first_gold', 's2'), a('arrows_1000', null)])).toEqual({ s1: ['sessions_1'], s2: ['first_gold', 'first_x'] });
  });
});

describe('fresh', () => {
  it('takes the first list as seen', () => {
    expect(fresh([a('sessions_1')], null)).toEqual([]);
  });
  it('announces what came since', () => {
    expect(fresh([a('sessions_1'), a('first_x'), a('future_1')], ['sessions_1'])).toEqual([a('first_x')]);
  });
});

it('says when the next session keeps the streak', () => {
  expect(streakDue(progress)?.toISOString()).toBe('2026-03-08T09:00:00.000Z');
  expect(streakDue({ ...progress, streak_days: 0, streak_last: null })).toBeNull();
});
