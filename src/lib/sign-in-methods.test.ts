import { describe, expect, it } from 'vitest';

import { isRelayAddress, proofProviderHere, providerRows } from './sign-in-methods';

const android = { google: true, apple: false };
const iphone = { google: false, apple: true };

describe('providerRows', () => {
  it('offers to link what the phone has a button for', () => {
    expect(providerRows({ has_password: true, sign_in_providers: [] }, android)).toEqual([
      { provider: 'google', linked: false, canLink: true, canRemove: false },
    ]);
  });
  it('lets a password account remove its providers', () => {
    const rows = providerRows({ has_password: true, sign_in_providers: ['apple'] }, android);
    expect(rows).toEqual([
      { provider: 'google', linked: false, canLink: true, canRemove: false },
      { provider: 'apple', linked: true, canLink: false, canRemove: true },
    ]);
  });
  it('never offers to remove the last way in', () => {
    expect(providerRows({ has_password: false, sign_in_providers: ['google'] }, android)[0].canRemove).toBe(false);
    const both = providerRows({ has_password: false, sign_in_providers: ['google', 'apple'] }, iphone);
    expect(both.map((r) => r.canRemove)).toEqual([true, true]);
  });
});

describe('proofProviderHere', () => {
  it('is null for a password account', () => {
    expect(proofProviderHere({ has_password: true, sign_in_providers: ['google'] }, android)).toBeNull();
  });
  it('takes a linked provider with a button on this phone', () => {
    expect(proofProviderHere({ has_password: false, sign_in_providers: ['google', 'apple'] }, iphone)).toBe('apple');
    expect(proofProviderHere({ has_password: false, sign_in_providers: ['google', 'apple'] }, android)).toBe('google');
    expect(proofProviderHere({ has_password: false, sign_in_providers: ['apple'] }, android)).toBeNull();
  });
});

describe('isRelayAddress', () => {
  it('knows Apple hidden addresses', () => {
    expect(isRelayAddress('abc@PrivateRelay.appleid.com')).toBe(true);
    expect(isRelayAddress('me@x.test')).toBe(false);
  });
});
