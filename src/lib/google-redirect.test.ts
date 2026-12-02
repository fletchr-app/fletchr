import assert from 'node:assert/strict'
import { test } from 'vitest'

import { googleAuthUrl, isCancelled, randomValue, readGoogleReturn } from './google-redirect.ts'

test('the address asks Google for an ID token back to our page, with state, nonce and the account chooser', () => {
  const url = new URL(googleAuthUrl('web-client', 'https://app.fletchr.de/web/sign-in', { state: 's-1', nonce: 'n-1' }, 'de'))
  assert.equal(url.origin + url.pathname, 'https://accounts.google.com/o/oauth2/v2/auth')
  assert.deepEqual(Object.fromEntries(url.searchParams), {
    client_id: 'web-client',
    redirect_uri: 'https://app.fletchr.de/web/sign-in',
    response_type: 'id_token',
    scope: 'openid email profile',
    state: 's-1',
    nonce: 'n-1',
    prompt: 'select_account',
    hl: 'de',
  })
})

test("Google's answer is read from the fragment", () => {
  assert.deepEqual(readGoogleReturn('#state=s-1&id_token=a.b.c&authuser=0'), { idToken: 'a.b.c', state: 's-1' })
  assert.deepEqual(readGoogleReturn('#error=access_denied&state=s-1'), { error: 'access_denied', state: 's-1' })
  assert.equal(readGoogleReturn(''), null)
  assert.equal(readGoogleReturn('#section'), null)
})

test('going back from Google on purpose is not an error', () => {
  assert.equal(isCancelled({ error: 'access_denied', state: '' }), true)
  assert.equal(isCancelled({ error: 'invalid_request', state: '' }), false)
  assert.equal(isCancelled({ idToken: 't', state: '' }), false)
})

test('random values are 32 bytes in base64url, different each time', () => {
  const value = randomValue()
  assert.match(value, /^[A-Za-z0-9_-]{43}$/)
  assert.notEqual(randomValue(), value)
  assert.equal(randomValue((b) => b.fill(255)), '_'.repeat(42) + '8')
})
