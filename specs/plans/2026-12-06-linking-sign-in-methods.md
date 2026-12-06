# Linking sign-in methods in Settings

Status: stages A and B implemented 2026-12-06 (server tests, app type-check and Vitest; email change tried in the browser against a local server). Not tried on a phone
Date: 2026-12-06

Issue [#239](https://github.com/fletchr-app/fletchr/issues/239). Decision: [ADR 0013](../adrs/0013-linking-sign-in-methods.md) (supersedes the "no linking" part of ADR 0005). Accounts today: [accounts.md](../design/accounts.md). Stage D of [2026-12-04-sign-in-with-apple.md](2026-12-04-sign-in-with-apple.md).

## Decisions (2026-12-06, with Tim)

- One account, any mix of email/password, Google and Apple. Linking happens only in Settings while signed in, never by email at sign-in.
- A password account adds Google and Apple with its password as proof. A Google account adds Apple and the other way round, proof is a fresh token of the provider already linked.
- A Google or Apple account can set a password and change its email. The new email is confirmed by a code before it counts.
- Removing a method is allowed except the last one. The password cannot be removed.
- An identity already on another account is refused; two existing accounts stay with the admin (`transfer_account`).
- Defaults Claude proposed and Tim took over with the scope: notice mail on every change; email confirmation for every email change (also for password accounts, today it is immediate); at most one Google and one Apple per account.

## Stage A: server

- [x] Check prod and dev for accounts with two identities of the same provider (admin attach could have made them) before the migration: `SocialIdentity.objects.values("user", "provider").annotate(n=Count("id")).filter(n__gt=1)`. Prod checked 2026-12-06 (v0.38.0, 5 identities): none, migration 0028 can run. Dev not checked (stack not running).
- [x] `UniqueConstraint(user, provider)` on `SocialIdentity`, migration.
- [x] `PasswordProofMixin` (`server/privacy/serializers.py`): for an account with a password and identities, the password stays the proof; for one without, any linked provider (the app says which). Move it to `core` if the new views would import from `privacy` (check the import direction).
- [x] `social.link(user, provider, claims)`: refuses `identity_taken` (409, the `sub` is on another account, logged like `_refuse` without the email of the other account in the answer) and `already_linked` (409, the account has this provider). An inactive other account counts as taken.
- [x] `POST /api/me/identities/`: proof fields plus `link: {provider, id_token, nonce?}`. Answers `MeSerializer`. Throttle `sensitive`. 404 when the provider is off on this server.
- [x] `POST /api/me/identities/<provider>/remove/`: proof fields. Refuses `last_method` (409) when the account has no usable password and this is its only identity. Answers `MeSerializer`.
- [x] Checked: Apple asks for the revoke when an account is deleted (TN3194, https://developer.apple.com/documentation/technotes/tn3194-handling-account-deletions-and-revoking-tokens-for-sign-in-with-apple); removing Apple from an account that stays is not covered. Not revoked, the password or the other provider is enough. Apple: does removing Apple have to revoke the Apple token like deletion does? To check in Apple's docs before building. If yes, the proof for the removal is the Apple sign-in itself (with `authorization_code`), and the password is not enough.
- [x] `POST /api/me/password/set/`: only without a usable password (else `password_set`, 400), proof is a fresh token of a linked provider, `new_password` through Django's validators. The sessions stay. Answers `MeSerializer`.
- [x] Email change in two steps. `EmailChange(user, new_email, code_hash, created_at, attempts)` like `PasswordReset` (8-character code, one hour, five wrong tries, three requests per hour). `POST /api/me/email/` takes the proof and `new_email`, refuses a taken address (as today), mails the code to the new address and answers 202. `POST /api/me/email/confirm/` takes `code`, checks again that the address is free, sets it, deletes the open changes of the user and answers `MeSerializer`. `refuse_without_password` goes from `ChangeEmailView`.
- [ ] With `DJANGO_SITE_URL`, a link `<site>/email/<code>` in the mail like the reset link? Decide when building; the code alone is enough for a first version.
- [x] Notice mails in `mail.py` (gettext, German): method linked, method removed, password set, email changed (to the old address). No link in them, only "if this was not you, write to the operator" and the server's contact address if there is one (to check what the reset mail says).
- [x] `sign_in`: `email_taken` and `no_account` say "sign in the way you did before and link %(provider)s in Settings". Keep the codes so old apps keep working.
- [x] `has_password` help text and `refuse_without_password` texts no longer say "no email change".
- [x] Export (`privacy/export.py`) lists the identities already; check that the pending email change is in it or deliberately left out.
- [x] Tests: link with password, with a token of the other provider, wrong proof, token of the new provider invalid, `identity_taken`, `already_linked`, provider off; remove with `last_method` and without; password set only once; email change: code, wrong code, expired, address taken between request and confirm, five tries; notice mails sent (locmem backend); `sign_in` messages.
- [x] OpenAPI and `npm run types:api`.

## Stage B: app

- [x] Account screen (`AccountView.vue`): a section "Sign-in methods" with three rows: Email and password (set or "Set password"), Google, Apple (linked, "Link", "Remove"). "Link" only where the provider has a button on this platform (`social-login.ts`; Apple on iOS, Google on Android and later iOS). "Remove" hidden for the last method.
- [x] Linking: ask for the proof first (password field, or the sheet of the linked provider through `useProof`), then the sheet of the new provider, then one request. Cancel on either sheet sends nothing.
- [x] `useProof` gets the provider to use from the caller when the account has two; default stays `proofProvider`. Built differently: the account screen has its own proof (`proofProviderHere` in `src/lib/sign-in-methods.ts`, a linked provider with a button on this phone); `useProof` is unchanged.
- [x] Set password: proof sheet, new password twice (`passwordFormError`). For a relay address a hint to change the email first, since reset mails would not arrive.
- [x] Email change for every account: proof, new address, then a code field ("We sent a code to ..."). The code can be typed later (keep the pending address on the device for an hour, like `pending-reset.ts`). Built differently: `/api/me/` has `pending_email`, so the code field comes back after a restart without anything on the device.
- [x] Error codes: `identity_taken`, `already_linked`, `last_method`, `password_set` in `errors.ts` (en, de). Built differently: the server's `detail` is already translated, so `errorMessage` shows it and no longer shows the `code` next to it.
- [x] i18n (en, de) for all new texts; the sign-in screen's `email_taken` and `no_account` texts come from the server.
- [x] `npm run type-check`, `npm test`; Vitest for any new logic in `src/lib` (which rows show which buttons, from `has_password`, `sign_in_providers` and the platform).

## Stage C: docs and test

- [x] `specs/design/accounts.md`: linking, the last-method rule, email confirmation, notice mails; the admin section stays for two existing accounts.
- [x] ADR 0005 index line and status say "superseded in part by 0013" (done with this plan).
- [x] Browser coach tools: no linking there for now; check that their account page does not offer the immediate email change any more.
- [ ] Phone test (Dev app against the dev server, Android): password account links Google, signs out, signs in with Google, removes Google. On the iPhone (TestFlight): link Apple to a password account and to a Google account (needs Google on iOS, stage C of the Apple plan).
- [ ] What's new entry.
- [ ] `MIN_APP_VERSION` to 0.39.0 (the first app with the code field), in a later release, once 0.39.0 has been on Play (closed track) and TestFlight for a few days. Not with this change: the server deploys at once, and apps on 0.38 would be asked to update before the new version can be downloaded (`specs/steering/releasing.md`). Until then old apps show "address changed" after an email change that waits for a code; the address stays as it was.

## Risks and open points

- Each linked method is a full way in (ADR 0013, Consequences).
- Mail to relay addresses depends on Apple's relay setup (Apple plan, setup step 3). Until then an Apple account with a hidden address gets no notices and no confirmation codes for its current address; the email change sends the code to the new address, so that still works.
- Self-hosted servers without mail: the confirmation code is only in the log.
- Old apps (0.38.0 and earlier) call `POST /api/me/email/` with `current_password` (still taken) and read `email` from the answer: they get the account with the old address and show "address changed", while the change waits for a code they have no field for. Nothing breaks, the address stays as it was. `MIN_APP_VERSION` goes up in a later release (stage C).
