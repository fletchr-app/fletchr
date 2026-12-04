# Sign in with Apple and Google on iOS

Status: stage A (server) done 2026-12-04, not tried against Apple; stages B to D open
Date: 2026-12-04

Part of stage 3 of [2026-12-04-ios-build.md](2026-12-04-ios-build.md). Rules for sign-in methods: [ADR 0005](../adrs/0005-sign-in-methods-are-separate.md). Google on the server: [2026-10-28-google-sign-in.md](2026-10-28-google-sign-in.md), [accounts.md](../design/accounts.md).

Why: an app in the App Store that offers Google sign-in must offer an equivalent login too (App Store Review Guideline 4.8; check the current wording before submitting), and Sign in with Apple is the safe way to meet it. Google stays, and gets its iOS setup in the same change, because both touch the same screens and the same audience and token checks.

## Decisions (2026-12-04, with Tim)

- **No merging, for now** ([#239](https://github.com/fletchr-app/fletchr/issues/239)). Tim asked for Google and Apple to match an existing account. The code does not do that for Google: ADR 0005 refuses an unknown `sub` even with a verified, matching email (`email_taken`, "ask an admin"). Apple follows the same rule (the ADR says so), and its relay addresses (`@privaterelay.appleid.com`) could not be matched anyway. Merging by email is an account-takeover risk and stays out. What would be safe is linking from Settings while signed in, with a second proof (password, or a fresh token of the method already on the account), for Google and Apple together. That reverses part of ADR 0005, so it needs its own ADR and plan (stage D below, not decided).
- The Apple relay address is accepted as the account email. Mail from the server (reset, invites) reaches it only when the sending domain and address are registered for the private email relay in the Apple Developer portal (Certificates, Identifiers & Profiles, More, "Configure" under Sign in with Apple for Email Communication). Setup step below.
- Apple sends the name only on the first sign-in, and not in the ID token. The app passes it to the server with the token (the plugin returns it on that first call; to check). If Apple gave none, the app asks for a display name right after the first registration.
- Apple button on iOS only. No web flow, no Services ID.
- Deleting an account, "delete my data" and export take a fresh Apple token as the proof, like Google (`useProof`). Account deletion also revokes the Apple token (Apple's rule for apps with account deletion, in review since 2022).
- Google on iOS in the same plan.

## Stage A: server

- [x] `social.APPLE = "apple"`; `verify_apple(id_token, nonce)`: signature with Apple's public keys (`https://appleid.apple.com/auth/keys`, cached), `iss` is `https://appleid.apple.com`, `aud` is `DJANGO_APPLE_CLIENT_ID` (the bundle ID `de.fletchr.app` for the native flow), not expired, `nonce` matches (the plugin takes a nonce; to check). Library: PyJWT with `PyJWKClient`; it is already installed through simplejwt, add it to `server/pyproject.toml` explicitly and check that `cryptography` is there too. Returns the same `Claims`. `email_verified` arrives as a string or boolean (Apple sends both); normalise.
- [x] `social.enabled(APPLE)` from `DJANGO_APPLE_CLIENT_ID`. Messages in `sign_in` say "Google" in text: make them provider-neutral (and `gettext` German).
- [x] `POST /api/auth/apple/` with `{id_token, nonce, name?, invite_code?}`, same answers and error codes as Google (`no_account`, `email_taken`, `email_unverified`, `invalid_token`), throttle scope `social`, 404 when unset. The name only counts for a new account. OpenAPI schema and `npm run types:api`.
- [x] Revoke on deletion: the revoke call needs the authorization code from the sign-in, exchanged for a refresh token at `https://appleid.apple.com/auth/token`, with a client secret (a JWT signed ES256 with the Sign in with Apple key, a `.p8` of its own, not the App Store Connect key). Decide where to keep the refresh token (a field on `SocialIdentity`, an encrypted value, or exchange and revoke in one go at deletion with a code obtained again from a fresh sign-in). Prefer the last: nothing secret at rest, and the deletion already asks for a fresh Apple sign-in. To verify against Apple's docs before building.
- [x] Privacy parts: export lists the Apple identity like the Google one; deletion and "delete my data" take `id_token` and `nonce` for Apple. Admin inline works for both providers already (attach by `sub` from the log line).
- [x] Tests with the verifier mocked: new account with code, known identity, unknown sub without code, email taken, relay address, name on first sign-in, wrong audience, wrong nonce, expired.
- [x] Settings: `DJANGO_APPLE_CLIENT_ID`, `DJANGO_APPLE_TEAM_ID`, `DJANGO_APPLE_KEY_ID`, `DJANGO_APPLE_KEY_FILE` (path of the .p8, in `deploy/secrets/` like the FCM key; compose passes all four) in `deploy/.env*.example` and `SELFHOSTING.md`; self-hosted servers leave them unset.
- Done as planned, with these choices: revoke at deletion is the "exchange and revoke in one go" variant (the app sends `authorization_code` with the deletion proof, nothing is stored); the proof fields are `provider` (`google` when left out), `id_token`, `nonce`, `authorization_code`; the nonce check accepts the nonce as is or its SHA-256, because which one the plugin hands Apple is not known yet; `/api/health/` gained `apple`. Unverified against the real Apple servers: key fetch, token and revoke calls (tests use a key of their own and a mocked `requests`). 1692 server tests pass.

## Stage B: app

- [ ] `capacitor.config.ts`: `apple: true` in the plugin's provider list (the plan's earlier text; check the plugin's current option names). `src/lib/social-login.ts`: `appleIdToken()` next to `googleIdToken()`, returning `{ idToken, nonce, name }` or null on cancel. Nonce generated per sign-in (random, with its hash if the plugin wants the hash).
- [ ] `useAuth`: `appleAvailable` (iOS native, official server only, same rule as Google), `signInWithApple(inviteCode?)` like `signInWithGoogle`; `googleAvailable` goes back to every native platform once stage C is done, not before.
- [ ] Screens: Apple button on sign-in and registration (Apple's button rules: same size as the other buttons, wording "Sign in with Apple" / "Continue with Apple", logo; check the human interface guidelines), the proof dialog (`useProof`) for deletion and export, a display-name prompt after a first Apple registration without a name.
- [ ] Texts in `en.ts` and `de.ts`, errors through `googleErrorKey`-style mapping for Apple; no literal English.
- [ ] Xcode project: the "Sign in with Apple" capability (entitlement `com.apple.developer.applesignin`) in `ios/App/App/App.entitlements` and the project settings. Without a Mac this is a file edit: the entitlements file plus `CODE_SIGN_ENTITLEMENTS` in both configurations. The provisioning profile must be regenerated after the capability is switched on for the App ID, or the signed build fails.
- [ ] Tests (Vitest) for the lib parts; the plugin call is not testable off the phone.

## Stage C: Google on iOS

- [ ] Google Cloud: an **iOS** OAuth client, bundle ID `de.fletchr.app`. Its ID goes to the plugin config as `iOSClientId` (public, a build variable like the web client ID: `VITE_GOOGLE_IOS_CLIENT_ID`) and, reversed, as a URL scheme in `Info.plist`. The iOS client ID is appended to `DJANGO_GOOGLE_CLIENT_IDS` (the web client stays first; the server already takes a list).
- [ ] To check in the plugin's docs and on the phone: the `aud` of the iOS ID token (the iOS client ID, or the web client ID when `serverClientID`/`webClientId` is set). Either one must be in the server's list.
- [ ] `googleAvailable` back to `isNativePlatform()`; the iOS release build sets the two variables (`release-ios.yml` gets the client ID check Android has).
- [ ] `specs/design/accounts.md` section on the Google project: the iOS client.

## Stage D: linking in Settings (not decided)

- [ ] ADR (supersedes the "no linking" part of ADR 0005) and a plan, only if Tim wants it after using the app: attach Apple or Google to the signed-in account, second proof from a method already on it, an "unlink" rule that never removes the last way in. Closes the "two accounts by mistake" case without an admin.

## Setup by hand (Apple Developer portal, App Store Connect)

1. Identifiers: the App ID `de.fletchr.app`, capability **Sign in with Apple** on (then regenerate the App Store profile and replace the secret `IOS_PROVISIONING_PROFILE_BASE64`).
2. Keys: a new key with **Sign in with Apple** for this App ID (`.p8`, Key ID, one download). Not the App Store Connect key.
3. Private email relay: register the sending domain and address of the server's mail (Certificates, Identifiers & Profiles, More). Test with a hidden address.
4. Server `.env.prod`: the four `DJANGO_APPLE_*` values (the .p8 into `deploy/secrets/`), then update.

## Risks and open points

- Plugin behaviour (nonce, name on first sign-in, authorization code for the revoke, token audience) is from memory, not read in its docs or run: check each before building the part that depends on it.
- Apple review: a working test account with the review notes, Sign in with Apple visible on the first sign-in screen, deletion in the app.
- Without a Mac every native problem costs a CI round trip; do the server stage first (testable here), the app stage next, and try both on the iPhone through TestFlight.
- A person who signed up with Google on Android and later opens the iOS app gets "no account" with Apple (the `sub` differs). The ADR's answer is the admin; stage D would be the in-app answer.
