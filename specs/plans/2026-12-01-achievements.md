# Achievements

Status: planned
Design: [achievements.md](../design/achievements.md)
Issue: #213

Comes after the coach badges (stage 4 of [2026-11-30-checklists-and-badges.md](2026-11-30-checklists-and-badges.md)), whose display on the profile and in the roster it reuses. One PR on `develop`.

## Server

- [ ] `shared/achievements.json`: groups, keys, thresholds; shared test cases (sessions in, keys out) for server and app.
- [ ] `Achievement` (user, key, session, reached_at, seen, detail; unique per user and key, except `best`), `PersonalBest` (user, distance, face, arrows, score, tens, xs, session, reached_at). Migration.
- [ ] Awarding after a session upload, edit and delete (offline-sync paths), for that user only. Rounds: one distance, one face, 30/36/60/72 arrows, whole session.
- [ ] Launch: data migration over all accounts, `seen` true.
- [ ] Routes: achievements and bests in the person answer (`sees_person`), new ones in the upload answer for the hint, `POST .../seen/`.
- [ ] Export, deletion, transfer classification. Texts (gettext).
- [ ] Tests: each group, thresholds, first hits only on `wa` faces, best on a tie, deleted best brings the previous one back, retroactive run gives no hint, visibility.

## App

- [ ] `src/lib/achievements.ts` (same rules on the local log, the shared test cases in Vitest).
- [ ] Session summary hint; server list replaces the local one after upload.
- [ ] Profile section "Achievements", next one per group for the archer, bests per round in the statistics.
- [ ] Coach: latest achievements on the archer page and in the coach overview.
- [ ] Locales (en, de).

## Checks

- [ ] pytest, Vitest, type-check; phone: a session offline gives the hint, after upload it stays.
