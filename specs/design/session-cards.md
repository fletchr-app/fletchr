# Session cards

Status: implemented, not yet checked on a phone (#77 later builds on it)
Date: 2026-11-28
Plan: [2026-11-28-session-cards.md](../plans/2026-11-28-session-cards.md)

The Training tab shows the archer's own sessions as big cards, like Strava's own activities, instead of the list of `SessionListItem` rows. The card is a component (`SessionCard`) so the team feed (#77) and the coach's `ArcherTrainingsView` can use it later.

## The card

Only what makes it recognizable; everything else stays on the session page.

- **Header**: avatar and name, date and time, place (`location`). The name is needed from the start: a coach's list holds sessions of other archers too (coach-opened sessions, profiles without an account).
- **Title and description**: new fields, written by the archer. Without a title: the event's name, else a generated one (decided, wording open, e.g. "Training", "Morning training").
- **Score**: score/max. Left out for a session without scored ends.
- **Face**: the full face with all arrows plotted (decided, not zoomed to the group). A session without shots (volume only) has no face, the card just ends after the score, like Strava's indoor activities without a map.
- A tap opens the session page, as today.
- A volume-only session shows its arrow count instead of a score, so its card is not empty.

Bow, arrow count, distance, Xs/10s, ratings, weather and so on are not on the card (decided).

## Data

- `TrainingSession` gets `title` (`CharField`, blank) and `description` (`TextField`, blank). Both offline first: in `log-model.ts`, sent in the upload, pulled back.
- **Not `notes`**: the existing `notes` field holds the archer's own thoughts and was written as such. Reusing it as the public description would show it to everyone once a session is shared with the team. Separate fields (decided).
- Own sessions come from the local log, so the tab works offline. Other archers' cards (coach view, later the feed) need the shots in the list response or a summary per session **[check]** what `GET /api/sessions/` returns today.

## Several faces in one session

`End.face` and `End.distance_m` are per end, so a session can mix faces or distances. The card shows the face and distance with the most arrows, and only those arrows; on a tie the one shot first (decided). Score/max still covers the whole session. The pick is logic without Vue, in `src/lib`, with a test.

## Open
- **Rendering**: one SVG per card is cheap, but with hundreds of sessions render only cards on screen **[check]** on a cheap Android phone.
- **Where title and description are edited**: the session details screen (`/training/:id/details`, next to the visibility choice), and maybe the end-of-session summary (72ce0db).
- Whether the card later shows visibility (lock as in the list today) and kudos/comments (#77).
