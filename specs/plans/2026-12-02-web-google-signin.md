# Sign in with Google in the browser (#223)

Design: [web-coach-tools.md](../design/web-coach-tools.md#sign-in-and-tokens). Date: 2026-12-02.

A coach whose account was made with Google has no password, so until now they could not sign in to the browser at all. The phone uses the Capacitor plugin, which the web entry must not import.

## Decisions (2026-12-02)

- **Our own button that redirects to Google, no Google script on our pages.** A first version used Google Identity Services (GIS): its script drew the button on the sign-in page. That loaded Google's script for every visitor (Google sees their address without a click, a privacy question for a German operator) and needed looser page headers (CSP for `accounts.google.com/gsi/`, `Cross-Origin-Opener-Policy: same-origin-allow-popups`, `Referrer-Policy: strict-origin-when-cross-origin`). Replaced the same day:
  - The button sends the browser to Google's OpenID Connect page (`response_type=id_token`, scope `openid email profile`, `prompt=select_account`). Google sends it back to `/web/sign-in` with the ID token in the URL fragment, which never reaches a server. One click, a page change instead of a popup.
  - Google sees nothing until somebody clicks. The page headers stay as strict as before.
  - Google calls this the implicit flow and recommends GIS instead because of tokens in the browser (https://developers.google.com/identity/openid-connect/openid-connect). GIS hands the ID token to our page code as well; the extra risk is the token in the URL. The page removes it from the address at once.
  - `state` (checked in the page) and `nonce` (checked by the server against the token) are random per click and kept in `sessionStorage`. `state` stops a token slipped into somebody's address (sign-in as the attacker); `nonce` stops a token from being replayed. The server requires the nonce from the browser (`X-Fletchr-Client: web`); the phone's plugin sends none, as before.
- **Sign-in only.** Only accounts that already have Google linked. New accounts with an invite or claim code are still made in the app.
- **Client ID at runtime from `/api/health/`** (`google_client_id`, empty when the server has no Google sign-in). The web bundle is built in the server image without `VITE_` values. The web client ID is the first entry of `DJANGO_GOOGLE_CLIENT_IDS`. Self-hosted servers leave the list empty (SELFHOSTING.md), so they show no button.

## Server

- [x] `GoogleSignInView` (`WebGoogleSignInView`): with `X-Fletchr-Client: web` the refresh token goes into the HttpOnly cookie and out of the JSON (`move_refresh_to_cookie`). Without the header it behaves as before.
- [x] `health`: `google_client_id`. Schema updated, `npm run types:api`.
- [x] `nonce` on `POST /api/auth/google/`: optional, required with `X-Fletchr-Client: web`; `verify_google` refuses a token whose `nonce` claim differs.
- [x] Page headers under `/web/` unchanged from before #223 (the GIS version's CSP, COOP and Referrer-Policy changes reverted).
- [x] `deploy/docker-compose.yml` passes `DJANGO_GOOGLE_CLIENT_IDS` (it did not, so the button never showed on the dev stack).
- [x] Tests: cookie mode, plain mode unchanged, refused sign-in sets no cookie, nonce required from the browser and checked, `google_client_id` in health, page headers the same with Google sign-in on.

## Browser

- [x] `src/lib/google-redirect.ts` (no Vue): the address of Google's page, reading the answer from the fragment, random values. Vitest.
- [x] `WebSession.signInWithGoogle(idToken, nonce)`, `useWebAuth.signInWithGoogle`.
- [x] `SignInPage`: our button below the form when `google_client_id` is set (Google's "G" and the app's text "Sign in with Google", after Google's branding guidelines: https://developers.google.com/identity/branding-guidelines). On return: fragment removed from the address, `state` compared, then sign-in; `next` survives the trip in `sessionStorage`. Cancelled at Google: no message.
- [x] Texts in `en.ts` and `de.ts`.

## Google project (operator)

- [x] Authorized JavaScript origins (for the GIS version; harmless, can stay or go).
- [ ] Authorized redirect URIs of the Web client: `https://app.fletchr.de/web/sign-in`, and for development `http://localhost:8080/web/sign-in` and `http://localhost:5174/web/sign-in`.

## Docs

- [x] `web-coach-tools.md`, `accounts.md`, `plans/index.md`, `CHANGELOG.md`.
- [ ] Correct #223: it points to `useAuth.ts`, but the web app has its own `useWebAuth` and must not use the Capacitor plugin.

## Checks

- [x] pytest, Vitest, type-check, `build-web`.
- [x] GIS version on the dev stack with the real Web client (2026-12-02): no-account message, sign-in, reload, sign-out; Chromium and Firefox; light and dark.
- [ ] Redirect version on the dev stack: no-account message, sign-in with the linked account, reload, sign-out, cancel at Google, `next` kept; Chromium and Firefox; light and dark.
- [x] Server without `DJANGO_GOOGLE_CLIENT_IDS`: no button (pytest for health; not tried in a browser).
- [x] Phone app: the route without the header answers as before, no nonce needed (pytest). Not tried on a phone.
