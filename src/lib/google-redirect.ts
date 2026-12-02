// Sign in with Google in the browser without Google's script (specs/plans/2026-12-02-web-google-signin.md): the button sends
// the browser to Google's OpenID Connect page, Google sends it back with the ID token in the URL fragment (implicit flow).
// `state` is checked here (a token slipped into somebody's address is refused), `nonce` by the server against the token.

const AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'

export type GoogleTrip = { state: string; nonce: string; next: string }
export type GoogleReturn = { idToken: string; state: string } | { error: string; state: string }

/** A random value for `state` and `nonce`: 32 bytes, base64url. */
export function randomValue(random: (bytes: Uint8Array<ArrayBuffer>) => Uint8Array<ArrayBuffer> = (b) => crypto.getRandomValues(b)): string {
  const bytes = random(new Uint8Array(32))
  return btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

/** The address of Google's sign-in page for this trip. */
export function googleAuthUrl(clientId: string, redirectUri: string, trip: Pick<GoogleTrip, 'state' | 'nonce'>, language: string): string {
  const params = new URLSearchParams({
    client_id: clientId,
    redirect_uri: redirectUri,
    response_type: 'id_token',
    scope: 'openid email profile',
    state: trip.state,
    nonce: trip.nonce,
    prompt: 'select_account',
    hl: language,
  })
  return `${AUTH_URL}?${params}`
}

/** Google's answer in the fragment (`#id_token=…&state=…` or `#error=…&state=…`), or null when the fragment is not one. */
export function readGoogleReturn(hash: string): GoogleReturn | null {
  const params = new URLSearchParams(hash.replace(/^#/, ''))
  const state = params.get('state') ?? ''
  const idToken = params.get('id_token')
  if (idToken) return { idToken, state }
  const error = params.get('error')
  if (error) return { error, state }
  return null
}

/** Whether the person went back from Google's page on purpose: that is not an error. */
export function isCancelled(answer: GoogleReturn): boolean {
  return 'error' in answer && answer.error === 'access_denied'
}
