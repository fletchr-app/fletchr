# One profile page

Status: implemented
Date: 2026-11-29
Builds on: [person-profile.md](person-profile.md) (replaces its two-page split), [session-visibility.md](session-visibility.md), [friends.md](friends.md). Plan: [2026-11-29-one-profile.md](../plans/2026-11-29-one-profile.md).

One page for every person: yourself (Du), an archer you coach, a teammate, a friend, a stranger. `/archers/:id` for everyone but yourself (the router sends your own id to `/you`), `usePersonProfile` in `src/composables/useProfile.ts`. The page has the same sections for everyone; what each section holds depends on what the viewer may see, decided by the server. The narrow `PersonView` and the guard that sent people there go away.

Markers: **[fact]** checked in the code, **[check]** verify before relying on it, **(decided)** confirmed by Tim, **(proposed)** my suggestion, not yet confirmed.

## Decisions

- **One page, sections by rights** (decided 2026-11-29). "Hidden" means the server does not send it; the app never receives data it then hides.
- **Coaches get the social parts too** (decided 2026-11-29): friend buttons, thumbs up and comments on the session cards. The server allows coaches to react already **[fact]** `reactable_sessions` includes `visible_to`.
- **Sessions** follow their own level, as now (decided 2026-11-29): a coach sees everything from `coaches` up with all fields; team, friends and strangers what `readable_by` gives them, without notes, ratings, goals, weather.
- **Equipment** gets its own setting in Settings, "Wer sieht meine Ausrüstung", on the usual scale (decided 2026-11-29). Default `coaches`, which is today's behavior (decided); `friends` for new accounts since #232, with the same rule for minors as training ([session-visibility.md](session-visibility.md)). It also governs the equipment on shared session pages (decided), which today is always empty for non-coaches **[fact]** `SharedSessionSerializer.PRIVATE_EMPTY`.
- **Photos and videos**: those in sessions the viewer may read (decided 2026-11-29: "they have a visibility"). Photos and videos in no session only for the owner and coaches, since their wider levels act as `coaches` **[fact]** `useClipVisibility.ts`. The consent rule for minors stays.
- **Coach only**: statistics, evaluations, coach notes, the profile line (hand, eye, age), the consent line, the details for competitions (#228; also for yourself), the archer menu (details, video consent, new session for the archer, profiles without an account) (decided 2026-11-29).
- **Du in the same rebuild** (decided 2026-11-29). Du already uses the same component **[fact]** `YouView` → `ArcherProfile` with `useOwnProfile`; it keeps its device-first data and gets the new session cards.

## The page

`ArcherProfile` stays the one component, fed by a `ProfileData`. Three sources fill it: `useOwnProfile` (Du, from the device, unchanged), and for anyone else one new `usePersonProfile(id)` that first asks `GET /api/people/<id>/` and then loads only the sections the answer allows. It replaces `useArcherProfile` and `PersonView`.

| Section | Du | Coach of the archer | Team, friend, stranger |
|---|---|---|---|
| Picture, name | yes | yes | yes (who can open the profile, as now) |
| Relation line, friend buttons | no | yes | yes |
| Profile line, consent | yes | yes | no |
| Equipment | yes | yes | when `equipment_visibility` reaches them |
| Sessions | own, cards | all from `coaches` up, cards | `readable_by`, cards |
| Evaluations | yes | yes | no |
| Statistics | yes | yes | no |
| Photos and videos | yes | yes | in sessions they read |
| Coach notes | shared ones | yes | no |
| Teams | yes | no | no |
| Menu in the app bar | yours | archer menu | none |

Sections a viewer has no right to are left out, not shown empty.

## Sessions as cards

The section "Letztes Training" shows the newest session as a `SessionCard` with thumbs up and comments, like the feed, and the arrow to all (decided 2026-11-29: one card, so the page stays short). Du: `/training` as now. Coach: today's archer session list (with the private fields); a session the coach logged on this device for the archer wins, with the server's thumbs and comments when it is the same one. Others: `/archers/:id/cards` (`PersonSessionsView`), the cards from `GET /api/people/<id>/sessions/`.

For the coach the cards need the coach read: `GET /api/people/<id>/sessions/` gives `visible_to` ∪ `readable_by` (decided 2026-11-29), so one endpoint feeds every card list. A tap opens the full session for the coach and the narrow one for the rest, as `GET /api/sessions/<id>/` does already **[fact]**.

## Server

- `GET /api/people/<id>/` says which sections the viewer may load: `coach_view` (statistics, evaluations, coach notes, details, menu) and `equipment`. Two flags were enough instead of a list. Each section's own endpoint still checks on its own.
- `Profile.equipment_visibility` (migration, default `coaches`, `friends` since #232). Minors at most `friends`, like sessions. In the data export and `PATCH /api/me/`.
- Equipment reads (`/api/bows/`, `/api/arrow-sets/`, setups) with `owner`: also for a viewer the owner's `equipment_visibility` reaches (relation `team`, `friends`, or `everyone` when the profile can be opened). Writes stay the owner's and their coach's.
- Session pages: `setup` and `setup_info` filled for team, friends and strangers when the equipment level reaches them.
- `GET /api/media/?owner=` includes the owner's public sessions (today only with `session` **[fact]**), so the photo tiles work for strangers too.

## Offline

Today the coach view polls and shows the device's copies of notes and evaluations **[fact]** `useNoteLibrary`. The new source remembers the last `GET /api/people/<id>/` answer per person on the device (store `people`), so a coach offline still gets the coach sections with what the device has (decided 2026-11-29). The coach sections poll as before, and only once the answer allows them. Others see what was loaded, and a line that profiles need a connection, as now.

## Not in this step

Statistics for friends (could follow a setting like equipment), blocking (#181, done in [blocking.md](blocking.md)).
