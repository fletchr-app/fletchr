# More details per archer (#228)

Issue: #228. Clubs: #229. Classes: #230 (uses association, bow types, gender and date of birth from here). Date: 2026-12-02.

New profile fields an archer fills in for themselves and a coach fills in for an archer without an account: association, licence number, bow types competed with, gender, draw length. The bow's draw weight is relabelled "on the fingers".

## Decisions (2026-12-02)

- **Who edits:** the archer, for their own profile (Settings, Account). For an archer without an account, the coaches of the team (as hand, eye and date of birth today, `ManagedArcherSerializer`). Coaches do **not** edit archers with an account: they see the values, the archer changes them.
- **Who sees:** the archer and the coaches of their teams, whatever `Profile.visibility` says. Other team members, friends and strangers never. In the data export, copied by the account transfer, deleted with the account (`Profile` is deleted with the user).
- **Association, two levels:** a fixed list in the code, each entry with a key, a short name, a full name and its umbrella. In Germany the archer picks their state association (Landesverband), because it issues the licence (DSB Sportordnung 0.7.3: the competition pass "obliegt den Anforderungen des jeweiligen Landesverbandes"); the umbrella (DSB) decides the class table in #230. Also choosable: DSB directly (state association not known), World Archery, other; empty means not given. "Other" (DFBV, DBSV, ...) gives no class suggestion. A new entry needs a release; there is no table in the admin, because #230 needs a class table per umbrella in the repo anyway. The key stays in the database when a name changes; a merged association needs a migration.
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

- **Display:** the full names are too long for a field on a phone and start alike ("Landesschützenverband …", "Schützenverband …"). The field shows the short name, the choice list the short name with the full name below, the members table the short name with the full name as a tooltip. The two-letter code is not shown. Three short names are unclear to outsiders ("Berlin" is Berlin-Brandenburg, "Norddeutschland" is the Norddeutscher Schützenbund, "Nordwest" lies next to "Niedersachsen"): the full name in the choice list covers that. Umbrellas keep plain keys (`dsb`, `wa`) and `other`.
- **Licence number:** label "Passnummer" with the hint "Schützenausweis / Wettkampfpass deines Landesverbands", "Licence number" in English. The state associations name the pass differently (BSSB "Schützenausweis", LV Nordrhein "Startpass", DSB SpO "Wettkampfpass"). Free text, no format check: no source gives the format.
- **One association and one number per archer.** An archer in two associations (DSB and DFBV) keeps one. Second clubs (a pass can name disciplines shot for a further club, SpO 0.7.3, BSSB form) are left out.
- **Gender:** male, female, empty (not given). With empty, #230 suggests no class.
- **Draw length** of the archer is new on the profile. The bow keeps its `draw_length` as the bow's setting. Stored in inches, entered and shown in cm when the profile's units are metric (`Profile.units`), in inches when imperial.
- **Draw weight** stays on the bow; label and help text become "Draw weight on the fingers".
- **No licence expiry:** dropped. The NSSV pass does not expire; the DSB SpO 0.7.3 lets a state association give the pass a validity ("ggf. Gültigkeitsdauer"), so others might. Can be added later.
- **Browser:** the members table (#205) shows the new fields; for an archer without an account they are in the edit row.

## Server

- [ ] `Profile`: new fields, one migration.
  - `association` (CharField, blank; the keys of the list in `core/associations.py`: the 20 `dsb-xx` state associations, `dsb`, `wa`, `other`; validated against the list)
  - `licence_number` (CharField 30, blank; free text)
  - `bow_types` (JSONField, list, default `[]`; each entry one of the bow types of `equipment.Bow`, no doubles; validated in the serializer). JSONField because the server runs on SQLite (`server/config/settings.py:119`), which has no ArrayField.
  - `gender` (CharField, choices `male`, `female`, blank)
  - `draw_length` (DecimalField 4.1, null, inches like `Bow.draw_length`; `measure()` from `equipment/models.py` or the same values)
- [ ] `ProfileSerializer` (`/api/me/`): the five fields, readable and writable, with help texts.
- [ ] `ManagedArcherSerializer`: the five fields, for a coach editing an archer without an account.
- [ ] `MemberSerializer` and `ArcherView`: the five fields for a viewer who coaches the archer's team (account or not), else empty or null. Today these serializers decide by `is_managed` (the date of birth); here the rule is "viewer is a coach of this team". **[check]** that `members_visible_to` lets archers of the team read the member list: then the gate must be the viewer's role, not who sees the row.
- [ ] Bow: help text of `draw_weight` "Draw weight on the fingers in lb" (a migration for the help text), the API description.
- [ ] `privacy/export.py`: the five fields under `profile`. `core/transfer.py`: the five into `COPY_FIELDS` (the guard test fails otherwise).
- [ ] `core/associations.py`: the list (key, short name, full name, umbrella) and `umbrella(key)` for #230; served to the app with the profile choices or as a small read-only route. **[check]** how other fixed lists reach the app (bow types, target faces in `shared/`): a JSON file in `shared/` read by both sides may be simpler than a route.
- [ ] Tests: me read and write, unknown association refused, bow types refused when unknown or doubled, coach edits a profile without an account, coach sees but cannot change an archer with an account (no route takes it), a fellow archer and a friend see nothing, export, transfer guard. German texts for new errors.
- [ ] `npm run types:api`.

## App

- [ ] `ProfileView` (Settings, Account): a section "Association" with the association (grouped: German state associations, then DSB, World Archery, other) and the licence number; gender; bow types as chips (preselected from the types of the archer's active bows when the list is still empty, saved only on save); draw length in cm or inches by the profile's units (converted in the app, stored in inches, one decimal).
- [ ] `ArcherDetailsView` (coach, archer without an account): the same fields; the draw length in the coach's units.
- [ ] Archer screen of a coach, archer with an account: the values read-only (from `ArcherView`), with the line that the archer fills them in. **[check]** where this fits best (the details entry is today only for archers without an account).
- [ ] Bow form: label "Draw weight on the fingers" (`src/lib/equipment-fields.ts:14`, `de.ts:742` "Zuggewicht auf den Fingern"). **[check]** that the longer label fits in the field and the equipment summary.
- [ ] Texts in `en.ts` and `de.ts`. Hints under the fields: who sees them ("Only you and the coaches of your teams").
- [ ] Local mode: **[check]** whether the profile exists there at all (`ProfileView` reads `/api/me/`). If not, nothing to do.

## Browser

- [ ] `MembersPage`: columns association (short name, full name as tooltip) with licence number and bow types (for coaches; gender and draw length only in the edit row, to keep the table narrow; draw length in the coach's units). For an archer without an account the edit row gets the five fields.

## Docs

- [ ] `site/datenschutz/index.html` and `site/en/privacy/index.html`: the new fields under "Konto" (voluntary, who sees them, export, deletion).
- [ ] `specs/design/data-model.md`: the profile fields.
- [ ] `plans/index.md`, `CHANGELOG.md`.
- [ ] #228: point to this plan; open questions answered.

## Checks

- [ ] pytest, Vitest, type-check, `build-web`.
- [ ] Dev stack: archer fills in and sees the fields; coach sees them read-only for an archer with an account and edits them for one without; a second archer of the team sees nothing (API); members table; light and dark.
- [ ] Phone: not planned unless you want it.
