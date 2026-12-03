# Coach tools in the browser

Status: implemented (stage 1: entry, sign-in, shell, hosting; stage 2: checklist editor, assign to many, grid; evaluations: form editor, team table, archer history; badges: editor, award to many, who has which; team statistics; the PDF on a checklist template; members, invites and roles; schedule; Google sign-in; coach notes; homework)
Issues: #196, #203, #194 (badges), #206 (statistics), #209 (checklist PDF), #205 (members), #204 (schedule), #223 (Google sign-in), #207 (coach notes), #177 (homework); builds on #178 (checklists)
Plan: [2026-11-30-web-coach-tools.md](../plans/2026-11-30-web-coach-tools.md)
Date: 2026-11-30

Some coach work is desk work: typing a checklist template with 40 items, assigning a list to a whole course, reading who in a course is how far. On the phone this is slow; in a browser with a keyboard and a wide screen it is quick. This adds a small team management in the browser for coaches. It starts with checklists only and is built so that more areas (evaluation forms, badges, members) can be added later as further entries in the sidebar.

The phone app stays the product. The browser covers desk work only; anything done at the range (logging, ticking, video, push) stays in the app.

## Decisions (2026-11-30)

- **Served from `app.fletchr.de`**, the same host as the API: no CORS, no second certificate, and self-hosters need no second host name. The admin there is already limited to the operator's address.
- **A second Vite entry (`web.html`)**, built on its own (`vite.web.config.ts`, `npm run build-web`, base `/web/`) so the phone bundle and the web bundle share no chunk, with its own shell and router, not the phone app on a wide screen. Ionic's navigation stack (pages stacked, transitions, back button) fits a phone, not a desk tool with side-by-side areas. Logic in `src/lib`, texts, the API types and the form components are shared.
- **Coaches only.** Who coaches no team sees "Use the app" after sign-in. Archers do not read their lists in the browser for now.
- **First scope: checklists.** Templates (list, create, edit, delete), assigning a template to several archers at once, and the grid (archers × items) **read only**. Ticking stays in the app.
- **Online only.** The browser keeps no copy of lists, logs or queues: nothing to sync, nothing left behind on a shared computer.
- **Refresh token in an HttpOnly cookie, access token in memory only** (below). The phone keeps its tokens in the Keystore as today.

## Hosting

**The web build is part of the server image and Django serves it** (decided 2026-11-30). Nobody else is involved: the external nginx keeps passing everything for `app.fletchr.de` to the container, as today.

- `npm run build-only` builds the phone app into `dist/` as before; `npm run build-web` builds `web.html` into `dist-web/web/` (a separate Vite config with base `/web/`, so nothing of the phone app ends up in it).
- `server/Dockerfile` gets a first stage on a Node image that runs `npm ci` and `npm run build-only`; the final image copies only the web files out of it (a few MB, no Node). The repository root comes in as a second build context (`app`, next to `shared`) in `deploy.yml` and both compose files. BuildKit transfers only what the `COPY` lines name (a few hundred kB); a root `.dockerignore` keeps the rest out anyway. No `.env` is copied, so no `VITE_` value reaches the web bundle.
- CI builds and pushes this image for each release tag (`deploy.yml`, unchanged otherwise); `update.sh` pulls it as today. Where the image cannot be pulled, `update.sh` builds it on the server, which needs Docker only.
- The web routes live under `/web/` **[proposed: no clash with Django paths]**. Django serves the files through WhiteNoise (as `/static/` today) and answers every other path under `/web/` with `web.html` (single-page app), with the CSP header below. `/` redirects to `/web/` (the placeholder "Fletchr server" in nginx goes away).
- Web app and API always have the same version: they ship in one image.
- The dev stack: the Caddyfile sends `/web/*` to Django too; the phone app in the browser (`/`) stays as it is.
- Self-hosting: nothing to configure, the next image brings the web tools.

## Sign-in and tokens

Why: in the browser localStorage is readable by any script on the page, so one XSS flaw would hand out a refresh token valid for 30 days. An HttpOnly cookie cannot be read by scripts.

- **Sign-in**: `POST /api/token/` with the header `X-Fletchr-Client: web`. The server answers the access token in the JSON as today, sets the refresh token as a cookie (`HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/api/token/`, max age = refresh lifetime) and leaves it out of the JSON.
- **Refresh**: `POST /api/token/refresh/` with the header and an empty body reads the refresh token from the cookie, rotates it (rotation and blacklist are already on) and sets the new cookie.
- **Reload of the tab**: the access token is gone; the shell calls refresh on start. No cookie or a refused one: the sign-in page.
- **Sign-out**: `POST /api/token/blacklist/` with the header blacklists the cookie's token and clears the cookie.
- **CSRF**: `SameSite=Strict` keeps the cookie off requests started by other sites. In addition the cookie is read only when `X-Fletchr-Client: web` is set; another site cannot send a custom header to this host without passing CORS, which allows only the phone app's origin.
- **Server**: three small subclasses of the simplejwt views (`TokenObtainPairView`, `SafeTokenRefreshView`, `TokenBlacklistView`); without the header they behave exactly as today. Tests for both modes. No change to the rights: the browser calls the same API with the same access token.
- **Remaining risk**: while the tab is open, a script injected through XSS can still make requests as the coach. Hence the CSP below.
- **Google sign-in** (#223, plan [2026-12-02-web-google-signin.md](../plans/2026-12-02-web-google-signin.md)): where the server offers it, the sign-in page shows Google's button (Google Identity Services, `src/web/google.ts`; the native plugin of the phone cannot be used here). The ID token goes to `POST /api/auth/google/` with the header, and the refresh token goes into the cookie as for email. The web client ID comes from `GET /api/health/` (`google_client_id`, the first of `DJANGO_GOOGLE_CLIENT_IDS`), because the bundle is built without `VITE_` values. Sign-in only: a Google account without a Fletchr account is sent to the app to register. Google's script is loaded only on the sign-in page and only then, so Google sees the visitor's address only there.

## Content Security Policy

Django sends for every answer under `/web/`: `default-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data: blob:; media-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`.

- **With Google sign-in on** (`DJANGO_GOOGLE_CLIENT_IDS` set) the policy adds Google's sources from its guide: `script-src https://accounts.google.com/gsi/client`, `connect-src` and `frame-src https://accounts.google.com/gsi/`, `style-src https://accounts.google.com/gsi/style`. Google's script then runs on a page that holds the access token: accepted for the sign-in. In addition `Cross-Origin-Opener-Policy: same-origin-allow-popups` (Django sends `same-origin`, and the button's popup could not report back) and `Referrer-Policy: strict-origin-when-cross-origin` instead of `same-origin` (Google's recommendation for loading its script; other sites see the origin, never a path). Without Google sign-in all three stay as they were.
- `style-src 'unsafe-inline'` because Ionic's components set inline styles (kept; not tried without).
- No `unsafe-eval`: checked on the dev stack, sign-in, the shell, an Ionic alert and the texts (vue-i18n 11) run without a CSP report in the console.
- **Media from S3** (#204, the training page shows photos and videos): with `DJANGO_S3_BUCKET` set the media routes answer a redirect into the bucket, and the policy checks the target of a redirect too. `img-src` and `media-src` then also allow the origin of `DJANGO_S3_ENDPOINT` and its subdomains (the bucket may be addressed as `bucket.endpoint`). Tested with pytest; not tried against IONOS from a browser yet, because the dev stack stores locally.

## Structure in the code

- `web.html` and `src/web/main.ts`: Vue app, plain `vue-router` (`createWebHistory('/web/')`), i18n, theme. No Capacitor plugin is imported, directly or through a shared composable.
- `src/web/`: shell (sidebar with team choice and areas, content), pages, and `useWebAuth` (the typed `openapi-fetch` client with the cookie refresh, access token in memory). The phone's `useAuth` and `token-storage.ts` stay as they are.
- **Shared components** take their data as props and report changes as events; the page of each shell does the API calls. The template editor is `ChecklistTemplateEditor.vue` (one column on the phone, `columns` in the browser; the fields of an item in `ChecklistItemFields.vue`), the grid `ChecklistGrid.vue` (ticks only on the phone, `detailed` in the browser: section row, answers as text, head and names stay in view; the name cell is a slot so the phone can link it). Neither imports anything that pulls in Capacitor (not even `ErrorText`, which reads `useAuth`: errors go into a slot). The logic is in `src/lib/checklist.ts` (`draftOf`, `draftSignature`, `draftBody`, `canHaveLists`, `openListArchers`, `listCounts`, `eachInTurn`, `sectionSpans`), tested with Vitest; the components themselves have no Vitest tests (no `@vue/test-utils` in the project), they were checked in the browser and on the phone.
- Pages under `src/web/pages/`: `ChecklistsPage`, `ChecklistEditorPage` (new and edit; asks before leaving with unsaved changes, also on reload or closing the tab), `ChecklistAssignPage`, `ChecklistGridPage`. `src/web/load.ts` turns an API call into data or a message.
- `npm run dev:web` answers `web.html` for deep links under `/web/` (a small plugin in `vite.web.config.ts`), as Django does.
- Ionic components (`IonInput`, `IonSelect`, buttons) are used inside the web shell. The shell is wrapped in `IonApp` (without the Ionic router) so overlays work; `alertController` checked. Ionic fixes the body and gives `ion-app` `contain: size`, so the page scrolls inside `ion-app` (`web.css`).
- A wide layout is the only one the web shell must support (from about 1024 px); below that it says the screen is too narrow and points to the app **[proposed]**.

## Screens (first scope)

- **Sign-in**: email and password. Password reset: a hint to use the app (a reset page in the browser later, if asked for).
- **Shell**: sidebar with the team choice (teams you coach) and the areas; for now "Checklists" only. Name and sign-out at the bottom.
- **Checklists of a team**: the templates as a table (name, items, lists assigned, last change), "New".
- **Template editor**: two columns, sections on the left, the items of the chosen section on the right, all fields visible. Keyboard: Enter in an item's title adds the next item, Tab moves through the fields, reorder with buttons (drag later). Save and discard as in the app.
- **Assign**: from a template, a list of the team's archers with check boxes; archers who already have an open list of this template are marked. "Assign" makes one list per chosen archer: one `PUT /api/checklists/<uid>/` each, with a new `uid` (the existing write, safe to repeat), sequentially, with progress and a summary of failures. No new endpoint **[proposed: a course is 5 to 20 archers]**.
- **Grid**: per template, rows are the archers with a list of it, columns the items grouped by section, cells ticked, open or the answer; progress per row; sticky first column and header. Read only. Data: `GET /api/checklists/?template=` (as `ChecklistGridView`).

## Evaluations (#203, decided 2026-12-01)

Plan: [2026-12-01-web-evaluations.md](../plans/2026-12-01-web-evaluations.md). Evaluations themselves: [evaluations.md](evaluations.md).

- **Form editor** (`EvaluationFormEditor.vue`, browser only): groups on the left (a criterion's group is the title of the group it is in), the criteria of the chosen group on the right (label, description, low, high); Enter in a label adds the next criterion. Saving sends the criteria flattened in group order, keys kept, so the server makes a new version only for a real change (the built-in form read in another language is no change). Deleting a form with evaluations is refused by the server (409); its message is shown. The phone keeps its own flat editor (`EvaluationFormsView`): turning it into the grouped editor would change the phone screen.
- **Team table** per form: rows the team's archers (and coaches who shoot; anyone else rated with the form, e.g. a former member, is added), columns the criteria of the newest version grouped, the cells the rating of each archer's latest **coach** evaluation (by date, then last change) on a tint that grows with the rating, plus date and average. Self-assessments are left out for now. A criterion only an older version had is not a column.
- **Archer history**: one archer and one form, rows the criteria (those only older versions had stay as rows), columns the coach evaluations oldest first with author and whether shared, then average, comment and goals.
- **Data**: `GET /api/evaluations/?team=&template=&kind=coach` (the `template` filter is new; it covers every version of a form). The pages also filter by `template_id` themselves, so an older server that ignores the filter cannot mix forms.
- Read only; rating stays in the app. Ready-made forms are #202.

## Badges (#194, decided 2026-12-01)

Badges themselves: [checklists-and-badges.md](checklists-and-badges.md).

- **List** per team: mark, name and description, how many have it; "New badge", "Award" per badge, a link to the table.
- **Editor**: the same fields as the app (`BadgeFields.vue`, shared: preview, name, description, icon, colour); asks before leaving with unsaved changes; delete says how many lose it. There is no route for one badge, the page picks it from the team's list.
- **Award to many**: the team's archers (and coaches who shoot) with check boxes; who has the badge already has no box but the date and "Take back". One `PUT /api/badges/<id>/awards/<user>/` per archer, one after the other with progress, failures can be tried again (as assigning a checklist). Each new award sends the archer the push, as in the app.
- **Who has which**: rows the archers, columns the badges, the mark where an archer has it. A click on a mark takes it back after a question; a click on a column head leads to awarding. Former members are not rows (the members answer has only members); taking back from them is refused by the server anyway (`note_teams`).
- **Checklist editor**: the badge choice also in the two-column layout (it was only in the phone's one column).
- No server change: the routes of the app are enough (`/api/teams/<id>/badges/`, members with `badges`).

## Team statistics (#206, decided 2026-12-01)

Plan: [2026-12-01-web-team-stats.md](../plans/2026-12-01-web-team-stats.md). Statistics themselves: [statistics.md](statistics.md).

- **Area "Statistics"** in the sidebar. Period: 4, 12, 26 or 52 weeks (as the app), weeks start on Monday in the browser's time zone.
- **Team table**: rows the team's archers (and coaches who shoot), columns the last session (date and type), arrows in the period, then one column per week with the arrows of that week. A week without arrows is visibly empty, so who has not trained stands out. A click on a name opens the archer's page.
- **Averages side by side only with the team's ranking switch** (`show_ranking`, off by default), as the ranking in the app: a choice of face and distance (default the one the team shot most in the period), then per archer the average per arrow week by week, as a table and as one line per archer. Without the switch the page says it is off and shows only arrows.
- **Archer page**: the same statistics as in the app for one archer (volume per week, per face and distance the score trend, distribution, 10/X and miss rate, group trend), from `GET /api/stats/?owner=`. A coach may see these in the app already, so no switch.
- **Server**: `GET /api/teams/<id>/stats/?weeks=&tz=&face=&distance_m=`, coaches of the team only, sessions as `visible_to(coach)` (the same as in the app). The rows are computed in a pure function next to `compute_ranking`, the averages left out of the answer when the switch is off. No new right.
- **Units**: `ScoreChart` and `GroupTrend` read `useUnits`, which pulls in Capacitor through `useAuth`. The unit system is a prop there now (the phone passes `useUnits`); the browser takes the units of the coach's own profile (`/api/me/`, already read by the shell), metric before it is read.
- **Chart**: with 5 to 20 archers a colour each cannot be told apart, so all lines are grey and the archer picked (a click on a line or on the name in the averages table) is drawn in the series colour with the name at the end.
- Read only, nothing written. Logic in `src/lib/team-stats.ts` (tints, the chart's range and lines), pages `TeamStatsPage` and `ArcherStatsPage`, chart `TeamTrendChart.vue` (browser only).

## Checklist PDF (#209, decided 2026-12-01)

The club's own PDF on a checklist template (stage 3 of #178, [checklists-and-badges.md](checklists-and-badges.md#pdf)), not a PDF made from a list. Plan: [2026-12-01-checklist-pdf.md](../plans/2026-12-01-checklist-pdf.md).

- **Template editor**: a "PDF" row in the left column (the shared `ChecklistPdfRow`, also in the app's editor): upload, replace, remove, at once and apart from saving, only on a saved template. The name is a link to the file in a new tab (a plain link, which no popup blocker stops); the link opens for an hour and the page fetches it again every 45 minutes.
- No print view and no PDF from a list in the browser.

## Members (#205, decided 2026-12-02)

Plan: [2026-12-02-web-members.md](../plans/2026-12-02-web-members.md). Members, roles and profiles without an account themselves: [accounts.md](accounts.md).

- **Area "Members"**: the team as a table (name, role, address or "no account", details, joined), ordered as in the app. The rights are the app's and the server checks each: admins change roles, remove members and manage invites; every coach adds, edits and deletes archers without an account.
- **Roles and removing** (admins): the role is a select in the row; a change and a removal ask first and name the person and what changes (the app's texts). No second password prompt: an injected script could wait for it too, and Google accounts have none; the CSP above is the protection.
- **Archers without an account**: a name and Enter, then the next; or a pasted list, one name per line, with a preview that leaves out names the team has already and doubles, added one after the other with progress (as assigning a checklist). A profile is edited in a row below its own (name, date of birth, hand, eye), gets a handover code, or is deleted with its sessions.
- **A profile is deleted, not removed**: removed from its team nobody could see it or its sessions any more and nothing would delete them, so the server refuses that (409) and neither the browser nor the app offers it.
- **Invites** (admins): a code for a role, the text to copy (with the fletchr.de link only on the official server), cancel.
- **Server**: the member answer carries date of birth, hand and eye of a profile without an account (only coaches see such profiles), so the table needs one request.

## Schedule (#204, decided 2026-12-02)

Plan: [2026-12-02-web-schedule.md](../plans/2026-12-02-web-schedule.md). The schedule itself: [schedule-and-events.md](schedule-and-events.md).

- **Area "Schedule"** in the sidebar, the month first. Whole weeks, every training written in its day with time and name (competition and camp coloured, cancelled ones struck through, a camp on each of its days), in the browser's time zone (said under the grid; a training planned in another zone says so when opened). The month is in the address (`?month=`), so a reload or the way back from a training keeps it. Asks only for the days of the grid (at most six weeks, the server allows 120 days).
- **One training** opens in a panel on the right: open its page, move it (start, end, location), cancel it after a question or take that back. A one-off is changed in full (kind, name, times, location) and can be deleted after a question; a training of a weekly slot cannot be deleted (the server says so), only cancelled. A refusal (409, e.g. cancelling a training with notes) shows the server's words in the panel.
- **A click on a free spot of a day** (or "New event") adds a one-off there: kind, name, start and end (several days for a camp), location; in the browser's time zone.
- **Weekly trainings**: a table (weekday, time, name, location, runs from/until, pause; ended ones dimmed) with a form under it for a new or a changed one. Changing the times of a slot whose later trainings are in use is refused (409); the form then offers "Change from this day" as the app does: a new slot from that day, the old one ending the day before.
- **Training page**, read only: who took part (sessions, notes, photos of each, the name links to the archer's statistics), the notes this coach may read (archer, author, when, who can read it) and the photos and videos as a grid; one opens large over the page (a video in the browser's player). Writing a note and putting things into a session stay in the app.
- No new route on the server; the writes are the app's (`scheduleApi` in `src/web/schedule-api.ts`, as `useSchedule` without the phone's caches). Only the page policy changed (above).
- **Not now**: copying a season or a week pattern, drag and drop in the month, a week view.

## Coach notes (#207, decided 2026-12-03)

- **Area "Coach notes"**: the team's archers on the left, the notes about the chosen one on the right, newest first by the time they are about, filtered by session or days. Read and write: preparing a talk and writing down what came out of it is desk work.
- **All notes the coach may read** about the archer, also from other teams they share (named then). A new note goes into the team of the page; text, readers (coaches only by default) and the day it is about.
- **Changing and deleting** with the app's rules (the author changes, the author or a team admin deletes). One note is changed at a time; leaving with unsaved text asks first.
- **Photos and videos** show small with the drawing (a drawing on a clip does not: the thumbnail is another frame) and open in a new tab. Drawing and notes on photos or frames are made in the app.
- No new route on the server. A new note is a `PUT` with an id made in the browser, so a second try does not write it twice. Page `NotesPage`, notes `ArcherNotes`, filter `src/lib/note-history.ts`.

## Homework (#177, decided 2026-12-03)

Homework itself: [homework.md](homework.md).

- **Area "Homework"**: what was given in the team, newest first, with how many archers are up to date.
- **Giving**: the app's fields on the left, the archers with check boxes on the right (everyone to begin with, except coaches who also shoot), in one request. Its ids are made when the page opens, so a second try does not give it twice.
- **One homework**: a table with a row per archer: where it stands, the comments, and for repeating homework the ticks of each week that has begun. Changed for everyone; withdrawn from one archer or all, after a question.
- **Only in the app**: ticking (also for archers without an account) and changing it for one archer. The table shows a title or last day that differs.
- No server change. The list leaves out what was done or ended more than 90 days ago, as on the phone; the page says so.

## Testing

- Server: pytest for the cookie mode of the three token views (sign-in sets the cookie and leaves the token out of the body, refresh rotates from the cookie, no header no cookie, blacklist clears it).
- App: Vitest for `useWebAuth` (refresh on start, a refused refresh signs out) and for the shared components.
- Manual: the dev stack on :8080 in the browser; check the CSP in the console (no violations).

## Not now

- Ticking in the grid, rating in the browser, archers in the browser, Google sign-in in the browser, a narrow layout, drag and drop in the editor, a PWA.
- Achievements (#213, decided 2026-12-01): no browser view. They motivate archers, nobody awards or takes one back, and a coach already sees them in the app on the profile and on the sessions.

## Open

- `stack.md` says no public web app is planned; this doc is the narrow exception and is linked from there.
