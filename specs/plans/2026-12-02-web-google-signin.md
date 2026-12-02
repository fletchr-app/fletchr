# Sign in with Google in the browser (#223)

Design: [web-coach-tools.md](../design/web-coach-tools.md#sign-in-and-tokens) (Open: Google sign-in in the browser). Date: 2026-12-02.

A coach whose account was made with Google has no password, so today they cannot sign in to the browser at all. The phone uses the Capacitor plugin, which the web entry must not import.

## Decisions (2026-12-02)

- **Google Identity Services (GIS)**: Google's `gsi/client` script renders the button in an iframe and hands back an ID token. The server already checks ID tokens (`POST /api/auth/google/`). No server redirect flow: it needs more server work and possibly a client secret.
- **Alternative kept on branch `web-google-signin-redirect`** (not merged): our own button that redirects to Google's OpenID Connect page (implicit flow, `state` checked in the page, `nonce` checked by the server). No Google script on our pages and the page headers stay strict, but Google recommends GIS over the implicit flow, and it needs the Web client's Authorized redirect URIs. Built and tested headless on 2026-12-02, then set aside for GIS.
- **Sign-in only.** Only accounts that already have Google linked. New accounts with an invite or claim code are still made in the app. The browser has no registration and stays that way.
- **Client ID at runtime from `/api/health/`** (`google_client_id`, empty when the server has no Google sign-in). The web bundle is built in the server image without `VITE_` values, so it cannot be baked in. The web client ID is the first entry of `DJANGO_GOOGLE_CLIENT_IDS`. Self-hosted servers leave the list empty (SELFHOSTING.md), so they show no button.
- **The CSP opens for `accounts.google.com/gsi/` only**, for all of `/web/` (one policy per document in a single-page app). This means trusting Google's script on a page that holds the access token. That is accepted. It is the main cost of this choice.

## Server

- [x] `GoogleSignInView`: with `X-Fletchr-Client: web` the refresh token goes into the HttpOnly cookie and out of the JSON (`move_refresh_to_cookie` from `core/web.py`). **Without this the browser would get a 30-day refresh token in readable JSON.** Without the header it behaves as today.
- [x] `health`: `google_client_id` (the first of `GOOGLE_CLIENT_IDS`, or `""`). Schema updated, `npm run types:api`.
- [x] `content_security_policy()` with Google sign-in enabled: `script-src https://accounts.google.com/gsi/client`, `frame-src` and `connect-src https://accounts.google.com/gsi/`, `style-src https://accounts.google.com/gsi/style`. Unchanged when it is off. (Checked 2026-12-02 against Google's guide, "Content Security Policy": https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid)
- [x] `WebHeadersMiddleware` (`core/web.py`), with Google sign-in enabled:
  - `Cross-Origin-Opener-Policy: same-origin-allow-popups` on `/web/`. The button opens a popup unless FedCM is turned on for it (`use_fedcm_for_button`, opt-in, Chrome 117+ only), and Django sends `same-origin` by default, which Google says gives a blank popup. We don't use FedCM: the popup works in every browser.
  - `Referrer-Policy: strict-origin-when-cross-origin` instead of `same-origin`. Loading `gsi/client` is a cross-origin request, and Google recommends this value. Other sites then see our origin (`app.fletchr.de`), never a path.
- [x] Tests: cookie mode on the Google route (cookie set, no `refresh` in the JSON), plain mode unchanged, unknown Google account without a code still refused, `google_client_id` in health (empty and set), CSP with and without Google.

## Browser

- [x] `src/lib/web-session.ts`: `signInWithGoogle(idToken)` posts to `/api/auth/google/` with the header and keeps the access token, like `signIn`.
- [x] `src/web/google.ts`: loads `https://accounts.google.com/gsi/client` only on the sign-in page, once, and renders the button (`google.accounts.id.initialize` + `renderButton`, locale from `currentLanguage`, theme from `src/web/theme.ts`). No Capacitor import.
- [x] `useWebAuth`: `signInWithGoogle`, then `loadAccount` as for email.
- [x] `SignInPage`: the button below the form when `google_client_id` is set. Errors through the existing keys (`googleErrorKey`, `auth.google.*`). The "no account" case gets a line pointing to the app for registering.
- [x] Texts in `en.ts` and `de.ts` for anything new.

## Google project (operator)

- [x] Add `https://app.fletchr.de` (for development `http://localhost`, `http://localhost:8080` and `http://localhost:5174`: Google wants the bare origin and the one with the port) as authorized JavaScript origins of the web client ID.

## Docs

- [x] `web-coach-tools.md`: Google moves from "not offered" and Open into "Sign-in and tokens", plus the CSP section.
- [x] `accounts.md`: the JavaScript origins in the setup of the Google project.
- [x] `plans/index.md`, `CHANGELOG.md`.
- [ ] Correct #223: it points to `useAuth.ts`, but the web app has its own `useWebAuth` and must not use the Capacitor plugin.

## Checks

- [x] pytest, Vitest, type-check, `build-web`.
- [x] Dev stack with the real Web client (2026-12-02): no-account message, sign-in with a linked account, reload, sign-out; Chromium and Firefox; light and dark (dark had a white frame around the iframe, fixed with `color-scheme: light` on it). Popup and headers checked in headless Chromium. English not tried.
- [x] Dev stack: `deploy/docker-compose.yml` passes `DJANGO_GOOGLE_CLIENT_IDS` (it did not, so the button never showed locally).
- [x] Server without `DJANGO_GOOGLE_CLIENT_IDS`: CSP, COOP and Referrer-Policy as today (pytest). No button: not tried in a browser.
- [x] Phone app: the route without the header answers as before (pytest). Not tried on a phone.
