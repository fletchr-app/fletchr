import createClient, { type Middleware } from 'openapi-fetch'

import type { paths } from '@/lib/api-types'
import { expiresAt } from '@/lib/jwt'

// Sign-in for the coach tools in the browser (specs/design/web-coach-tools.md). The access token lives in memory only; the
// refresh token is an HttpOnly cookie the server sets and reads (header X-Fletchr-Client: web), so no script can read it.
// A reload of the tab gets a new access token from the cookie.

export type WebApi = ReturnType<typeof createClient<paths>>
export type WebState = { loaded: boolean; signedIn: boolean }
export type Fetch = (request: Request) => Promise<Response>

export const CLIENT_HEADER = 'X-Fletchr-Client'
const TOKEN_PATHS = ['/api/token/', '/api/token/refresh/', '/api/token/blacklist/']
const REFRESH_MARGIN_MS = 30_000
const REFRESH_TIMEOUT_MS = 10_000

export class WebSession {
  state: WebState = { loaded: false, signedIn: false }
  readonly api: WebApi
  private access: string | null = null
  private refreshing: Promise<string | null> | null = null
  private listeners = new Set<() => void>()

  constructor(
    readonly baseUrl: string,
    private language: () => string = () => 'en',
    private send: Fetch = (request) => globalThis.fetch(request),
  ) {
    this.api = createClient<paths>({ baseUrl, fetch: (request: Request) => this.send(request) })
    const headers: Middleware = {
      onRequest: async ({ request, schemaPath }) => {
        request.headers.set('Accept-Language', this.language())
        if (TOKEN_PATHS.includes(schemaPath)) return request
        const access = await this.freshAccessToken()
        if (access) request.headers.set('Authorization', `Bearer ${access}`)
        return request
      },
      // The access token was refused (revoked, or the account is gone): try the cookie once; if that fails too, signed out.
      onResponse: async ({ response, schemaPath }) => {
        if (response.status === 401 && !TOKEN_PATHS.includes(schemaPath) && this.access) {
          this.access = null
          await this.refreshOnce()
        }
      },
    }
    this.api.use(headers)
  }

  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => {
      this.listeners.delete(listener)
    }
  }

  /** At start: a new access token from the cookie, if there is a valid one. */
  async start(): Promise<void> {
    await this.refreshOnce()
    this.update()
  }

  /** Null when signed in; otherwise the server's error body. Throws when the server cannot be reached. */
  signIn(email: string, password: string): Promise<unknown | null> {
    return this.signInAt('/api/token/', { email, password })
  }

  /** As `signIn`, with the ID token Google sent back and the nonce of that trip. Only an account linked to Google signs in. */
  signInWithGoogle(idToken: string, nonce: string): Promise<unknown | null> {
    return this.signInAt('/api/auth/google/', { id_token: idToken, nonce })
  }

  private async signInAt(path: string, credentials: object): Promise<unknown | null> {
    const response = await this.post(path, credentials)
    const body = (await response.json().catch(() => ({}))) as { access?: string }
    if (!response.ok || !body.access) return body
    this.access = body.access
    this.update()
    return null
  }

  /** Revokes the cookie's token on the server and forgets the access token. Signed out even if the server cannot be reached. */
  async signOut(): Promise<void> {
    try {
      await this.post('/api/token/blacklist/', {})
    } catch {
      // The cookie stays until it expires or the next sign-in replaces it.
    }
    this.access = null
    this.update()
  }

  freshAccessToken(): Promise<string | null> {
    if (this.access && expiresAt(this.access) - Date.now() > REFRESH_MARGIN_MS) return Promise.resolve(this.access)
    if (!this.access && this.state.loaded && !this.state.signedIn) return Promise.resolve(null)
    return this.refreshOnce()
  }

  /** One refresh at a time: the server rotates the cookie on every use, a second refresh with the old one would be refused. */
  private refreshOnce(): Promise<string | null> {
    this.refreshing ??= this.refresh().finally(() => {
      this.refreshing = null
    })
    return this.refreshing
  }

  private async refresh(): Promise<string | null> {
    try {
      const response = await this.post('/api/token/refresh/', {}, AbortSignal.timeout(REFRESH_TIMEOUT_MS))
      if (response.ok) {
        this.access = ((await response.json()) as { access: string }).access
      } else if (response.status === 400 || response.status === 401) {
        this.access = null // no cookie, expired or revoked
      }
    } catch {
      // No connection: keep what we have and let the request fail on its own.
    }
    if (this.state.loaded) this.update()
    return this.access
  }

  private post(path: string, body: object, signal?: AbortSignal): Promise<Response> {
    return this.send(
      new Request(`${this.baseUrl}${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', [CLIENT_HEADER]: 'web', 'Accept-Language': this.language() },
        body: JSON.stringify(body),
        credentials: 'same-origin',
        signal,
      }),
    )
  }

  private update() {
    const next = { loaded: true, signedIn: this.access !== null }
    if (next.loaded === this.state.loaded && next.signedIn === this.state.signedIn) return
    this.state = next
    this.listeners.forEach((l) => l())
  }
}
