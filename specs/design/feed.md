# Feed

Status: implemented (#77, first step)
Date: 2026-11-28
Builds on: [session-cards.md](session-cards.md), [session-visibility.md](session-visibility.md). Plan: [2026-11-28-feed.md](../plans/2026-11-28-feed.md).

Start becomes a feed like Strava's: the archer's own sessions and the sessions their teammates share with the team, as cards (`SessionCard`), newest first. Kudos and comments are the next step, not this one (decided).

## Tabs (decided)

| Tab | What |
|---|---|
| Start | the feed, with a round plus button for a new session |
| Statistik | as today |
| Team | as today (account only) |
| Du | today's Start: the archer's profile; "Last session" leads to the list of all own sessions |
| Einstellungen | as today |

The Training tab goes. The session routes (`/training/new`, `/training/:id`, ...) stay; the list moves into Du.

## Who is in the feed

- **Own sessions**: all of them, whatever their visibility, from the device (`useLog`), so the feed works offline and shows unsent sessions.
- **Teammates' sessions**: `visibility` at least `team`, the owner shares a team with the viewer, and the owner's name is visible to the viewer (`Profile.visibility` at least `team`, `sees_person`). A session whose owner hides their name from the team is left out, since a card without a name says little (decided 2026-11-28).
- **Friends' sessions** (since [friends.md](friends.md)): `visibility` at least `friends` and an accepted friendship. The name rule does not apply: a friend always sees the name.
- **Not in the feed**: sessions of strangers at `everyone` (decided 2026-11-29; they show on the owner's profile, [person-profile.md](person-profile.md); team and friends get them in the feed, since the level includes them), sessions of profiles without an account (they stay `coaches`), sessions a coach sees only as coach (`coaches` level; decided 2026-11-28: a coach is a team member, so whatever an archer shares with the team reaches the coach's feed anyway).

## Visibility levels in this step

- `team` is accepted by the server and offered in the app: Nur ich / Coaches / Team, for a session and for the archer's default. The system default stays `coaches` (since #232 `friends` for adults, see [session-visibility.md](session-visibility.md)).
- `everyone` (Alle) is not offered and still refused by the server until there is a place where it does something: searching for archers, profiles of people outside one's teams, friends (decided 2026-11-28).

## What a teammate sees

- **Card**: as for own sessions (name and picture, date, place, title, description, score/max, the face with the most arrows).
- **Session page** (tap): results (ends, shots, plots, statistics of the session), title and description, the training it belongs to, photos and videos. **Not**: weather, physical and mental rating, goals, notes, equipment, coach notes (decided 2026-11-28). A coach of the archer still gets everything, as today.
- **Photos and videos** follow the session. Clips of an archer under 18 without consent on record are not shown to teammates, same rule as the profile picture (decided 2026-11-28).

## Two reads, not one

ADR 0009 has one filter, `visible_to(viewer)`, for every read of someone else's training data. That filter stays as it is and keeps meaning "the owner and their coaches": statistics, team overview and ranking, event lists, notes, `gone`, the coach's live view. Opening it to teammates would hand them notes, ratings and statistics they must not see.

The feed adds a second, narrower read: `TrainingSession.objects.shared_with(viewer)` (teammates, level `team`, name visible), used only by the feed list, the shared session page and media of those sessions (`shared_media`, `readable_media` in `media/access.py`). A teammate's copy of a session has weather, ratings, goals, notes and equipment empty (`SharedSessionSerializer`), a clip comes without its caption. Every other route stays on `visible_to`. A viewer who is both coach and teammate gets the coach's read.

**Only finished sessions** (#186, decided 2026-11-30): `shared_with` and `public` (and so everything built on them: feed, profile cards, the shared session page, photos, thumbs up and comments) take a session only once it is ended, or once it started more than `OPEN_SESSION_CAP` (4 hours) ago (`TrainingSessionQuerySet.finished`). Coaches keep following it live through `visible_to`. A session reopened within those 4 hours disappears again, with its thumbs up and comments, until it is finished again. No setting for showing a session in progress. The app ends a session left open for longer than 4 hours itself, at 4 hours after its start (`finishStale` in `log-model.ts`, on each sync), the same end the server assumes for merging. The server does not close sessions: the app uploads `ended_at` from its own copy and would open it again, and there is no scheduler. A session whose phone never syncs again stays open on the server but counts as finished after 4 hours.

## Data for a teammate's card

The card needs the shots of the chosen face. The feed response carries the ends in a compact form (face, distance, and per shot `x`, `y`, `spot`, `value`, `is_x`, `is_miss`), and the app picks the face and the max score with the same code as for own sessions (`session-card.ts`). One place for the rule, no Python copy. A page holds 20 sessions; a session has rarely more than 150 arrows **[check]** the response size with a long session.

## Paging and freshness

- `GET /api/feed/?cursor=&limit=20`, newest first, cursor pages on `started_at` (with `id` as tie-break). Own sessions are not in it: the app merges them in from the device.
- Loaded when Start opens and on pull to refresh; more when scrolling to the end. No polling.
- A session made private disappears at the next load; a card already on screen may still be there until then.
- Offline: own sessions only, with a line that teammates' sessions need a connection. No cache of other people's sessions on the device (proposed: less data about others on the phone).

## Open

- Local mode (no account): Start shows the own sessions only, the Team tab stays hidden as today **[inferred]**.
