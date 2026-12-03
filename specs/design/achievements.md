# Achievements

Status: implemented (#213, 2026-12-01)
Issues: #213 (achievements), #194 (coach badges, in [checklists-and-badges.md](checklists-and-badges.md))
Date: 2026-12-01

Two kinds of awards. **Badges** come from a coach ("Platzreife"), see [checklists-and-badges.md](checklists-and-badges.md). **Achievements** ("Erfolge" in German) come from Fletchr on its own, for what an archer logged: the first session, 1,000 arrows, the first X, the first competition, 90 days of training without a long break. Nobody awards or takes back an achievement. They are there to motivate the archer, not as a tool for the coach.

## Decisions (2026-12-01)

- **Name:** "Achievements" / "Erfolge", so they do not mix with the coaches' "Badges" / "Abzeichen".
- **Who sees them: as badges.** Whoever may open the archer's profile sees their achievements (`sees_person`, [person-profile.md](person-profile.md)). On a session they follow the session: whoever sees the session (feed, session page) sees what it earned.
- **Computed by the server only**, which awards them when a session, an end or a volume entry is uploaded. The app does not work the rules out (decided 2026-12-01, changing the first plan): the phone does not hold all of an archer's sessions, and ends go up live during a session, so a second copy of the rules would count wrong offline. The hint comes once the uploads are done: online seconds after the last end, offline at the next sync.
- **Retroactive, silently:** at launch every account gets the achievements its old sessions earn, dated by the session that earned them, without a hint.
- **First version small:** counts, first hits, competitions, streak. More achievements and higher steps later; personal bests later (they need round detection and working bests out again on a delete).
- **Shown:** a window "New achievements" with the large marks once the server has awarded them (not while a session of the archer is open), on the session in the feed and on its page, on the profile as small marks of the reached ones, and on a page of their own with all of them (decided 2026-12-01). No push, no separate display for coaches (the coach sees them where any viewer of the session or profile does).
- **Order:** coach badges (#194) first, achievements after.

## Catalogue

Kept in the repository as data (`shared/achievements.json`, read by server and app like `shared/target-faces.json`), texts through gettext and vue-i18n. A new step or a new group only adds achievements; one already reached stays.

| Group | Steps | Counts | Shape |
|---|---|---|---|
| Sessions | 1, 10, 50, 100, 250 | sessions with at least one arrow (ends or volume) | shield |
| Arrows | 1,000, 5,000, 10,000, 25,000 | every arrow: plotted, typed and volume | hexagon |
| First hits | first gold, first 10, first X | a shot on a face of kind `wa` (not field, not blank); gold is 9 or 10 | star |
| Competitions | 1, 10 | sessions of type `competition` (named "tournaments" in the code and the API; "Wettkampf" as the session type, so an archer finds how to earn it; renamed 2026-12-02, official tournaments are #173) | trophy |
| Streak | 30, 60, 90, 180, 365 days | see below | flame |

### Streak

- A streak holds while there are at most 7 days (168 hours) between the starts of two sessions that follow each other. Measured on the UTC times the server stores, so no time zone and no calendar week (decided 2026-12-01; the server keeps `started_at` in UTC without the archer's zone).
- Its length is the days from the first to the last session of the streak. A streak of 90 days earns 30, 60 and 90, each dated by the session that crossed the step.
- The profile shows the running streak to the archer: "Streak for 47 days, next session by Monday" (the day is the last session's start plus 7 days, in the phone's zone).
- A daily streak was considered and dropped: archers train 2 to 4 times a week, rest days belong to it, and a day needs a midnight too **[my estimate, not checked]**.

## Look

- Each achievement is a stylised element: the group's shape (shield, hexagon, star, trophy, flame) with the number in the middle ("100", "25k", "X", "90"). Numbers from 10,000 on are shortened ("10k", "25k"); the full number is in the text below.
- **Colour by step**, not by group: the first step of a group bronze, then silver, gold, and two more colours for the fourth and fifth step **[open: which, e.g. platinum and ruby]**. First hits count as steps in the order gold, 10, X.
- Own SVGs in the app (`src/components/AchievementMark.vue`), no icon library. The first sketch was too plain; the shapes get worked out with a preview of all steps in both themes before the rest is built **[open: final drawings]**.
- As large as they fit in the window for new ones and on the achievements page (60 px); small on the profile (34 px, icons only) and next to a text on the feed card and the session page (28 px), since the number is not readable at that size.

## Model (server, new app `achievements`)

- `Achievement`: user (also a profile without an account), `key` (from the catalogue, e.g. `arrows_1000`, `first_x`, `streak_90`), `session` (the one that earned it, null when deleted), `reached_at` (the session's start). Unique per user and key. No `seen` on the server: which ones were announced is kept on the phone (`useAchievements`), and the first list a phone reads counts as seen.
- Awarding (`achievements/rules.py`) runs after a session PUT, an end PUT and a volume PUT, for the owner only. It works everything out from all of the user's sessions, oldest first (two aggregate queries), and only adds what is missing, so the order of uploads does not matter. A delete changes nothing.
- A deleted session leaves its achievements in place (`session` null); they stay in the profile with their date and are on no card.
- Launch: a data migration (`0002_award_existing`) over every account with sessions. Silent, because the app takes its first list as seen.
- Routes: `GET /api/me/achievements/` (your list with session ids, and `progress`: counts and the running streak); `achievements` in the person answer (`/api/people/<id>/`, without session ids for someone else), in the feed and in the session answer (keys of that session).
- Transfer of an account: the source's achievements go, the target's are worked out again once the sessions have moved.

## Access

| | Archer | Coach of the team | Teammate, friend, stranger |
|---|---|---|---|
| Achievements on the profile | read | read | read when `sees_person` |
| Achievements on a session | with the session | with the session | with the session (`shared_with`, `public`) |
| Award, take back | no one | no one | no one |

## App

- **New ones:** `useAchievements` reads `/api/me/achievements/` when the uploads are done (and on start and reconnect), keeps it on the phone, and `AchievementsSheet` shows what is new since the last list, unless a session of the archer is still open. The window is fullscreen with the marks as large as they fit (`CelebrationSheet`, shared with new badges); they pop in one after another with a short burst (`CelebrationBurst`, #233); with reduced motion they are just there. The window stays until it is closed, since it may come long after the session.
- **Feed and session page:** the achievements the session earned, small mark and text. Teammates' sessions carry them in the feed answer; your own sessions take them from your list once the server has awarded them.
- **Profile (one-profile.md):** a section "Achievements" with the reached ones as small marks and, for yourself, the running streak; the arrow and a tap open the page.
- **Achievements page** (`/archers/<id>/achievements`): all achievements per group. Reached ones in colour, a tap gives the date; for yourself the others grey with a bar and "2,340 of 5,000" on a tap, and the streak line; someone else's page shows only the reached ones.

## Data protection, export, deletion

- Export of the archer's data: achievements. Deleting the account deletes them.
- Achievements say how much someone shoots. They follow the profile and session visibility, which a minor's profile already limits (friends.md).

## Not now

- Personal bests per round (distance, face, 30/36/60/72 arrows, whole session; worked out again on a delete), push for achievements, a separate display for coaches, achievements per team or club, rankings between archers, achievements for coaches, own achievements made by a club (that is a badge).
