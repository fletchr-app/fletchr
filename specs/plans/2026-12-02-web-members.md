# Members, invites and roles in the browser (#205)

Design: [web-coach-tools.md](../design/web-coach-tools.md#members-205-decided-2026-12-02). Date: 2026-12-02.

The work at the start of a course: the team's members as a table, archers without an account typed in one after the other or pasted as a list, roles, removing, invites.

## Decisions (2026-12-02)

- Everything the app's team screen does for members: the table, roles and removing (admins), invites (admins), adding archers without an account and editing them (every coach: rename, date of birth, hand, eye, handover code, delete).
- A pasted list of names, one per line, with a preview that marks names the team has already and doubles in the list; added one after the other with progress, as assigning a checklist.
- Role changes and removing only after a question that names the person and says what changes. No second password prompt: a script injected through XSS could wait for it as well, and accounts signed up with Google have no password. The CSP stays the protection against XSS.
- The rights stay the server's: no new right, the browser calls the app's routes.

## Server

- [x] `MemberSerializer`: `date_of_birth`, `dominant_hand`, `dominant_eye` for an archer without an account (null or empty for anybody else). Such a profile is seen by the coaches of its team only, who keep these details; without them the table would need one request per archer.
- [x] `DELETE /api/teams/<id>/members/<user>/` refuses an archer without an account with 409. Removed from its team nobody could see the profile or its sessions any more and nothing would delete them (found while planning; the app offered it to admins). It is deleted instead (`DELETE /api/teams/<id>/archers/<user>/`).
- [x] Tests: the details in the member answer only for profiles, the 409; German text.

## Browser

- [x] Area "Members" in the sidebar, page `MembersPage` (`/web/teams/<id>/members`).
- [x] Table: name, role, address or "no account", details (hand, eye, date of birth of a profile; "shares own training" of a coach), joined. Ordered as the app (admins, coaches, archers).
- [x] Admins: the role as a select in the row; a change asks first with the app's texts (`roleChangeWarning`), cancelling puts the select back. Stepping down reloads the account, so the page shows what a coach may. "Remove from the team" after a question; not for oneself, not for a profile.
- [x] Coaches, for a profile: "Edit" opens a row below (name, date of birth, hand, eye; Enter saves, Escape closes), "Code" makes a handover code and copies the message, "Delete" after the app's question.
- [x] `AddArchers`: name and Enter adds and keeps the field for the next; "Paste a list" with a preview (`namesFromList` in `src/lib/team-admin.ts`: numbers and bullets dropped, tabs made spaces, marked when already in the team, twice in the list or too long), then one after the other with progress; what failed stays in the field and can be tried again.
- [x] `InvitesPanel` (admins): role and "Create invite", the open codes as a table with "Copy invite text" and "Cancel invite" (after a question). The text has the fletchr.de link only on the official server (`OFFICIAL_HOST`), as in the app.
- [x] Coaches who are not admins see a line that invites, roles and removing are for admins.

## App

- [x] `MemberActions`: no "Remove from the team" for a profile without an account, a line pointing to "Delete profile" in the menu on the archer's screen instead.

## Checks

- [x] pytest, Vitest (`namesFromList`), type-check, `build-web`.
- [x] Dev stack (admin and coach): table, single add with Enter, pasted list with an existing name and a double, edit with date and hand, role change cancelled and confirmed, handover code, delete, invite create, copy and cancel, light and dark.
- [ ] Not checked: removing a member with an account in the browser (the dialog only; the server route is the app's, with its tests), the app's member screen with a profile on a phone.
