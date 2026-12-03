# More details per archer (#228)

Issue: #228. Clubs: #229. Classes: #230 (uses association, bow types, gender and date of birth from here). Date: 2026-12-02.

New details an archer fills in for themselves and a coach fills in for an archer without an account: memberships (association and licence number, one row each; #229 adds the club to the row), bow types competed with, gender, draw length. The bow's draw weight is relabelled "on the fingers".

## Decisions (2026-12-02)

- **Who edits:** the archer, for their own profile (Settings, Account). For an archer without an account, the coaches of the team (as hand, eye and date of birth today, `ManagedArcherSerializer`). Coaches do **not** edit archers with an account: they see the values, the archer changes them.
- **Who sees:** the archer and the coaches of their teams, whatever `Profile.visibility` says. Other team members, friends and strangers never. The club of a row (#229) is the exception (decided 2026-12-02): it follows `Profile.visibility`, like name and picture; coaches always see it. In the data export, moved by the account transfer, deleted with the account.
- **Claiming a profile without an account** (decided 2026-12-02): `claim_profile` (`core/claims.py:39`) today moves sessions, notes, media and the picture but no profile fields, so hand, eye and date of birth the coach entered are lost. From now on every field of the claimed profile goes into the account where the account's field is empty; rows of the claimed profile are added unless the account has a row with the same association and club. The account's own values are never overwritten. This fixes hand, eye and date of birth too.
- **Several memberships per archer** (decided 2026-12-02): an archer can be in several clubs and several associations (a DSB club and a DFBV club, or two DSB clubs). The profile holds a list of rows, each with an association and a licence number; #229 adds the club to the row. The app shows one row and "Add another" below it. No row is marked as the main one: lists and tables show the first row, the archer orders them; #230 suggests a class per row (each association its table); a competition (#173) picks the row there. The same association may be in two rows (two DSB clubs of one state association); the server refuses two rows with the same association and the same club. Until #229 adds the club, a row is its association, so the server refuses the same association twice. Chosen now because nothing is built yet; single fields would need a migration later.
- **Association, two levels:** a fixed list in the code, each entry with a key, a short name, a full name and its umbrella. In Germany the archer picks their state association (Landesverband), because it issues the licence (DSB Sportordnung 0.7.3: the competition pass "obliegt den Anforderungen des jeweiligen Landesverbandes"); the umbrella (DSB) decides the class table in #230. Also choosable: DSB directly (state association not known), World Archery, the further German umbrellas, other.
- **Further German umbrellas** (decided 2026-12-02): own keys without a state level, so a club in #229 can name them (for example "NSSV and DFBV"): `dfbv` (Deutscher Feldbogensportverband), `dbsv` (Deutscher Bogensport-Verband 1959). **[check]** further ones (for example the BDS, which also has archery) with sources before the list is written. They give no class suggestion in #230 until a table exists. `other` stays for everything else. A new entry needs a release; there is no table in the admin, because #230 needs a class table per umbrella in the repo anyway. The key stays in the database when a name changes; a merged association needs a migration.
- **The 20 DSB state associations.** Key: `dsb-` and the two-letter code of the DSB Sportordnung (Impressum p. 9-10, Stand 01.01.2027, https://dsb.de/fileadmin/dsb/sportordnung/11/ and /12/; the same codes in the 2011 and 2018 editions). The umbrella in the key, because a two-letter code may recur elsewhere, also among other German umbrellas (DFBV, DBSV); a country prefix (`de-`) would not prevent that. The umbrella is also a field of its own, so nobody parses keys. Short name: as in the DSB member statistic of 31.12.2025 (https://www.dsb.de/fileadmin/DSB.DE/PDF/PDF_2026/Mitgliederstatistik_Mitgliedsvereine_31.12.2025_-_03.02.2026.pdf). Full name: dsb.de, "Landesverbände" (https://www.dsb.de/der-verband/ueber-uns/mitglieder/landesverbaende, read 2026-12-02).

  | Key | Short name | Full name |
  |---|---|---|
  | `dsb-bd` | Baden | Badischer Sportschützenverband |
  | `dsb-bl` | Berlin | Schützenverband Berlin-Brandenburg |
  | `dsb-br` | Brandenburg | Brandenburgischer Schützenbund |
  | `dsb-by` | Bayern | Bayerischer Sportschützenbund |
  | `dsb-hh` | Hamburg | Schützenverband Hamburg und Umgegend |
  | `dsb-hs` | Hessen | Hessischer Schützenverband |
  | `dsb-mv` | Meckl.-Vorpommern | Landesschützenverband Mecklenburg-Vorpommern |
  | `dsb-nd` | Norddeutschland | Norddeutscher Schützenbund |
  | `dsb-ns` | Niedersachsen | Niedersächsischer Sportschützenverband |
  | `dsb-nw` | Nordwest | Nordwestdeutscher Schützenbund |
  | `dsb-op` | Oberpfalz | Oberpfälzer Schützenbund |
  | `dsb-pf` | Pfalz | Pfälzischer Sportschützenbund |
  | `dsb-rh` | Rheinland | Rheinischer Schützenbund |
  | `dsb-sa` | Saar | Schützenverband Saar |
  | `dsb-sb` | Südbaden | Südbadischer Sportschützenverband |
  | `dsb-sc` | Sachsen | Sächsischer Schützenbund |
  | `dsb-st` | Sachsen-Anhalt | Landesschützenverband Sachsen-Anhalt |
  | `dsb-th` | Thüringen | Thüringer Schützenbund |
  | `dsb-wf` | Westfalen | Westfälischer Schützenbund |
  | `dsb-wt` | Württemberg | Württembergischer Schützenverband |

- **Display:** the full names are too long for a field on a phone and start alike ("Landesschützenverband …", "Schützenverband …"). The field shows the short name, the choice list the short name with the full name below, the members table the short name with the full name as a tooltip. The two-letter code is not shown. Three short names are unclear to outsiders ("Berlin" is Berlin-Brandenburg, "Norddeutschland" is the Norddeutscher Schützenbund, "Nordwest" lies next to "Niedersachsen"): the full name in the choice list covers that. Umbrellas keep plain keys (`dsb`, `wa`, `dfbv`, `dbsv`) and `other`. Texts in en and de for the entries that are not proper names ("DSB directly", "Other").
- **Licence number:** per row. Label "Passnummer" with the hint "Schützenausweis / Wettkampfpass deines Landesverbands", "Licence number" in English. The state associations name the pass differently (BSSB "Schützenausweis", LV Nordrhein "Startpass", DSB SpO "Wettkampfpass"; **[check]** "LV Nordrhein": not in the list of the 20, perhaps the Rheinischer Schützenbund). Free text, no format check: no source gives the format.
- **Association changed in a row** (decided 2026-12-02): the licence number stays; the app shows "Does the licence number still fit?" under it until saved. Nothing is cleared automatically.
- **Club and association (with #229)** (decided 2026-12-02): the app suggests the club's association for the row (with several, the archer picks) when the row's association is empty or the archer changes the club themselves; saved only on save. The server never overwrites an association. A row the server creates (below) gets the club's association when the club has exactly one, else none.
- **Team club (with #229)** (decided 2026-12-02): an archer joining a team, or all archers when an admin sets the team's club, get a row with that club unless they already have one. When the team changes its club, only the rows with the old club change (after the admin's question in #229); the association in those rows stays, so an admin does not switch the class table (#230) of somebody else's account.
- **Gender:** male, female, empty (not given). With empty, #230 suggests no class.
- **Draw length** of the archer is new on the profile. The bow keeps its `draw_length` as the bow's setting. Stored in inches, entered and shown in cm when the profile's units are metric (`Profile.units`), in inches when imperial.
- **Draw weight** stays on the bow; label and help text become "Draw weight on the fingers".
- **No licence expiry:** dropped. The NSSV pass does not expire; the DSB SpO 0.7.3 lets a state association give the pass a validity ("ggf. Gültigkeitsdauer"), so others might. Can be added later.
- **Browser:** the members table (#205) shows the new fields; for an archer without an account they are in the edit row.

## Server

- [x] New model `Affiliation` (one row per membership; not "Membership", `User.memberships` is `TeamMember`): `user` (FK, cascade), `position` (order, the first row is shown in lists), `association` (CharField, blank; the keys of the list: the 20 `dsb-xx` state associations, `dsb`, `wa`, `dfbv`, `dbsv`, `other`; validated against the list), `licence_number` (CharField 30, blank; free text). #229 adds `club` (FK, null). No unique constraint yet (#229 adds one on user, association, club); the serializer refuses doubles. Written as a whole list with the profile (replace all rows), not row by row.
- [x] `Profile`: new fields, one migration with the model above.
  - `bow_types` (JSONField, list, default `[]`; each entry one of the bow types of `equipment.Bow`, no doubles; validated in the serializer). JSONField because the server runs on SQLite (`server/config/settings.py:119`), which has no ArrayField.
  - `gender` (CharField, choices `male`, `female`, blank)
  - `draw_length` (DecimalField 5.2, null, inches; two decimals so a length typed in cm comes back unchanged, 71.5 cm is 28.15 in)
- [x] `ProfileSerializer` (`/api/me/`): `affiliations` (list of rows) and the three fields, readable and writable, with help texts.
- [x] `ManagedArcherSerializer`: the same, for a coach editing an archer without an account.
- [x] `MemberSerializer` and `ArcherView`: the details for a viewer who coaches the archer's team (account or not), else an empty list or null. Today these serializers decide by `is_managed` (the date of birth); here the rule is "viewer is a coach of this team", per row. Checked: `members_visible_to` shows an archer the coaches of the team and themselves, so with `is_managed` as the gate an archer would see their coaches' details. The gate is the viewer's role. Test with the member list, not only `ArcherView`.
- [x] `claim_profile`: the fields and rows of the claimed profile into the account where empty (decision above), with a test that the account's own values stay.
- [x] Bow: help text of `draw_weight` "Draw weight on the fingers in lb" (a migration for the help text), the API description.
- [x] `privacy/export.py`: the three fields and the rows under `profile`. `core/transfer.py`: the three into `COPY_FIELDS` (the guard test fails otherwise); the rows move to the target, except those with an association and club the target already has.
- [x] The association list (key, short name, full name, umbrella) as a JSON file in `shared/`, read by the server (`core/associations.py`, `umbrella(key)` for #230) and the app, as the target faces are shared today. No route. Read by `src/lib/associations.ts`. A merged association needs a migration of the rows (and of clubs in #229).
- [x] Tests: me read and write, unknown association refused, two rows with the same association and club refused, bow types refused when unknown or doubled, coach edits a profile without an account, coach sees but cannot change an archer with an account (no route takes it), a fellow archer and a friend see nothing, export, transfer guard. German texts for new errors.
- [x] `npm run types:api`.

## App

- [x] `ProfileView` (Settings, Account): a section "Associations" with one row (association, grouped: German state associations, then DSB, the further German umbrellas, World Archery, other; licence number), "Add another", remove and reorder; the hint when a row's association changes; gender; bow types as chips (preselected from the types of the archer's active bows when the list is still empty, saved only on save); draw length in cm or inches by the profile's units (converted in the app, stored in inches, one decimal).
- [x] `ArcherDetailsView` (coach, archer without an account): the same fields; the draw length in the coach's units.
- [x] Archer screen of a coach, archer with an account: the values read-only (from `ArcherView`), with the line that the archer fills them in. Changed 2026-12-02: a section "For competitions" on the profile page (`CompetitionSummary`), shown to whoever gets the details from the server (the archer and their coaches), with an arrow to the form for yourself and for a profile without an account. The draw length is not a competition detail: it stands with hand and eye (the line under the picture, and next to them in the forms).
- [x] Bow form: label "Draw weight on the fingers" (`src/lib/equipment-fields.ts:14`, `de.ts:742` "Zuggewicht auf den Fingern"). Not checked on a screen yet.
- [x] Texts in `en.ts` and `de.ts`. Hints under the fields: who sees them ("Only you and the coaches of your teams").
- [x] Local mode: Checked: `/profile` needs an account (`meta.auth: 'account'`), nothing to do.

## Browser

- [x] `MembersPage`: columns association of the first row (short name, full name as tooltip; "+1" when there are more) with licence number, and bow types (for coaches; all rows, gender and draw length only in the edit row, to keep the table narrow; draw length in the coach's units). For an archer without an account the edit row gets all details.

## Docs

- [x] `site/datenschutz/index.html` and `site/en/privacy/index.html`: the new fields under "Konto" (voluntary, who sees them, export, deletion).
- [x] `specs/design/data-model.md`: the profile fields.
- [x] `plans/index.md`, `CHANGELOG.md`.
- [x] #228 and #229: decisions of 2026-12-02 written in.

## Risks

- With several rows and several bow types, #230 may suggest many classes per archer. Where #230 shows them is to be settled before #230 is built.

## Checks

- [x] pytest, Vitest, type-check, `build-web`.
- [x] Dev stack: archer fills in and sees the fields; coach sees them read-only for an archer with an account and edits them for one without; a second archer of the team sees nothing (API); members table; light and dark.
- [x] Phone (Dev app): the archer fills in the details (association choice, licence number, gender, bow types suggested from the bow, draw length 71.5 cm stored as 28.15 in and shown again as 71.5), the coach sees them on the profile of an archer with an account, the archer on their own profile. Not checked: the longer draw weight label in the bow form.
