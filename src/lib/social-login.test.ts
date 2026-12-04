import { beforeEach, describe, expect, it, vi } from 'vitest';

const initialize = vi.fn();
const login = vi.fn();
vi.mock('@capgo/capacitor-social-login', () => ({ SocialLogin: { initialize, login } }));

const { appleCredentials, googleIdToken, isCancelled } = await import('./social-login');
const { sha256Hex } = await import('./sha256');

beforeEach(() => {
  initialize.mockReset().mockResolvedValue(undefined);
  login.mockReset();
});

describe('googleIdToken', () => {
  it('returns the ID token and initialises the plugin once', async () => {
    login.mockResolvedValue({ provider: 'google', result: { responseType: 'online', idToken: 'abc' } });
    expect(await googleIdToken()).toBe('abc');
    expect(await googleIdToken()).toBe('abc');
    expect(initialize).toHaveBeenCalledTimes(1);
  });

  it('returns null when the person cancels', async () => {
    login.mockRejectedValue(Object.assign(new Error('Google Sign-In cancelled by user'), { code: 'USER_CANCELLED' }));
    expect(await googleIdToken()).toBeNull();
  });

  it('throws on other failures and on a missing token', async () => {
    login.mockRejectedValue(new Error('network'));
    await expect(googleIdToken()).rejects.toThrow('network');
    login.mockResolvedValue({ provider: 'google', result: { responseType: 'online', idToken: null } });
    await expect(googleIdToken()).rejects.toThrow();
  });
});

it('recognises a cancel by its code', () => {
  expect(isCancelled({ code: 'USER_CANCELLED' })).toBe(true);
  expect(isCancelled(new Error('x'))).toBe(false);
  expect(isCancelled(null)).toBe(false);
});

describe('appleCredentials', () => {
  const apple = (over: object = {}) => ({
    provider: 'apple',
    result: { idToken: 'tok', accessToken: null, authorizationCode: 'code-1', profile: { user: 'u', email: 'a@b.c', givenName: 'Nina', familyName: 'Neu' }, ...over },
  });

  it('hands Apple the hash of the nonce and returns the nonce itself, the name and the code', async () => {
    login.mockResolvedValue(apple());
    const creds = await appleCredentials();
    const sent = login.mock.calls[0][0].options;
    expect(creds).toEqual({ idToken: 'tok', nonce: expect.stringMatching(/^[0-9a-f]{32}$/), name: 'Nina Neu', authorizationCode: 'code-1' });
    expect(sent.nonce).toBe(sha256Hex(creds!.nonce));
    expect(sent.scopes).toEqual(['name', 'email']);
  });

  it('uses a new nonce every time', async () => {
    login.mockResolvedValue(apple());
    const a = await appleCredentials();
    const b = await appleCredentials();
    expect(a!.nonce).not.toBe(b!.nonce);
  });

  it('gives an empty name and code when Apple sent none', async () => {
    login.mockResolvedValue(apple({ authorizationCode: undefined, profile: { user: 'u', email: null, givenName: null, familyName: 'Neu' } }));
    expect(await appleCredentials()).toMatchObject({ name: 'Neu', authorizationCode: '' });
    login.mockResolvedValue(apple({ profile: { user: 'u', email: null, givenName: null, familyName: null } }));
    expect(await appleCredentials()).toMatchObject({ name: '' });
  });

  it('returns null when the person cancels and throws on a missing token or another failure', async () => {
    login.mockRejectedValue(Object.assign(new Error('cancelled'), { code: 'USER_CANCELLED' }));
    expect(await appleCredentials()).toBeNull();
    login.mockResolvedValue(apple({ idToken: null }));
    await expect(appleCredentials()).rejects.toThrow();
    login.mockRejectedValue(new Error('network'));
    await expect(appleCredentials()).rejects.toThrow('network');
  });
});
