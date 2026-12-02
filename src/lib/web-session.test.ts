import assert from 'node:assert/strict'
import { test } from 'vitest'

import { WebSession } from './web-session.ts'

const json = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })
const token = (minutes: number, n = 0) => `h.${btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + minutes * 60, n }))}.s`

type Seen = { path: string; client: string | null; auth: string | null; body: string }

function harness(handler: (path: string, seen: Seen[]) => Response | Promise<Response>) {
  const seen: Seen[] = []
  const session = new WebSession('http://server', () => 'de', async (request) => {
    const path = new URL(request.url).pathname
    seen.push({ path, client: request.headers.get('X-Fletchr-Client'), auth: request.headers.get('Authorization'), body: await request.clone().text() })
    return handler(path, seen)
  })
  return { session, seen }
}

test('start without a cookie: loaded and signed out', async () => {
  const { session, seen } = harness(() => json(401, { detail: 'no' }))
  await session.start()
  assert.deepEqual(session.state, { loaded: true, signedIn: false })
  assert.equal(seen[0]!.path, '/api/token/refresh/')
  assert.equal(seen[0]!.client, 'web')
  assert.equal(seen[0]!.body, '{}') // the token comes from the cookie, never from the page
})

test('start with a cookie: signed in, and requests carry the access token', async () => {
  const access = token(5)
  const { session, seen } = harness((path) => (path === '/api/token/refresh/' ? json(200, { access }) : json(200, [])))
  await session.start()
  assert.deepEqual(session.state, { loaded: true, signedIn: true })
  await session.api.GET('/api/teams/')
  assert.equal(seen.at(-1)!.auth, `Bearer ${access}`)
  assert.equal(seen.filter((s) => s.path === '/api/token/refresh/').length, 1)
})

test('sign-in keeps the access token in memory and tells listeners', async () => {
  const { session, seen } = harness((path) => (path === '/api/token/' ? json(200, { access: token(5) }) : json(401)))
  await session.start()
  let told = 0
  session.subscribe(() => told++)
  assert.equal(await session.signIn('a@b.de', 'pw'), null)
  assert.equal(session.state.signedIn, true)
  assert.equal(told, 1)
  const call = seen.find((s) => s.path === '/api/token/')!
  assert.equal(call.client, 'web')
  assert.deepEqual(JSON.parse(call.body), { email: 'a@b.de', password: 'pw' })
})

test('a refused sign-in returns the error body', async () => {
  const { session } = harness((path) => (path === '/api/token/' ? json(401, { detail: 'Wrong' }) : json(401)))
  await session.start()
  assert.deepEqual(await session.signIn('a@b.de', 'x'), { detail: 'Wrong' })
  assert.equal(session.state.signedIn, false)
})

test('Google sign-in sends the ID token and the nonce as the browser and keeps the access token', async () => {
  const { session, seen } = harness((path) => (path === '/api/auth/google/' ? json(200, { access: token(5) }) : json(401)))
  await session.start()
  assert.equal(await session.signInWithGoogle('id-token', 'n-1'), null)
  assert.equal(session.state.signedIn, true)
  const call = seen.find((s) => s.path === '/api/auth/google/')!
  assert.equal(call.client, 'web') // so the server puts the refresh token into the cookie
  assert.deepEqual(JSON.parse(call.body), { id_token: 'id-token', nonce: 'n-1' })
})

test('a refused Google sign-in returns the error body', async () => {
  const refusal = { code: 'no_account', detail: 'No account' }
  const { session } = harness((path) => (path === '/api/auth/google/' ? json(403, refusal) : json(401)))
  await session.start()
  assert.deepEqual(await session.signInWithGoogle('id-token', 'n-1'), refusal)
  assert.equal(session.state.signedIn, false)
})

test('an access token about to expire is refreshed once for parallel requests', async () => {
  let n = 0
  const { session, seen } = harness(async (path) => {
    if (path === '/api/token/refresh/') return json(200, { access: n++ === 0 ? token(0.1) : token(5, n) })
    return json(200, [])
  })
  await session.start() // gets a token that expires in 6 s, inside the margin
  await Promise.all([session.api.GET('/api/teams/'), session.api.GET('/api/teams/'), session.api.GET('/api/teams/')])
  assert.equal(seen.filter((s) => s.path === '/api/token/refresh/').length, 2)
})

test('a refused access token tries the cookie once; refused too, signed out', async () => {
  const { session, seen } = harness((path) => {
    if (path === '/api/token/refresh/') return seen.filter((s) => s.path === path).length === 1 ? json(200, { access: token(5) }) : json(401)
    return json(401, { detail: 'Token is invalid' })
  })
  await session.start()
  await session.api.GET('/api/teams/')
  assert.equal(session.state.signedIn, false)
  assert.equal(seen.filter((s) => s.path === '/api/token/refresh/').length, 2)
})

test('no connection at start: loaded, signed out, nothing thrown', async () => {
  const { session } = harness(() => {
    throw new TypeError('offline')
  })
  await session.start()
  assert.deepEqual(session.state, { loaded: true, signedIn: false })
})

test('sign-out revokes on the server and is signed out even without a connection', async () => {
  let online = true
  const { session, seen } = harness((path) => {
    if (!online) throw new TypeError('offline')
    return path === '/api/token/refresh/' ? json(200, { access: token(5) }) : json(200)
  })
  await session.start()
  await session.signOut()
  assert.equal(session.state.signedIn, false)
  assert.equal(seen.at(-1)!.path, '/api/token/blacklist/')
  assert.equal(seen.at(-1)!.client, 'web')
  await session.signIn('a@b.de', 'pw').catch(() => {})
  online = false
  await session.signOut()
  assert.equal(session.state.signedIn, false)
})
