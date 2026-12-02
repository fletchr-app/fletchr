# More details per archer (#228)

Issue: #228. Clubs: #229. Classes: #230 (uses association, bow types, gender and date of birth from here). Date: 2026-12-02.

New profile fields an archer fills in for themselves and a coach fills in for an archer without an account: association, association number, bow types competed with, gender, draw length. The bow's draw weight is relabelled "on the fingers".

## Decisions (2026-12-02)

- **Who edits:** the archer, for their own profile (Settings, Account). For an archer without an account, the coaches of the team (as hand, eye and date of birth today, `ManagedArcherSerializer`). Coaches do **not** edit archers with an account: they see the values, the archer changes them.
- **Who sees:** the archer and the coaches of their teams, whatever `Profile.visibility` says. Other team members, friends and strangers never. In the data export, copied by the account transfer, deleted with the account (`Profile` is deleted with the user).
- **Association:** a fixed list in the code (`Profile.Association`): DSB, World Archery, other; empty means not given. "Other" (DFBV, DBSV, ...) gives no class suggestion in #230. A new entry needs a release; there is no table in the admin, because #230 needs a class table per association in the repo anyway.
- **Gender:** male, female, empty (not given). With empty, #230 suggests no class.
- **Draw length** of the archer is new on the profile. The bow keeps its `draw_length` as the bow's setting. Stored in inches, entered and shown in cm when the profile's units are metric (`Profile.units`), in inches when imperial.
- **Draw weight** stays on the bow; label and help text become "Draw weight on the fingers".
- **No licence expiry:** dropped, a DSB Schützenausweis does not expire. Can be added later if another association needs it.
- **Browser:** the members table (#205) shows the new fields; for an archer without an account they are in the edit row.

## Server

- [ ] `Profile`: new fields, one migration.
  - `association` (CharField, choices `dsb`, `wa`, `other`, blank)
  - `association_number` (CharField 30, blank; free text, no format check: the DSB number's format is not known to us, and other associations differ)
  - `bow_types` (JSONField, list, default `[]`; each entry one of the bow types of `equipment.Bow`, no doubles; validated in the serializer). JSONField because the server runs on SQLite (`server/config/settings.py:119`), which has no ArrayField.
  - `gender` (CharField, choices `male`, `female`, blank)
  - `draw_length` (DecimalField 4.1, null, inches like `Bow.draw_length`; `measure()` from `equipment/models.py` or the same values)
- [ ] `ProfileSerializer` (`/api/me/`): the five fields, readable and writable, with help texts.
- [ ] `ManagedArcherSerializer`: the five fields, for a coach editing an archer without an account.
- [ ] `MemberSerializer` and `ArcherView`: the five fields for a viewer who coaches the archer's team (account or not), else empty or null. Today these serializers decide by `is_managed` (the date of birth); here the rule is "viewer is a coach of this team". **[check]** that `members_visible_to` lets archers of the team read the member list: then the gate must be the viewer's role, not who sees the row.
- [ ] Bow: help text of `draw_weight` "Draw weight on the fingers in lb" (a migration for the help text), the API description.
- [ ] `privacy/export.py`: the five fields under `profile`. `core/transfer.py`: the five into `COPY_FIELDS` (the guard test fails otherwise).
- [ ] Tests: me read and write, bow types refused when unknown or doubled, coach edits a profile without an account, coach sees but cannot change an archer with an account (no route takes it), a fellow archer and a friend see nothing, export, transfer guard. German texts for new errors.
- [ ] `npm run types:api`.

## App

- [ ] `ProfileView` (Settings, Account): a section "Association" with association and number; gender; bow types as chips (preselected from the types of the archer's active bows when the list is still empty, saved only on save); draw length in cm or inches by the profile's units (converted in the app, stored in inches, one decimal).
- [ ] `ArcherDetailsView` (coach, archer without an account): the same fields; the draw length in the coach's units.
- [ ] Archer screen of a coach, archer with an account: the values read-only (from `ArcherView`), with the line that the archer fills them in. **[check]** where this fits best (the details entry is today only for archers without an account).
- [ ] Bow form: label "Draw weight on the fingers" (`src/lib/equipment-fields.ts:14`, `de.ts:742` "Zuggewicht auf den Fingern"). **[check]** that the longer label fits in the field and the equipment summary.
- [ ] Texts in `en.ts` and `de.ts`. Hints under the fields: who sees them ("Only you and the coaches of your teams").
- [ ] Local mode: **[check]** whether the profile exists there at all (`ProfileView` reads `/api/me/`). If not, nothing to do.

## Browser

- [ ] `MembersPage`: columns association with number and bow types (for coaches; gender and draw length only in the edit row, to keep the table narrow; draw length in the coach's units). For an archer without an account the edit row gets the five fields.

## Docs

- [ ] `site/datenschutz/index.html` and `site/en/privacy/index.html`: the new fields under "Konto" (voluntary, who sees them, export, deletion).
- [ ] `specs/design/data-model.md`: the profile fields.
- [ ] `plans/index.md`, `CHANGELOG.md`.
- [ ] #228: point to this plan; open questions answered.

## Checks

- [ ] pytest, Vitest, type-check, `build-web`.
- [ ] Dev stack: archer fills in and sees the fields; coach sees them read-only for an archer with an account and edits them for one without; a second archer of the team sees nothing (API); members table; light and dark.
- [ ] Phone: not planned unless you want it.

## Open

- **Name of the number field:** "Association number" / "Verbandsnummer" for now. In Germany people say "DSB-Nummer" or "Mitgliedsnummer"; the label could follow the chosen association ("DSB number" when DSB). *Inferred*, not decided.
