import { ribbon, trophy } from 'ionicons/icons';
import { describe, expect, it } from 'vitest';

import { awardable, BADGE_COLORS, BADGE_ICONS, badgeBody, badgeColor, badgeDraft, badgeIcon, type Badge } from './badges';

const badge = (id: number, holders: number[] = []): Badge => ({ id, team: 1, name: `B${id}`, description: '', icon: 'trophy', color: 'gold', holders, created_at: '' });

describe('badges', () => {
  it('has an svg for every icon of the shared list', () => {
    for (const name of BADGE_ICONS) expect(badgeIcon(name), name).not.toBe(name === 'ribbon' ? '' : ribbon);
    expect(badgeIcon('trophy')).toBe(trophy);
  });

  it('falls back for names it does not know', () => {
    expect(badgeIcon('skull')).toBe(ribbon);
    expect(badgeColor('gold')).toBe('var(--badge-gold)');
    expect(badgeColor('#f00')).toBe('var(--badge-gray)');
  });

  it('starts a new one with the first icon and colour and trims what it sends', () => {
    const d = badgeDraft();
    expect(d).toMatchObject({ id: null, icon: BADGE_ICONS[0], color: BADGE_COLORS[0] });
    expect(badgeBody({ ...d, name: '  Platzreife ', description: ' x ' })).toEqual({ name: 'Platzreife', description: 'x', icon: d.icon, color: d.color });
    expect(badgeDraft(badge(3))).toMatchObject({ id: 3, name: 'B3', icon: 'trophy', color: 'gold' });
  });

  it('offers only badges the archer does not have', () => {
    expect(awardable([badge(1, [7]), badge(2, [8])], 7).map((b) => b.id)).toEqual([2]);
  });
});
