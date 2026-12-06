# Linking sign-in methods in Settings

Status: plan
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

- [ ] Check prod and dev for accounts with two identities of the same provider (admin attach could have made them) before the migration: `SocialIdentity.objects.values("user", "provider").annotate(n=Count("id")).filter(n__gt=1)`.
- [ ] `UniqueConstraint(user, provider)` on `SocialIdentity`, migration.
- [ ] `PasswordProofMixin` (`server/privacy/serializers.py`): for an account with a password and identities, the password stays the proof; for one without, any linked provider (the app says which). Move it to `core` if the new views would import from `privacy` (check the import direction).
- [ ] `social.link(user, provider, claims)`: refuses `identity_taken` (409, the `sub` is on another account, logged like `_refuse` without the email of the other account in the answer) and `already_linked` (409, the account has this provider). An inactive other account counts as taken.
- [ ] `POST /api/me/identities/`: proof fields plus `link: {provider, id_token, nonce?}`. Answers `MeSerializer`. Throttle `sensitive`. 404 when the provider is off on this server.
- [ ] `POST /api/me/identities/<provider>/remove/`: proof fields. Refuses `last_method` (409) when the account has no usable password and this is its only identity. Answers `MeSerializer`.
- [ ] Apple: does removing Apple have to revoke the Apple token like deletion does? To check in Apple's docs before building. If yes, the proof for the removal is the Apple sign-in itself (with `authorization_code`), and the password is not enough.
- [ ] `POST /api/me/password/set/`: only without a usable password (else `password_set`, 400), proof is a fresh token of a linked provider, `new_password` through Django's validators. The sessions stay. Answers `MeSerializer`.
- [ ] Email change in two steps. `EmailChange(user, new_email, code_hash, created_at, attempts)` like `PasswordReset` (8-character code, one hour, five wrong tries, three requests per hour). `POST /api/me/email/` takes the proof and `new_email`, refuses a taken address (as today), mails the code to the new address and answers 202. `POST /api/me/email/confirm/` takes `code`, checks again that the address is free, sets it, deletes the open changes of the user and answers `MeSerializer`. `refuse_without_password` goes from `ChangeEmailView`.
- [ ] With `DJANGO_SITE_URL`, a link `<site>/email/<code>` in the mail like the reset link? Decide when building; the code alone is enough for a first version.
- [ ] Notice mails in `mail.py` (gettext, German): method linked, method removed, password set, email changed (to the old address). No link in them, only "if this was not you, write to the operator" and the server's contact address if there is one (to check what the reset mail says).
- [ ] `sign_in`: `email_taken` and `no_account` say "sign in the way you did before and link %(provider)s in Settings". Keep the codes so old apps keep working.
- [ ] `has_password` help text and `refuse_without_password` texts no longer say "no email change".
- [ ] Export (`privacy/export.py`) lists the identities already; check that the pending email change is in it or deliberately left out.
- [ ] Tests: link with password, with a token of the other provider, wrong proof, token of the new provider invalid, `identity_taken`, `already_linked`, provider off; remove with `last_method` and without; password set only once; email change: code, wrong code, expired, address taken between request and confirm, five tries; notice mails sent (locmem backend); `sign_in` messages.
- [ ] OpenAPI and `npm run types:api`.

## Stage B: app

- [ ] Account screen (`AccountView.vue`): a section "Sign-in methods" with three rows: Email and password (set or "Set password"), Google, Apple (linked, "Link", "Remove"). "Link" only where the provider has a button on this platform (`social-login.ts`; Apple on iOS, Google on Android and later iOS). "Remove" hidden for the last method.
- [ ] Linking: ask for the proof first (password field, or the sheet of the linked provider through `useProof`), then the sheet of the new provider, then one request. Cancel on either sheet sends nothing.
- [ ] `useProof` gets the provider to use from the caller when the account has two; default stays `proofProvider`.
- [ ] Set password: proof sheet, new password twice (`passwordFormError`). For a relay address a hint to change the email first, since reset mails would not arrive.
- [ ] Email change for every account: proof, new address, then a code field ("We sent a code to ..."). The code can be typed later (keep the pending address on the device for an hour, like `pending-reset.ts`).
- [ ] Error codes: `identity_taken`, `already_linked`, `last_method`, `password_set` in `errors.ts` (en, de).
- [ ] i18n (en, de) for all new texts; the sign-in screen's `email_taken` and `no_account` texts come from the server.
- [ ] `npm run type-check`, `npm test`; Vitest for any new logic in `src/lib` (which rows show which buttons, from `has_password`, `sign_in_providers` and the platform).

## Stage C: docs and test

- [ ] `specs/design/accounts.md`: linking, the last-method rule, email confirmation, notice mails; the admin section stays for two existing accounts.
- [ ] ADR 0005 index line and status say "superseded in part by 0013" (done with this plan).
- [ ] Browser coach tools: no linking there for now; check that their account page does not offer the immediate email change any more.
- [ ] Phone test (Dev app against the dev server, Android): password account links Google, signs out, signs in with Google, removes Google. On the iPhone (TestFlight): link Apple to a password account and to a Google account (needs Google on iOS, stage C of the Apple plan).
- [ ] What's new entry.

## Risks and open points

- Each linked method is a full way in (ADR 0013, Consequences).
- Mail to relay addresses depends on Apple's relay setup (Apple plan, setup step 3). Until then an Apple account with a hidden address gets no notices and no confirmation codes for its current address; the email change sends the code to the new address, so that still works.
- Self-hosted servers without mail: the confirmation code is only in the log.
- Old apps call `POST /api/me/email/` and expect the changed address in the answer; a 202 without it shows them an error or nothing. Check what the current app does with a 202 and set `min_app_version` if needed.
