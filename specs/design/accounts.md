# Accounts and sign-in methods

status: implemented (Google sign-in and account transfer, #78; linking in Settings, #239)
Decisions: [ADR 0005](../adrs/0005-sign-in-methods-are-separate.md), its "no linking" part superseded by [ADR 0013](../adrs/0013-linking-sign-in-methods.md). Plans: [2026-10-28-google-sign-in.md](../plans/2026-10-28-google-sign-in.md), [2026-12-06-linking-sign-in-methods.md](../plans/2026-12-06-linking-sign-in-methods.md).

## How people sign in

- **Email and password**: `/api/token/`, register with an invite or claim code.
- **Google** (Android, official server only): `POST /api/auth/google/` with `{id_token, invite_code?}`. The server verifies the Google ID token (`google-auth`, audience = `DJANGO_GOOGLE_CLIENT_IDS`) and answers like the login (`access`, `refresh`, `user`), 200 for a known identity and 201 for a new account. Errors carry a `code`: `no_account` (unknown `sub`, no code), `email_taken`, `email_unverified`, `invalid_token`; a bad invite or claim code is the usual `invite_code` error. The endpoint answers 404 when `DJANGO_GOOGLE_CLIENT_IDS` is unset (self-hosted servers).
- **Apple** (iOS, official server only, server and app done 2026-12-04, not tried on a phone): `POST /api/auth/apple/` with `{id_token, nonce, name?, invite_code?}`, answers and error codes like Google's. `verify_apple` checks the signature against Apple's key set (PyJWT), issuer, audience (`DJANGO_APPLE_CLIENT_ID`, the bundle ID), expiry and the nonce (the token may carry the nonce as is or its SHA-256). The token has no name: the app sends the one Apple gave on the first sign-in, used only for a new account; without one the profile is named after the address, or "New archer" for a relay address (`@privaterelay.appleid.com`). 404 when `DJANGO_APPLE_CLIENT_ID` is unset; `/api/health/` has `apple: true/false`. Export, "delete my data" and "delete account" take `provider: "apple"` with `id_token` and `nonce`; deleting the account also sends `authorization_code` (from the same sign-in), and the server exchanges it and revokes the Apple token (`social.revoke_apple`; the app sends the code because the plugin runs with `useProperTokenExchange`, `src/lib/social-login.ts`; needs `DJANGO_APPLE_TEAM_ID`, `DJANGO_APPLE_KEY_ID`, `DJANGO_APPLE_KEY_FILE`; a failure is logged and does not undo the deletion). Plan: [2026-12-04-sign-in-with-apple.md](../plans/2026-12-04-sign-in-with-apple.md).
- `SocialIdentity(user, provider, subject)` is unique on provider and subject, and on user and provider (one Google and one Apple per account). An unknown `sub` never signs in to an existing account, even with the same email; the `email_taken` and `no_account` messages point to linking in Settings.
- A new Google or Apple account gets the verified email of the token, a name, an unusable password and the team of the code (`has_password` is false in `/api/me/`). Reset sends no mail for it until it sets a password. Export, "delete my data", "delete account" and the changes below take a fresh token of a linked provider (`id_token`, with `provider: "apple"` and `nonce` for Apple) instead of the password (`core/proof.py`, `PasswordProofMixin`).
- Code: `server/core/social.py` (one verifier per provider, `sign_in` for all, `link`, `unlink`), app: `src/lib/social-login.ts`, `useAuth().signInWithGoogle`, `useProof`, `AccountView.vue` with `src/lib/sign-in-methods.ts`.

## Linking in Settings (ADR 0013)

Settings, Sign-in (`/account`) lists the ways in. Every change takes the proof of the account: the password, or for an account without one a fresh token of a linked provider that has a button on this phone (`proofProviderHere`; an Apple-only account on Android can change nothing there).

- `POST /api/me/identities/` with the proof and `link: {provider, id_token, nonce?}`: the fresh token of the provider to add. Refused with `identity_taken` (409, the `sub` is on another account; logged as "Social sign-in refused (identity taken)") and `already_linked` (409). 404 when the provider is off on this server.
- `POST /api/me/identities/<provider>/remove/` with the proof. `last_method` (409) when it is the only way in left (checked after the delete in the same transaction). Apple's token is not revoked: Apple asks for that when an account is deleted (TN3194), the account stays here. The person can remove Fletchr under their Apple ID's "Sign in with Apple" list.
- `POST /api/me/password/set/` with the proof and `new_password`: only without a usable password (else `password_set`). The sessions stay. A password once set cannot be removed.
- Email change for every account: `POST /api/me/email/` with the proof and `new_email` mails an 8-character code to the new address (`core/email_changes.py`, rules as for a reset: one hour, five wrong tries, three requests an hour) and answers 202 with `pending_email` in the account; `POST /api/me/email/confirm/` with `code` makes it the login. Old apps send `current_password`; it is taken as `password`. Same address: 200, nothing mailed.
- Notice mails to the account's address on link, removal and first password, and to the old address on an email change. Mail to an Apple relay address arrives only once the server's domain is registered with Apple (setup step 3 of the Apple plan).
- A transfer leaves pending email changes with the old account (dead after the move).

## Password reset by mail

- `POST /api/password-reset/` mails an 8-character code (valid one hour, five wrong tries, three requests per hour); `POST /api/password-reset/confirm/` takes address, code and new password. Code: `server/core/resets.py`, `mail.py`.
- With `DJANGO_SITE_URL` set (official server: `https://fletchr.de`) the mail also carries `<site>/reset/<code>`. Android opens it in the app (App Links, `site/.well-known/assetlinks.json`); otherwise `site/reset/index.html` shows the code and a button. Plan: [2026-11-01-app-links-and-reset-link.md](../plans/2026-11-01-app-links-and-reset-link.md).
- The link carries only the code. The app keeps the address the code was sent to on the device for an hour (`src/lib/pending-reset.ts`) and asks for it when it has none. A reset link tapped while signed in only shows a hint.

## Phones that get notifications

Signing out removes the phone from the server (`DELETE /api/devices/`) before the tokens go, then from Firebase. A password change or reset deletes every phone of the account (the other sessions are signed out; the phone that changed the password registers again at once). Deleting the account deletes them too. An account transfer leaves them with the deactivated source; the target registers its own phones. See [push-notifications.md](push-notifications.md).

## Without an account (#93)

The app can be used without an account or server: a phone with no account starts in it, and signing out ends in it. It is a state next to signed in (`local`; `signedOut` is only passed through), described in [offline-sync.md](offline-sync.md#without-an-account-93). Signing in or registering with local data asks once whether to upload it to the account (counts, the account's email, "Share your existing sessions with your coaches?" with no preselection; Upload, Keep on this phone only, Cancel). For a registration the question comes before the request, so Cancel creates no account; for a sign-in it comes after the credentials are accepted, and Cancel revokes the tokens. Nothing is asked when the local owner holds nothing. Details in [local-mode.md](local-mode.md#signing-in-or-registering-with-local-data-built-not-run-on-a-phone).

## Admin: a person changes how they sign in

Most people can do this themselves now (Linking in Settings above). For two accounts that already exist, or someone who cannot reach Settings:

Cheap, nothing moves: change the email in the User admin, or add the Google or Apple identity in the "Social identities" inline of the User admin. The `sub` comes from the server log after the person tried to sign in:

```bash
docker compose logs django | grep "Social sign-in refused"
```

The line holds the provider, the `sub` and the email. Check that the email and name match the person before you attach it: attaching a wrong `sub` hands the account over.

Expensive (data moves to the new account): `transfer_account <from> <to> [--dry-run] [--id]` (emails, or ids with `--id`), or the action "Transfer data to another account..." in the User admin (superusers; it shows the dry run before the confirm button). Not undoable: back up first (`restic`, SELFHOSTING section 4).

- The target must have no data of its own (no sessions, equipment, photos, notes or evaluations about it); a fresh account made with an invite qualifies. Profiles without an account and staff accounts are refused.
- Team memberships move; in a team both are in with the same role the target's row stays, with different roles the transfer is refused.
- The profile (name, hand, eye, date of birth, units, who sees name and picture, consent, picture) is copied to the target, the source profile is blanked. The source is deactivated, its tokens are blacklisted, its Google identity stays on it (and can no longer sign in).
- What moves is **discovered**, not listed: `core/transfer.py` walks every relation to `User` and `HANDLERS` has one entry per relation (move, special, or ignore with a reason). `core/tests/test_transfer_guard.py` fails when a new model points at a user, a `Profile` field is new, or a `FileField` is new and nobody said what to do. Add the entry in the same change.
- Files on disk keep names with the old user id after a move (as in `claim_profile`). Fine for serving; if a later change derives paths from the owner id, it breaks transferred files.

## Setup of the Google project (official server, by hand)

1. Google Cloud console: new project, OAuth consent screen (external, app name, support email, link to the privacy page, scopes `openid`, `email`, `profile` only). Publishing status "In production" (in "Testing" only listed test users can sign in; unverified whether basic scopes need a review).
2. Credentials: one **Web application** client, its ID is `DJANGO_GOOGLE_CLIENT_IDS` (server `.env.prod`) and `VITE_GOOGLE_WEB_CLIENT_ID` (app `.env`, public). One **Android** client per signing key: package `de.fletchr.app`, SHA-1 of the debug key (`keytool -list -v -keystore ~/.android/debug.keystore -alias androiddebugkey -storepass android`; the debug app is `de.fletchr.app.dev`, so its client takes that package) and, for the Play build, **the SHA-1 the app reports on the phone**: install the build from Play, tap "Sign in with Google" and read `adb logcat -d | grep GoogleProvider` (`signingSha1=…`). Do not take it from the Play Console: its App integrity page lists a classic and a post-quantum key, and neither matched what Google checked (0.16.0, 2026-10-31; with only the logcat value registered, sign-in worked). Without the right value the app fails with "[16] Account reauth failed". The Android client ID is given to neither the app nor the server. Never delete the Web client: the app and the server both carry its ID, and without it every build fails with "[28444] Developer console is not set up correctly" (2026-11-01; "Restore deleted OAuth clients" brought it back with the same ID). A new signing key only needs its SHA-1 added to the Android client.
   For the coach tools in the browser (#223) the Web client also needs **Authorized JavaScript origins**: `https://app.fletchr.de`, and for development `http://localhost`, `http://localhost:8080` and `http://localhost:5174` (Google wants the bare origin and the one with the port). With more than one ID in `DJANGO_GOOGLE_CLIENT_IDS` the Web client comes first: the browser gets it from `/api/health/`.
3. Rebuild the app with `VITE_GOOGLE_WEB_CLIENT_ID` set, `npx cap sync android`. `DJANGO_CORS_ORIGINS` still needs `https://localhost`. The Google call goes from the phone to Google; the server only fetches Google's public certificates.
4. Google Play data safety form: email address and user IDs collected for account management (already declared for email sign-in, check the entry).

## Known limits

- No `nonce`: the ID token has no replay protection beyond its expiry (about an hour). The plugin offers a nonce option; a server-made nonce is a possible follow-up.
- Sign in with Apple (needed before an iOS release with Google) is a separate issue.
- The plugin is `@capgo/capacitor-social-login` (MPL-2.0, file-level copyleft). Fallback if it fails on a phone: `@capawesome/capacitor-google-sign-in`.
