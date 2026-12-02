// Sign in with Google in the browser: Google Identity Services draws the button and hands back an ID token, which the
// server checks as it does the phone's (specs/plans/2026-12-02-web-google-signin.md). The script is loaded only on the
// sign-in page, and only when the server offers Google sign-in; the page policy allows accounts.google.com/gsi/ then.
// The button opens Google's popup (FedCM stays off for it: that is Chrome only), so /web/ is served with
// Cross-Origin-Opener-Policy: same-origin-allow-popups.

const SCRIPT = 'https://accounts.google.com/gsi/client'

type ButtonOptions = { type: 'standard'; theme: 'outline' | 'filled_black'; size: 'large'; text: 'signin_with'; width: number; locale: string }
type Gsi = {
  accounts: {
    id: {
      initialize(options: { client_id: string; callback: (response: { credential?: string }) => void; auto_select: boolean }): void
      renderButton(parent: HTMLElement, options: ButtonOptions): void
    }
  }
}

let loading: Promise<Gsi> | null = null

function load(): Promise<Gsi> {
  loading ??= new Promise<Gsi>((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT
    script.async = true
    script.onload = () => {
      const gsi = (window as unknown as { google?: Gsi }).google
      if (gsi?.accounts?.id) resolve(gsi)
      else reject(new Error('Google Identity Services did not start'))
    }
    script.onerror = () => reject(new Error('Google Identity Services could not be loaded'))
    document.head.appendChild(script)
  }).catch((e) => {
    loading = null // blocked or offline: try again next time
    throw e
  })
  return loading
}

/** Draws Google's button into `parent`; `signedIn` gets the ID token of the account the person picks. Throws when the script cannot be loaded. */
export async function renderGoogleButton(parent: HTMLElement, clientId: string, language: string, signedIn: (idToken: string) => void) {
  const gsi = await load()
  gsi.accounts.id.initialize({
    client_id: clientId,
    auto_select: false,
    callback: (response) => {
      if (response.credential) signedIn(response.credential)
    },
  })
  const dark = document.documentElement.getAttribute('data-bs-theme') === 'dark'
  gsi.accounts.id.renderButton(parent, {
    type: 'standard',
    theme: dark ? 'filled_black' : 'outline',
    size: 'large',
    text: 'signin_with',
    width: Math.min(400, parent.clientWidth || 400), // Google's button is at most 400 px wide
    locale: language,
  })
}
