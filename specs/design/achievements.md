# Achievements

Status: proposed
Issues: #213 (achievements), #194 (coach badges, in [checklists-and-badges.md](checklists-and-badges.md))
Date: 2026-12-01

Two kinds of awards. **Badges** come from a coach ("Platzreife"), see [checklists-and-badges.md](checklists-and-badges.md). **Achievements** ("Erfolge" in German) come from Fletchr on its own, for what an archer logged: the first session, 1,000 arrows, the first X, the first tournament, a new personal best. Nobody awards or takes back an achievement.

## Decisions (2026-12-01)

- **Name:** "Achievements" / "Erfolge", so they do not mix with the coaches' "Badges" / "Abzeichen".
- **Who sees them: as badges.** Whoever may open the archer's profile sees their achievements (`sees_person`, [person-profile.md](person-profile.md)).
- **Computed by the server**, which awards them when a session is uploaded or changed. The app checks the same rules on the device right after a session, so the hint shows offline too; the server's answer replaces it after the upload.
- **Retroactive, silently:** at launch every account gets the achievements its old sessions earn, dated by the session that earned them, without a hint.
- **First version:** count milestones, first hits, tournaments, personal bests.
- **Shown:** a hint on the session summary ("New: first 10"), and the coaches of the archer's teams see it (archer page, coach overview). No push.
- **Order:** coach badges (#194) first, achievements after; they share the display on the profile and in the roster.

## Catalogue

Kept in the repository as data (`shared/achievements.json`, read by server and app like `shared/target-faces.json`), texts through gettext and vue-i18n. A change to a threshold only adds achievements; one already reached stays.

| Group | Achievements | Counts |
|---|---|---|
| Sessions | 1, 10, 50, 100, 250, 500, 1,000 | sessions with at least one arrow (ends or volume) |
| Arrows | 100, 1,000, 5,000, 10,000, 25,000, 50,000, 100,000 | every arrow: plotted, typed and volume |
| First hits | first gold, first 10, first X | a shot on a face of kind `wa` (not field, not blank); gold is 9 or 10 |
| Tournaments | first tournament, 10 tournaments | sessions of type `competition` |
| Personal bests | a new best per round (below) | |

The numbers are a proposal **[to check: whether 100,000 arrows is in reach; a club archer shoots maybe 10,000 to 20,000 a year, my estimate]**.

### Personal bests

A **round** is distance, face and number of arrows: "18 m, WA 40 cm, 60 arrows". A session counts for a round when all of its scored ends have the same distance and face and the arrow count is one of 30, 36, 60, 72 (the usual round lengths; an open session with 47 arrows is no round). Only the whole session counts: a session with two distances or two faces is no round, and its distance blocks are not split into rounds (decided 2026-12-01).

- The best is the highest total, on a tie the one with more 10s and X, then the earlier one.
- The first session of a round is a best too, but it gets no hint ("New best" on the first try says nothing).
- Bests are worked out again from the sessions that exist, so deleting the best session brings the one before back. The achievement "new best on 2026-03-04" stays in the history.

## Model (server, in `training` or a new app `achievements`)

- `Achievement`: user (also a profile without an account), `key` (from the catalogue, e.g. `arrows_1000`, `first_x`), `session` (the one that earned it, null when deleted), `reached_at` (the session's start), `seen` (for the hint). Unique per user and key.
- `PersonalBest`: user, distance, face, arrows, `score`, `tens`, `xs`, `session`, `reached_at`. One row per round, worked out again when a session of that round changes. The history of bests is the `Achievement` rows with key `best` and the round in a `detail` field **[inferred: simpler than a second history table]**.
- Awarding runs after the upload of a session (offline-sync) and after an edit or delete, for that user only: counts are two aggregates, first hits and bests look at the changed session only, except a delete, which works the bests of its rounds out again.
- Launch: a data migration or management command per account, without `seen = false`, so nobody gets a hint for old sessions.

## Access

| | Archer | Coach of the team | Teammate, friend, stranger |
|---|---|---|---|
| Own achievements and bests | read | read | read when `sees_person` |
| Award, take back | no one | no one | no one |

## App

- **Session summary:** after saving, "New: first 10, 1,000 arrows". Offline the app works it out from the local log (`src/lib/achievements.ts`, same catalogue); after the upload the server's list counts. Divergence (the device has fewer sessions than the server) only means a hint is missing or comes late, never a wrong award, because the server stores them **[risk: two implementations of the same rules; shared test cases in `shared/` to keep them equal]**.
- **Profile (one-profile.md):** a section "Achievements" with the reached ones as icons, and for the archer themselves the next one per group ("2,340 of 5,000 arrows"). Bests in the statistics as a table per round.
- **Coach:** the archer page shows the latest achievements; the coach overview marks archers with a new achievement since the last visit **[open: what "new" means for a coach]**.

## Data protection, export, deletion

- Export of the archer's data: achievements and bests. Deleting the account deletes them.
- Achievements say how much and how well someone shoots. They follow the profile visibility, which a minor's profile already limits (friends.md).

## Not now

- Push for achievements, streaks ("4 weeks in a row"), achievements per team or club, rankings between archers, achievements for coaches, own achievements made by a club (that is a badge).

## Open

- Icons: from the curated Ionicons set of the badges, one per group.
