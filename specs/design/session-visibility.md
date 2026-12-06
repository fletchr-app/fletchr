# Who sees a training session

Status: implemented (server and app; not yet checked on a phone)
Date: 2026-10-30
Updated: 2026-10-31
Decision: [ADR 0009](../adrs/0009-ordered-audience-scale.md). Plan: [2026-10-30-session-visibility.md](../plans/2026-10-30-session-visibility.md).

Today a coach sees every session of every archer they coach (`archers_visible_to` in `server/core/access.py`); the archer cannot keep one to themselves. This adds a per-session choice, and the scale later used by profile visibility (#80) and a feed (#77).

## The audience scale

- One ordered scale of strings: `me` < `coaches` < `team` < `friends` < `everyone`. A wider level includes every narrower one. The order is defined once, in `server/core/access.py` (`AUDIENCES`), and nowhere else; code compares levels through it (`at_least(level)`), never by spelling out lists.
- All levels are accepted (`team` since the feed, [feed.md](feed.md), `friends` since [friends.md](friends.md), `everyone` since [person-profile.md](person-profile.md): on the profile page, not in the feed of strangers). The server clamps, the app does not decide.
- `friends` (#77, [friends.md](friends.md)) slots in between `team` and `everyone`, named `followers` here before friendships became mutual. Being a level on the scale, it means "team and friends": sharing with friends but not the team is not possible (decided 2026-11-28, accepted to keep one scale).
- Meaning of the wider levels (decided 2026-11-28): `team` is every member of every team the owner is in (no choice per team); coaches are always team members, since `archers_visible_to` only covers teams one coaches **[fact]**. `everyone` is every user of this server, not public on the web.
- UI labels: Nur ich / Ich und meine Trainer / Mein Team / Team und Freunde / Alle. With more than two levels the session toggle becomes a choice of levels (on the session details screen, `SessionVisibility`).
- Each subject has its own field and its own default, all on this scale: training (this doc), profile name and picture (#80, later), feed (#77, later). Setting one never changes another.

## What carries a visibility

- **Session**: `TrainingSession.visibility`. Changeable by the owner at any time, in both directions. Ends, shots and volume entries follow their session.
- **Archer's default**: `Profile.training_visibility`, used when a session is created without a visibility. Default for new accounts: `friends` (#232, decided 2026-12-03; until then `coaches`). Archers under 18 stay at `coaches` (decided 2026-12-06): when a date of birth under 18 is saved (Settings, a coach, a claim, the admin), `Profile.save` lowers a default above `coaches` that the archer did not choose (`training_visibility_chosen`, set by `PATCH /api/me/`). A minor may still pick up to `friends` themselves. Known gap: an archer whose age is unknown counts as adult, as for video, so a minor who never enters a date of birth starts at `friends`. A profile without an account starts at `coaches`. Existing archers keep their value; the app asks adults whose training and equipment are both still `coaches` once per phone whether to switch both to `friends` (`FriendsDefaultPrompt`, to be removed a few releases after 0.39). Set in Settings.
- **Existing sessions**: migrate to `coaches`, which is what coaches see today.
- **Photos and videos**: a clip in a session follows the session. A clip in no session follows the archer's default, unless it has its own value (`Media.visibility`, null by default; needed so "keep private" at the upload of local data covers clips without a session, see [local-mode.md](local-mode.md)). Decided.
- **Notes**: keep their own `private | coach_only | shared` field; that is a different question (who reads a note), not unified with this scale. A note on a session, end or clip is shown to a coach only when the coach can also see that session or clip. Its own visibility still applies on top.
- **A session a coach opens** for an archer (#82) starts at `coaches`, since the coach must see what they opened; the archer can narrow it afterwards (decided).
- **Profiles without an account**: their sessions stay `coaches` and cannot be changed by the coach; the archer can change them after claiming the profile.
- **Merge** (ADR 0004): the archer's session wins, and with it the archer's visibility. A coach's clips and notes moved into a private session are then hidden from that coach too.

## One filter for every coach-facing read

- `TrainingSession.objects.visible_to(viewer)`: the viewer's own sessions, plus sessions of the archers the viewer coaches (`archers_visible_to`) whose visibility is at least `coaches`. `Media.objects.visible_to(viewer)` and `visible_notes` build on it. `can_view(viewer, obj)` is the single-object form.
- Every route that shows training data of someone else goes through it. Rows not visible answer 404, as for archers one does not coach today.

| Route | What changes |
|---|---|
| `GET /api/sessions/`, `?updated_after=` (coach live view) | list filtered; a session made private drops out at the next poll |
| `GET/PUT /api/sessions/<id>/`, ends, volume | 404 for a coach when private (writes are owner-only already, except managed profiles) |
| `GET /api/sessions/gone/` | a coach gets their own, and those of an archer's sessions that were merged into a session they can see; a deleted session of someone else, or one merged into a private one, says nothing. The phone only asks for `owner=` itself |
| `GET /api/stats/`, `/stats/positions/`, `/stats/arrows/` (with `owner`) | shots, volume and ratings of private sessions left out for a coach |
| `GET /api/teams/<id>/overview/` | last session and arrows of 7 days from visible sessions only |
| `GET /api/teams/<id>/ranking/` | same |
| `GET /api/events/<id>/archers/`, `/events/mine/`, `POST /events/<id>/attach/` | private sessions not listed or used |
| `GET /api/media/`, `/media/<id>/`, file and thumbnail | follow session or default |
| `GET /api/notes/`, `PUT /api/notes/<uid>/` | notes on hidden sessions or clips hidden; a coach cannot write a note on them |
| `PUT /api/media/<id>/` by a coach into a private session | 400 on `session` ("object does not exist", as for an id that is not there) |
| `PUT /api/sessions/<id>/` by a coach that overlaps a private session of the archer | not merged into it: a merge would hand the coach the private one in the response |
| Evaluation scores that link a clip | the link is left out when the coach cannot see the clip |
| Data export (`/api/me/export/`) | own data only, so nothing is hidden; it gains the `visibility` fields |

Left as they are: `links_of` (the counts in "cannot cancel: 3 sessions are linked" for an event count private sessions too, since the event cannot be cancelled either way), and the stale copy a coach's phone may hold of a session that became private (nothing tells it; it goes at the next full refresh).

Team progress (`TeamProgressView`) reads evaluations only, not sessions **[fact]**, so it is unaffected apart from the clip link above. Equipment and setups are not covered: they are not part of a session's audience (a later subject if asked for).

## App

- Session screens: a toggle "Coaches can see this session" (on = `coaches`, off = `me`), and a lock mark on private sessions in the lists.
- Settings: the default for new sessions (account only).
- Photo or video in no session: both full-screen views (the player and the viewer in the photo grid) have an eye icon in the app bar that opens a Me / Coaches choice for the owner, at any time (on the server or still queued on the phone). The eye is crossed out when the clip is private. Without a choice of its own, it shows the default from Settings. For a clip in a session the eye says that it follows the session. The logic is `useClipVisibility`, the icons are `MediaActions`.
- A session logged offline leaves `visibility` out until the archer changes it, so the server applies the default; the pull takes the server's value. Same pattern as the other optional fields in `log-model.ts`.
- Coaches see nothing new: private sessions just are not there.

## Open points (not decided)

- **Several teams per archer**: an archer may want a session seen by the coaches of one team and not another. The audience may later become a level plus an optional list of teams. No column may block that: keep `visibility` a plain level and add a team list beside it later, do not encode teams into the level.
- Decided 2026-11-29 ([friends.md](friends.md)): an archer under 18 shares sessions at most with `friends`, shows the name at most to `team`, and makes friends only within their teams.
- Decided: a coach's own note on a session that later becomes private is hidden from the coach too. It comes back if the archer shares again.

## What was built

- The scale is in `server/core/audience.py` (re-exported by `core/access.py`, which also has `can_view`, `check_visibility`, `starting_visibility`): models take their choices from it without importing `access`. `TrainingSession.objects.visible_to(viewer)` and `Media.objects.visible_to(viewer)` are the filters; `visible_media`, `visible_notes` and `visible_sessions` call them.
- `visible_notes` hides a note on a session or clip the viewer coaches the archer of but may not see (author included); a note on something outside the viewer's reach is unchanged.
- The matrix is `server/training/tests/test_visibility.py`: five viewers against a private and a shared session for each route, and `test_every_route_is_classified`, which fails for a route that is neither in the matrix nor listed as carrying no training data.
- App: the toggle is on the session notes screen (`SessionDetailsView`), saved with the notes; a lock mark in the lists for `me`; the default under Settings (needs a connection, kept on the device for the label). Not shown without an account, for a session logged for another archer or a coach's copy of one they opened.
