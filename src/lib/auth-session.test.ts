import assert from 'node:assert/strict';
import { afterEach, test, vi } from 'vitest';

import { AuthSession } from './auth-session.ts';

const saveTokens = vi.hoisted(() => vi.fn(async (_url: string, _tokens: unknown) => {}));
vi.mock('@/lib/token-storage', () => ({ loadTokens: async () => null, saveTokens }));
afterEach(() => vi.unstubAllGlobals());

test('a request that gets no answer reports the server as not reached, an answer reports it as reached', async () => {
  // The client keeps the `fetch` it finds when it is created, so the stub is in place first and answers as told.
  let answer: () => Promise<Response> = async () => new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } });
  vi.stubGlobal('fetch', () => answer());
  const reported: boolean[] = [];
  const session = new AuthSession('http://server.test', () => 'en', (reached) => reported.push(reached));

  answer = async () => {
    throw new TypeError('Failed to fetch');
  };
  // The caller still gets the network error itself.
  await assert.rejects(session.api.GET('/api/health/'), TypeError);
  assert.deepEqual(reported, [false]);

  answer = async () => new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } });
  await session.api.GET('/api/health/');
  answer = async () => new Response('', { status: 502 });
  await session.api.GET('/api/health/');
  assert.deepEqual(reported, [false, true, false]);
});

const jwt = (minutes: number) => `h.${btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + minutes * 60 }))}.s`;

test('a refresh answers only after the new tokens are stored', async () => {
  // The server revokes the old refresh token when it answers; a phone that loses the new one cannot sign in again.
  const next = { access: jwt(5), refresh: 'r2' };
  vi.stubGlobal('fetch', async () => new Response(JSON.stringify(next), { status: 200, headers: { 'Content-Type': 'application/json' } }));
  const session = new AuthSession('http://server.test');
  session.setTokens({ access: jwt(-1), refresh: 'r1' });
  saveTokens.mockClear();
  let stored!: () => void;
  saveTokens.mockImplementationOnce(() => new Promise<void>((resolve) => (stored = resolve)));

  let done = false;
  const fresh = session.freshAccessToken().then((access) => {
    done = true;
    return access;
  });
  await vi.waitFor(() => assert.equal(saveTokens.mock.calls.length, 1));
  assert.deepEqual(saveTokens.mock.calls[0], ['http://server.test', next]);
  assert.equal(done, false);
  stored();
  assert.equal(await fresh, next.access);
});
