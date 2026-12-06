import { describe, expect, it } from 'vitest';

import { classLine, classNumbers, seasonKey, type ArcherClass } from './archer-class.ts';

const base: ArcherClass = {
  table: 'dsb',
  season: 2027,
  key: 'jugend',
  name: 'Jugend w',
  bows: [],
  suggested_key: 'jugend',
  overridden: false,
  set_by: null,
  set_at: null,
};

describe('classLine', () => {
  it('adds the numbers of the bow types that have one', () => {
    const c = { ...base, bows: [{ bow_type: 'recurve', number: 31 }, { bow_type: 'longbow', number: null }, { bow_type: 'barebow', number: 231 }] };
    expect(classNumbers(c)).toBe('31 / 231');
    expect(classLine(c)).toBe('Jugend w · 31 / 231');
  });

  it('is the name alone without numbers (WA, no gender, no bow type)', () => {
    expect(classLine({ ...base, table: 'wa', name: 'U18', bows: [{ bow_type: 'recurve', number: null }] })).toBe('U18');
    expect(classLine(base)).toBe('Jugend w');
  });
});

describe('seasonKey', () => {
  it('says sport year for the DSB and season for WA', () => {
    expect(seasonKey({ table: 'dsb' })).toBe('archerClass.sportYear');
    expect(seasonKey({ table: 'wa' })).toBe('archerClass.season');
  });
});
