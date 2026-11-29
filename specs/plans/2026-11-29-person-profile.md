# Person profile and level Alle

Status: implemented
Design: [person-profile.md](../design/person-profile.md) (#183, #77 fourth step)

## Server

- [x] `core/audience.py`: `ACCEPTED` gets `everyone`.
- [x] `TrainingSession.objects.public()`; `readable_sessions` includes it, thumbs and comments write through `reactable_sessions`.
- [x] `SessionDetailView`: a public session as `SharedSessionSerializer`. `shared_media` includes public sessions of adults.
- [x] `GET /api/people/<id>/` (person, relation, state, coach_view) and `GET /api/people/<id>/sessions/` (paged feed cards).
- [x] Comments carry `author_id` when the name is shown.
- [x] Tests: who opens a profile (stranger with and without `everyone`, minor, managed, teammate with hidden name), which sessions (team, friends, everyone, profile not everyone), session page and media for a stranger, thumbs and comments refused for a stranger, readable, feed unchanged for strangers.

## App

- [x] `everyone` in `VISIBILITIES`, globe on the card, hints.
- [x] `/archers/:id` guard (`coachOrPerson`): coach view, else the narrow profile `PersonView` at `/people/:id`, yourself `/you`.
- [x] Session page: no comment field and no thumb for a stranger (`can_react`).
- [x] Links from Friends screen, card head, comment author, roster.
- [x] `npm run types:api`.

## Docs

- [x] CHANGELOG, privacy policy, `feed.md`, `friends.md`, `session-visibility.md`, indexes.
- [x] pytest, Vitest, type-check, phone.
