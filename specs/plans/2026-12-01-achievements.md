# Achievements

Status: implemented (2026-12-01)
Design: [achievements.md](../design/achievements.md)
Issue: #213

Comes after the coach badges (stage 4 of [2026-11-30-checklists-and-badges.md](2026-11-30-checklists-and-badges.md)). One PR on `develop`.

## Look first

- [x] `AchievementMark.vue`: shield, hexagon, star, trophy, flame with the number; colours per step (bronze, silver, gold, two more) in `main.css`, light and dark. A preview of all achievements, agreed before the rest is built.

## Server

- [x] `shared/achievements.json`: groups, keys, steps, shape. (No shared test cases: the app does not work the rules out, decided 2026-12-01.)
- [x] `Achievement` (user, key, session, reached_at; unique per user and key; `seen` stays on the phone). Migration.
- [x] Awarding after a session, end and volume upload (a delete takes nothing back), for that user only: counts, first hits on `wa` faces, streak (at most 168 hours between starts, length in days).
- [x] Launch: data migration over all accounts (silent: the app takes its first list as seen).
- [x] Routes: `GET /api/me/achievements/` (list and progress), achievements in the person answer (`sees_person`), per session in the feed and session answer.
- [x] Export, deletion, transfer (worked out again for the target), privacy pages. No server texts needed (names are in the app).
- [x] Tests: each group, steps, first hits only on `wa` faces, streak (gap of exactly 7 days holds, 7 days and an hour breaks, several steps from one session), deleted session keeps the achievement, retroactive run gives no hint, visibility on profile and session.

## App

- [x] `src/lib/achievements.ts` (catalogue, marks, names, profile list with progress, new ones; Vitest). No rules on the phone.
- [x] `useAchievements` (copy on the phone, read after uploads) and the window for new ones (`AchievementsSheet`), held while a session is open.
- [x] Feed card and session page: the session's achievements.
- [x] Profile: reached ones as small marks and the running streak; page `/archers/<id>/achievements` with all of them and progress.
- [x] Locales (en, de).

## Checks

- [x] pytest (1534), Vitest (982), type-check. Phone (Dev app, 2026-12-01, dark theme): teammate's feed card shows "10 Einheiten", own card shows its achievements, the window for new ones after a session made on the server (1,000 arrows, first tournament) and not again after OK, profile marks, the achievements page with progress bars.
- [ ] Phone: light theme, a session shot on the phone offline and synced later (not checked).
