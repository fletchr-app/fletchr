# Checklists and badges

Status: implemented (stage 3 through [2026-12-01-checklist-pdf.md](2026-12-01-checklist-pdf.md))
Design: [checklists-and-badges.md](../design/checklists-and-badges.md)
Issues: #178, #194

Four stages, each its own PR on `develop`, each usable on its own. Every stage ends with pytest, Vitest, type-check and a try on the phone.

## 1. Templates and lists, online

Server (new app `checklists`):

- [x] `ChecklistTemplate` (team, name, description, `sections` JSON, created_by, updated_at), `Checklist` (uid, team, archer, template null on delete, name, `sections` copy, assigned_by, created_at, finished_at), `ChecklistEntry` (checklist, item key, done, value, ticked_by, ticked_at; unique per checklist and key), `ChecklistNote` (checklist, section key, remarks, work_on, updated_by, updated_at). Migration.
- [x] Validation of `sections`: keys unique and stable, kinds `tick` / `choice` / `value`, options for `choice`, `field` only `dominant_eye` or `dominant_hand`; a template edit may not reuse a removed key.
- [x] Access: coaches of the team write templates and lists; the archer reads their own lists; nobody else (a test per route in `test_visibility.py`'s route list).
- [x] Routes: templates `GET`/`POST /api/teams/<id>/checklist-templates/`, `GET`/`PUT`/`DELETE .../<id>/`; lists `GET /api/checklists/?archer=<id>`, `PUT /api/checklists/<uid>/` (assign: copies the template), `GET`, `PATCH` (finished), `DELETE`; `PUT /api/checklists/<uid>/entries/<key>/`, `PUT /api/checklists/<uid>/notes/<section>/`. Items with `field` write the profile.
- [x] Profiles without an account as archers.
- [x] Export (the archer's lists with entries and texts), account deletion, transfer (classification test), privacy policy (de, en).
- [x] Tests: copy on assignment unchanged by a later template edit, several lists per archer, tick stores who and when, profile field written, access matrix, a coach who left the team.

App:

- [x] `npm run types:api`; `src/lib/checklist.ts`: progress (done / total, choice and value count when answered), sections view model; Vitest.
- [x] Team settings: "Checklists" list and template editor (sections, items, kind, options, reorder), modelled on `EvaluationFormsView` / `EvaluationEditView`.
- [x] Archer page (coach): row "Checklists" with progress, "Assign" from a template, list screen with ticks (name and date), choice and value fields, section texts, "Finish".
- [x] You (archer): row "Checklists", list read only.
- [x] Team grid per template (archers × items), online.
- [x] Locales (en, de).

Docs: design status, CHANGELOG, privacy pages.

## 2. Ticking offline

- [x] `src/lib/checklist-store.ts` (reducer: lists, waiting writes), `checklist-sync.ts` (`send`, `drain`, pull with `updated_after` and the overlap of `sync-overlap.ts`), `useChecklists`; a file per account (`checklists:` key).
- [x] Server: `GET /api/checklists/?updated_after=` (all lists you may read, no `coach=me`), `GET /api/checklist-templates/` (templates of all teams you coach), tombstones `GET /api/gone/?kind=checklist`; writes answer 410 for a deleted list.
- [x] The copy: all lists you may read (finished ones too), templates of their teams (to assign offline).
- [x] `ticked_at` from the phone, shown only.
- [x] Banner: waiting and failed writes, retry or give up (as evaluations).
- [x] Removed on sign-out (waiting writes stay) and with the account.
- [x] Tests: repeat a write, two coaches on different items, list deleted while ticks wait, pull never overwrites a waiting entry.
- [x] Phone: Wi-Fi off (flight mode keeps Wi-Fi), tick, text, assign, cold start, back online, everything arrives.
- [x] offline-sync.md section.

## 3. PDF on the template

Built in its own plan with the browser part (#209): [2026-12-01-checklist-pdf.md](2026-12-01-checklist-pdf.md).

- [x] Server: document file (PDF only, limit 10 MB, starts with `%PDF`), stored like media (local disk or S3), on the template; lists keep the file they were assigned with; served only to those who may read the list; deleted when nothing uses it.
- [x] Upload and replace in the template editor.
- [x] Opening on the phone: `@capawesome-team/capacitor-file-opener` through the app's FileProvider, no new permission; the file is kept once opened.
- [x] Tests: access, size and type refused, old file kept while lists use it.

## 4. Badges

- [x] Server (app `badges`): `Badge` (team, name, description, icon, color, created_by), `BadgeAward` (badge, archer, awarded_by, awarded_at; unique per badge and archer). Routes: `GET`/`POST /api/teams/<id>/badges/` (every member reads), `PUT`/`DELETE /api/badges/<id>/`, `PUT`/`DELETE /api/badges/<id>/awards/<archer>/`, `GET /api/people/<id>/awardable-badges/`. `badges` in the person answer, members, roster and coach overview (only people the viewer sees by name are in them).
- [x] `ChecklistTemplate.badge` (optional, same team; a PUT without it keeps it): the list screen offers it when every item is answered.
- [x] Push type `badge` (switch `push_badges`, channel `badges`, text without names), as push-notifications.md.
- [x] Export and deletion of awards, transfer.
- [x] App: icons and colours in `shared/badges.json` (`src/lib/badges.ts`), colours in `main.css`; badge editor (`/team/<id>/badges`, section on the team page); award and take back on the archer page; badges on the profile and next to names in the roster, members and coach overview.
- [x] Tests: who sees a badge (team, stranger by profile level), award by a coach of another team refused, repeated award, push once, export, transfer.
- [x] Phone (Dev app, 2026-12-01): badge made on the team page, awarded on an archer's page, details and take-back offered, mark next to the name in the coach overview.
- [x] Phone: badge chosen in the template editor, list assigned and completed, the offer appears and awards. Found and fixed on the way: the team page did not reload its sections after an editor; the offer read the template from the phone's copy (older than the badge), now from the server; the award button ran off the screen.
- [ ] Phone: the push, the light theme (not checked).
- [x] Badges in the browser coach tools (web-coach-tools.md, Badges): editor, award to many, who has which, take back, badge choice in the browser's checklist editor. Checked in the browser on the dev stack, 2026-12-01; the phone's badge editor (now on the shared `BadgeFields`) checked on the Dev app: new, icon and colour, save, edit, delete.

## Open, decided while building

- Exact icon set and colours.
- PDF viewer (stage 3): the phone's own viewer, see above.
- Whether the team grid needs paging for large courses.
