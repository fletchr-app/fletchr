# Sign-in methods can be linked to one account from Settings

status: accepted
date: 2026-12-06
supersedes: the "separate accounts, no linking" part of [ADR 0005](0005-sign-in-methods-are-separate.md)

## Context and Problem Statement

ADR 0005 keeps every sign-in method its own account: an unknown Google `sub` never signs in to an existing account, an admin connects things by hand. With Sign in with Apple on iOS (tested 2026-12-06: sign-in, registration, name, deletion) the same person can now have up to three ways in, and the common cases end in two accounts: a password account that wants Google, Google on Android and Apple on the iPhone. The admin path does not scale and needs the `sub` from the server log. Accounts made with Google or Apple also have no password and cannot change their email, which ties them to the provider and leaves Apple's relay address (`@privaterelay.appleid.com`) as the address for mail.

ADR 0005 rejected linking with two arguments: every connection is a takeover risk, and a password-less account has no second proof. Both have answers now. The risk of email matching does not apply to linking while signed in, and a fresh token of a provider already on the account is a second proof (it is what export and deletion already take, `PasswordProofMixin`).

## Considered Options

- **Keep ADR 0005.** No new code, the admin stays in the loop. Every iPhone user with a Google account needs the admin.
- **Match by email at sign-in.** Trusts the provider's `email_verified` and an address that may have been changed or reused; Apple's relay addresses cannot be matched anyway. Rejected again.
- **Link from Settings, while signed in, with a second proof.** The person proves both sides: control of the account (password, or a fresh token of a linked provider) and control of the new identity (its fresh token).

## Decision Outcome

Link from Settings. Every account can hold an email/password, at most one Google and at most one Apple identity, in any combination.

- **Add Google or Apple:** a fresh token of the new provider, plus the proof of the account (the password if it has one, else a fresh token of a provider already linked). Refused when that identity belongs to another account: linking never merges two accounts.
- **Set a password** (account without one): a fresh token of a linked provider. The password works with the account's email as it is. The address can be changed (below), so an Apple account can move away from the relay address.
- **Change the email** (every account): the proof of the account, then a code mailed to the new address. The address changes only after the code is confirmed. This replaces today's immediate change for password accounts too.
- **Remove Google or Apple:** the proof of the account. Refused when it is the last way in. A password, once set, cannot be removed.
- **Notice mail** to the account's address on every link, removal, first password and email change (on an email change to the old address).
- Signing in with an unknown `sub` still never reaches an existing account. The `email_taken` and `no_account` messages point to Settings instead of the admin.
- The admin paths stay (attach in the admin, `transfer_account` for two accounts that already exist).

## Consequences

- Each linked method is a full way in, so the account is as safe as its weakest method: a person who links a Google account they lose control of loses the Fletchr account too. This is the price of the feature; the notice mail at least tells them.
- A stolen session (a refresh token on a lost phone) cannot add a method or change the email without the second proof.
- The email change becomes two steps for everybody and depends on mail. Without `DJANGO_EMAIL_HOST` the code goes to the server log (like the reset code), so a self-hosted server without mail needs its operator for an email change.
- Mail to a relay address arrives only once the sending domain is registered with Apple (setup step 3 in [2026-12-04-sign-in-with-apple.md](../plans/2026-12-04-sign-in-with-apple.md)); until then notices to such accounts get lost.
- One identity per provider per account: a new constraint on `SocialIdentity(user, provider)`.
- Linking Google and Apple on one phone needs both providers on that platform (Google on iOS is stage C of the Apple plan; Apple has no Android button). Removing works everywhere.
- Code for linking, removing, the last-method rule, the email confirmation and the notice mails, server and app. Plan: [2026-12-06-linking-sign-in-methods.md](../plans/2026-12-06-linking-sign-in-methods.md) (#239).
