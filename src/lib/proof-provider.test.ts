import { describe, expect, it } from 'vitest';

import { proofProvider, providerNames } from './proof-provider';

describe('proofProvider', () => {
  it('takes Apple on an iPhone and Google on Android when the account has both', () => {
    expect(proofProvider(['apple', 'google'], 'ios')).toBe('apple');
    expect(proofProvider(['apple', 'google'], 'android')).toBe('google');
  });
  it('takes the only one the account has', () => {
    expect(proofProvider(['apple'], 'android')).toBe('apple');
    expect(proofProvider(['google'], 'ios')).toBe('google');
  });
  it('falls back to Google for an unknown list', () => {
    expect(proofProvider([], 'ios')).toBe('google');
  });
});

describe('providerNames', () => {
  it('names the known ones in order', () => {
    expect(providerNames(['apple', 'google'])).toEqual(['Apple', 'Google']);
    expect(providerNames(['facebook'])).toEqual([]);
  });
});
