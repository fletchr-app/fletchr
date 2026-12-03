# Checklists and badges

Status: implemented (templates and lists, ticking offline, badges, the PDF on a template)
Issues: #178 (checklists), #194 (badges); homework (#177) stays a separate feature, see [homework.md](homework.md)
Date: 2026-11-30

A club keeps a booklet for new archers: per lesson a few things the coach explains or watches, ticked off over several weeks, until the archer may shoot on their own ("Platzreife"). This brings the booklet into Fletchr: the club builds the list as a template, a coach assigns it to an archer and ticks items during training, the archer reads their progress and the club's PDF, and a badge shows who is done.

## Decisions (2026-11-30)

- **Two features, not one model with homework.** A checklist item is "can do this", ticked by a coach, over weeks without a due date. Homework is "do this by then", ticked by the archer. They may share attachments and templates later; a checklist item may point to homework once #177 exists.
- **The club builds its templates itself** (coaches of the team). Since #202 (2026-12-01) "New checklist" can start from a checklist that ships with Fletchr instead of an empty one: a beginners' course in six lessons (lesson 6 only the range's safety rules and range rules; coaches add their own), following the structure of a club's beginners' booklet in our own words (no health data, no privacy page; dominant eye and bow hand are the profile fields). The coach changes it and saves it as the team's own; nothing links back. Kept in the repository (`server/checklists/starters.py`, texts through gettext, so English and German), served by `GET /api/checklist-starters/`, the same list in the app and the browser.
- **Copy on assignment:** a list takes a copy of the template as it is. Later edits of the template change only lists assigned after them.
- **Several lists per archer** (a beginners' course now, a licence later), each from its own template.
- **No date entry.** Each tick stores who ticked and when; the list shows it ("Anna, 12 Nov"). The lessons of the booklet become sections without a date field.
- **Per section, two texts per archer:** "Remarks" and "Work on", plain text.
- **Item kinds:** tick, choice (one of a few options, e.g. bow hand RH/LH, training arrow length 28/30/32/33"), value (short text or number, e.g. draw length, glove size). Dominant eye and bow hand are the profile's fields (`dominant_eye`, `dominant_hand`), not stored twice.
- **A PDF on the template** (the club's booklet or a handout), read by the archer in the app.
- **Coaches tick offline**: at the range there is often no reception. Ticks queue like evaluations.
- **The archer sees their lists on their profile (You)**, read only, with progress (7/30) and the PDF.
- **Medical notes** from the booklet are left out (health data, GDPR Art. 9).
- **Badges** come from a coach; automatic awards from Fletchr are achievements, see [achievements.md](achievements.md) (2026-12-01).
- **Badges** are made by the coaches of a team, with a name, an optional description, an icon from a curated set of Ionicons and a colour. Uploading an own image comes later.
- **Who sees a badge: as the name.** Whoever may open the archer's profile sees their badges.

## Model (server, new app `checklists`)

- `ChecklistTemplate`: team, name, description, `sections` (JSON: sections with a key, title and text; items with a key, title, description, kind, options), optional `pdf` (below), optional `badge` (suggested when a list is complete), created_by, updated_at. Keys are made by the app and never reused, so a list can be compared with the template it came from **[inferred: worth it for a later "update from template"]**.
- `Checklist` (one assigned list): `uid` (made by the app), team, archer (a user, also a profile without an account), `template` (null when it was deleted), `name` and `sections` copied from the template, `pdf` (the template's file, kept while lists use it), assigned_by, created_at, `finished_at` (set by a coach, also before every item is ticked).
- `ChecklistEntry`: checklist, item key, `done` (tick), `value` (choice or value), `ticked_by`, `ticked_at`. One row per item that has an answer. For the section texts: `ChecklistNote` (checklist, section key, `remarks`, `work_on`, updated_by, updated_at).
- `Badge` (app `badges`): team, name, description, `icon` and `color` from `shared/badges.json` (30 Ionicons names, 8 colours with a light and a dark variant in `main.css`), created_by.
- `BadgeAward`: badge, archer, awarded_by, awarded_at. Taking a badge back deletes the row.

The choice items for eye and bow hand carry `field: "dominant_eye" | "dominant_hand"` instead of options and read and write the profile.

## Who may do what

| | Coach of the archer's team | The archer | Others |
|---|---|---|---|
| Templates and badges of the team | create, edit, delete | no | no |
| Assign a list, tick, write texts, finish | yes (any coach of that team) | no | no |
| Read a list and its PDF | yes | yes | no |
| Award and take back a badge | yes | no | no |
| See awarded badges | yes | yes | as the name (`sees_person`, person-profile.md) |

Lists follow the coach read (`visible_to` in the sense of ADR 0009) but are not tied to session visibility: a list is about the archer, not about a session. A coach who leaves the team loses access; their ticks keep their name.

## Offline (coach ticks at the range)

Following the pattern of evaluations (offline-sync.md):

- The phone keeps a copy of the lists you may read (yours, and those of the archers you coach; finished ones too), pulled with `updated_after` and a tombstone list, and the templates of the teams you coach to assign a list offline. Details: offline-sync.md, "Checklists on the phone".
- A tick, a value or a section text goes up as its own write, safe to repeat: `PUT /api/checklists/<uid>/entries/<item key>/` and `PUT /api/checklists/<uid>/notes/<section key>/`. A new list is `PUT /api/checklists/<uid>/` with the template's copy. Per entry the last upload wins (two coaches ticking different items do not clash).
- `ticked_at` is the time on the phone when the coach ticked, sent with the write. It is only shown, never used for ordering (the order comes from uploads, as everywhere).
- A list deleted on the server while ticks wait: the writes answer 410, they show as failed in the banner (as evaluations).
- Online only: creating and editing templates and badges, awarding badges, the team grid, deleting a list.

## Screens

- **Coach, team:** Settings of the team (where the evaluation forms are, `EvaluationFormsView`) gets "Checklists" and "Badges": list, editor. The template editor works like the evaluation form editor: sections, items, kind per item, reorder, PDF.
- **Coach, archer page:** a row "Checklists" with each list and its progress; "Assign" picks a template. A list opens as sections with their items; a tap ticks (with name and date shown), choice and value open a small field; per section "Remarks" and "Work on". When the last item is ticked and the template has a badge, the screen offers to award it. "Badges" on the archer page: award, take back.
- **Coach, team grid:** per template, archers × items (ticked / open), for a course group. Online.
- **Archer, You:** "Checklists" with progress per list; a list opens read only, with who ticked when, the texts and the PDF. Badges next to the name on the profile.
- **Team roster and coach overview:** the badges of an archer as small icons next to the name.

## PDF

Built 2026-12-01 (#209, plan [2026-12-01-checklist-pdf.md](../plans/2026-12-01-checklist-pdf.md)).

- `ChecklistDocument` (team, file, name as uploaded, size): PDF only, at most 10 MB, the content checked (starts with `%PDF-`), stored like photos and videos (local disk or S3, [media-and-video-player.md](media-and-video-player.md)) under `checklists/<team>/<id>.pdf`. Read by the coaches of the team and by whoever may read a list with it (`GET /api/checklist-documents/<id>/file/`, sign-in header or a signed link for an hour, as photos).
- The template holds the file (`POST`/`DELETE /api/checklist-templates/<id>/pdf/`, coaches of the team, at once and apart from saving the template); a list takes the template's file when assigned. Replacing or removing the template's PDF changes it for new lists only; a file goes, row and file, when no template and no list points to it any more (also after a cascade, such as an account deletion).
- Upload and replace in the template editor, in the app and in the browser (a file field; the WebView answers it with the system file picker).
- The archer and the coach open it from the list in the phone's PDF viewer (`@capawesome-team/capacitor-file-opener`, through the app's FileProvider, no new permission). It is fetched once with the sign-in header and kept in the app's folder (`checklist-pdf/<id>/<name>.pdf`, the viewer shows the name), so it opens offline afterwards; files no list or template on the phone uses go after a sync and at sign-out.
- Export of the archer's data: their lists with entries and texts, and their badges; the PDF is the club's, not in the export. Deleting the archer deletes their lists and awards.

## Push

- A badge awarded: push to the archer (new type `badge`, switch under Settings, Notifications). A tap opens the profile and a fullscreen window with the badge, which pops in with a short burst (`BadgeSheet`, #234); without a connection only the profile.
- A tick: no push (a coach ticks many at once).

## Not now

- Homework (#177), links and attachments on items, photo or clip as evidence, a second coach confirming, self-assessment by the archer, an expiring badge, own badge images, badges that count across teams, "update this list from the template", medical notes.

## Open

- Should the team grid also be readable by the archers of a course (who else is done)? Proposed no.
- Can an archer without an account read anything? They have no app login; the coach shows them the list on their phone **[inferred]**.
- Size of the curated icon set and the exact names: picked when building.
