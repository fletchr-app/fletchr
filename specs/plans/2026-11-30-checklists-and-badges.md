# Checklists and badges

Status: stages 1 and 2 implemented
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

- [ ] Server: document file (PDF only, limit 10 MB, starts with `%PDF`), stored like media (local disk or S3), on the template; lists keep the file they were assigned with; served only to those who may read the list; deleted when nothing uses it.
- [ ] Upload and replace in the template editor.
- [ ] Opening on the phone: decide between a Capacitor file opener and the browser with a short-lived URL (check what works on Android without a new permission); keep the file once opened.
- [ ] Tests: access, size and type refused, old file kept while lists use it.

## 4. Badges

- [ ] Server: `Badge` (team, name, description, icon, color, created_by), `BadgeAward` (badge, archer, awarded_by, awarded_at; unique per badge and archer). Routes: `GET`/`POST /api/teams/<id>/badges/`, `PUT`/`DELETE .../<id>/`, `PUT`/`DELETE /api/badges/<id>/awards/<archer>/`. `badges` in the person answer and the roster, filtered by `sees_person`.
- [ ] `ChecklistTemplate.badge` (optional): the list screen offers it when the last item is ticked.
- [ ] Push type `badge` (switch, channel, text without names), as push-notifications.md.
- [ ] Export and deletion of awards, transfer.
- [ ] App: curated icon list (`src/lib/badge-icons.ts`, about 30 Ionicons names) and colours from the chart palette; badge editor in team settings; award and take back on the archer page; badges on the profile and next to names in the roster and coach overview.
- [ ] Tests: who sees a badge (team, friend, stranger by profile level, blocked), award by a coach of another team refused.

## Open, decided while building

- Exact icon set and colours.
- PDF viewer (stage 3).
- Whether the team grid needs paging for large courses.
