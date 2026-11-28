# Session cards in the Training tab

Date: 2026-11-28
Status: implemented, not yet checked on a phone
Design: [session-cards.md](../design/session-cards.md)

The Training tab shows the archer's own sessions as big cards (header, title and description, score/max, the face with the most arrows) instead of `SessionListItem` rows. Sessions get a title and a description. Visibility levels stay `me | coaches`; `team` and `everyone` come with the feed.

Markers: **[fact]** checked in the code, **[check]** verify before relying on it, **(decided)** a default Tim has to confirm.

## Facts

- `TrainingListView` builds its rows with `sessionRows` (`src/lib/session-rows.ts`) from three sources: sessions on the device, sessions only the server has (`SessionSummary` from `GET /api/sessions/`), and team trainings with notes or photos of the archer but no session (`/api/events/mine/`) **[fact]**.
- `SessionSummary` has counts and `score_total`, no ends or shots **[fact]**. A face can only be drawn for sessions on the device.
- `blocksOf` (`src/lib/session-view.ts`) already groups a session's ends by distance and face, with plotted and typed arrows **[fact]**. `FaceView` draws a face with arrows, read-only **[fact]**.
- There is no max score anywhere yet **[fact]**.
- The details of a session (`weather`, ratings, `goals`, `notes`) live in `LogSession.details`, left out until filled in, so an upload does not clear the server; the server maps them back in `session-view.ts` and merges them in `server/training/merge.py` (`FILLED_FIELDS`) **[fact]**. Title and description follow the same path.
- `SessionListItem` and `sessionRows` are also used by `ArcherProfile` (Home) and `ArcherTrainingsView` (coach) **[fact]**. Those stay on the list for now.

## Server

- [x] `TrainingSession.title` (`CharField(max_length=120, blank=True)`) and `description` (`TextField(blank=True)`), migration.
- [x] Both in `SessionWriteSerializer`, `SessionSerializer` and `SessionSummarySerializer`.
- [x] `merge.py`: add both to `FILLED_FIELDS` (the archer's session wins, an empty field takes the other's value).
- [x] Data export: both fields; the export uses `SessionSerializer` **[fact]**.
- [x] `npm run types:api`.
- [x] Tests: write and read both; summary has them; merge keeps the archer's title; a coach cannot write them on an archer's session (same as `notes`) **[check]** what the existing rule for `notes` is.

## App: data

- [x] `SessionDetails` gets `title` and `description` (`log-model.ts`); `session-view.ts` maps them from the server, `log-sync.ts` already sends `details` as a whole **[fact]**.
- [x] `src/lib/session-card.ts`, without Vue:
  - `cardBlock(session)`: the block from `blocksOf` with the most arrows (plotted + typed), on a tie the one shot first; `null` without ends (decided, design doc).
  - `maxScore(session)`: per end, arrows shot × the best ring value of its face; `null` when no end has a scoring face. Counts arrows shot, not `arrows_per_end`, so an unfinished end does not lower the ratio.
  - `fallbackTitle(session)`: event name, else the session type (decided; time-of-day titles like Strava's "Morning run" left out, wording via i18n keys).
- [x] Tests in `session-card.test.ts`: one face, mixed faces, tie, volume only, unscored face, unfinished end.
- [x] `SessionRow` gets optional `title`, `description`, `maxPoints`, and `card` (face, distance, plotted shots) for device sessions; server-only rows get `title` and `description` only.

## App: screens

- [x] `SessionCard.vue`:
  - Header: avatar and name, date and time, `location`. Lock icon for `me` as in `SessionListItem`.
  - Title (or fallback) and description (clamped to a few lines).
  - Score/max; left out without scored ends. Server-only rows show the score without max.
  - The face (`FaceView`, full face, decided). None for volume-only sessions and server-only rows.
  - "In progress" for an unfinished session.
  - Event-only rows (training without a session): header, event name as title, the note and media counts. No score, no face.
  - Tap opens `row.to`, as today.
- [x] `TrainingListView` uses `SessionCard` instead of `SessionListItem`.
- [x] `SessionDetailsView`: title and description at the top (`FormField`, description multiline), next to the visibility toggle. Only where the details are editable today **[check]** the condition.
- [x] Session page: title and description at the top of `SessionDetailsText` (session page, server session page, summary).
- [x] i18n: en and de for the new labels and the fallback title.
- [ ] Rendering: measure scrolling with ~200 sessions on a cheap phone; if slow, draw faces only for cards near the screen (`IntersectionObserver`).

## Not in this plan

- Shots in `SessionSummary` (faces on server-only rows and in the coach view): with the coach view or the feed.
- Cards on Home (`ArcherProfile`) and in `ArcherTrainingsView`.
- `team` and `everyone`, the feed, kudos and comments.
- Editing title and description on the end-of-session summary (72ce0db): later, if the details screen is too far away.

## Open

- Server-only rows without a face: rare for the archer's own sessions if the two-way sync pulls them onto the device **[check]** whether the pull puts every own session into the local log; if yes, the gap only matters for the coach view.
- Max length of the title (120 proposed).

## Done when

- [x] `npm run type-check`, `npm test`, `cd server && uv run pytest` pass.
- [ ] Checked on the phone (Dev app): cards for a scored session, a mixed session, a volume session, an event-only row, offline.
